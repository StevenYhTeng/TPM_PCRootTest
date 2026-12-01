import os
import sys
import time
import socket
import ctypes
import random
import datetime
import threading
import subprocess
import urllib.request
import concurrent.futures
import wave
import struct
import math
import re  # Added for UI XML parsing
import tkinter as tk
from tkinter import ttk, scrolledtext, messagebox, filedialog

# ==========================================
# Windows API Constants for preventing sleep
# ==========================================
ES_CONTINUOUS = 0x80000000
ES_SYSTEM_REQUIRED = 0x00000001

def prevent_system_sleep():
    if os.name == 'nt':
        try: ctypes.windll.kernel32.SetThreadExecutionState(ES_CONTINUOUS | ES_SYSTEM_REQUIRED)
        except Exception: pass

def allow_system_sleep():
    if os.name == 'nt':
        try: ctypes.windll.kernel32.SetThreadExecutionState(ES_CONTINUOUS)
        except Exception: pass

def get_cflags():
    if os.name == 'nt':
        return {'creationflags': subprocess.CREATE_NO_WINDOW}
    return {}

# ==========================================
# Basic Configuration
# ==========================================
LOG_DIR = "PC_Test_Logs"
os.makedirs(LOG_DIR, exist_ok=True)

class ADBStressGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("Android ADB Stress Test Console v4.4.6")
        self.root.geometry("1150x980")
        
        try: self.root.iconbitmap("app_icon.ico")
        except Exception: pass
            
        prevent_system_sleep()
        self.check_gdpr_consent()
        
        self.device_testing_state = {} 
        self.device_stop_event = {}     
        self.devices_status = {}       
        self.logcat_procs = {}
        self.monkey_procs = {}
        self.cpu_procs = {}
        self.dl_procs = {} 
        
        self.expected_disconnect = {}  
        self.device_adb_fail = {}      
        self.device_progress = {}      

        self.setup_ui()
        self.root.protocol("WM_DELETE_WINDOW", self.on_closing)
        
        threading.Thread(target=self._adb_watchdog, daemon=True).start()
        self.update_status_console()

    def check_gdpr_consent(self):
        msg = (
            "GDPR & Privacy Data Notice:\n\n"
            "This tool extracts System Logs (Logcat) and Bugreports from connected Android devices.\n"
            "All extracted data is stored STRICTLY LOCALLY in the 'PC_Test_Logs' directory on this machine "
            "and is NEVER transmitted over the internet by this software.\n\n"
            "Do you agree to proceed?"
        )
        consent = messagebox.askyesno("Privacy Consent & GDPR Compliance", msg)
        if not consent:
            allow_system_sleep()
            self.root.destroy()
            sys.exit(0)

    def get_all_local_subnets(self):
        subnets = set()
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.connect(("8.8.8.8", 80))
            local_ip = s.getsockname()[0]
            s.close()
            parts = local_ip.split('.')
            subnets.add(f"{parts[0]}.{parts[1]}.{parts[2]}.")
        except Exception: pass
            
        try:
            hostname = socket.gethostname()
            _, _, ips = socket.gethostbyname_ex(hostname)
            for ip in ips:
                if not ip.startswith("127.") and not ip.startswith("169.254."):
                    parts = ip.split('.')
                    subnets.add(f"{parts[0]}.{parts[1]}.{parts[2]}.")
        except Exception: pass
            
        if not subnets: return "192.168.1."
        return ", ".join(list(subnets))

    def setup_ui(self):
        left_container = tk.Frame(self.root, width=440, padx=10, pady=10)
        left_container.pack(side=tk.LEFT, fill=tk.Y)
        left_container.pack_propagate(False)

        self.btn_frame = tk.Frame(left_container)
        self.btn_frame.pack(side=tk.BOTTOM, fill=tk.X)

        self.btn_start = tk.Button(self.btn_frame, text="▶️ START Selected", font=("Arial", 12, "bold"), bg="#4CAF50", fg="white", command=self.start_test)
        self.btn_start.pack(fill=tk.X, pady=(0, 10))

        self.btn_stop = tk.Button(self.btn_frame, text="⏹️ STOP Selected", font=("Arial", 12, "bold"), bg="#F44336", fg="white", command=self.stop_test)
        self.btn_stop.pack(fill=tk.X, pady=(0, 10))

        self.btn_open_logs = tk.Button(self.btn_frame, text="📁 Open Logs", font=("Arial", 12), bg="#2196F3", fg="white", command=self.open_logs)
        self.btn_open_logs.pack(fill=tk.X)

        canvas = tk.Canvas(left_container)
        scrollbar = ttk.Scrollbar(left_container, orient="vertical", command=canvas.yview)
        control_frame = tk.Frame(canvas)

        control_frame.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))

        canvas.create_window((0, 0), window=control_frame, anchor="nw", width=400)
        canvas.configure(yscrollcommand=scrollbar.set)
        
        canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        dev_frame = tk.LabelFrame(control_frame, text="📱 Connected Devices Dashboard", font=("Arial", 10, "bold"), padx=10, pady=5)
        dev_frame.pack(fill=tk.X, pady=(0, 15))
        
        scan_frame = tk.Frame(dev_frame)
        scan_frame.pack(fill=tk.X, pady=(0, 5))
        
        local_prefixes = self.get_all_local_subnets()
        
        tk.Label(scan_frame, text="Subnet:", font=("Arial", 9)).pack(side=tk.LEFT)
        self.entry_ip_prefix = tk.Entry(scan_frame, font=("Arial", 9), width=18)
        self.entry_ip_prefix.insert(0, local_prefixes)
        self.entry_ip_prefix.pack(side=tk.LEFT, padx=(0, 2))
        
        self.entry_ip_start = tk.Entry(scan_frame, font=("Arial", 9), width=3)
        self.entry_ip_start.insert(0, "1")
        self.entry_ip_start.pack(side=tk.LEFT)
        
        tk.Label(scan_frame, text="-", font=("Arial", 9)).pack(side=tk.LEFT)
        
        self.entry_ip_end = tk.Entry(scan_frame, font=("Arial", 9), width=3)
        self.entry_ip_end.insert(0, "254")
        self.entry_ip_end.pack(side=tk.LEFT, padx=(0, 2))

        self.btn_scan = tk.Button(scan_frame, text="📡 Scan", font=("Arial", 9, "bold"), bg="#FF9800", fg="white", command=self.auto_connect_subnet)
        self.btn_scan.pack(side=tk.RIGHT, fill=tk.X, expand=True, padx=(5, 0))

        manual_conn_frame = tk.Frame(dev_frame)
        manual_conn_frame.pack(fill=tk.X, pady=(0, 5))

        tk.Label(manual_conn_frame, text="Manual IP:", font=("Arial", 9)).pack(side=tk.LEFT)
        self.entry_manual_ip = tk.Entry(manual_conn_frame, font=("Arial", 9), width=14)
        self.entry_manual_ip.pack(side=tk.LEFT, padx=(0, 2))
        
        self.btn_manual_conn = tk.Button(manual_conn_frame, text="🔗 Connect", font=("Arial", 9, "bold"), bg="#03A9F4", fg="white", command=self.manual_connect)
        self.btn_manual_conn.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(2, 0))

        self.btn_init_usb = tk.Button(manual_conn_frame, text="🔌 Init USB", font=("Arial", 9, "bold"), bg="#9C27B0", fg="white", command=self.init_usb_tcpip)
        self.btn_init_usb.pack(side=tk.RIGHT, fill=tk.X, expand=True, padx=(2, 0))

        self.device_listbox = tk.Listbox(dev_frame, selectmode=tk.MULTIPLE, height=5, font=("Consolas", 10), exportselection=False)
        self.device_listbox.pack(fill=tk.X, pady=(0, 5))
        
        self.btn_refresh_dev = tk.Button(dev_frame, text="🔄 Refresh Devices", command=self.refresh_devices)
        self.btn_refresh_dev.pack(fill=tk.X)

        tk.Label(control_frame, text="⚙️ Configure Next Test", font=("Arial", 12, "bold")).pack(anchor=tk.W, pady=(0, 5))
        
        self.test_type_var = tk.StringVar(value="[APM] System Restart & Shutdown Stress")
        self.last_valid_test = self.test_type_var.get()
        
        test_options = [
            "--- 🚀 APM Core Test Suites ---",
            "[APM] System Restart & Shutdown Stress",
            "[APM] Connectivity (WiFi/BT/Airplane) Toggle",
            "[APM] Data I/O (Browser Download)",
            "[APM] Burn-in (Video Streaming)",
            "[APM] Power & Display (Wake-up & Brightness)",
            "[APM] Camera & Media Stress",
            
            "--- 📷 Camera & Media ---",
            "Camera - Front/Rear",
            "Camera - Continuous Shooting (100 shots)",
            "Camera - Switch Storage Space (Ext/Int)",
            "Video - Local Video Playback Stress",
            "Audio - Playback & Controls Stress",
            "Audio - Background Play & Screen Lock",
            
            "--- 💾 System & Storage I/O ---",
            "Storage I/O Stress (1GB dd)",
            "Storage Fake OOM Fill (%)",
            "Local File Copy Stress",
            "Download Multiple Files via WiFi (<100MB)",
            "Download Large Files via WiFi (>200MB)",
            "Background Download Stress (curl/wget)",
            "CPU Thermal Throttling (Mins)",
            "Battery Spoofing & Power State",
            "Brightness Random Toggle Stress",
            
            "--- 📱 Apps & Framework ---",
            "Batch APK Installation Stress",
            "Multi-App Background & One-Click Clean",
            "MDM Framework Stress (Work Profile)",
            "Monkey (System-wide Random)",
            "Monkey (Specific App)",
            "App Cold-Start & Kill",
            "App Clear Data & Restart",
            "Gallery UI Tap",
            
            "--- ⚙️ Hardware & Sensors ---",
            "Fingerprint HAL Stress",
            "Microphone Audio HAL Stress",
            "Mic/Camera Privacy Toggle",
            "Standalone: WiFi ON/OFF",
            "Standalone: Bluetooth ON/OFF",
            "Standalone: Mobile Data Toggle",
            "Standalone: Airplane Mode Toggle"
        ]
        
        self.combo_test = ttk.Combobox(control_frame, textvariable=self.test_type_var, values=test_options, state="readonly", font=("Arial", 11))
        self.combo_test.pack(fill=tk.X, pady=(0, 10))
        self.combo_test.bind("<<ComboboxSelected>>", self.on_test_type_changed)

        target_frame = tk.Frame(control_frame)
        target_frame.pack(fill=tk.X, pady=(0, 5))
        
        self.lbl_target = tk.Label(target_frame, text="🎯 Target (Cycles/Mins):", font=("Arial", 10, "bold"))
        self.lbl_target.pack(side=tk.LEFT)
        self.entry_target = tk.Entry(target_frame, font=("Arial", 11), width=10)
        self.entry_target.insert(0, "60")
        self.entry_target.pack(side=tk.LEFT, padx=5)

        self.osd_var = tk.BooleanVar(value=True)
        self.chk_osd = tk.Checkbutton(control_frame, text="🖥️ Show OSD Watermark (Needs TPM_OSD.apk)", variable=self.osd_var, font=("Arial", 9, "bold"), fg="#1976D2")
        self.chk_osd.pack(anchor=tk.W, pady=(0, 10))

        # --- Dynamic Sub-Frames ---
        self.reboot_frame = tk.LabelFrame(control_frame, text="Reboot & Shutdown Settings", padx=10, pady=5)
        rf_top = tk.Frame(self.reboot_frame)
        rf_top.pack(fill=tk.X, pady=(0, 5))
        tk.Label(rf_top, text="⏱️ Wait after boot (sec):", font=("Arial", 9)).pack(side=tk.LEFT)
        self.entry_reboot_up = tk.Entry(rf_top, font=("Arial", 10), width=5)
        self.entry_reboot_up.insert(0, "60")
        self.entry_reboot_up.pack(side=tk.LEFT, padx=(0, 10))
        tk.Label(rf_top, text="⌛ Timeout (Mins):", font=("Arial", 9)).pack(side=tk.LEFT)
        self.entry_reboot_timeout = tk.Entry(rf_top, font=("Arial", 10), width=5)
        self.entry_reboot_timeout.insert(0, "15")
        self.entry_reboot_timeout.pack(side=tk.LEFT)
        self.do_shutdown_var = tk.BooleanVar(value=False)
        self.chk_do_shutdown = tk.Checkbutton(self.reboot_frame, text="🛑 Include Shutdown Phase", variable=self.do_shutdown_var, fg="#F44336", command=self.verify_shutdown_check)
        self.chk_do_shutdown.pack(anchor=tk.W)
        tk.Label(self.reboot_frame, text="⏳ Wait after shutdown (sec):", font=("Arial", 9)).pack(anchor=tk.W)
        self.entry_reboot_down = tk.Entry(self.reboot_frame, font=("Arial", 10))
        self.entry_reboot_down.insert(0, "30")
        self.entry_reboot_down.pack(fill=tk.X)
        
        self.apm_conn_frame = tk.LabelFrame(control_frame, text="Connectivity Toggle Settings", padx=10, pady=10)
        self.apm_wifi_var = tk.BooleanVar(value=True)
        self.apm_bt_var = tk.BooleanVar(value=True)
        self.apm_air_var = tk.BooleanVar(value=True)
        tk.Checkbutton(self.apm_conn_frame, text="Toggle WiFi", variable=self.apm_wifi_var).pack(side=tk.LEFT, padx=5)
        tk.Checkbutton(self.apm_conn_frame, text="Toggle Bluetooth", variable=self.apm_bt_var).pack(side=tk.LEFT, padx=5)
        tk.Checkbutton(self.apm_conn_frame, text="Toggle Airplane Mode", variable=self.apm_air_var).pack(side=tk.LEFT, padx=5)
        
        self.audio_frame = tk.LabelFrame(control_frame, text="Audio Test Settings", padx=10, pady=10)
        af1 = tk.Frame(self.audio_frame); af1.pack(fill=tk.X, pady=2)
        tk.Label(af1, text="Local Audio Files:").pack(side=tk.LEFT)
        self.entry_audio_local = tk.Entry(af1, font=("Arial", 10))
        self.entry_audio_local.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=5)
        tk.Button(af1, text="Browse", command=self.browse_audio_files).pack(side=tk.RIGHT)
        af2 = tk.Frame(self.audio_frame); af2.pack(fill=tk.X, pady=(5,0))
        tk.Label(af2, text="Device Dest Path:").pack(side=tk.LEFT)
        self.entry_audio_remote = tk.Entry(af2, font=("Arial", 10))
        self.entry_audio_remote.insert(0, "/sdcard/Download/test_audio.mp3")
        self.entry_audio_remote.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=5)

        self.local_video_frame = tk.LabelFrame(control_frame, text="Local Video Playback Settings", padx=10, pady=10)
        lv1 = tk.Frame(self.local_video_frame); lv1.pack(fill=tk.X, pady=2)
        tk.Label(lv1, text="Local Video Files:").pack(side=tk.LEFT)
        self.entry_local_vids = tk.Entry(lv1, font=("Arial", 10))
        self.entry_local_vids.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=5)
        tk.Button(lv1, text="Browse", command=self.browse_local_videos).pack(side=tk.RIGHT)
        lv2 = tk.Frame(self.local_video_frame); lv2.pack(fill=tk.X, pady=(5,0))
        tk.Label(lv2, text="Play Duration per Cycle (sec):").pack(side=tk.LEFT)
        self.entry_local_vid_time = tk.Entry(lv2, font=("Arial", 10), width=10)
        self.entry_local_vid_time.insert(0, "300")
        self.entry_local_vid_time.pack(side=tk.LEFT, padx=5)

        self.mdm_frame = tk.LabelFrame(control_frame, text="MDM Test Settings & Provisioning", padx=10, pady=10)
        self.install_mdm_var = tk.BooleanVar(value=True)
        tk.Checkbutton(self.mdm_frame, text="📦 Auto-Install MDM APK (-g)", variable=self.install_mdm_var).pack(anchor=tk.W)
        mf = tk.Frame(self.mdm_frame); mf.pack(fill=tk.X, pady=(2, 5))
        self.entry_mdm_apk = tk.Entry(mf, font=("Arial", 10)); self.entry_mdm_apk.insert(0, "mdm_test.apk"); self.entry_mdm_apk.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 5))
        tk.Button(mf, text="Browse", command=self.browse_mdm_apk).pack(side=tk.RIGHT)
        self.set_owner_var = tk.BooleanVar(value=True)
        tk.Checkbutton(self.mdm_frame, text="👑 Set MDM Owner (Profile/Device) & Grant Permissions", variable=self.set_owner_var).pack(anchor=tk.W)
        self.entry_mdm_comp = tk.Entry(self.mdm_frame, font=("Arial", 10)); self.entry_mdm_comp.insert(0, "com.mdm.client/.MyDeviceAdminReceiver"); self.entry_mdm_comp.pack(fill=tk.X)

        self.oom_frame = tk.LabelFrame(control_frame, text="OOM Storage Fill Settings", padx=10, pady=10)
        tk.Label(self.oom_frame, text="📈 Target Fill Percentage (%):", font=("Arial", 9)).pack(anchor=tk.W)
        self.entry_oom_pct = tk.Entry(self.oom_frame, font=("Arial", 10)); self.entry_oom_pct.insert(0, "95"); self.entry_oom_pct.pack(fill=tk.X, pady=(0, 5))
        tk.Label(self.oom_frame, text="⏳ Hold Duration (Mins):", font=("Arial", 9)).pack(anchor=tk.W)
        self.entry_oom_mins = tk.Entry(self.oom_frame, font=("Arial", 10)); self.entry_oom_mins.insert(0, "5"); self.entry_oom_mins.pack(fill=tk.X, pady=(0, 5))

        self.dl_frame = tk.LabelFrame(control_frame, text="Download Stress Settings", padx=10, pady=10)
        self.dl_presets = {
            "Google CTS Media 1.5 [Global] (~240MB)": {"url": "https://dl.google.com/dl/android/cts/android-cts-media-1.5.zip", "file": "android-cts-media-1.5.zip", "timeout": "300"},
            "Google Platform Tools [Global] (~15MB)": {"url": "https://dl.google.com/android/repository/platform-tools-latest-windows.zip", "file": "platform-tools-latest-windows.zip", "timeout": "120"},
            "Tencent WeChat Setup [China] (~210MB)": {"url": "https://dldir1.qq.com/weixin/Windows/WeChatSetup.exe", "file": "WeChatSetup.exe", "timeout": "300"},
            "Tsinghua Ubuntu ISO [China] (~2.6GB)": {"url": "https://mirrors.tuna.tsinghua.edu.cn/ubuntu-releases/24.04/ubuntu-24.04.1-live-server-amd64.iso", "file": "ubuntu-24.04.1-live-server-amd64.iso", "timeout": "1800"} 
        }
        tk.Label(self.dl_frame, text="📂 Quick Select Test File:", font=("Arial", 9, "bold")).pack(anchor=tk.W)
        self.combo_dl_preset = ttk.Combobox(self.dl_frame, values=list(self.dl_presets.keys()), state="readonly", font=("Arial", 9))
        self.combo_dl_preset.set("Google CTS Media 1.5 [Global] (~240MB)")
        self.combo_dl_preset.pack(fill=tk.X, pady=(0, 5))
        self.combo_dl_preset.bind("<<ComboboxSelected>>", self.on_dl_preset_changed)
        
        tk.Label(self.dl_frame, text="🔗 Download URL:", font=("Arial", 9)).pack(anchor=tk.W)
        self.entry_dl_url = tk.Entry(self.dl_frame, font=("Arial", 10))
        self.entry_dl_url.insert(0, self.dl_presets["Google CTS Media 1.5 [Global] (~240MB)"]["url"]) 
        self.entry_dl_url.pack(fill=tk.X)
        
        tk.Label(self.dl_frame, text="📄 Expected Filename:", font=("Arial", 9)).pack(anchor=tk.W)
        self.entry_dl_file = tk.Entry(self.dl_frame, font=("Arial", 10))
        self.entry_dl_file.insert(0, self.dl_presets["Google CTS Media 1.5 [Global] (~240MB)"]["file"]) 
        self.entry_dl_file.pack(fill=tk.X)
        
        tk.Label(self.dl_frame, text="⏱️ Timeout (sec):", font=("Arial", 9)).pack(anchor=tk.W)
        self.entry_dl_timeout = tk.Entry(self.dl_frame, font=("Arial", 10))
        self.entry_dl_timeout.insert(0, "300") 
        self.entry_dl_timeout.pack(fill=tk.X)
        
        self.delete_dl_var = tk.BooleanVar(value=True)
        self.chk_delete_dl = tk.Checkbutton(self.dl_frame, text="Delete file after cycle/test completes", variable=self.delete_dl_var)
        self.chk_delete_dl.pack(anchor=tk.W)

        self.wifi_dl_frame = tk.LabelFrame(control_frame, text="WiFi Multiple Download Settings", padx=10, pady=10)
        tk.Label(self.wifi_dl_frame, text="🔄 Concurrent Files to Download:", font=("Arial", 9)).pack(anchor=tk.W)
        self.entry_wifi_dl_concurrent = tk.Entry(self.wifi_dl_frame, font=("Arial", 10))
        self.entry_wifi_dl_concurrent.insert(0, "5")
        self.entry_wifi_dl_concurrent.pack(fill=tk.X, pady=(0, 5))
        
        tk.Label(self.wifi_dl_frame, text="--- Auto Connect WiFi (Optional) ---", fg="grey", font=("Arial", 8)).pack(pady=(5,0))
        wf1 = tk.Frame(self.wifi_dl_frame)
        wf1.pack(fill=tk.X, pady=2)
        tk.Label(wf1, text="SSID:", width=5, anchor="e").pack(side=tk.LEFT)
        self.entry_wifi_ssid = tk.Entry(wf1, font=("Arial", 10))
        self.entry_wifi_ssid.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=5)
        
        wf2 = tk.Frame(self.wifi_dl_frame)
        wf2.pack(fill=tk.X, pady=2)
        tk.Label(wf2, text="PWD:", width=5, anchor="e").pack(side=tk.LEFT)
        self.entry_wifi_pwd = tk.Entry(wf2, font=("Arial", 10))
        self.entry_wifi_pwd.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=5)
        tk.Button(wf2, text="🔍 Scan AP", command=self.scan_wifi_ui, font=("Arial", 8)).pack(side=tk.RIGHT)

        self.copy_frame = tk.LabelFrame(control_frame, text="Local File Copy Settings", padx=10, pady=10)
        tk.Label(self.copy_frame, text="Source File/Directory (e.g. /sdcard/DCIM):", font=("Arial", 9)).pack(anchor=tk.W)
        self.entry_copy_src = tk.Entry(self.copy_frame, font=("Arial", 10))
        self.entry_copy_src.insert(0, "/data/local/tmp/source_test")
        self.entry_copy_src.pack(fill=tk.X, pady=(0, 5))
        tk.Label(self.copy_frame, text="Destination Directory (e.g. /sdcard/Download):", font=("Arial", 9)).pack(anchor=tk.W)
        self.entry_copy_dest = tk.Entry(self.copy_frame, font=("Arial", 10))
        self.entry_copy_dest.insert(0, "/data/local/tmp/dest_test")
        self.entry_copy_dest.pack(fill=tk.X, pady=(0, 5))

        self.apk_install_frame = tk.LabelFrame(control_frame, text="Batch APK Install Settings", padx=10, pady=10)
        tk.Label(self.apk_install_frame, text="Local Folder containing APKs:", font=("Arial", 9)).pack(anchor=tk.W)
        apk_f = tk.Frame(self.apk_install_frame)
        apk_f.pack(fill=tk.X)
        self.entry_apk_folder = tk.Entry(apk_f, font=("Arial", 10))
        self.entry_apk_folder.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 5))
        tk.Button(apk_f, text="Browse", command=self.browse_apk_folder).pack(side=tk.RIGHT)

        self.app_frame = tk.LabelFrame(control_frame, text="App & Monkey Settings", padx=10, pady=10)
        tk.Label(self.app_frame, text="📦 Target Package (comma-separated):", font=("Arial", 9)).pack(anchor=tk.W)
        self.entry_pkg = tk.Entry(self.app_frame, font=("Arial", 10)); self.entry_pkg.pack(fill=tk.X, pady=(0, 5))
        af = tk.Frame(self.app_frame); af.pack(fill=tk.X, pady=5)
        self.include_sys_apps_var = tk.BooleanVar(value=False)
        tk.Checkbutton(af, text="Include System Apps", variable=self.include_sys_apps_var, fg="#9C27B0").pack(side=tk.LEFT)
        self.btn_fetch_apps = tk.Button(af, text="🔍 Fetch Apps", command=self.fetch_apps_ui)
        self.btn_fetch_apps.pack(side=tk.RIGHT, fill=tk.X, expand=True, padx=(5, 0))
        tk.Label(self.app_frame, text="⏱️ Tap Interval (Monkey only, ms):", font=("Arial", 9)).pack(anchor=tk.W)
        self.entry_throttle = tk.Entry(self.app_frame, font=("Arial", 10)); self.entry_throttle.insert(0, "300"); self.entry_throttle.pack(fill=tk.X, pady=(0, 5))
        self.ignore_crash_var = tk.BooleanVar(value=True)
        self.chk_ignore_crash = tk.Checkbutton(self.app_frame, text="Ignore Crash (Monkey & OOM)", variable=self.ignore_crash_var)
        self.chk_ignore_crash.pack(anchor=tk.W)
        self.ignore_anr_var = tk.BooleanVar(value=True)
        self.chk_ignore_anr = tk.Checkbutton(self.app_frame, text="Ignore ANR / Timeouts (Monkey & OOM)", variable=self.ignore_anr_var)
        self.chk_ignore_anr.pack(anchor=tk.W)
        self.skip_sys_apps_var = tk.BooleanVar(value=False)
        self.chk_skip_sys_apps = tk.Checkbutton(self.app_frame, text="Skip System Apps during Monkey (Blacklist)", variable=self.skip_sys_apps_var, fg="#D32F2F", font=("Arial", 9, "bold"))
        self.chk_skip_sys_apps.pack(anchor=tk.W, pady=(5, 0))

        self.storage_frame = tk.LabelFrame(control_frame, text="Storage I/O Settings", padx=10, pady=10)
        tk.Label(self.storage_frame, text="Target Paths (comma-separated):", font=("Arial", 9)).pack(anchor=tk.W)
        self.entry_storage_paths = tk.Entry(self.storage_frame, font=("Arial", 10)); self.entry_storage_paths.insert(0, "/data/local/tmp"); self.entry_storage_paths.pack(fill=tk.X, pady=(0, 5))
        tk.Button(self.storage_frame, text="🔍 Fetch Available Storages (Mounts)", command=self.fetch_storages_ui, fg="blue").pack(fill=tk.X, pady=5)
        self.concurrent_io_var = tk.BooleanVar(value=False)
        tk.Checkbutton(self.storage_frame, text="Test Concurrent (Default: Sequential)", variable=self.concurrent_io_var).pack(anchor=tk.W)

        self.video_frame = tk.LabelFrame(control_frame, text="Video Streaming Settings", padx=10, pady=10)
        self.vid_presets = {
            "Global [YouTube Endless Music]": "https://www.youtube.com/watch?v=oa1qKT-VJvo",
            "China [W3C Standard MP4]": "https://media.w3.org/2010/05/sintel/trailer.mp4"
        }
        tk.Label(self.video_frame, text="🌍 Region Preset:", font=("Arial", 9)).pack(anchor=tk.W)
        self.combo_vid_preset = ttk.Combobox(self.video_frame, values=list(self.vid_presets.keys()), state="readonly", font=("Arial", 9))
        self.combo_vid_preset.set("Global [YouTube Endless Music]")
        self.combo_vid_preset.pack(fill=tk.X, pady=(0, 5))
        self.combo_vid_preset.bind("<<ComboboxSelected>>", self.on_vid_preset_changed)

        tk.Label(self.video_frame, text="🔗 Custom Video URL:", font=("Arial", 9)).pack(anchor=tk.W)
        self.entry_vid_url = tk.Entry(self.video_frame, font=("Arial", 10))
        self.entry_vid_url.insert(0, self.vid_presets["Global [YouTube Endless Music]"])
        self.entry_vid_url.pack(fill=tk.X, pady=(0, 10))

        vid_time_frame = tk.Frame(self.video_frame)
        vid_time_frame.pack(fill=tk.X)

        tk.Label(vid_time_frame, text="Hrs/Cyc:", font=("Arial", 9)).pack(side=tk.LEFT)
        self.entry_vid_hours = tk.Entry(vid_time_frame, font=("Arial", 9), width=5)
        self.entry_vid_hours.insert(0, "2")
        self.entry_vid_hours.pack(side=tk.LEFT, padx=(0, 10))

        tk.Label(vid_time_frame, text="Cycles:", font=("Arial", 9)).pack(side=tk.LEFT)
        self.entry_vid_cycles = tk.Entry(vid_time_frame, font=("Arial", 9), width=5)
        self.entry_vid_cycles.insert(0, "5")
        self.entry_vid_cycles.pack(side=tk.LEFT, padx=(0, 10))

        tk.Label(vid_time_frame, text="Pause(M):", font=("Arial", 9)).pack(side=tk.LEFT)
        self.entry_vid_pause = tk.Entry(vid_time_frame, font=("Arial", 9), width=5)
        self.entry_vid_pause.insert(0, "5")
        self.entry_vid_pause.pack(side=tk.LEFT)

        self.screen_frame = tk.LabelFrame(control_frame, text="Screen ON/OFF Settings", padx=10, pady=10)
        tk.Label(self.screen_frame, text="🌙 Sleep Duration (sec):", font=("Arial", 9)).pack(anchor=tk.W)
        self.entry_sleep_time = tk.Entry(self.screen_frame, font=("Arial", 10))
        self.entry_sleep_time.insert(0, "10") 
        self.entry_sleep_time.pack(fill=tk.X, pady=(0, 5))
        
        tk.Label(self.screen_frame, text="☀️ Wake Duration (sec):", font=("Arial", 9)).pack(anchor=tk.W)
        self.entry_wake_time = tk.Entry(self.screen_frame, font=("Arial", 10))
        self.entry_wake_time.insert(0, "10") 
        self.entry_wake_time.pack(fill=tk.X, pady=(0, 5))

        self.fp_frame = tk.LabelFrame(control_frame, text="Fingerprint / Biometric Settings", padx=10, pady=8)
        tk.Label(self.fp_frame, text="🧪 Test Mode:", font=("Arial", 9, "bold")).pack(anchor=tk.W)
        self.fp_mode_var = tk.StringVar(value="1. HAL Sync + Sleep/Wake Stress")
        fp_modes = [
            "1. HAL Sync + Sleep/Wake Stress",
            "2. Standard BiometricPrompt Functional Stress",
            "3. cmd fingerprint / Virtual HAL Auto-Sim",
            "4. USB / Vendor SDK Stress (No Enroll)"
        ]
        self.combo_fp_mode = ttk.Combobox(self.fp_frame, textvariable=self.fp_mode_var, values=fp_modes, state="readonly", font=("Arial", 9))
        self.combo_fp_mode.pack(fill=tk.X, pady=(0, 5))

        tk.Label(self.fp_frame, text="📦 BiometricPrompt Helper Component (Mode 2/3):", font=("Arial", 9)).pack(anchor=tk.W)
        self.entry_fp_comp = tk.Entry(self.fp_frame, font=("Arial", 9))
        self.entry_fp_comp.insert(0, "com.tpm.osd/.BiometricTestActivity")
        self.entry_fp_comp.pack(fill=tk.X, pady=(0, 5))

        self.fp_auto_cancel_var = tk.BooleanVar(value=True)
        tk.Checkbutton(
            self.fp_frame,
            text="⏱️ Auto-Cancel Prompt after 4s (Unattended Stress)",
            variable=self.fp_auto_cancel_var,
            font=("Arial", 9)
        ).pack(anchor=tk.W, pady=(0, 4))

        tk.Label(self.fp_frame, text="🔌 USB VID:PID Filter (Mode 4, e.g. 05ba: or blank=Auto):", font=("Arial", 9)).pack(anchor=tk.W)
        self.entry_fp_usb_id = tk.Entry(self.fp_frame, font=("Arial", 9))
        self.entry_fp_usb_id.insert(0, "")
        self.entry_fp_usb_id.pack(fill=tk.X, pady=(0, 5))

        tk.Label(self.fp_frame, text="📱 Vendor SDK App Package (Mode 4, Optional):", font=("Arial", 9)).pack(anchor=tk.W)
        self.entry_fp_vendor_pkg = tk.Entry(self.fp_frame, font=("Arial", 9))
        self.entry_fp_vendor_pkg.insert(0, "")
        self.entry_fp_vendor_pkg.pack(fill=tk.X, pady=(0, 2))

        # 右側面板：修改為 PanedWindow 雙層結構
        right_frame = tk.Frame(self.root, padx=10, pady=10)
        right_frame.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True)
        
        self.tpm_dashboard = tk.Frame(right_frame, bg="#1E1E1E", bd=2, relief=tk.RAISED)
        self.tpm_dashboard.pack(fill=tk.X, pady=(0, 10))
        
        self.lbl_tpm_title = tk.Label(self.tpm_dashboard, text="⚡ TPM / APM Executive Dashboard", font=("Arial", 16, "bold"), fg="#FFD700", bg="#1E1E1E", pady=10)
        self.lbl_tpm_title.pack(fill=tk.X)
        self.lbl_tpm_title.bind("<Double-Button-1>", self.trigger_easter_egg)
        
        stats_frame = tk.Frame(self.tpm_dashboard, bg="#1E1E1E")
        stats_frame.pack(fill=tk.X, pady=(0, 10))
        
        self.lbl_stat_devs = tk.Label(stats_frame, text="Connected Devices: 0", font=("Consolas", 12, "bold"), fg="#00FF00", bg="#1E1E1E", width=25)
        self.lbl_stat_devs.pack(side=tk.LEFT, expand=True)
        
        self.lbl_stat_tests = tk.Label(stats_frame, text="Active Tests: 0", font=("Consolas", 12, "bold"), fg="#00FFFF", bg="#1E1E1E", width=25)
        self.lbl_stat_tests.pack(side=tk.RIGHT, expand=True)

        # 建立上下分割視窗
        paned = tk.PanedWindow(right_frame, orient=tk.VERTICAL, sashwidth=6, bg="#555555")
        paned.pack(fill=tk.BOTH, expand=True)
        
        frame_top = tk.Frame(paned, bg="#1E1E1E")
        frame_bot = tk.Frame(paned, bg="#1E1E1E")
        paned.add(frame_top, minsize=200)
        paned.add(frame_bot, minsize=100)

        # 上半部：Log 顯示區
        log_header_frame = tk.Frame(frame_top, bg="#1E1E1E")
        log_header_frame.pack(fill=tk.X, pady=(0, 5))
        tk.Label(log_header_frame, text="📝 Real-time Multi-Device Log", font=("Arial", 12, "bold"), bg="#1E1E1E", fg="white").pack(side=tk.LEFT)
        tk.Button(log_header_frame, text="📋 Copy Logs", font=("Arial", 9, "bold"), bg="#2196F3", fg="white", command=self.copy_logs).pack(side=tk.RIGHT)

        self.text_log = scrolledtext.ScrolledText(frame_top, font=("Consolas", 10), bg="#1E1E1E", fg="#00FF00")
        self.text_log.pack(fill=tk.BOTH, expand=True)

        # 下半部：即時狀態監控區
        status_header_frame = tk.Frame(frame_bot, bg="#1E1E1E")
        status_header_frame.pack(fill=tk.X, pady=(5, 5))
        tk.Label(status_header_frame, text="📊 Active Devices & Progress", font=("Arial", 12, "bold"), bg="#1E1E1E", fg="#00FFFF").pack(side=tk.LEFT)

        self.text_status = tk.Text(frame_bot, font=("Consolas", 11, "bold"), bg="#1A1A1A", fg="#00FFFF", height=6)
        self.text_status.pack(fill=tk.BOTH, expand=True)
        self.text_status.config(state=tk.DISABLED)

        self.on_test_type_changed(None)
        
        self.ui_log(f"System ready. Automatically detecting local subnets and initializing scan...")
        self.root.after(500, self.auto_connect_subnet)
        
        self.update_dashboard_stats()

    # 斷線守門員：背景定期檢查 ADB 狀態
    def _adb_watchdog(self):
        while True:
            time.sleep(3)
            active_serials = [s for s, state in self.device_testing_state.items() if state]
            if not active_serials:
                continue
            try:
                res = subprocess.run(["adb", "devices"], capture_output=True, text=True, timeout=5, **get_cflags())
                online_devices = [line.split()[0] for line in res.stdout.splitlines()[1:] if "device" in line and "offline" not in line and "unauthorized" not in line]
                
                for serial in active_serials:
                    if self.expected_disconnect.get(serial, False):
                        continue
                    if serial not in online_devices:
                        if not self.device_adb_fail.get(serial, False):
                            self.device_adb_fail[serial] = True
                            self.device_stop_event[serial] = True
                            self.ui_log(f"🚨 [FATAL ERROR] ADB Connection Lost! Stopping test for {serial}.", serial=serial)
            except Exception:
                pass

    # 即時狀態更新 UI 執行緒
    def update_status_console(self):
        try:
            self.text_status.config(state=tk.NORMAL)
            self.text_status.delete(1.0, tk.END)
            active_count = 0
            for serial, is_running in self.device_testing_state.items():
                if is_running:
                    active_count += 1
                    prog = self.device_progress.get(serial, "Initializing...")
                    self.text_status.insert(tk.END, f"📱 [{serial}] -> {prog}\n")
            if active_count == 0:
                self.text_status.insert(tk.END, "💤 No active tests running.\n")
            self.text_status.config(state=tk.DISABLED)
        except Exception:
            pass
        self.root.after(1000, self.update_status_console)
        
    def ui_update_progress(self, serial, test_type, current, total, unit="Cycle"):
        self.device_progress[serial] = f"Test: {test_type} | Progress: {current}/{total} {unit}"

    def browse_audio_files(self):
        paths = filedialog.askopenfilenames(title="Select Audio Files", filetypes=[("Audio Files", "*.mp3 *.wav *.ogg *.m4a"), ("All Files", "*.*")])
        if paths:
            self.entry_audio_local.delete(0, tk.END)
            self.entry_audio_local.insert(0, ",".join(paths))

    def browse_local_videos(self):
        paths = filedialog.askopenfilenames(title="Select Video Files", filetypes=[("Video Files", "*.mp4 *.mkv *.avi *.webm"), ("All Files", "*.*")])
        if paths:
            self.entry_local_vids.delete(0, tk.END)
            self.entry_local_vids.insert(0, ",".join(paths))

    def scan_wifi_ui(self):
        selections = self.device_listbox.curselection()
        if not selections:
            return messagebox.showwarning("Warning", "Select at least one device from the Dashboard first!")
        target_serial = self._get_serial_from_listbox_text(self.device_listbox.get(selections[0]))

        top = tk.Toplevel(self.root)
        top.title("Select WiFi AP")
        top.geometry("380x450")
        tk.Label(top, text="Select network to auto-connect:", font=("Arial", 10)).pack(pady=5)
        
        lbl_status = tk.Label(top, text="Scanning...", fg="blue", font=("Arial", 9))
        lbl_status.pack()

        lb = tk.Listbox(top, font=("Arial", 11))
        lb.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)

        def confirm():
            sel = lb.curselection()
            if sel:
                val = lb.get(sel[0])
                if ". " in val:
                    val = val.split(". ", 1)[1]
                self.entry_wifi_ssid.delete(0, tk.END)
                self.entry_wifi_ssid.insert(0, val)
            top.destroy()

        def trigger_scan():
            lb.delete(0, tk.END)
            lbl_status.config(text="Scanning nearby APs...", fg="blue")
            btn_scan.config(state=tk.DISABLED)
            btn_confirm.config(state=tk.DISABLED)
            self.ui_log(f"🔄 Scanning nearby WiFi APs from device [{target_serial}]...")
            threading.Thread(target=self._bg_scan_wifi, args=(target_serial, top, lb, lbl_status, btn_scan, btn_confirm), daemon=True).start()

        btn_f = tk.Frame(top)
        btn_f.pack(fill=tk.X, padx=10, pady=10)

        btn_scan = tk.Button(btn_f, text="🔄 Scan Again", command=trigger_scan, font=("Arial", 10))
        btn_scan.pack(side=tk.LEFT, expand=True, fill=tk.X, padx=(0, 5))

        btn_confirm = tk.Button(btn_f, text="Confirm", command=confirm, bg="#4CAF50", fg="white", font=("Arial", 10, "bold"))
        btn_confirm.pack(side=tk.RIGHT, expand=True, fill=tk.X, padx=(5, 0))

        trigger_scan()

    def _bg_scan_wifi(self, serial, top, lb, lbl_status, btn_scan, btn_confirm):
        self.run_adb(["shell", "cmd", "wifi", "start-scan"], serial=serial)
        time.sleep(2)
        out = self.run_adb(["shell", "cmd", "wifi", "list-scan-results"], serial=serial)
        ssids = []
        for line in out.splitlines()[1:]:
            parts = line.split()
            if len(parts) >= 5:
                ssid = " ".join(parts[4:])
                if ssid and ssid not in ssids:
                    ssids.append(ssid)

        def _update_ui():
            if not tk.Toplevel.winfo_exists(top): return 
            lb.delete(0, tk.END)
            if not ssids:
                lbl_status.config(text="No WiFi APs found. (Check WiFi state)", fg="red")
            else:
                lbl_status.config(text=f"Found {len(ssids)} APs.", fg="green")
                for idx, s in enumerate(ssids, 1):
                    lb.insert(tk.END, f"{idx}. {s}")
            
            btn_scan.config(state=tk.NORMAL)
            btn_confirm.config(state=tk.NORMAL)

        self.root.after(0, _update_ui)

    def on_vid_preset_changed(self, event):
        selected = self.combo_vid_preset.get()
        if selected in self.vid_presets:
            self.entry_vid_url.delete(0, tk.END)
            self.entry_vid_url.insert(0, self.vid_presets[selected])

    def browse_mdm_apk(self):
        path = filedialog.askopenfilename(title="Select MDM APK", filetypes=[("APK Files", "*.apk"), ("All Files", "*.*")])
        if path:
            self.entry_mdm_apk.delete(0, tk.END)
            self.entry_mdm_apk.insert(0, path)
            
    def browse_apk_folder(self):
        path = filedialog.askdirectory(title="Select Folder containing APKs")
        if path:
            self.entry_apk_folder.delete(0, tk.END)
            self.entry_apk_folder.insert(0, path)

    def verify_shutdown_check(self):
        if self.do_shutdown_var.get():
            ans = messagebox.askyesno(
                "CRITICAL WARNING",
                "You are about to enable the 'Shutdown' phase.\n\n"
                "Does your device have a hardware auto-wake mechanism?\n\n"
                "If NO, the device will STAY POWERED OFF permanently.\n\n"
                "Do you want to proceed?"
            )
            if not ans:
                self.do_shutdown_var.set(False)

    def copy_logs(self):
        try:
            self.root.clipboard_clear()
            self.root.clipboard_append(self.text_log.get("1.0", tk.END))
            messagebox.showinfo("Copied", "✅ All system logs successfully copied to clipboard!")
        except:
            pass

    def get_remote_file_size_pc(self, url):
        try:
            req = urllib.request.Request(url, method='HEAD')
            with urllib.request.urlopen(req, timeout=5) as response:
                return int(response.headers.get('Content-Length', 0))
        except:
            return 0

    def manual_connect(self):
        ip = self.entry_manual_ip.get().strip()
        if not ip:
            messagebox.showerror("Error", "Please enter an IP address to connect manually!")
            return
        self.ui_log(f"🔗 Attempting manual connection to {ip}:5555...")
        threading.Thread(target=self._bg_manual_connect, args=(ip,), daemon=True).start()

    def _bg_manual_connect(self, ip):
        cmd = ["adb", "connect", f"{ip}:5555"]
        try:
            res = subprocess.run(cmd, capture_output=True, text=True, timeout=5, **get_cflags())
            self.ui_log(f"Manual Connect Result: {res.stdout.strip()}")
        except Exception as e:
            self.ui_log(f"❌ Failed to connect: {e}")
        self.root.after(500, self.refresh_devices)

    def update_dashboard_stats(self):
        try:
            dev_count = len(self.devices_status)
            active_count = sum(1 for state in self.device_testing_state.values() if state)
            self.lbl_stat_devs.config(text=f"Connected Devices: {dev_count}")
            self.lbl_stat_tests.config(text=f"Active Tests: {active_count}")
        except:
            pass
        self.root.after(1000, self.update_dashboard_stats)

    def trigger_easter_egg(self, event):
        self.lbl_tpm_title.config(text="🚀 OVERDRIVE MODE ACTIVATED 🚀", fg="#FF00FF")
        self.text_log.config(fg="#FF00FF") 
        self.ui_log("==================================================")
        self.ui_log("May God protect us and our project, granting us peace and wisdom.")
        self.ui_log("==================================================")

    def init_usb_tcpip(self):
        self.ui_log("🔌 Searching for USB connected devices to initialize TCP/IP...")
        try:
            res = subprocess.run(["adb", "devices"], capture_output=True, text=True, timeout=5, **get_cflags())
            lines = res.stdout.splitlines()
            usb_devices = []
            for line in lines[1:]:
                if "device" in line and "offline" not in line and "unauthorized" not in line:
                    serial = line.split()[0]
                    if ":" not in serial and "." not in serial:
                        usb_devices.append(serial)
            if not usb_devices:
                self.ui_log("⚠️ No USB devices found! Please connect device via USB first.")
                return
            for serial in usb_devices:
                self.ui_log(f"   >>> Sending 'adb tcpip 5555' to device [{serial}]...")
                subprocess.run(["adb", "-s", serial, "tcpip", "5555"], capture_output=True, timeout=5, **get_cflags())
            self.ui_log("✅ Initialization complete! You can unplug the USB cable now and click 'Scan'.")
        except Exception as e:
            self.ui_log(f"❌ Failed to init USB devices: {e}")

    def _get_file_size(self, serial, path):
        out = self.run_adb(["shell", "stat", "-c", "%s", f'"{path}"'], serial=serial).strip()
        if out and out.isdigit():
            return int(out)
        out = self.run_adb(["shell", "/system/bin/ls", "-nl", f'"{path}"'], serial=serial).strip()
        if not out or "No such" in out or "Not a" in out:
            return 0
        for line in out.splitlines():
            parts = line.split()
            if len(parts) >= 5:
                size_str = parts[4]
                if size_str.isdigit(): return int(size_str)
                size_str = size_str.upper()
                if size_str.endswith('K') and size_str[:-1].isdigit(): return int(size_str[:-1]) * 1024
                if size_str.endswith('M') and size_str[:-1].isdigit(): return int(size_str[:-1]) * 1024 * 1024
                if size_str.endswith('G') and size_str[:-1].isdigit(): return int(size_str[:-1]) * 1024 * 1024 * 1024
        return 0

    def _get_storage_info(self, serial):
        out = self.run_adb(["shell", "stat", "-f", "-c", '\"%b %a %S\"', "/data"], serial=serial).strip().replace('"', '')
        try:
            b, a, s = map(int, out.split())
            return (b * s) / (1024 * 1024), (a * s) / (1024 * 1024)
        except: pass
        out = self.run_adb(["shell", "df", "/data"], serial=serial).strip()
        try:
            lines = out.splitlines()
            if len(lines) > 1:
                parts = lines[1].split()
                return int(parts[1]) / 1024, int(parts[3]) / 1024
        except: pass
        return 0, 0

    def _get_device_ip(self, serial):
        out = self.run_adb(["shell", "ip", "route"], serial=serial)
        for line in out.splitlines():
            if "src " in line:
                return line.split("src ")[1].split()[0]
        return "Unknown IP"

    def _get_content_uri(self, serial, file_path):
        out = self.run_adb(["shell", "content", "query", "--uri", "content://media/external/file", "--projection", "_id", "--where", f"\\\"_data=\'{file_path}\'\\\""], serial=serial)
        for line in out.splitlines():
            if "Row:" in line and "_id=" in line:
                try:
                    file_id = line.split("_id=")[1].split(",")[0].strip()
                    return f"content://media/external/file/{file_id}"
                except: pass
        return f"file://{file_path}"

    def dismiss_camera_prompts(self, serial):
        self.run_adb(["shell", "input", "tap", "800", "2000"], serial=serial, capture=False)
        self.run_adb(["shell", "input", "tap", "500", "2000"], serial=serial, capture=False)
        self.run_adb(["shell", "input", "tap", "900", "1800"], serial=serial, capture=False)
        self.run_adb(["shell", "input", "keyevent", "66"], serial=serial, capture=False)

    def dismiss_chrome_prompts(self, serial):
        self.run_adb(["shell", "am", "force-stop", "com.google.android.setupwizard"], serial=serial, capture=False)
        self.run_adb(["shell", "input", "keyevent", "4"], serial=serial, capture=False) 
        for _ in range(2):
            self.run_adb(["shell", "input", "keyevent", "61"], serial=serial, capture=False)
            time.sleep(0.5)
        self.run_adb(["shell", "input", "keyevent", "66"], serial=serial, capture=False)

    # ==========================================
    # v4.4.6 UI Automator Download & Chrome FRE Bypass
    # ==========================================
    def _check_and_click_download_prompt(self, serial, run_log_file):
        try:
            self.run_adb(["shell", "uiautomator", "dump", "/data/local/tmp/uidump.xml"], serial=serial, timeout=10)
            xml_dump = self.run_adb(["shell", "cat", "/data/local/tmp/uidump.xml"], serial=serial, timeout=10)
            if not xml_dump or "<node" not in xml_dump:
                return False

            # Parse all <node ...> elements independent of XML attribute order
            nodes = []
            for node_str in re.findall(r'<node\b[^>]*>', xml_dump):
                b_m = re.search(r'bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"', node_str)
                if not b_m:
                    continue
                x1, y1, x2, y2 = map(int, b_m.groups())
                cx, cy = (x1 + x2) // 2, (y1 + y2) // 2
                if cx <= 0 or cy <= 0:
                    continue
                t_m = re.search(r'text="([^"]*)"', node_str)
                d_m = re.search(r'content-desc="([^"]*)"', node_str)
                id_m = re.search(r'resource-id="([^"]*)"', node_str)
                nodes.append({
                    "text": (t_m.group(1) if t_m else "").strip(),
                    "desc": (d_m.group(1) if d_m else "").strip(),
                    "res_id": (id_m.group(1) if id_m else "").strip(),
                    "cx": cx,
                    "cy": cy
                })

            def _tap(node, reason):
                label = node["text"] or node["desc"] or node["res_id"]
                self.ui_log(f"   ... [Chrome UI] Clicking '{label}' ({reason}) at ({node['cx']}, {node['cy']})", serial, run_log_file)
                self.run_adb(["shell", "input", "tap", str(node["cx"]), str(node["cy"])], serial=serial, capture=False)
                time.sleep(1.5)
                return True

            # Priority 1: Download confirmation / harmful file / duplicate download buttons
            dl_priority_phrases = [
                "download anyway", "download again", "keep",
                "仍要下載", "仍要下载", "重新下載", "重新下载"
            ]
            for n in nodes:
                tl = n["text"].lower()
                if any(p in tl for p in dl_priority_phrases):
                    return _tap(n, "download-confirm")
            for n in nodes:
                tl = n["text"].lower()
                if tl in ("download", "下載", "下载"):
                    return _tap(n, "download-btn")

            # Priority 2: High-precision Chrome FRE & Permission resource-ids (language independent)
            # Ordered so "Use without an account" / "No thanks" / "Got it" come BEFORE sign-in continue
            priority_res_ids = [
                "signin_fre_dismiss_button",
                "ack_button",
                "terms_accept",
                "negative_button",
                "button_secondary",
                "permission_allow_button",
                "permission_allow_foreground_only_button",
                "modal_dialog_positive_button",
                "positive_button",
                "button_primary",
                "signin_fre_continue_button"
            ]
            for target_id in priority_res_ids:
                for n in nodes:
                    if target_id in n["res_id"].lower():
                        if n["text"].lower() in ("cancel", "取消"):
                            continue
                        return _tap(n, f"res-id:{target_id}")

            # Priority 3: Modern Chrome FRE & Dialog text matching (English + Traditional/Simplified Chinese)
            fre_text_groups = [
                ["use without an account", "不使用帳戶", "不使用帐户", "無須登入即可使用", "无须登录即可使用"],
                ["no thanks", "no, thanks", "not now", "skip", "不用了", "暫時不用", "暂时不用", "略過", "跳过"],
                ["got it", "我知道了", "明白了"],
                ["accept & continue", "接受並繼續", "接受并继续"],
                ["allow", "允許", "允许"],
                ["continue", "繼續", "继续", "ok", "確定", "确定"]
            ]
            for group in fre_text_groups:
                for n in nodes:
                    tl = n["text"].lower()
                    if not tl or len(tl) > 40:
                        continue
                    if any(excl in tl for excl in ("choose", "選擇", "选择")) or tl == "downloads":
                        continue
                    if any(k == tl or (len(k) >= 4 and k in tl) for k in group):
                        return _tap(n, "fre-text")

            # Priority 4: Fallback if known prompt keywords exist in XML but button bounds weren't matched
            fallback_keywords = [
                "Choose where to download", "File might be harmful", "Welcome to Chrome",
                "Sign in to Chrome", "Turn on sync", "選擇下載位置", "选择下载位置"
            ]
            if any(k.lower() in xml_dump.lower() for k in fallback_keywords):
                self.ui_log("   ... [Chrome UI] Prompt detected without exact button match; sending TAB -> ENTER fallback.", serial, run_log_file)
                self.run_adb(["shell", "input", "keyevent", "61"], serial=serial, capture=False)
                time.sleep(0.5)
                self.run_adb(["shell", "input", "keyevent", "66"], serial=serial, capture=False)
                return True
        except Exception:
            pass
        return False

    def on_dl_preset_changed(self, event):
        selected = self.combo_dl_preset.get()
        if selected in self.dl_presets:
            self.entry_dl_url.delete(0, tk.END)
            self.entry_dl_url.insert(0, self.dl_presets[selected]["url"])
            self.entry_dl_file.delete(0, tk.END)
            self.entry_dl_file.insert(0, self.dl_presets[selected]["file"])
            if "timeout" in self.dl_presets[selected]:
                self.entry_dl_timeout.delete(0, tk.END)
                self.entry_dl_timeout.insert(0, self.dl_presets[selected]["timeout"])

    def auto_connect_subnet(self):
        prefixes_raw = self.entry_ip_prefix.get().strip()
        prefixes = [p.strip() for p in prefixes_raw.split(',') if p.strip()]
        if not prefixes: return
        try:
            start_ip = int(self.entry_ip_start.get().strip())
            end_ip = int(self.entry_ip_end.get().strip())
        except ValueError: return
        if start_ip > end_ip: return
        self.btn_scan.config(state=tk.DISABLED)
        self.btn_refresh_dev.config(state=tk.DISABLED)
        threading.Thread(target=self._bg_auto_connect, args=(prefixes, start_ip, end_ip), daemon=True).start()

    def _bg_auto_connect(self, prefixes, start, end):
        self.ui_log(f"📡 Fast scanning subnets: {', '.join(prefixes)} (Range: {start}~{end})...")
        try: subprocess.run(["adb", "start-server"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=5, **get_cflags())
        except: pass
        def connect_ip(ip):
            try: subprocess.run(["adb", "connect", f"{ip}:5555"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=2, **get_cflags())
            except: pass
        ips_to_scan = [f"{prefix}{i}" for prefix in prefixes for i in range(start, end + 1)]
        with concurrent.futures.ThreadPoolExecutor(max_workers=50) as executor:
            executor.map(connect_ip, ips_to_scan)
        self.ui_log(f"✅ Subnet scan finished. Refreshing list...")
        self.root.after(0, self.refresh_devices)
        self.root.after(0, lambda: self.btn_scan.config(state=tk.NORMAL))

    def on_closing(self):
        active_tests = any(self.device_testing_state.values())
        if active_tests: self.ui_log("⚠️ App close requested. Force cleaning up devices before exit...")
        for serial in list(self.devices_status.keys()):
            self.device_stop_event[serial] = True
        time.sleep(1 if active_tests else 0.2)
        allow_system_sleep()
        self.root.destroy()

    def refresh_devices(self, auto_recover=True):
        self.device_listbox.delete(0, tk.END)
        self.btn_refresh_dev.config(state=tk.DISABLED)
        try:
            res = subprocess.run(["adb", "devices"], capture_output=True, text=True, timeout=10, **get_cflags())
            if res.returncode != 0:
                if auto_recover: raise Exception(f"ADB process failed. Return code: {res.returncode}")
            out = res.stdout
            lines = out.splitlines()
            current_serials = []
            for line in lines[1:]:
                if "device" in line and "offline" not in line and "unauthorized" not in line:
                    serial = line.split()[0]
                    current_serials.append(serial)
                    if serial not in self.devices_status:
                        self.devices_status[serial] = "Idle"
                        self.device_testing_state[serial] = False
                        self.device_stop_event[serial] = False
            keys_to_remove = [s for s in self.devices_status if s not in current_serials]
            for s in keys_to_remove:
                if self.device_testing_state.get(s, False):
                    self.devices_status[s] = "Heavy I/O (Offline)"
                else:
                    del self.devices_status[s]
                    if s in self.device_testing_state: del self.device_testing_state[s]
                    if s in self.device_stop_event: del self.device_stop_event[s]
            self.update_listbox_display()
            if not current_serials:
                self.device_listbox.insert(tk.END, "No devices found")
                self.device_listbox.config(state=tk.DISABLED)
                self.btn_start.config(state=tk.DISABLED)
            else:
                self.device_listbox.config(state=tk.NORMAL)
                self.btn_start.config(state=tk.NORMAL)
            self.btn_refresh_dev.config(state=tk.NORMAL)
        except Exception as e:
            if auto_recover:
                self.ui_log(f"⚠️ ADB Server unresponsive. Attempting Auto-Recovery...")
                threading.Thread(target=self._bg_recover_adb, daemon=True).start()
            else:
                self.btn_refresh_dev.config(state=tk.NORMAL)

    def _bg_recover_adb(self):
        try:
            subprocess.run(["adb", "kill-server"], timeout=5, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **get_cflags())
            time.sleep(1)
            subprocess.run(["adb", "start-server"], timeout=10, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **get_cflags())
        except: pass
        self.root.after(500, lambda: self.refresh_devices(auto_recover=False))

    def update_listbox_display(self):
        selections = self.device_listbox.curselection()
        selected_serials = [self._get_serial_from_listbox_text(self.device_listbox.get(i)) for i in selections] if selections else []
        self.device_listbox.delete(0, tk.END)
        for i, (serial, status) in enumerate(self.devices_status.items()):
            display_text = f"{serial} - {status}"
            self.device_listbox.insert(tk.END, display_text)
            if serial in selected_serials:
                self.device_listbox.select_set(i)

    def _get_serial_from_listbox_text(self, text):
        if " - " in text: return text.split(" - ")[0]
        return text

    def on_test_type_changed(self, event):
        t = self.test_type_var.get()
        if t.startswith("---"):
            self.test_type_var.set(getattr(self, "last_valid_test", "[APM] System Restart & Shutdown Stress"))
            t = self.test_type_var.get()
        else:
            self.last_valid_test = t
            
        for f in [self.dl_frame, self.app_frame, self.screen_frame, self.fp_frame, self.oom_frame, self.reboot_frame, self.mdm_frame, self.video_frame, self.storage_frame, self.wifi_dl_frame, self.copy_frame, self.apk_install_frame, self.apm_conn_frame, self.audio_frame, self.local_video_frame]: 
            f.pack_forget()

        if t in ["Video Streaming Stress Test", "[APM] Burn-in (Video Streaming)"]:
            self.video_frame.pack(fill=tk.X, pady=(0, 10))
            self.entry_target.config(state=tk.DISABLED)
            self.lbl_target.config(fg="grey")
        else:
            self.entry_target.config(state=tk.NORMAL)
            self.lbl_target.config(fg="black")

        if "Restart" in t or "Reboot" in t: self.reboot_frame.pack(fill=tk.X, pady=(0, 10))
        if "MDM" in t: self.mdm_frame.pack(fill=tk.X, pady=(0, 10))
        if "Storage I/O" in t: self.storage_frame.pack(fill=tk.X, pady=(0, 10))
        if t.startswith("Audio -"): self.audio_frame.pack(fill=tk.X, pady=(0, 10))
        if "Local Video" in t: self.local_video_frame.pack(fill=tk.X, pady=(0, 10))
        if "[APM] Connectivity" in t: self.apm_conn_frame.pack(fill=tk.X, pady=(0, 10))
        
        if "Download Multiple" in t or "Download Large" in t:
            self.wifi_dl_frame.pack(fill=tk.X, pady=(0, 10))
        elif "Download" in t or "Data I/O" in t:
            self.dl_frame.pack(fill=tk.X, pady=(0, 10))
            if "Browser" in t or "Data I/O" in t: self.entry_dl_file.config(state=tk.NORMAL)
            else: self.entry_dl_file.config(state=tk.DISABLED)
                
        if "OOM" in t: self.oom_frame.pack(fill=tk.X, pady=(0, 10))
        if "Copy" in t: self.copy_frame.pack(fill=tk.X, pady=(0, 10))
        if "Batch APK" in t: self.apk_install_frame.pack(fill=tk.X, pady=(0, 10))

        if "App" in t or "Monkey" in t or "OOM" in t:
            self.app_frame.pack(fill=tk.X, pady=(0, 10))
            if "System-wide" not in t and "OOM" not in t and "Clean" not in t and "Batch" not in t:
                self.entry_pkg.config(state=tk.NORMAL)
                self.btn_fetch_apps.config(state=tk.NORMAL)
            else:
                self.entry_pkg.config(state=tk.DISABLED)
                self.btn_fetch_apps.config(state=tk.DISABLED)
            if "Monkey" in t or "OOM" in t:
                self.entry_throttle.config(state=tk.NORMAL)
                self.chk_ignore_crash.config(state=tk.NORMAL)
                self.chk_ignore_anr.config(state=tk.NORMAL)
            else:
                self.entry_throttle.config(state=tk.DISABLED)
                self.chk_ignore_crash.config(state=tk.DISABLED)
                self.chk_ignore_anr.config(state=tk.DISABLED)

        if "Fingerprint" in t:
            self.fp_frame.pack(fill=tk.X, pady=(0, 10))

        if "Screen" in t or "MDM" in t or "Fingerprint" in t or "Power & Display" in t or "Background Play" in t:
            self.screen_frame.pack(fill=tk.X, pady=(0, 10))

    def open_logs(self):
        path = os.path.abspath(LOG_DIR)
        try: os.startfile(path) if os.name == 'nt' else subprocess.Popen(['xdg-open', path])
        except Exception as e: self.ui_log(f"Failed to open folder: {e}")

    def ui_log(self, msg, serial=None, log_file=None):
        ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        prefix = f"[{serial}] " if serial else ""
        full_msg = f"[{ts}] {prefix}{msg}"
        self.root.after(0, lambda: self._gui_log_insert(full_msg))
        if log_file:
            try:
                with open(log_file, "a", encoding="utf-8") as f:
                    f.write(full_msg + "\n")
            except: pass

    def _gui_log_insert(self, full_msg):
        self.text_log.insert(tk.END, full_msg + "\n")
        self.text_log.see(tk.END)

    def run_adb(self, cmd_list, serial=None, capture=True, timeout=15):
        try:
            cmd = ["adb"]
            if serial: cmd.extend(["-s", serial])
            cmd.extend(cmd_list)
            res = subprocess.run(cmd, stdout=subprocess.PIPE if capture else subprocess.DEVNULL, stderr=subprocess.STDOUT if capture else subprocess.DEVNULL, text=True, timeout=timeout, **get_cflags())
            return res.stdout.strip() if capture and res.stdout else ""
        except subprocess.TimeoutExpired:
            return "ERROR: TIMEOUT_EXPIRED"
        except Exception as e:
            return str(e)

    def fetch_apps_ui(self):
        selections = self.device_listbox.curselection()
        if not selections or "No devices" in self.device_listbox.get(selections[0]):
            messagebox.showerror("Error", "Please select at least one device to fetch apps from.")
            return
        target_serial = self._get_serial_from_listbox_text(self.device_listbox.get(selections[0]))
        self.ui_log(f"🔄 Fetching apps from device [{target_serial}]...")
        self.btn_fetch_apps.config(state=tk.DISABLED)
        threading.Thread(target=self._bg_fetch_apps, args=(target_serial,), daemon=True).start()

    def _bg_fetch_apps(self, serial):
        cmd = ["shell", "pm", "list", "packages"]
        if not self.include_sys_apps_var.get(): cmd.append("-3")
        out = self.run_adb(cmd, serial=serial)
        pkgs = sorted([p.replace("package:", "") for p in out.splitlines() if p.startswith("package:")])
        
        def _ui():
            self.btn_fetch_apps.config(state=tk.NORMAL)
            if not pkgs: return messagebox.showwarning("Warning", "No apps found.")
            top = tk.Toplevel(self.root); top.title("Select Apps to Test"); top.geometry("400x500")
            tk.Label(top, text="Please check the apps for testing:", font=("Arial", 11)).pack(pady=10)
            listbox = tk.Listbox(top, selectmode=tk.MULTIPLE, font=("Consolas", 11)); listbox.pack(fill=tk.BOTH, expand=True, padx=10)
            for p in pkgs: listbox.insert(tk.END, p)
            def confirm_selection():
                self.entry_pkg.delete(0, tk.END)
                self.entry_pkg.insert(0, ",".join([listbox.get(i) for i in listbox.curselection()]))
                top.destroy()
                self.ui_log(f"✅ Selected {len([listbox.get(i) for i in listbox.curselection()])} apps.")
            tk.Button(top, text="Confirm Selection", font=("Arial", 12, "bold"), bg="#4CAF50", fg="white", command=confirm_selection).pack(pady=10, fill=tk.X, padx=10)
        self.root.after(0, _ui)

    def fetch_storages_ui(self):
        selections = self.device_listbox.curselection()
        if not selections or "No devices" in self.device_listbox.get(selections[0]): return messagebox.showerror("Error", "Please select at least one device to fetch storages from.")
        target_serial = self._get_serial_from_listbox_text(self.device_listbox.get(selections[0]))
        self.ui_log(f"🔄 Fetching available storage mounts from device [{target_serial}]...")
        threading.Thread(target=self._bg_fetch_storages, args=(target_serial,), daemon=True).start()

    def _bg_fetch_storages(self, serial):
        out = self.run_adb(["shell", "df"], serial=serial)
        mounts = []
        for line in out.splitlines()[1:]:
            parts = line.split()
            if len(parts) >= 6:
                mount = parts[5]
                if not mount.startswith(('/apex', '/sys', '/proc', '/dev', '/vendor', '/system', '/linkerconfig')):
                    if mount not in mounts: mounts.append(mount)
        if not mounts: mounts = ["/data/local/tmp", "/sdcard"]
        def _ui():
            top = tk.Toplevel(self.root); top.title("Select Storage Mounts"); top.geometry("400x400")
            tk.Label(top, text="Select paths to test (Multi-select OK):", font=("Arial", 11)).pack(pady=10)
            listbox = tk.Listbox(top, selectmode=tk.MULTIPLE, font=("Consolas", 11)); listbox.pack(fill=tk.BOTH, expand=True, padx=10)
            for m in mounts: listbox.insert(tk.END, m)
            def confirm_selection():
                self.entry_storage_paths.delete(0, tk.END)
                self.entry_storage_paths.insert(0, ",".join([listbox.get(i) for i in listbox.curselection()]))
                top.destroy()
            tk.Button(top, text="Confirm Selection", font=("Arial", 12, "bold"), bg="#4CAF50", fg="white", command=confirm_selection).pack(pady=10, fill=tk.X, padx=10)
        self.root.after(0, _ui)

    # ==========================================
    # Core Testing Logic
    # ==========================================
    def start_test(self):
        selections = self.device_listbox.curselection()
        test_type = self.test_type_var.get()
        if test_type.startswith("---"):
            messagebox.showwarning("Invalid Selection", "This is a category separator. Please select an actual test from the list.")
            return
            
        target_val = 0
        if test_type in ["Video Streaming Stress Test", "[APM] Burn-in (Video Streaming)"]:
            try: target_val = int(self.entry_vid_cycles.get().strip())
            except: return messagebox.showerror("Error", "Please enter a valid number of Cycles for Video Streaming!")
            if target_val <= 0: return messagebox.showerror("Error", "Must be > 0")
        else:
            target_str = self.entry_target.get().strip()
            if not target_str.isdigit() or int(target_str) <= 0: return messagebox.showerror("Error", "Please enter a valid target number greater than 0!")
            target_val = int(target_str)
            
        if not selections or "No devices" in self.device_listbox.get(selections[0]): return messagebox.showerror("Error", "Please select at least one device from the list!")
        target_serials = [self._get_serial_from_listbox_text(self.device_listbox.get(i)) for i in selections]

        kwargs = {
            "pkgs_str": getattr(self, "entry_pkg", tk.Entry(self.root)).get().strip(),
            "throttle_val": getattr(self, "entry_throttle", tk.Entry(self.root)).get().strip() or "300",
            "ignore_crash_val": getattr(self, "ignore_crash_var", tk.BooleanVar(value=True)).get(),
            "ignore_anr_val": getattr(self, "ignore_anr_var", tk.BooleanVar(value=True)).get(),
            "install_mdm": getattr(self, "install_mdm_var", tk.BooleanVar(value=True)).get(),
            "set_owner": getattr(self, "set_owner_var", tk.BooleanVar(value=True)).get(),
            "mdm_apk": getattr(self, "entry_mdm_apk", tk.Entry(self.root)).get().strip(),
            "mdm_comp": getattr(self, "entry_mdm_comp", tk.Entry(self.root)).get().strip(),
            "do_shutdown": getattr(self, "do_shutdown_var", tk.BooleanVar(value=False)).get(),
            "enable_osd": getattr(self, "osd_var", tk.BooleanVar(value=True)).get(),
            "storage_paths": getattr(self, "entry_storage_paths", tk.Entry(self.root)).get().strip(),
            "concurrent_io": getattr(self, "concurrent_io_var", tk.BooleanVar(value=False)).get(),
            "wifi_dl_concurrent": getattr(self, "entry_wifi_dl_concurrent", tk.Entry(self.root)).get().strip(),
            "wifi_ssid": getattr(self, "entry_wifi_ssid", tk.Entry(self.root)).get().strip(),
            "wifi_pwd": getattr(self, "entry_wifi_pwd", tk.Entry(self.root)).get().strip(),
            "copy_src": getattr(self, "entry_copy_src", tk.Entry(self.root)).get().strip(),
            "copy_dest": getattr(self, "entry_copy_dest", tk.Entry(self.root)).get().strip(),
            "apk_folder": getattr(self, "entry_apk_folder", tk.Entry(self.root)).get().strip(),
            "apm_wifi": getattr(self, "apm_wifi_var", tk.BooleanVar(value=True)).get(),
            "apm_bt": getattr(self, "apm_bt_var", tk.BooleanVar(value=True)).get(),
            "apm_air": getattr(self, "apm_air_var", tk.BooleanVar(value=True)).get(),
            "audio_local_path": getattr(self, "entry_audio_local", tk.Entry(self.root)).get().strip(),
            "audio_remote_path": getattr(self, "entry_audio_remote", tk.Entry(self.root)).get().strip(),
            "local_vids": getattr(self, "entry_local_vids", tk.Entry(self.root)).get().strip(),
            "local_vid_time": getattr(self, "entry_local_vid_time", tk.Entry(self.root)).get().strip(),
            "fp_mode": getattr(self, "fp_mode_var", tk.StringVar(value="1. HAL Sync + Sleep/Wake Stress")).get(),
            "fp_comp": getattr(self, "entry_fp_comp", tk.Entry(self.root)).get().strip(),
            "fp_auto_cancel": getattr(self, "fp_auto_cancel_var", tk.BooleanVar(value=True)).get(),
            "fp_usb_id": getattr(self, "entry_fp_usb_id", tk.Entry(self.root)).get().strip(),
            "fp_vendor_pkg": getattr(self, "entry_fp_vendor_pkg", tk.Entry(self.root)).get().strip()
        }
        
        try: kwargs["reboot_timeout_mins"] = int(getattr(self, "entry_reboot_timeout", tk.Entry(self.root)).get().strip())
        except: kwargs["reboot_timeout_mins"] = 15
        
        if test_type.startswith("Audio -"):
            if not kwargs["audio_local_path"]:
                return messagebox.showerror("Error", "Please select valid local Audio file(s) for playback testing!")
            if not kwargs["audio_remote_path"].startswith("/sdcard/"):
                kwargs["audio_remote_path"] = "/sdcard/Download/test_audio.mp3"
                
        if test_type == "Video - Local Video Playback Stress":
            if not kwargs["local_vids"]: return messagebox.showerror("Error", "Please select at least one local Video file for testing!")
        
        system_apps_list = []
        if ("Monkey" in test_type or "OOM" in test_type) and self.skip_sys_apps_var.get():
            self.ui_log("🔄 Fetching system apps for Monkey blacklist...")
            out = self.run_adb(["shell", "pm", "list", "packages", "-s"], serial=target_serials[0])
            system_apps_list = sorted([p.replace("package:", "").strip() for p in out.splitlines() if p.startswith("package:")])
            if system_apps_list:
                dialog = tk.Toplevel(self.root)
                dialog.title("System Apps to be Skipped")
                dialog.geometry("450x550")
                dialog.transient(self.root)
                dialog.grab_set()
                tk.Label(dialog, text=f"Found {len(system_apps_list)} System Apps. These will be blacklisted:", font=("Arial", 10, "bold"), fg="#D32F2F").pack(pady=10)
                lb_frame = tk.Frame(dialog)
                lb_frame.pack(fill=tk.BOTH, expand=True, padx=10)
                scrollbar = tk.Scrollbar(lb_frame)
                scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
                lb = tk.Listbox(lb_frame, font=("Consolas", 10), selectmode=tk.NONE, yscrollcommand=scrollbar.set)
                lb.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
                scrollbar.config(command=lb.yview)
                for app in system_apps_list: lb.insert(tk.END, app)
                user_ok = tk.BooleanVar(value=False)
                def on_ok():
                    user_ok.set(True)
                    dialog.destroy()
                def on_cancel(): dialog.destroy()
                btn_f = tk.Frame(dialog)
                btn_f.pack(fill=tk.X, pady=10, padx=10)
                tk.Button(btn_f, text="OK (Continue Test)", font=("Arial", 11, "bold"), bg="#4CAF50", fg="white", command=on_ok).pack(side=tk.LEFT, expand=True, fill=tk.X, padx=5)
                tk.Button(btn_f, text="Cancel", font=("Arial", 11), bg="#F44336", fg="white", command=on_cancel).pack(side=tk.RIGHT, expand=True, fill=tk.X, padx=5)
                self.root.wait_window(dialog)
                if not user_ok.get():
                    self.ui_log("⚠️ Test cancelled by user at System Apps dialog.")
                    return
        kwargs["system_apps_list"] = system_apps_list

        if test_type in ["Video Streaming Stress Test", "[APM] Burn-in (Video Streaming)"]:
            try: kwargs["vid_hours"] = float(getattr(self, "entry_vid_hours", tk.Entry(self.root)).get().strip())
            except: kwargs["vid_hours"] = 2.0
            try: kwargs["vid_pause"] = float(getattr(self, "entry_vid_pause", tk.Entry(self.root)).get().strip())
            except: kwargs["vid_pause"] = 5.0
            kwargs["vid_url"] = getattr(self, "entry_vid_url", tk.Entry(self.root)).get().strip()
        
        if "MDM" in test_type:
            if kwargs["install_mdm"] and not os.path.exists(kwargs["mdm_apk"]): return messagebox.showerror("Error", f"MDM APK file not found at: {kwargs['mdm_apk']}")
            check_msg = ("⚠️ MDM TEST PRE-CHECK ⚠️\n\nAndroid restricts setting Profile Owner/Device Owner if conflicting accounts exist.\n\nProceed now?")
            if not messagebox.askyesno("MDM Provisioning Check", check_msg): return
        
        try: oom_pct = float(getattr(self, "entry_oom_pct", tk.Entry(self.root)).get().strip())
        except: oom_pct = 95.0
        try: oom_mins = float(getattr(self, "entry_oom_mins", tk.Entry(self.root)).get().strip())
        except: oom_mins = 5.0
        try: reboot_up_time = int(getattr(self, "entry_reboot_up", tk.Entry(self.root)).get().strip())
        except: reboot_up_time = 60
        try: reboot_down_time = int(getattr(self, "entry_reboot_down", tk.Entry(self.root)).get().strip())
        except: reboot_down_time = 30
        do_shutdown = kwargs.get("do_shutdown", False)
        try: dl_timeout = int(getattr(self, "entry_dl_timeout", tk.Entry(self.root)).get().strip())
        except: dl_timeout = 300
        try: sleep_sec = int(getattr(self, "entry_sleep_time", tk.Entry(self.root)).get().strip())
        except: sleep_sec = 10 
        try: wake_sec = int(getattr(self, "entry_wake_time", tk.Entry(self.root)).get().strip())
        except: wake_sec = 10 
        
        type_map = {
            "[APM] System Restart & Shutdown Stress": "APM_Restart",
            "[APM] Connectivity (WiFi/BT/Airplane) Toggle": "APM_Conn",
            "[APM] Data I/O (Browser Download)": "APM_DataIO",
            "[APM] Burn-in (Video Streaming)": "APM_BurnIn",
            "[APM] Power & Display (Wake-up & Brightness)": "APM_PowerDisp",
            "[APM] Camera & Media Stress": "APM_Camera",
            "Camera - Front/Rear": "Cam_FrontRear",
            "Camera - Continuous Shooting (100 shots)": "Cam_ContShoot",
            "Camera - Switch Storage Space (Ext/Int)": "Cam_StorageSwitch",
            "Video - Local Video Playback Stress": "Local_Video",
            "Audio - Playback & Controls Stress": "Audio_Playback",
            "Audio - Background Play & Screen Lock": "Audio_BgLock",
            "Storage I/O Stress (1GB dd)": "Storage_IO",
            "Storage Fake OOM Fill (%)": "OOM_Fill",
            "Local File Copy Stress": "Local_Copy",
            "Download Multiple Files via WiFi (<100MB)": "WiFi_DL_Small",
            "Download Large Files via WiFi (>200MB)": "WiFi_DL_Large",
            "Background Download Stress (curl/wget)": "Bg_Download",
            "CPU Thermal Throttling (Mins)": "CPU_Thermal",
            "Battery Spoofing & Power State": "Battery_Spoof",
            "Brightness Random Toggle Stress": "Brightness_Rand",
            "Fingerprint HAL Stress": "Fingerprint",
            "Microphone Audio HAL Stress": "Mic_HAL",
            "Mic/Camera Privacy Toggle": "Privacy_Toggle",
            "Standalone: WiFi ON/OFF": "WiFi",
            "Standalone: Bluetooth ON/OFF": "Bluetooth",
            "Standalone: Mobile Data Toggle": "Mobile_Data",
            "Standalone: Airplane Mode Toggle": "Airplane_Mode",
            "MDM Framework Stress (Work Profile)": "MDM_Stress",
            "Monkey (System-wide Random)": "Monkey_Sys",
            "Monkey (Specific App)": "Monkey_App",
            "Multi-App Background & One-Click Clean": "MultiApp_Clean",
            "Batch APK Installation Stress": "Batch_APK_Install",
            "App Cold-Start & Kill": "App_ColdStart",
            "App Clear Data & Restart": "App_ClearData",
            "Gallery UI Tap": "Gallery_UI"
        }
        
        base_test_name = type_map.get(test_type, "Test")
        unit = "Mins" if ("Monkey" in test_type or "Mins" in test_type) else "Cycle"
        timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")

        dispatched_count = 0
        for serial in target_serials:
            if self.device_testing_state.get(serial, False):
                self.ui_log(f"⚠️ Device [{serial}] is busy. Ignoring start command.")
                continue
            self.device_testing_state[serial] = True
            self.device_stop_event[serial] = False
            self.device_adb_fail[serial] = False
            self.expected_disconnect[serial] = False
            self.device_progress[serial] = f"Initializing..."
            self.devices_status[serial] = f"Running: {test_type}"
            self.cpu_procs[serial] = []
            threading.Thread(
                target=self._run_test_thread, 
                args=(test_type, target_val, timestamp, base_test_name, unit, serial, kwargs, sleep_sec, wake_sec, getattr(self, "entry_dl_url", tk.Entry(self.root)).get().strip(), getattr(self, "delete_dl_var", tk.BooleanVar(value=True)).get(), getattr(self, "entry_dl_file", tk.Entry(self.root)).get().strip(), dl_timeout, oom_pct, oom_mins, reboot_up_time, reboot_down_time, do_shutdown), 
                daemon=True
            ).start()
            dispatched_count += 1

        if dispatched_count > 0:
            self.update_listbox_display()
            self.ui_log(f"🚀 Successfully dispatched '{test_type}' to {dispatched_count} device(s).")

    def _verify_wifi(self, serial, run_log_file):
        self.ui_log("🔍 Verifying WiFi Connection...", serial, run_log_file)
        wifi_check = self.run_adb(["shell", "dumpsys", "wifi"], serial=serial)
        if "mNetworkInfo" in wifi_check and "CONNECTED/CONNECTED" in wifi_check:
            self.ui_log("✅ WiFi is CONNECTED.", serial, run_log_file)
            return True
        ping_res = self.run_adb(["shell", "ping", "-c", "1", "-W", "2", "8.8.8.8"], serial=serial)
        if "1 packets transmitted, 1 received" in ping_res or "1 packets transmitted, 1 packets received" in ping_res:
            self.ui_log("✅ WiFi / Internet is CONNECTED (Ping success).", serial, run_log_file)
            return True
        self.ui_log("❌ WiFi NOT CONNECTED! Please connect to WiFi first.", serial, run_log_file)
        return False

    # ==========================================
    # v4.4.4 Fingerprint / Biometric Helpers
    # ==========================================
    def _check_fingerprint_hal_health(self, serial, run_log_file, do_sync=True):
        """Verify Fingerprint/Biometric Service liveness and optionally probe IPC via cmd fingerprint sync."""
        fp_dump = self.run_adb(["shell", "dumpsys", "fingerprint"], serial=serial, timeout=10)
        if "Can't find service" in fp_dump or not fp_dump.strip():
            bio_dump = self.run_adb(["shell", "dumpsys", "biometric"], serial=serial, timeout=10)
            if "Can't find service" in bio_dump or not bio_dump.strip():
                return False, "Fingerprint & Biometric services unavailable (HAL crashed or absent)"
            fp_dump = bio_dump

        if do_sync:
            sync_out = self.run_adb(["shell", "cmd", "fingerprint", "sync"], serial=serial, timeout=10)
            if "Unknown command" not in sync_out and "Error" in sync_out:
                return False, f"cmd fingerprint sync failed: {sync_out}"
            self.ui_log("   ... [HAL IPC] cmd fingerprint sync executed.", serial, run_log_file)

        return True, fp_dump

    def _is_biometric_client_active(self, serial):
        """Check dumpsys fingerprint to confirm whether HAL has entered an active authentication client."""
        out = self.run_adb(["shell", "dumpsys", "fingerprint"], serial=serial, timeout=8)
        active_markers = ["AuthenticationClient", "FingerprintAuthenticationClient", "Current operation:", "mCurrentClient"]
        for line in out.splitlines():
            if any(m in line for m in active_markers) and "null" not in line.lower() and "none" not in line.lower():
                return True, line.strip()
        return False, ""

    def _trigger_virtual_fp_auth(self, serial, run_log_file, expect_hit=True):
        """Trigger automated Hit/Reject simulation on devices with Virtual HAL or custom cmd fingerprint simulate."""
        virtual_enabled = self.run_adb(["shell", "settings", "get", "secure", "biometric_virtual_enabled"], serial=serial).strip()
        help_out = self.run_adb(["shell", "cmd", "fingerprint", "help"], serial=serial)

        if virtual_enabled == "1":
            enrolled = self.run_adb(["shell", "getprop", "persist.vendor.fingerprint.virtual.enrollments"], serial=serial).strip()
            target_id = enrolled.split(",")[0].strip() if enrolled else "1"
            hit_val = target_id if expect_hit else "0"
            self.run_adb(["shell", "setprop", "vendor.fingerprint.virtual.enrollment_hit", hit_val], serial=serial)
            self.ui_log(f"   ... [Virtual HAL] Set enrollment_hit={hit_val} (expect_hit={expect_hit})", serial, run_log_file)
            return True, "virtual_hal"

        if "simulate" in help_out.lower():
            fid = "1" if expect_hit else "99"
            sim_out = self.run_adb(["shell", "cmd", "fingerprint", "simulate", fid], serial=serial)
            self.ui_log(f"   ... [cmd simulate] cmd fingerprint simulate {fid} -> {sim_out}", serial, run_log_file)
            return True, "cmd_simulate"

        return False, "unsupported"

    def _get_usb_devices(self, serial):
        """Return list of lowercase 'vid:pid' strings currently enumerated on the Android device.
        Uses 3-tier detection: (1) lsusb, (2) /sys/bus/usb/devices sysfs, (3) dumpsys usb (SELinux-safe).
        """
        devices = []
        # Tier 1: lsusb
        out = self.run_adb(["shell", "lsusb"], serial=serial, timeout=8)
        if out and "not found" not in out.lower() and "inaccessible" not in out.lower():
            for match in re.finditer(r'ID\s+([0-9a-fA-F]{4}:[0-9a-fA-F]{4})', out):
                devices.append(match.group(1).lower())

        # Tier 2: sysfs
        if not devices:
            sysfs_cmd = "for d in /sys/bus/usb/devices/*; do if [ -f $d/idVendor ] && [ -f $d/idProduct ]; then echo $(cat $d/idVendor):$(cat $d/idProduct); fi; done"
            sys_out = self.run_adb(["shell", sysfs_cmd], serial=serial, timeout=8)
            for line in sys_out.splitlines():
                line = line.strip().lower()
                if re.match(r'^[0-9a-f]{4}:[0-9a-f]{4}$', line):
                    devices.append(line)

        # Tier 3: dumpsys usb (accessible to shell without root / SELinux denial)
        if not devices:
            dump_out = self.run_adb(["shell", "dumpsys", "usb"], serial=serial, timeout=10)
            if dump_out:
                def _parse_int_id(val_str, default_base=10):
                    v = val_str.strip()
                    if v.lower().startswith("0x"):
                        return int(v, 16)
                    return int(v, default_base)

                # Format A: UsbDevice[mName=...,mVendorId=1466,mProductId=10,...]
                for m in re.finditer(r'mVendorId\s*=\s*(0x[0-9a-fA-F]+|\d+)[^\]]*?mProductId\s*=\s*(0x[0-9a-fA-F]+|\d+)', dump_out, re.S):
                    try:
                        vid = _parse_int_id(m.group(1), 10)
                        pid = _parse_int_id(m.group(2), 10)
                        if vid > 0:
                            devices.append(f"{vid:04x}:{pid:04x}")
                    except Exception:
                        pass

                # Format B: vendor_id: 1466 ... product_id: 10 (proto / indented dump)
                for m in re.finditer(r'vendor_id\s*[:=]\s*(0x[0-9a-fA-F]+|\d+)[\s\S]{0,120}?product_id\s*[:=]\s*(0x[0-9a-fA-F]+|\d+)', dump_out, re.I):
                    try:
                        vid = _parse_int_id(m.group(1), 10)
                        pid = _parse_int_id(m.group(2), 10)
                        if vid > 0:
                            devices.append(f"{vid:04x}:{pid:04x}")
                    except Exception:
                        pass

                # Format C: idVendor=0x05ba ... idProduct=0x000a or hex 05ba
                for m in re.finditer(r'idVendor\s*[:=]\s*(0x[0-9a-fA-F]+|[0-9a-fA-F]{4})[\s\S]{0,120}?idProduct\s*[:=]\s*(0x[0-9a-fA-F]+|[0-9a-fA-F]{4})', dump_out, re.I):
                    try:
                        vid = int(m.group(1), 16)
                        pid = int(m.group(2), 16)
                        if vid > 0:
                            devices.append(f"{vid:04x}:{pid:04x}")
                    except Exception:
                        pass

        return sorted(set(devices))

    def _check_usb_fingerprint_present(self, serial, target_vid_pid, baseline_usb=None):
        """Verify USB fingerprint sensor is present by VID:PID filter or baseline comparison."""
        current = self._get_usb_devices(serial)
        if not current:
            return False, "No USB devices enumerated (USB bus unresponsive or permission denied)", current
        if target_vid_pid:
            needle = target_vid_pid.strip().lower()
            matched = [d for d in current if needle in d]
            if matched:
                return True, f"Matched USB device(s): {', '.join(matched)}", current
            return False, f"Target USB VID:PID '{needle}' NOT found! Current USB list: {', '.join(current)}", current
        if baseline_usb:
            missing = [d for d in baseline_usb if d not in current]
            if missing:
                return False, f"USB device(s) dropped after suspend/stress: {', '.join(missing)}", current
        return True, f"USB bus healthy ({len(current)} devices): {', '.join(current)}", current

    def _run_test_thread(self, test_type, target_val, timestamp, base_test_name, unit, serial, kw, sleep_sec, wake_sec, dl_url, dl_delete_after, dl_file, dl_timeout, oom_pct, oom_mins, reboot_up, reboot_down, do_shutdown):
        status = "FAIL"
        err_msg = ""
        completed = 0
        device_ready = False
        orig_stay_on = "0" 
        orig_screen_timeout = "60000"
        
        safe_serial = serial.replace(":", "_").replace(".", "_")
        log_prefix = f"Dev[{safe_serial}]_{base_test_name}_{target_val}{unit}_{timestamp}"
        run_log_file = os.path.join(LOG_DIR, f"{log_prefix}_run.txt")

        try:
            self.ui_log(f"=== Test Started: {test_type} ===", serial, run_log_file)
            for _ in range(10): 
                if self.device_stop_event.get(serial, False): return
                if "adb_ok" in self.run_adb(["shell", "echo", "adb_ok"], serial=serial):
                    device_ready = True
                    break
                time.sleep(1)
            if not device_ready: raise Exception("Failed to connect to device!")
            
            orig_stay_on = self.run_adb(["shell", "settings", "get", "global", "stay_on_while_plugged_in"], serial=serial).strip()
            orig_screen_timeout_raw = self.run_adb(["shell", "settings", "get", "system", "screen_off_timeout"], serial=serial).strip()
            if orig_screen_timeout_raw.isdigit(): orig_screen_timeout = orig_screen_timeout_raw
            
            self.run_adb(["shell", "settings", "put", "global", "stay_on_while_plugged_in", "7"], serial=serial) 
            self.run_adb(["shell", "settings", "put", "system", "screen_off_timeout", "86400000"], serial=serial) 
            
            self.run_adb(["shell", "input", "keyevent", "224"], serial=serial) 
            time.sleep(1)
            self.run_adb(["shell", "input", "keyevent", "82"], serial=serial)  
            
            if kw.get("enable_osd", False):
                if os.path.exists("TPM_OSD.apk"):
                    self.ui_log("📺 Installing and configuring OSD Watermark...", serial, run_log_file)
                    self.run_adb(["install", "-r", "-t", "-g", "TPM_OSD.apk"], serial=serial, timeout=30)
                    time.sleep(1)
                    self.run_adb(["shell", "appops", "set", "com.tpm.osd", "SYSTEM_ALERT_WINDOW", "allow"], serial=serial)
                    time.sleep(1)
                    self.run_adb(["shell", "am", "start", "-n", "com.tpm.osd/.MainActivity"], serial=serial)
                    time.sleep(2)
                    self.run_adb(["shell", "am", "startservice", "com.tpm.osd/.OverlayService"], serial=serial)
                    time.sleep(2)
                    self.run_adb(["shell", "dumpsys", "deviceidle", "whitelist", "+com.tpm.osd"], serial=serial)
                    dev_ip = self._get_device_ip(serial)
                    self.run_adb(["shell", "am", "broadcast", "-a", "com.tpm.osd.UPDATE", "-p", "com.tpm.osd", "--es", "text", f'"{f"Device: {serial}||IP: {dev_ip}||Running: {test_type}"}"'], serial=serial)
            
            logcat_file = os.path.join(LOG_DIR, f"{log_prefix}_logcat.txt")
            self.run_adb(["logcat", "-c"], serial=serial, capture=False) 
            proc = subprocess.Popen(["adb", "-s", serial, "logcat", "-v", "threadtime"], stdout=open(logcat_file, "w", encoding="utf-8"), stderr=subprocess.DEVNULL, **get_cflags())
            self.logcat_procs[serial] = (proc, proc.stdout)

            # --- Test Blocks ---
            
            if test_type == "[APM] Power & Display (Wake-up & Brightness)":
                for i in range(1, target_val + 1):
                    if self.device_stop_event.get(serial, False): break
                    self.ui_update_progress(serial, test_type, i, target_val, unit)
                    self.ui_log(f"--- Cycle {i}/{target_val} : APM Power & Display (Screen OFF) ---", serial, run_log_file)
                    self.run_adb(["shell", "input", "keyevent", "223"], serial=serial)
                    for _ in range(sleep_sec):
                        if self.device_stop_event.get(serial, False): break
                        time.sleep(1)
                    if self.device_stop_event.get(serial, False): break
                    b1, b2 = random.randint(10, 255), random.randint(10, 255)
                    self.ui_log(f"--- Cycle {i}/{target_val} : Wake up & Random Brightness Toggle ---", serial, run_log_file)
                    self.run_adb(["shell", "input", "keyevent", "224"], serial=serial)
                    time.sleep(1)
                    self.run_adb(["shell", "input", "keyevent", "82"], serial=serial)
                    self.ui_log(f"   ... Setting Brightness to {b1}/255", serial, run_log_file)
                    self.run_adb(["shell", "cmd", "display", "set-brightness", str(b1/255.0)], serial=serial)
                    self.run_adb(["shell", "settings", "put", "system", "screen_brightness", str(b1)], serial=serial)
                    time.sleep(2)
                    self.ui_log(f"   ... Setting Brightness to {b2}/255", serial, run_log_file)
                    self.run_adb(["shell", "cmd", "display", "set-brightness", str(b2/255.0)], serial=serial)
                    self.run_adb(["shell", "settings", "put", "system", "screen_brightness", str(b2)], serial=serial)
                    for _ in range(wake_sec):
                        if self.device_stop_event.get(serial, False): break
                        time.sleep(1)
                    completed = i

            elif test_type == "[APM] Camera & Media Stress":
                cam_pkgs = ["org.codeaurora.snapcam", "com.android.camera2", "com.android.camera", "com.google.android.GoogleCamera", "com.mediatek.camera"]
                target_cam = None
                
                self.ui_log("🔍 Pre-granting Camera permissions to bypass dialogs...", serial, run_log_file)
                for pkg in cam_pkgs:
                    check = self.run_adb(["shell", "pm", "list", "packages", pkg], serial=serial)
                    if pkg in check:
                        target_cam = pkg
                        self.run_adb(["shell", "pm", "grant", pkg, "android.permission.CAMERA"], serial=serial, capture=False)
                        self.run_adb(["shell", "pm", "grant", pkg, "android.permission.ACCESS_FINE_LOCATION"], serial=serial, capture=False)
                        self.run_adb(["shell", "pm", "grant", pkg, "android.permission.ACCESS_COARSE_LOCATION"], serial=serial, capture=False)
                        break

                for i in range(1, target_val + 1):
                    if self.device_stop_event.get(serial, False): break
                    self.ui_update_progress(serial, test_type, i, target_val, unit)
                    
                    # --- Sub-Test 1: Base Camera & Media ---
                    self.ui_log(f"--- Cycle {i}/{target_val} [Phase 1] : Base Camera Capture ---", serial, run_log_file)
                    self.run_adb(["shell", "input", "keyevent", "224"], serial=serial)
                    self.run_adb(["shell", "am", "start", "-a", "android.media.action.STILL_IMAGE_CAMERA"], serial=serial)
                    time.sleep(4)
                    self.dismiss_camera_prompts(serial) 
                    
                    self.ui_log("📸 Triggering Shutter (Capture)", serial, run_log_file)
                    self.run_adb(["shell", "input", "keyevent", "27"], serial=serial)
                    time.sleep(3)
                    if target_cam: self.run_adb(["shell", "am", "force-stop", target_cam], serial=serial)
                    
                    # --- Sub-Test 2: Camera Front/Rear Switch ---
                    if self.device_stop_event.get(serial, False): break
                    self.ui_log(f"--- Cycle {i}/{target_val} [Phase 2] : Camera Front/Rear Switch ---", serial, run_log_file)
                    self.run_adb(["shell", "am", "start", "-a", "android.media.action.STILL_IMAGE_CAMERA", "--ei", "android.intent.extras.CAMERA_FACING", "1"], serial=serial)
                    time.sleep(4)
                    self.dismiss_camera_prompts(serial)
                    
                    self.run_adb(["shell", "input", "keyevent", "27"], serial=serial) # Take photo (Front)
                    time.sleep(3)
                    self.ui_log(f"🔄 Executing Smart Lens Switch Combo...", serial, run_log_file)
                    self.run_adb(["shell", "input", "keyevent", "277"], serial=serial) # Switch camera lens
                    time.sleep(2)
                    self.run_adb(["shell", "input", "keyevent", "27"], serial=serial) # Take photo (Rear)
                    time.sleep(3)
                    if target_cam: self.run_adb(["shell", "am", "force-stop", target_cam], serial=serial)
                    
                    # --- Sub-Test 3: Continuous Shooting ---
                    if self.device_stop_event.get(serial, False): break
                    self.ui_log(f"--- Cycle {i}/{target_val} [Phase 3] : Continuous Shooting (100 shots) ---", serial, run_log_file)
                    self.run_adb(["shell", "am", "start", "-a", "android.media.action.STILL_IMAGE_CAMERA"], serial=serial)
                    time.sleep(4)
                    self.dismiss_camera_prompts(serial)
                    self.ui_log("📸 Triggering 100 rapid shots...", serial, run_log_file)
                    for _ in range(100):
                        if self.device_stop_event.get(serial, False): break
                        self.run_adb(["shell", "input", "keyevent", "27"], serial=serial, capture=False)
                    time.sleep(2)
                    if target_cam: self.run_adb(["shell", "am", "force-stop", target_cam], serial=serial)
                    
                    # --- Sub-Test 4: Switch Storage Space ---
                    if self.device_stop_event.get(serial, False): break
                    self.ui_log(f"--- Cycle {i}/{target_val} [Phase 4] : Switch Storage Space ---", serial, run_log_file)
                    self.run_adb(["shell", "setprop", "sys.camera.storage", "sdcard"], serial=serial)
                    self.run_adb(["shell", "am", "start", "-a", "android.media.action.STILL_IMAGE_CAMERA"], serial=serial)
                    time.sleep(4)
                    self.dismiss_camera_prompts(serial)
                    self.run_adb(["shell", "input", "keyevent", "27"], serial=serial)
                    time.sleep(2)
                    if target_cam: self.run_adb(["shell", "am", "force-stop", target_cam], serial=serial)
                    
                    self.run_adb(["shell", "setprop", "sys.camera.storage", "internal"], serial=serial)
                    self.run_adb(["shell", "am", "start", "-a", "android.media.action.STILL_IMAGE_CAMERA"], serial=serial)
                    time.sleep(4)
                    self.dismiss_camera_prompts(serial)
                    self.run_adb(["shell", "input", "keyevent", "27"], serial=serial)
                    time.sleep(2)
                    
                    self.ui_log("⏹️ Phase 4 completed. Closing Camera...", serial, run_log_file)
                    self.run_adb(["shell", "input", "keyevent", "3"], serial=serial) 
                    time.sleep(2)
                    completed = i

            elif test_type in ["Download Multiple Files via WiFi (<100MB)", "Download Large Files via WiFi (>200MB)"]:
                ssid, pwd = kw.get("wifi_ssid", ""), kw.get("wifi_pwd", "")
                if ssid:
                    self.ui_log(f"🌐 Attempting to auto-connect to WiFi: {ssid}...", serial, run_log_file)
                    self.run_adb(["shell", "cmd", "wifi", "connect-network", f'"{ssid}"', "wpa2", f'"{pwd}"'], serial=serial)
                    self.ui_log("⏳ Waiting 8s for network to establish...", serial, run_log_file)
                    time.sleep(8)
                if not self._verify_wifi(serial, run_log_file):
                    messagebox.showerror("WiFi Error", f"Device {serial} is not connected to WiFi!\nPlease connect to WiFi first.")
                    raise Exception("WiFi not connected. Test aborted.")
                try: concurrent_tasks = int(kw.get("wifi_dl_concurrent", "5"))
                except: concurrent_tasks = 5
                if "<100MB" in test_type: dl_urls = [f"https://speed.hetzner.de/100MB.bin?v={j}" for j in range(concurrent_tasks)]
                else: dl_urls = [f"https://speed.hetzner.de/1GB.bin?v={j}" for j in range(concurrent_tasks)]
                
                for i in range(1, target_val + 1):
                    if self.device_stop_event.get(serial, False): break
                    self.ui_update_progress(serial, test_type, i, target_val, unit)
                    self.ui_log(f"--- Cycle {i}/{target_val} : Background Downloading {concurrent_tasks} files via WiFi ---", serial, run_log_file)
                    self.run_adb(["shell", "rm", "-f", "/data/local/tmp/wifi_dl_*.tmp"], serial=serial)
                    start_time = time.time()
                    procs = []
                    for idx, url in enumerate(dl_urls):
                        cmd_dl = ["adb", "-s", serial, "shell", f"curl -s -k -L -o /data/local/tmp/wifi_dl_{idx}.tmp {url} || wget -q --no-check-certificate -O /data/local/tmp/wifi_dl_{idx}.tmp {url}"]
                        procs.append(subprocess.Popen(cmd_dl, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **get_cflags()) )
                    self.ui_log(f"⏳ Waiting for downloads to finish (Timeout {dl_timeout}s)...", serial, run_log_file)
                    is_timeout = False
                    while any(p.poll() is None for p in procs):
                        if self.device_stop_event.get(serial, False): break
                        if time.time() - start_time > dl_timeout:
                            is_timeout = True
                            break
                        time.sleep(2)
                    for p in procs:
                        try: p.terminate()
                        except: pass
                    self.run_adb(["shell", "killall", "curl"], serial=serial, capture=False)
                    self.run_adb(["shell", "killall", "wget"], serial=serial, capture=False)
                    if self.device_stop_event.get(serial, False): break
                    if is_timeout: self.ui_log(f"⚠️ Cycle {i}: Some downloads timed out.", serial, run_log_file)
                    else: self.ui_log(f"✅ Cycle {i}: Downloads completed in {time.time() - start_time:.1f}s", serial, run_log_file)
                    self.run_adb(["shell", "rm", "-f", "/data/local/tmp/wifi_dl_*.tmp"], serial=serial)
                    completed = i

            elif test_type == "Brightness Random Toggle Stress":
                for i in range(1, target_val + 1):
                    if self.device_stop_event.get(serial, False): break
                    self.ui_update_progress(serial, test_type, i, target_val, unit)
                    rand_brightness = random.randint(10, 255)
                    self.ui_log(f"--- Cycle {i}/{target_val} : Set Brightness to {rand_brightness}/255 ---", serial, run_log_file)
                    self.run_adb(["shell", "cmd", "display", "set-brightness", str(rand_brightness/255.0)], serial=serial)
                    self.run_adb(["shell", "settings", "put", "system", "screen_brightness", str(rand_brightness)], serial=serial)
                    time.sleep(1)
                    completed = i

            elif test_type == "[APM] Connectivity (WiFi/BT/Airplane) Toggle":
                do_wifi, do_bt, do_air = kw.get("apm_wifi", True), kw.get("apm_bt", True), kw.get("apm_air", True)
                toggles = []
                if do_air: toggles.append("Airplane")
                if do_wifi: toggles.append("WiFi")
                if do_bt: toggles.append("BT")
                t_str = "/".join(toggles) if toggles else "None"
                if not toggles: self.ui_log("⚠️ Warning: No connectivity options selected. Test will do nothing.", serial, run_log_file)
                for i in range(1, target_val + 1):
                    if not toggles or self.device_stop_event.get(serial, False): break
                    self.ui_update_progress(serial, test_type, i, target_val, unit)
                    self.ui_log(f"--- Cycle {i}/{target_val} : APM Connectivity Disable ({t_str} OFF) ---", serial, run_log_file)
                    if do_air:
                        self.run_adb(["shell", "settings put global airplane_mode_on 1"], serial=serial)
                        self.run_adb(["shell", "am broadcast -a android.intent.action.AIRPLANE_MODE --ez state true"], serial=serial)
                    if do_wifi: self.run_adb(["shell", "svc wifi disable"], serial=serial)
                    if do_bt: self.run_adb(["shell", "svc bluetooth disable"], serial=serial)
                    time.sleep(3)
                    self.ui_log(f"--- Cycle {i}/{target_val} : APM Connectivity Enable ({t_str} ON) ---", serial, run_log_file)
                    if do_air:
                        self.run_adb(["shell", "settings put global airplane_mode_on 0"], serial=serial)
                        self.run_adb(["shell", "am broadcast -a android.intent.action.AIRPLANE_MODE --ez state false"], serial=serial)
                    if do_wifi: self.run_adb(["shell", "svc wifi enable"], serial=serial)
                    if do_bt: self.run_adb(["shell", "svc bluetooth enable"], serial=serial)
                    time.sleep(5)
                    completed = i

            elif test_type in ["Browser Download Stress (Intent)", "[APM] Data I/O (Browser Download)"]:
                if not dl_url or not dl_file: raise Exception("Download URL and Expected Filename cannot be empty!")
                
                base_name = os.path.splitext(dl_file)[0]
                total_bytes = self.get_remote_file_size_pc(dl_url)
                
                for i in range(1, target_val + 1):
                    if self.device_stop_event.get(serial, False): break
                    self.ui_update_progress(serial, test_type, i, target_val, unit)
                    self.ui_log(f"--- Cycle {i}/{target_val} : Launching Browser to Download ---", serial, run_log_file)
                    
                    # 確保每一輪環境完全乾淨，避免「是否要重新下載?」的干擾彈窗
                    self.ui_log(f"🧹 Clearing Chrome data for a fresh start...", serial, run_log_file)
                    self.run_adb(["shell", "pm", "clear", "com.android.chrome"], serial=serial)
                    self.run_adb(["shell", "echo 'chrome --disable-fre --no-default-browser-check --no-first-run' > /data/local/tmp/chrome-command-line"], serial=serial)
                    
                    self.run_adb(["shell", "pm", "grant", "com.android.chrome", "android.permission.POST_NOTIFICATIONS"], serial=serial, capture=False)
                    self.run_adb(["shell", "pm", "grant", "com.android.chrome", "android.permission.READ_EXTERNAL_STORAGE"], serial=serial, capture=False)
                    self.run_adb(["shell", "pm", "grant", "com.android.chrome", "android.permission.WRITE_EXTERNAL_STORAGE"], serial=serial, capture=False)

                    self.run_adb(["shell", "rm", "-f", f"/sdcard/Download/{base_name}*"], serial=serial)
                    
                    self.run_adb(["shell", "am", "start", "-n", "com.android.chrome/com.google.android.apps.chrome.Main", "-a", "android.intent.action.VIEW", "-d", f"\"{dl_url}\""], serial=serial)
                    
                    start_time = time.time()
                    last_size, stable_count, downloaded = -1, 0, False
                    last_ui_check_time = 0
                    fre_clicks = 0
                    retrigger_count = 0
                    
                    self.ui_log("⏳ Waiting for browser download to complete...", serial, run_log_file)
                    
                    while time.time() - start_time < dl_timeout:
                        if self.device_stop_event.get(serial, False): break
                        
                        final_sz = self._get_file_size(serial, f"/sdcard/Download/{dl_file}")
                        cr_sz = self._get_file_size(serial, f"/sdcard/Download/{dl_file}.crdownload")
                        part_sz = self._get_file_size(serial, f"/sdcard/Download/{dl_file}.part")
                        
                        current_size = max(final_sz, cr_sz, part_sz)
                        is_temp = (current_size != final_sz or current_size == 0)
                        
                        # Fast-poll Chrome FRE & download prompts; re-fire VIEW intent if FRE swallowed initial URL
                        elapsed_dl = time.time() - start_time
                        if current_size == 0 and elapsed_dl > 3:
                            if (time.time() - last_ui_check_time) >= 3:
                                last_ui_check_time = time.time()
                                prompt_handled = self._check_and_click_download_prompt(serial, run_log_file)
                                if prompt_handled:
                                    fre_clicks += 1
                                    time.sleep(1.5)
                                elif retrigger_count < 2 and (fre_clicks > 0 or elapsed_dl >= 15):
                                    retrigger_count += 1
                                    self.ui_log(f"   ... [Chrome Recovery #{retrigger_count}] Re-sending download URL after FRE dismissal...", serial, run_log_file)
                                    self.run_adb(["shell", "am", "start", "-n", "com.android.chrome/com.google.android.apps.chrome.Main", "-a", "android.intent.action.VIEW", "-d", f"\"{dl_url}\""], serial=serial)
                                    time.sleep(2)
                        
                        if current_size > 0:
                            if total_bytes > 0:
                                pct = min(100.0, (current_size / total_bytes) * 100)
                                self.ui_log(f"   ... Browser downloading: {current_size/(1024*1024):.1f} MB / {total_bytes/(1024*1024):.1f} MB ({pct:.1f}%)", serial, run_log_file)
                            else:
                                self.ui_log(f"   ... Browser downloading: {current_size/(1024*1024):.1f} MB", serial, run_log_file)
                                
                            if not is_temp:
                                downloaded = True
                                break
                            
                            if current_size == last_size:
                                stable_count += 1
                                if stable_count >= 5: 
                                    self.ui_log(f"❌ Download stalled at {current_size/(1024*1024):.1f} MB for 15s. Aborting.", serial, run_log_file)
                                    break
                            else: 
                                stable_count = 0
                        else:
                            self.ui_log(f"   ... Waiting for browser to start download...", serial, run_log_file)
                            
                        last_size = current_size
                        time.sleep(3)
                            
                    if self.device_stop_event.get(serial, False): break
                    for app in ["com.android.chrome", "com.android.browser", "org.mozilla.firefox"]: self.run_adb(["shell", "am", "force-stop", app], serial=serial)
                    
                    if downloaded: 
                        self.ui_log(f"✅ Browser downloaded {last_size / (1024 * 1024):.2f} MB in {time.time() - start_time:.1f}s", serial, run_log_file)
                    else: 
                        raise Exception(f"Cycle {i} Error: Browser download failed/timed out.")
                        
                    if dl_delete_after:
                        self.ui_log(f"🧹 Cycle {i} finished. Cleaning up downloaded files...", serial, run_log_file)
                        self.run_adb(["shell", "rm", "-f", f"/sdcard/Download/{base_name}*"], serial=serial)
                    time.sleep(2)
                    completed = i

            elif test_type == "Audio - Playback & Controls Stress":
                audios = [p.strip() for p in kw.get("audio_local_path", "").split(",") if p.strip()]
                remote_dir = "/sdcard/Download/stress_audio"
                self.run_adb(["shell", "mkdir", "-p", remote_dir], serial=serial)
                pushed = []
                for idx, a in enumerate(audios):
                    if os.path.exists(a):
                        r_path = f"{remote_dir}/aud_{idx}_{os.path.basename(a).replace(' ', '_')}"
                        self.ui_log(f"🎵 Pushing audio: {os.path.basename(a)}...", serial, run_log_file)
                        self.run_adb(["push", a, r_path], serial=serial)
                        pushed.append(r_path)
                time.sleep(2)
                
                self.run_adb(["shell", "am", "broadcast", "-a", "android.intent.action.MEDIA_SCANNER_SCAN_FILE", "-d", f"\"file://{remote_dir}\""], serial=serial)
                time.sleep(5)

                for i in range(1, target_val + 1):
                    if self.device_stop_event.get(serial, False): break
                    self.ui_update_progress(serial, test_type, i, target_val, unit)
                    curr_aud = pushed[(i-1) % len(pushed)]
                    self.ui_log(f"--- Cycle {i}/{target_val} : Playing Audio {os.path.basename(curr_aud)} ---", serial, run_log_file)
                    
                    resolved_uri = self._get_content_uri(serial, curr_aud)
                    self.ui_log(f"   ... Resolved URI: {resolved_uri}", serial, run_log_file)
                    
                    self.run_adb(["shell", "am", "start", "-a", "android.intent.action.VIEW", "-d", f"\"{resolved_uri}\"", "-t", "audio/*"], serial=serial)
                    time.sleep(3)
                    
                    self.ui_log(f"▶️ Forcing Playback and Chooser Bypass...", serial, run_log_file)
                    for _ in range(2):
                        self.run_adb(["shell", "input", "keyevent", "66"], serial=serial, capture=False) 
                        time.sleep(1)
                    
                    for _ in range(3):
                        self.run_adb(["shell", "input", "keyevent", "126"], serial=serial, capture=False) # KEYCODE_MEDIA_PLAY
                        time.sleep(1)
                    
                    time.sleep(8)
                    
                    if self.device_stop_event.get(serial, False): break
                    self.ui_log(f"🔊 Max Volume", serial, run_log_file)
                    for _ in range(15): self.run_adb(["shell", "input", "keyevent", "24"], serial=serial, capture=False)
                    time.sleep(5)
                    if self.device_stop_event.get(serial, False): break
                    self.ui_log(f"🔈 Min Volume", serial, run_log_file)
                    for _ in range(15): self.run_adb(["shell", "input", "keyevent", "25"], serial=serial, capture=False)
                    time.sleep(5)
                    if self.device_stop_event.get(serial, False): break
                    self.ui_log(f"⏸️ Pause", serial, run_log_file)
                    self.run_adb(["shell", "input", "keyevent", "127"], serial=serial)
                    time.sleep(5)
                    if self.device_stop_event.get(serial, False): break
                    self.ui_log(f"▶️ Resume Playback", serial, run_log_file)
                    self.run_adb(["shell", "input", "keyevent", "126"], serial=serial)
                    time.sleep(5)
                    if self.device_stop_event.get(serial, False): break
                    self.ui_log(f"⏩ Change Progress (Fast Forward)", serial, run_log_file)
                    self.run_adb(["shell", "input", "keyevent", "90"], serial=serial)
                    time.sleep(5)
                    if self.device_stop_event.get(serial, False): break
                    self.ui_log(f"⏪ Change Progress (Rewind)", serial, run_log_file)
                    self.run_adb(["shell", "input", "keyevent", "89"], serial=serial)
                    time.sleep(5)
                    self.ui_log(f"⏹️ Exiting Music Player", serial, run_log_file)
                    self.run_adb(["shell", "input", "keyevent", "127"], serial=serial) 
                    self.run_adb(["shell", "input", "keyevent", "3"], serial=serial) 
                    time.sleep(2)
                    completed = i

            elif test_type == "Audio - Background Play & Screen Lock":
                audios = [p.strip() for p in kw.get("audio_local_path", "").split(",") if p.strip()]
                remote_dir = "/sdcard/Download/stress_audio"
                self.run_adb(["shell", "mkdir", "-p", remote_dir], serial=serial)
                pushed = []
                for idx, a in enumerate(audios):
                    if os.path.exists(a):
                        r_path = f"{remote_dir}/aud_{idx}_{os.path.basename(a).replace(' ', '_')}"
                        self.ui_log(f"🎵 Pushing audio: {os.path.basename(a)}...", serial, run_log_file)
                        self.run_adb(["push", a, r_path], serial=serial)
                        pushed.append(r_path)
                time.sleep(2)
                self.run_adb(["shell", "am", "broadcast", "-a", "android.intent.action.MEDIA_SCANNER_SCAN_FILE", "-d", f"\"file://{remote_dir}\""], serial=serial)
                time.sleep(5)

                for i in range(1, target_val + 1):
                    if self.device_stop_event.get(serial, False): break
                    self.ui_update_progress(serial, test_type, i, target_val, unit)
                    curr_aud = pushed[(i-1) % len(pushed)]
                    self.ui_log(f"--- Cycle {i}/{target_val} : Start Background Music {os.path.basename(curr_aud)} ---", serial, run_log_file)
                    
                    resolved_uri = self._get_content_uri(serial, curr_aud)
                    
                    self.run_adb(["shell", "am", "start", "-a", "android.intent.action.VIEW", "-d", f"\"{resolved_uri}\"", "-t", "audio/*"], serial=serial)
                    time.sleep(3)
                    
                    self.ui_log(f"▶️ Forcing Playback and Chooser Bypass...", serial, run_log_file)
                    for _ in range(2):
                        self.run_adb(["shell", "input", "keyevent", "66"], serial=serial, capture=False) 
                        time.sleep(1)
                        
                    for _ in range(3):
                        self.run_adb(["shell", "input", "keyevent", "126"], serial=serial, capture=False) # KEYCODE_MEDIA_PLAY
                        time.sleep(1)
                    
                    time.sleep(4)
                    
                    self.run_adb(["shell", "input", "keyevent", "3"], serial=serial) 
                    self.ui_log(f"🔒 Locking Screen for 2 minutes...", serial, run_log_file)
                    self.run_adb(["shell", "input", "keyevent", "223"], serial=serial) 
                    time.sleep(2)
                    self.run_adb(["shell", "input", "keyevent", "126"], serial=serial, capture=False) 
                    
                    for _ in range(120):
                        if self.device_stop_event.get(serial, False): break
                        time.sleep(1)
                    if self.device_stop_event.get(serial, False): break
                    self.ui_log(f"🔓 Waking Screen & Unlocking", serial, run_log_file)
                    self.run_adb(["shell", "input", "keyevent", "224"], serial=serial)
                    time.sleep(1)
                    self.run_adb(["shell", "input", "keyevent", "82"], serial=serial)
                    time.sleep(2)
                    self.run_adb(["shell", "input", "keyevent", "127"], serial=serial)
                    completed = i

            elif test_type == "Video - Local Video Playback Stress":
                vids_raw = kw.get("local_vids", "")
                if not vids_raw: raise Exception("Please select at least one local video file!")
                vid_paths = [p.strip() for p in vids_raw.split(",") if p.strip()]
                try: play_sec = int(kw.get("local_vid_time", "300"))
                except: play_sec = 300
                remote_dir = "/sdcard/Movies/stress_vids"
                self.run_adb(["shell", "rm", "-rf", remote_dir], serial=serial)
                self.run_adb(["shell", "mkdir", "-p", remote_dir], serial=serial)
                pushed_files = []
                for v_idx, v_path in enumerate(vid_paths):
                    if self.device_stop_event.get(serial, False): break
                    if not os.path.exists(v_path):
                        self.ui_log(f"⚠️ Warning: File not found on PC: {v_path}", serial, run_log_file)
                        continue
                    v_name = os.path.basename(v_path)
                    safe_name = f"vid_{v_idx}_{v_name.replace(' ', '_')}"
                    remote_path = f"{remote_dir}/{safe_name}"
                    self.ui_log(f"🎥 Pushing video: {v_name} -> {remote_path}...", serial, run_log_file)
                    self.run_adb(["push", v_path, remote_path], serial=serial)
                    pushed_files.append(remote_path)
                    
                if not pushed_files: raise Exception("No valid video files were pushed to the device!")
                self.run_adb(["shell", "am", "broadcast", "-a", "android.intent.action.MEDIA_SCANNER_SCAN_FILE", "-d", f"\"file://{remote_dir}\""], serial=serial)
                time.sleep(5)
                
                for i in range(1, target_val + 1):
                    if self.device_stop_event.get(serial, False): break
                    self.ui_update_progress(serial, test_type, i, target_val, unit)
                    current_vid = pushed_files[(i-1) % len(pushed_files)]
                    self.ui_log(f"--- Cycle {i}/{target_val} : Playing Local Video via Smart Intent ---", serial, run_log_file)
                    self.ui_log(f"▶️ Video: {os.path.basename(current_vid)}", serial, run_log_file)
                    
                    resolved_uri = self._get_content_uri(serial, current_vid)
                    self.run_adb(["shell", "am", "start", "-a", "android.intent.action.VIEW", "-d", f"\"{resolved_uri}\"", "-t", "video/*"], serial=serial)
                    time.sleep(4)
                    
                    self.ui_log(f"▶️ Forcing Playback and Chooser Bypass...", serial, run_log_file)
                    for _ in range(2):
                        self.run_adb(["shell", "input", "keyevent", "66"], serial=serial, capture=False) # Enter
                        time.sleep(1)
                    
                    self.run_adb(["shell", "input", "keyevent", "126"], serial=serial, capture=False) # PLAY
                    time.sleep(2)
                    
                    self.ui_log(f"⏳ Holding playback for {play_sec} seconds...", serial, run_log_file)
                    for s in range(play_sec):
                        if self.device_stop_event.get(serial, False): break
                        
                        if s > 0 and s % 30 == 0:
                            self.run_adb(["shell", "input", "keyevent", "126"], serial=serial, capture=False)
                            
                        if s % 60 == 0 and s > 0: self.ui_log(f"   ... Played {int(s/60)} mins", serial, run_log_file)
                        time.sleep(1)
                        
                    if self.device_stop_event.get(serial, False): break
                    self.ui_log(f"⏹️ Stopping Video Player", serial, run_log_file)
                    self.run_adb(["shell", "input", "keyevent", "127"], serial=serial) # STOP
                    self.run_adb(["shell", "input", "keyevent", "3"], serial=serial) 
                    time.sleep(2)
                    completed = i

            elif test_type == "Camera - Front/Rear":
                self.ui_log(f"💡 備註: 針對 USB Camera 與 AOSP 組合，將使用強制冷啟動與手勢盲切換防禦機制。", serial, run_log_file)
                cam_pkgs = ["org.codeaurora.snapcam", "com.android.camera2", "com.android.camera", "com.google.android.GoogleCamera", "com.mediatek.camera"]
                
                target_cam = None
                for pkg in cam_pkgs:
                    check = self.run_adb(["shell", "pm", "list", "packages", pkg], serial=serial)
                    if pkg in check:
                        target_cam = pkg
                        self.ui_log(f"🔍 Detected Camera App: {target_cam}", serial, run_log_file)
                        self.run_adb(["shell", "pm", "grant", pkg, "android.permission.CAMERA"], serial=serial, capture=False)
                        self.run_adb(["shell", "pm", "grant", pkg, "android.permission.ACCESS_FINE_LOCATION"], serial=serial, capture=False)
                        self.run_adb(["shell", "pm", "grant", pkg, "android.permission.ACCESS_COARSE_LOCATION"], serial=serial, capture=False)
                        break
                        
                for i in range(1, target_val + 1):
                    if self.device_stop_event.get(serial, False): break
                    self.ui_update_progress(serial, test_type, i, target_val, unit)
                    
                    self.run_adb(["shell", "input", "keyevent", "224"], serial=serial)
                    time.sleep(0.5)
                    self.run_adb(["shell", "input", "swipe", "500", "1500", "500", "300"], serial=serial, capture=False)
                    self.run_adb(["shell", "input", "keyevent", "82"], serial=serial)
                    time.sleep(1)
                    
                    for pkg in cam_pkgs: self.run_adb(["shell", "am", "force-stop", pkg], serial=serial, capture=False)
                    time.sleep(1)
                    
                    self.ui_log(f"--- Cycle {i}/{target_val} : Launching Front Camera (Photo) ---", serial, run_log_file)
                    if target_cam:
                        self.run_adb(["shell", "am", "start", "-a", "android.media.action.STILL_IMAGE_CAMERA", "--ei", "android.intent.extras.CAMERA_FACING", "1"], serial=serial)
                        time.sleep(1)
                        self.run_adb(["shell", "monkey", "-p", target_cam, "-c", "android.intent.category.LAUNCHER", "1"], serial=serial, capture=False)
                    else:
                        self.run_adb(["shell", "am", "start", "-W", "-a", "android.media.action.STILL_IMAGE_CAMERA", "--ei", "android.intent.extras.CAMERA_FACING", "1"], serial=serial)
                    
                    self.ui_log("⏳ Waiting 4s for USB camera to initialize...", serial, run_log_file)
                    time.sleep(4)
                    self.dismiss_camera_prompts(serial) 
                    
                    self.ui_log("📸 Taking Photo (Lens A)...", serial, run_log_file)
                    self.run_adb(["shell", "input", "keyevent", "27"], serial=serial)
                    time.sleep(3)
                    
                    for pkg in cam_pkgs: self.run_adb(["shell", "am", "force-stop", pkg], serial=serial, capture=False)
                    time.sleep(1)
                    
                    self.ui_log(f"--- Cycle {i}/{target_val} : Launching Rear Camera (Video/Photo) ---", serial, run_log_file)
                    if target_cam:
                        self.run_adb(["shell", "am", "start", "-a", "android.media.action.STILL_IMAGE_CAMERA", "--ei", "android.intent.extras.CAMERA_FACING", "0"], serial=serial)
                        time.sleep(1)
                        self.run_adb(["shell", "monkey", "-p", target_cam, "-c", "android.intent.category.LAUNCHER", "1"], serial=serial, capture=False)
                    else:
                        self.run_adb(["shell", "am", "start", "-W", "-a", "android.media.action.STILL_IMAGE_CAMERA", "--ei", "android.intent.extras.CAMERA_FACING", "0"], serial=serial)
                    time.sleep(4)
                    self.dismiss_camera_prompts(serial)
                    
                    self.ui_log(f"🔄 Executing Smart Lens Switch Combo...", serial, run_log_file)
                    self.run_adb(["shell", "input", "keyevent", "277"], serial=serial) 
                    
                    cx, cy = "500", "600"
                    try:
                        wm_size = self.run_adb(["shell", "wm", "size"], serial=serial)
                        if "Physical size:" in wm_size:
                            dims = wm_size.split(":")[1].strip().split("x")
                            cx, cy = str(int(dims[0])//2), str(int(dims[1])//2)
                    except: pass
                    
                    fg_app = self.run_adb(["shell", "dumpsys", "window", "windows"], serial=serial)
                    if "launcher3" in fg_app.lower() or "quickstep" in fg_app.lower() or "nexuslauncher" in fg_app.lower():
                        self.ui_log("⚠️ [WARNING] Camera failed to launch (Launcher is in foreground). Skipping swipe to prevent pulling down Notification Bar.", serial, run_log_file)
                    else:
                        self.run_adb(["shell", "input", "tap", cx, cy], serial=serial, capture=False)
                        time.sleep(0.2)
                        self.run_adb(["shell", "input", "tap", cx, cy], serial=serial, capture=False)
                        self.run_adb(["shell", "input", "swipe", cx, cy, cx, str(int(cy)+300), "300"], serial=serial, capture=False)
                        time.sleep(0.5)
                        self.run_adb(["shell", "input", "swipe", cx, str(int(cy)+300), cx, "100", "200"], serial=serial, capture=False)
                    time.sleep(3)
                    
                    self.ui_log("🎥 Recording/Taking Photo for 5 seconds (Lens B)...", serial, run_log_file)
                    self.run_adb(["shell", "input", "keyevent", "27"], serial=serial)
                    time.sleep(5)
                    self.run_adb(["shell", "input", "keyevent", "27"], serial=serial)
                    time.sleep(2)
                    
                    self.ui_log("⏹️ Closing Camera...", serial, run_log_file)
                    for pkg in cam_pkgs: self.run_adb(["shell", "am", "force-stop", pkg], serial=serial, capture=False)
                    self.run_adb(["shell", "input", "keyevent", "3"], serial=serial) 
                    time.sleep(2)
                    completed = i

            elif test_type == "Camera - Continuous Shooting (100 shots)":
                for i in range(1, target_val + 1):
                    if self.device_stop_event.get(serial, False): break
                    self.ui_update_progress(serial, test_type, i, target_val, unit)
                    self.ui_log(f"--- Cycle {i}/{target_val} : Continuous Shooting (100 shots) ---", serial, run_log_file)
                    self.run_adb(["shell", "am", "start", "-a", "android.media.action.STILL_IMAGE_CAMERA"], serial=serial)
                    time.sleep(4)
                    self.dismiss_camera_prompts(serial)
                    
                    self.ui_log("📸 Triggering 100 rapid shots...", serial, run_log_file)
                    for _ in range(100):
                        if self.device_stop_event.get(serial, False): break
                        self.run_adb(["shell", "input", "keyevent", "27"], serial=serial)
                    self.run_adb(["shell", "input", "keyevent", "3"], serial=serial)
                    time.sleep(2)
                    completed = i

            elif test_type == "Camera - Switch Storage Space (Ext/Int)":
                for i in range(1, target_val + 1):
                    if self.device_stop_event.get(serial, False): break
                    self.ui_update_progress(serial, test_type, i, target_val, unit)
                    self.ui_log(f"--- Cycle {i}/{target_val} : Storage Switch (Note: Requires native camera support) ---", serial, run_log_file)
                    self.ui_log("💾 Switching to External Storage (Simulated via property)...", serial, run_log_file)
                    self.run_adb(["shell", "setprop", "sys.camera.storage", "sdcard"], serial=serial)
                    self.run_adb(["shell", "am", "start", "-a", "android.media.action.STILL_IMAGE_CAMERA"], serial=serial)
                    time.sleep(4)
                    self.dismiss_camera_prompts(serial) 
                    
                    self.run_adb(["shell", "input", "keyevent", "27"], serial=serial)
                    time.sleep(2)
                    self.run_adb(["shell", "input", "keyevent", "3"], serial=serial)
                    
                    self.ui_log("💾 Switching to Internal Storage (Built-in)...", serial, run_log_file)
                    self.run_adb(["shell", "setprop", "sys.camera.storage", "internal"], serial=serial)
                    self.run_adb(["shell", "am", "start", "-a", "android.media.action.STILL_IMAGE_CAMERA"], serial=serial)
                    time.sleep(4)
                    self.dismiss_camera_prompts(serial)
                    
                    self.run_adb(["shell", "input", "keyevent", "27"], serial=serial)
                    time.sleep(2)
                    self.run_adb(["shell", "input", "keyevent", "3"], serial=serial)
                    completed = i

            elif test_type == "Fingerprint HAL Stress":
                fp_mode = kw.get("fp_mode", "1. HAL Sync + Sleep/Wake Stress")
                fp_comp = kw.get("fp_comp", "com.tpm.osd/.BiometricTestActivity")
                fp_auto_cancel = kw.get("fp_auto_cancel", True)
                fp_usb_id = kw.get("fp_usb_id", "").strip()
                fp_vendor_pkg = kw.get("fp_vendor_pkg", "").strip()
                self.ui_log(f"🔬 Fingerprint/Biometric Mode: {fp_mode}", serial, run_log_file)

                # ------------------------------------------------------
                # Mode 4: USB / Vendor SDK Stress (No Lockscreen / No Enroll)
                # ------------------------------------------------------
                if fp_mode.startswith("4."):
                    known_fp_vids = ["05ba:", "04f3:", "27c6:", "06cb:", "1c7a:", "2808:", "147e:", "138a:"]
                    baseline_usb = self._get_usb_devices(serial)
                    self.ui_log(f"🔌 [USB Baseline] Detected USB devices: {', '.join(baseline_usb) if baseline_usb else 'None'}", serial, run_log_file)

                    if not fp_usb_id:
                        auto_hits = [d for d in baseline_usb if any(d.startswith(v) for v in known_fp_vids)]
                        if auto_hits:
                            fp_usb_id = auto_hits[0]
                            self.ui_log(f"🎯 [Auto-Detect] Found Fingerprint USB Sensor: {fp_usb_id}", serial, run_log_file)
                        else:
                            self.ui_log("ℹ️ [USB Mode] No VID:PID specified; monitoring full baseline USB device list for any drops.", serial, run_log_file)

                    if fp_vendor_pkg:
                        pkg_chk = self.run_adb(["shell", "pm", "list", "packages", fp_vendor_pkg], serial=serial)
                        if fp_vendor_pkg not in pkg_chk:
                            raise Exception(f"Vendor SDK App '{fp_vendor_pkg}' is not installed on device!")
                        self.ui_log(f"📱 [Vendor App] Verified package installed: {fp_vendor_pkg}", serial, run_log_file)

                    for i in range(1, target_val + 1):
                        if self.device_stop_event.get(serial, False): break
                        self.ui_update_progress(serial, test_type, i, target_val, unit)
                        self.ui_log(f"--- Cycle {i}/{target_val} : USB / Vendor SDK Fingerprint Stress ---", serial, run_log_file)

                        # 1. Pre-check USB sensor enumeration
                        usb_ok, usb_msg, _ = self._check_usb_fingerprint_present(serial, fp_usb_id, baseline_usb)
                        if not usb_ok:
                            raise Exception(f"Cycle {i} Error (Pre-check): {usb_msg}")
                        self.ui_log(f"   ✅ [USB Pre-Check] {usb_msg}", serial, run_log_file)

                        # 2. Launch Vendor SDK App (Cold-start -> Init Sensor -> Verify Alive -> Force-stop)
                        if fp_vendor_pkg:
                            self.run_adb(["shell", "input", "keyevent", "224"], serial=serial)
                            time.sleep(0.5)
                            self.run_adb(["shell", "input", "keyevent", "82"], serial=serial)
                            time.sleep(0.5)
                            self.run_adb(["shell", "am", "force-stop", fp_vendor_pkg], serial=serial)
                            time.sleep(1)
                            self.ui_log(f"   🚀 Launching Vendor SDK App: {fp_vendor_pkg}...", serial, run_log_file)
                            self.run_adb(["shell", "monkey", "-p", fp_vendor_pkg, "-c", "android.intent.category.LAUNCHER", "1"], serial=serial)

                            hold_t = max(3, wake_sec)
                            for _ in range(hold_t):
                                if self.device_stop_event.get(serial, False): break
                                time.sleep(1)
                            if self.device_stop_event.get(serial, False): break

                            pid_out = self.run_adb(["shell", "pidof", fp_vendor_pkg], serial=serial).strip()
                            if not pid_out:
                                raise Exception(f"Cycle {i} Error: Vendor SDK App '{fp_vendor_pkg}' crashed or exited unexpectedly!")
                            self.ui_log(f"   ✅ [App Alive] {fp_vendor_pkg} running (PID: {pid_out}). Closing to release USB handle...", serial, run_log_file)
                            self.run_adb(["shell", "am", "force-stop", fp_vendor_pkg], serial=serial)
                            time.sleep(1)

                        # 3. Sleep & Wake to stress USB Suspend/Resume
                        if sleep_sec > 0 and not self.device_stop_event.get(serial, False):
                            self.ui_log(f"   🌙 Sleeping {sleep_sec}s (USB Suspend test)...", serial, run_log_file)
                            self.run_adb(["shell", "input", "keyevent", "223"], serial=serial)
                            for _ in range(sleep_sec):
                                if self.device_stop_event.get(serial, False): break
                                time.sleep(1)
                            if self.device_stop_event.get(serial, False): break
                            self.ui_log("   ☀️ Waking screen (USB Resume test)...", serial, run_log_file)
                            self.run_adb(["shell", "input", "keyevent", "224"], serial=serial)
                            time.sleep(1)
                            self.run_adb(["shell", "input", "keyevent", "82"], serial=serial)
                            time.sleep(2)

                        # 4. Post-wake USB re-enumeration check
                        usb_ok_post, usb_msg_post, _ = self._check_usb_fingerprint_present(serial, fp_usb_id, baseline_usb)
                        if not usb_ok_post:
                            raise Exception(f"Cycle {i} Error (Post-Wake): {usb_msg_post}")
                        self.ui_log(f"   ✅ [USB Post-Wake] {usb_msg_post}", serial, run_log_file)

                        completed = i
                else:

                    has_helper = False
                    if fp_comp and "/" in fp_comp:
                        helper_pkg = fp_comp.split("/")[0]
                        pkg_chk = self.run_adb(["shell", "pm", "list", "packages", helper_pkg], serial=serial)
                        has_helper = (helper_pkg in pkg_chk)

                    if fp_mode.startswith("3."):
                        v_en = self.run_adb(["shell", "settings", "get", "secure", "biometric_virtual_enabled"], serial=serial).strip()
                        h_out = self.run_adb(["shell", "cmd", "fingerprint", "help"], serial=serial)
                        self.ui_log(f"   ... [Env Check] biometric_virtual_enabled={v_en} | cmd help: {h_out[:120]}", serial, run_log_file)
                        if v_en != "1" and "simulate" not in h_out.lower():
                            self.ui_log("⚠️ [Notice] Real hardware HAL detected (no Virtual HAL / simulate cmd). Running active 'cmd fingerprint sync' + Prompt state-machine verification instead.", serial, run_log_file)

                    for i in range(1, target_val + 1):
                        if self.device_stop_event.get(serial, False): break
                        self.ui_update_progress(serial, test_type, i, target_val, unit)

                        ok, info = self._check_fingerprint_hal_health(serial, run_log_file, do_sync=True)
                        if not ok:
                            raise Exception(f"Cycle {i} Error: {info}")
                        self.ui_log(f"✅ Cycle {i}/{target_val}: Fingerprint Service & HAL IPC ALIVE.", serial, run_log_file)

                        # Mode 1: HAL Sync + Sleep/Wake Stress
                        if fp_mode.startswith("1."):
                            self.ui_log(f"--- Cycle {i}/{target_val} : Sleep ({sleep_sec}s) & Wake ({wake_sec}s) ---", serial, run_log_file)
                            self.run_adb(["shell", "input", "keyevent", "223"], serial=serial)
                            for _ in range(sleep_sec):
                                if self.device_stop_event.get(serial, False): break
                                time.sleep(1)
                            if self.device_stop_event.get(serial, False): break
                            self.run_adb(["shell", "input", "keyevent", "224"], serial=serial)
                            time.sleep(1)
                            self.run_adb(["shell", "input", "keyevent", "82"], serial=serial)
                            for _ in range(wake_sec):
                                if self.device_stop_event.get(serial, False): break
                                time.sleep(1)

                        # Mode 2 & Mode 3: Standard BiometricPrompt + State Machine / Virtual HAL Auto-Sim
                        else:
                            self.run_adb(["shell", "input", "keyevent", "224"], serial=serial)
                            time.sleep(0.5)
                            self.run_adb(["shell", "input", "keyevent", "82"], serial=serial)
                            time.sleep(1)

                            if has_helper:
                                self.ui_log(f"🔐 Launching Standard BiometricPrompt via {fp_comp}...", serial, run_log_file)
                                start_out = self.run_adb(
                                    ["shell", "am", "start", "-W", "-n", fp_comp, "--ez", "auto_finish", "true"],
                                    serial=serial,
                                    timeout=15
                                )
                                if "Error" in start_out:
                                    raise Exception(f"Cycle {i} Error: Failed to launch {fp_comp}: {start_out}")
                            else:
                                self.ui_log("⚠️ Helper APK not found. Fallback to system ACTION_BIOMETRIC_ENROLL...", serial, run_log_file)
                                self.run_adb(["shell", "am", "start", "-a", "android.settings.BIOMETRIC_ENROLL"], serial=serial)

                            time.sleep(2)

                            active, detail = self._is_biometric_client_active(serial)
                            if active:
                                self.ui_log(f"   ... [HAL Active] {detail}", serial, run_log_file)
                            else:
                                self.ui_log("   ... [Info] No active AuthenticationClient detected in dumpsys (check if fingerprint is enrolled).", serial, run_log_file)

                            sim_triggered = False
                            if fp_mode.startswith("3."):
                                expect_hit = (i % 2 == 1)
                                sim_triggered, _ = self._trigger_virtual_fp_auth(serial, run_log_file, expect_hit=expect_hit)
                                if sim_triggered:
                                    time.sleep(2)
                                    if not expect_hit:
                                        self.run_adb(["shell", "input", "keyevent", "4"], serial=serial)

                            if not sim_triggered:
                                wait_t = 4 if fp_auto_cancel else max(5, wake_sec)
                                self.ui_log(f"⏳ Waiting {wait_t}s for fingerprint interaction / prompt hold...", serial, run_log_file)
                                for _ in range(wait_t):
                                    if self.device_stop_event.get(serial, False): break
                                    time.sleep(1)
                                if fp_auto_cancel and not self.device_stop_event.get(serial, False):
                                    self.ui_log("   ... Sending Cancel (KEYCODE_BACK) to verify HAL cancel/teardown path.", serial, run_log_file)
                                    self.run_adb(["shell", "input", "keyevent", "4"], serial=serial)
                                    time.sleep(1)

                            if has_helper:
                                bio_log = self.run_adb(["shell", "logcat", "-d", "-s", "TPM_BIOMETRIC_TEST:V", "-t", "20"], serial=serial)
                                if "TPM_BIO:PROMPT_LAUNCHING" in bio_log:
                                    current_bio_log = bio_log.rsplit("TPM_BIO:PROMPT_LAUNCHING", 1)[-1]
                                else:
                                    current_bio_log = bio_log

                                if "TPM_BIO:UNAVAILABLE:" in current_bio_log:
                                    raise Exception(f"Cycle {i} Error: BiometricPrompt unavailable (no fingerprint enrolled or HW unavailable). Log: {current_bio_log.strip()}")
                                elif "TPM_BIO:SUCCESS" in current_bio_log:
                                    self.ui_log("✅ [Result] BiometricPrompt Authentication SUCCEEDED.", serial, run_log_file)
                                elif "TPM_BIO:FAILED" in current_bio_log:
                                    self.ui_log("⚠️ [Result] BiometricPrompt Authentication REJECTED (Mismatch).", serial, run_log_file)
                                elif "TPM_BIO:ERROR:" in current_bio_log:
                                    err_lines = [ln for ln in current_bio_log.splitlines() if "TPM_BIO:ERROR:" in ln]
                                    self.ui_log(f"ℹ️ [Result] BiometricPrompt closed/error: {err_lines[-1] if err_lines else current_bio_log.strip()}", serial, run_log_file)

                            self.run_adb(["shell", "input", "keyevent", "3"], serial=serial)
                            time.sleep(1)
                            still_stuck, stuck_info = self._is_biometric_client_active(serial)
                            if still_stuck:
                                self.ui_log(f"⚠️ [Warning] Fingerprint client still active after prompt teardown: {stuck_info}", serial, run_log_file)

                            if sleep_sec > 0 and not self.device_stop_event.get(serial, False):
                                self.run_adb(["shell", "input", "keyevent", "223"], serial=serial)
                                for _ in range(sleep_sec):
                                    if self.device_stop_event.get(serial, False): break
                                    time.sleep(1)
                                self.run_adb(["shell", "input", "keyevent", "224"], serial=serial)
                                time.sleep(1)

                        completed = i
            elif test_type == "Microphone Audio HAL Stress":
                for i in range(1, target_val + 1):
                    if self.device_stop_event.get(serial, False): break
                    self.ui_update_progress(serial, test_type, i, target_val, unit)
                    self.ui_log(f"--- Cycle {i}/{target_val} : Opening Audio HAL & Recording (3s) ---", serial, run_log_file)
                    cmd_mic = ["adb", "-s", serial, "shell", "tinycap /data/local/tmp/mic_stress.wav"]
                    mic_proc = subprocess.Popen(cmd_mic, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, **get_cflags())
                    for _ in range(3):
                        if self.device_stop_event.get(serial, False): break
                        time.sleep(1)
                    try: mic_proc.terminate()
                    except: pass
                    self.run_adb(["shell", "killall", "tinycap"], serial=serial, capture=False)
                    time.sleep(1)
                    self.ui_log(f"--- Cycle {i}/{target_val} : Deleting Audio File ---", serial, run_log_file)
                    self.run_adb(["shell", "rm", "-f", "/data/local/tmp/mic_stress.wav"], serial=serial)
                    time.sleep(2)
                    completed = i

            elif test_type == "Mic/Camera Privacy Toggle":
                for i in range(1, target_val + 1):
                    if self.device_stop_event.get(serial, False): break
                    self.ui_update_progress(serial, test_type, i, target_val, unit)
                    self.ui_log(f"--- Cycle {i}/{target_val} : Enable Privacy Mute (Sensors OFF) ---", serial, run_log_file)
                    self.run_adb(["shell", "cmd", "sensor_privacy", "enable", "microphone"], serial=serial)
                    self.run_adb(["shell", "cmd", "sensor_privacy", "enable", "camera"], serial=serial)
                    time.sleep(3)
                    self.ui_log(f"--- Cycle {i}/{target_val} : Disable Privacy Mute (Sensors ON) ---", serial, run_log_file)
                    self.run_adb(["shell", "cmd", "sensor_privacy", "disable", "microphone"], serial=serial)
                    self.run_adb(["shell", "cmd", "sensor_privacy", "disable", "camera"], serial=serial)
                    time.sleep(3)
                    completed = i

            elif test_type == "Standalone: WiFi ON/OFF":
                for i in range(1, target_val + 1):
                    if self.device_stop_event.get(serial, False): break
                    self.ui_update_progress(serial, test_type, i, target_val, unit)
                    self.ui_log(f"--- Cycle {i}/{target_val} : Disable WiFi ---", serial, run_log_file)
                    self.run_adb(["shell", "svc", "wifi", "disable"], serial=serial)
                    time.sleep(3)
                    self.ui_log(f"--- Cycle {i}/{target_val} : Enable WiFi ---", serial, run_log_file)
                    self.run_adb(["shell", "svc", "wifi", "enable"], serial=serial)
                    time.sleep(5)
                    completed = i

            elif test_type == "Standalone: Bluetooth ON/OFF":
                for i in range(1, target_val + 1):
                    if self.device_stop_event.get(serial, False): break
                    self.ui_update_progress(serial, test_type, i, target_val, unit)
                    self.ui_log(f"--- Cycle {i}/{target_val} : Disable Bluetooth ---", serial, run_log_file)
                    self.run_adb(["shell", "svc", "bluetooth", "disable"], serial=serial)
                    time.sleep(3)
                    self.ui_log(f"--- Cycle {i}/{target_val} : Enable Bluetooth ---", serial, run_log_file)
                    self.run_adb(["shell", "svc", "bluetooth", "enable"], serial=serial)
                    time.sleep(5)
                    completed = i

            elif test_type == "Standalone: Mobile Data Toggle":
                for i in range(1, target_val + 1):
                    if self.device_stop_event.get(serial, False): break
                    self.ui_update_progress(serial, test_type, i, target_val, unit)
                    self.ui_log(f"--- Cycle {i}/{target_val} : Disable Mobile Data ---", serial, run_log_file)
                    self.run_adb(["shell", "svc", "data", "disable"], serial=serial)
                    time.sleep(3)
                    self.ui_log(f"--- Cycle {i}/{target_val} : Enable Mobile Data ---", serial, run_log_file)
                    self.run_adb(["shell", "svc", "data", "enable"], serial=serial)
                    time.sleep(5)
                    completed = i
                    
            elif test_type == "Standalone: Airplane Mode Toggle":
                for i in range(1, target_val + 1):
                    if self.device_stop_event.get(serial, False): break
                    self.ui_update_progress(serial, test_type, i, target_val, unit)
                    self.ui_log(f"--- Cycle {i}/{target_val} : Airplane Mode ON ---", serial, run_log_file)
                    self.run_adb(["shell", "settings", "put", "global", "airplane_mode_on", "1"], serial=serial)
                    self.run_adb(["shell", "am", "broadcast", "-a", "android.intent.action.AIRPLANE_MODE", "--ez", "state", "true"], serial=serial)
                    time.sleep(4)
                    self.ui_log(f"--- Cycle {i}/{target_val} : Airplane Mode OFF ---", serial, run_log_file)
                    self.run_adb(["shell", "settings", "put", "global", "airplane_mode_on", "0"], serial=serial)
                    self.run_adb(["shell", "am", "broadcast", "-a", "android.intent.action.AIRPLANE_MODE", "--ez", "state", "false"], serial=serial)
                    time.sleep(4)
                    completed = i

            elif test_type in ["Reboot & Shutdown Stress", "[APM] System Restart & Shutdown Stress"]:
                for i in range(1, target_val + 1):
                    if self.device_stop_event.get(serial, False): break
                    self.ui_update_progress(serial, test_type, i, target_val, unit)
                    self.ui_log(f"--- Cycle {i}/{target_val} : Issuing Reboot Command ---", serial, run_log_file)
                    self.expected_disconnect[serial] = True
                    self.run_adb(["reboot"], serial=serial)
                    self.ui_log("⏳ Waiting for device to disconnect...", serial, run_log_file)
                    offline_wait_start = time.time()
                    is_offline = False
                    while time.time() - offline_wait_start < 120:
                        if self.device_stop_event.get(serial, False): break
                        ping = self.run_adb(["shell", "echo", "ping"], serial=serial, timeout=3)
                        if "ping" not in ping:
                            is_offline = True
                            break
                        time.sleep(2)
                    if not is_offline and not self.device_stop_event.get(serial, False): 
                        self.expected_disconnect[serial] = False
                        raise Exception(f"Cycle {i} Error: Device refused to reboot (Hang up detected).")

                    timeout_mins = int(kw.get("reboot_timeout_mins", 15))
                    timeout_seconds = timeout_mins * 60
                    self.ui_log(f"🔌 Device offline. Waiting for boot & reconnect (Timeout {timeout_mins} mins)...", serial, run_log_file)
                    time.sleep(15)
                    
                    wait_start = time.time()
                    device_online = False
                    while time.time() - wait_start < timeout_seconds:
                        if self.device_stop_event.get(serial, False): break
                        if ":" in serial:
                            try:
                                subprocess.run(["adb", "disconnect", serial], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **get_cflags())
                                subprocess.run(["adb", "connect", serial], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=5, **get_cflags())
                            except: pass 
                        sys_boot = self.run_adb(["shell", "getprop", "sys.boot_completed"], serial=serial)
                        anim_state = self.run_adb(["shell", "getprop", "init.svc.bootanim"], serial=serial)
                        if "1" in sys_boot and "stopped" in anim_state:
                            win_check = self.run_adb(["shell", "dumpsys", "window", "displays"], serial=serial)
                            if "DisplayContents" in win_check or "Display" in win_check:
                                device_online = True
                                break
                        time.sleep(5)
                        
                    if self.device_stop_event.get(serial, False): break
                    if not device_online:
                        self.expected_disconnect[serial] = False
                        check_conn = self.run_adb(["shell", "echo", "ping"], serial=serial)
                        if "ping" in check_conn: raise Exception(f"Cycle {i} Error: Device is stuck in BOOTLOOP or Boot Anim! (ADB connected but UI failed)")
                        else: raise Exception(f"Cycle {i} Error: Device failed to connect within {timeout_mins} mins. (Shutdown or Hang up)")
                        
                    self.ui_log(f"✅ Device boot completed and UI ready. Holding for {reboot_up} sec...", serial, run_log_file)
                    for remain in range(reboot_up, 0, -1):
                        if self.device_stop_event.get(serial, False): break
                        if remain % 5 == 0 or remain <= 5: self.ui_log(f"   ... Waiting {remain} sec", serial, run_log_file)
                        
                        if ":" in serial and remain % 10 == 0:
                            try: subprocess.run(["adb", "connect", serial], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=3, **get_cflags())
                            except: pass
                            
                        time.sleep(1)
                    
                    self.expected_disconnect[serial] = False
                        
                    if self.device_stop_event.get(serial, False): break
                    if do_shutdown:
                        self.ui_log(f"--- Cycle {i}/{target_val} : Issuing Shutdown Command (reboot -p) ---", serial, run_log_file)
                        self.expected_disconnect[serial] = True
                        self.run_adb(["shell", "reboot", "-p"], serial=serial)
                        self.ui_log(f"⏳ Device shutting down. Holding for {reboot_down} sec before next reboot...", serial, run_log_file)
                        for remain in range(reboot_down, 0, -1):
                            if self.device_stop_event.get(serial, False): break
                            if remain % 5 == 0 or remain <= 5: self.ui_log(f"   ... {remain} sec remaining until next cycle", serial, run_log_file)
                            time.sleep(1)
                        self.expected_disconnect[serial] = False
                    else:
                        self.ui_log(f"⏳ Skipping Shutdown phase. Waiting {reboot_down} sec interval before next Reboot...", serial, run_log_file)
                        for remain in range(reboot_down, 0, -1):
                            if self.device_stop_event.get(serial, False): break
                            if remain % 5 == 0 or remain <= 5: self.ui_log(f"   ... {remain} sec remaining until next Reboot", serial, run_log_file)
                            time.sleep(1)
                    completed = i

            elif test_type == "Storage Fake OOM Fill (%)":
                for i in range(1, target_val + 1):
                    if self.device_stop_event.get(serial, False): break
                    self.ui_update_progress(serial, test_type, i, target_val, unit)
                    self.ui_log(f"--- Cycle {i}/{target_val} : Storage OOM Fill (Target: {oom_pct}%) ---", serial, run_log_file)
                    self.run_adb(["shell", "rm", "-f", "/data/local/tmp/oom_fill*"], serial=serial)
                    total_mb, free_mb = self._get_storage_info(serial)
                    if total_mb <= 0: raise Exception(f"Cycle {i} Error: Cannot retrieve storage info.")
                    current_used_mb = total_mb - free_mb
                    target_used_mb = total_mb * (oom_pct / 100.0)
                    mb_to_fill = int(target_used_mb - current_used_mb)
                    
                    if mb_to_fill <= 0:
                        self.ui_log(f"⚠️ Storage already at {current_used_mb/total_mb*100:.1f}%. Skipping filling step.", serial, run_log_file)
                    else:
                        self.ui_log(f"⏳ Dynamic Calc: Total {total_mb:.1f}MB, Free {free_mb:.1f}MB. Filling {mb_to_fill}MB to reach {oom_pct}%...", serial, run_log_file)
                        start_time = time.time()
                        chunk_size = 200
                        chunks = mb_to_fill // chunk_size
                        remainder = mb_to_fill % chunk_size
                        self.ui_log(f"⏳ Generating payload in {chunk_size}MB chunks to prevent system RAM overflow...", serial, run_log_file)

                        for c in range(int(chunks)):
                            if self.device_stop_event.get(serial, False): break
                            cmd_dd = ["adb", "-s", serial, "shell", f"dd if=/dev/zero bs=1048576 count={chunk_size} >> /data/local/tmp/oom_fill.tmp"]
                            subprocess.run(cmd_dd, capture_output=True, **get_cflags())
                            self.ui_log(f"   ... Filling progress: {(c+1)*chunk_size} MB / {mb_to_fill} MB ({(c+1)*chunk_size/mb_to_fill*100:.1f}%)", serial, run_log_file)
                            time.sleep(0.01)

                        if remainder > 0 and not self.device_stop_event.get(serial, False):
                            cmd_dd = ["adb", "-s", serial, "shell", f"dd if=/dev/zero bs=1048576 count={int(remainder)} >> /data/local/tmp/oom_fill.tmp"]
                            subprocess.run(cmd_dd, capture_output=True, **get_cflags())
                            self.ui_log(f"   ... Filling progress: {mb_to_fill} MB / {mb_to_fill} MB (100.0%)", serial, run_log_file)
                        
                        if self.device_stop_event.get(serial, False): break
                        self.ui_log(f"✅ Filled approx. {mb_to_fill} MB in {time.time() - start_time:.1f}s", serial, run_log_file)
                    
                    hold_seconds = int(oom_mins * 60)
                    self.ui_log(f"⏳ Holding OOM state for {oom_mins} minutes...", serial, run_log_file)
                    
                    oom_monkey_proc = None
                    if kw["pkgs_str"].strip():
                        self.ui_log(f"🚀 Launching Monkey on '{kw['pkgs_str']}' under extreme storage pressure!", serial, run_log_file)
                        cmd = ["adb", "-s", serial, "shell", "monkey"]
                        for p in [x.strip() for x in kw["pkgs_str"].split(",") if x.strip()]: cmd.extend(["-p", p])
                        cmd.extend(["--throttle", str(kw["throttle_val"])])
                        if kw.get("ignore_crash_val", True): cmd.extend(["--ignore-crashes", "--ignore-security-exceptions"])
                        if kw.get("ignore_anr_val", True): cmd.extend(["--ignore-timeouts"])
                        cmd.extend(["-v", "-v", "-v", "999999999"])
                        if kw.get("system_apps_list"):
                            try:
                                with open(os.path.join(LOG_DIR, f"blacklist_{safe_serial}.txt"), "w", encoding="utf-8") as f: f.write("\n".join(kw["system_apps_list"]))
                                self.run_adb(["push", os.path.join(LOG_DIR, f"blacklist_{safe_serial}.txt"), "/data/local/tmp/sys_blacklist.txt"], serial=serial)
                                cmd.extend(["--pkg-blacklist-file", "/data/local/tmp/sys_blacklist.txt"])
                            except: pass
                        oom_monkey_proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding='utf-8', errors='replace', **get_cflags())
                        self.monkey_procs[serial] = oom_monkey_proc
                        
                        def log_oom_monkey_output(p, s, log_f):
                            try:
                                for line in p.stdout:
                                    if self.device_stop_event.get(s, False): break
                                    line_str = line.strip()
                                    if "CRASH" in line_str or "ANR" in line_str or "Exception" in line_str: self.ui_log("🔥 [OOM-Monkey-CRASH] " + line_str, s, log_f)
                            except: pass
                        threading.Thread(target=log_oom_monkey_output, args=(oom_monkey_proc, serial, run_log_file), daemon=True).start()

                    for _ in range(hold_seconds):
                        if self.device_stop_event.get(serial, False): break
                        time.sleep(1)
                        
                    if oom_monkey_proc:
                        try: oom_monkey_proc.terminate()
                        except: pass
                        self.run_adb(["shell", "killall", "com.android.commands.monkey"], serial=serial, capture=False)
                        self.ui_log(f"⏹️ [OOM-App-Test] Monkey test finished.", serial, run_log_file)
                    
                    if self.device_stop_event.get(serial, False): break
                    self.ui_log(f"🧹 Cycle {i} finished. Cleaning up OOM payload...", serial, run_log_file)
                    self.run_adb(["shell", "rm", "-f", "/data/local/tmp/oom_fill*"], serial=serial)
                    completed = i

            elif "Monkey" in test_type:
                cmd = ["adb", "-s", serial, "shell", "monkey"]
                if "Specific App" in test_type:
                    for p in [x.strip() for x in kw["pkgs_str"].split(",") if x.strip()]: cmd.extend(["-p", p])
                cmd.extend(["--throttle", str(kw["throttle_val"])])
                if kw.get("ignore_crash_val", True): cmd.extend(["--ignore-crashes", "--ignore-security-exceptions"])
                if kw.get("ignore_anr_val", True): cmd.extend(["--ignore-timeouts"])
                cmd.extend(["-v", "-v", "-v", "999999999"])
                if kw.get("system_apps_list"):
                    try:
                        with open(os.path.join(LOG_DIR, f"blacklist_{safe_serial}.txt"), "w", encoding="utf-8") as f: f.write("\n".join(kw["system_apps_list"]))
                        self.run_adb(["push", os.path.join(LOG_DIR, f"blacklist_{safe_serial}.txt"), "/data/local/tmp/sys_blacklist.txt"], serial=serial)
                        cmd.extend(["--pkg-blacklist-file", "/data/local/tmp/sys_blacklist.txt"])
                        self.ui_log(f"🛡️ Applied {len(kw['system_apps_list'])} system apps to Monkey blacklist.", serial, run_log_file)
                    except Exception as e: pass

                self.ui_log(f"🚀 [Monkey CMD] monkey {' '.join(cmd[4:])}", serial, run_log_file)
                self.ui_log(f"🚀 Launching Monkey for {target_val} minutes...", serial, run_log_file)
                m_proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding='utf-8', errors='replace', **get_cflags())
                self.monkey_procs[serial] = m_proc
                
                def log_monkey_output(p, s, log_f):
                    try:
                        for line in p.stdout:
                            if self.device_stop_event.get(s, False): break
                            self.ui_log("Monkey: " + line.strip(), s, log_f)
                    except: pass
                threading.Thread(target=log_monkey_output, args=(m_proc, serial, run_log_file), daemon=True).start()
                
                start_time = time.time()
                target_sec = target_val * 60
                while m_proc.poll() is None:
                    elapsed_mins = int((time.time() - start_time) / 60)
                    self.ui_update_progress(serial, test_type, min(elapsed_mins, target_val), target_val, "Mins")
                    if self.device_stop_event.get(serial, False) or time.time() - start_time >= target_sec: break
                    time.sleep(1)
                
                try: m_proc.terminate()
                except: pass
                self.run_adb(["shell", "killall", "com.android.commands.monkey"], serial=serial, capture=False)
                
                elapsed = time.time() - start_time
                completed = min(target_val, int(elapsed / 60))
                
                if self.device_stop_event.get(serial, False):
                    pass 
                elif elapsed < target_sec - 15: 
                    raise Exception(f"Monkey test terminated prematurely! Only ran {completed}/{target_val} mins. Check log for crashes.")
                else:
                    completed = target_val

            elif test_type == "CPU Thermal Throttling (Mins)":
                self.ui_log(f"🔥 Spawning heavy processes...", serial, run_log_file)
                for _ in range(4):
                    cmd_cpu = ["adb", "-s", serial, "shell", "cat /dev/urandom | md5sum"]
                    p = subprocess.Popen(cmd_cpu, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **get_cflags())
                    self.cpu_procs[serial].append(p)
                
                for m in range(target_val):
                    self.ui_update_progress(serial, test_type, m+1, target_val, "Mins")
                    for s in range(60): 
                        if self.device_stop_event.get(serial, False): break
                        time.sleep(1)
                    if self.device_stop_event.get(serial, False): break
                    
                    temp_raw = self.run_adb(["shell", "cat /sys/class/thermal/thermal_zone*/temp 2>/dev/null"], serial=serial)
                    temps = []
                    for line in temp_raw.splitlines():
                        line = line.strip()
                        if line.isdigit() or (line.startswith('-') and line[1:].isdigit()):
                            try:
                                t = float(line)
                                if t > 1000: t /= 1000.0
                                if 10 < t < 150: temps.append(t)
                            except: pass
                            
                    if temps:
                        self.ui_log(f"--- {m+1}/{target_val} Mins. CPU/SoC Max Temp: {max(temps):.1f}°C ---", serial, run_log_file)
                    else:
                        dumpsys_out = self.run_adb(["shell", "dumpsys thermalservice | grep -i 'mValue=' | head -n 1"], serial=serial)
                        if "mValue=" in dumpsys_out:
                            self.ui_log(f"--- {m+1}/{target_val} Mins. ThermalService Temp: {dumpsys_out.split('mValue=')[1].split()[0]}°C ---", serial, run_log_file)
                        else:
                            self.ui_log(f"--- {m+1}/{target_val} Mins. CPU Temp: [Permission Denied or 0] ---", serial, run_log_file)
                    completed = m + 1
                    
            elif test_type == "App Cold-Start & Kill":
                pkgs = [x.strip() for x in kw["pkgs_str"].split(",") if x.strip()]
                if not pkgs: raise Exception("Target Package is required!")
                pkg = pkgs[0] 
                for i in range(1, target_val + 1):
                    if self.device_stop_event.get(serial, False): break
                    self.ui_update_progress(serial, test_type, i, target_val, unit)
                    self.ui_log(f"--- Cycle {i}/{target_val} : Force-Stopping App [{pkg}] ---", serial, run_log_file)
                    self.run_adb(["shell", "am", "force-stop", pkg], serial=serial)
                    time.sleep(2)
                    self.ui_log(f"--- Cycle {i}/{target_val} : Cold-Starting App [{pkg}] ---", serial, run_log_file)
                    self.run_adb(["shell", "monkey", "-p", pkg, "-c", "android.intent.category.LAUNCHER", "1"], serial=serial)
                    time.sleep(5) 
                    completed = i

            elif test_type == "App Clear Data & Restart":
                pkgs = [x.strip() for x in kw["pkgs_str"].split(",") if x.strip()]
                if not pkgs: raise Exception("Target Package is required!")
                pkg = pkgs[0] 
                for i in range(1, target_val + 1):
                    if self.device_stop_event.get(serial, False): break
                    self.ui_update_progress(serial, test_type, i, target_val, unit)
                    self.ui_log(f"--- Cycle {i}/{target_val} : Wiping Data for [{pkg}] ---", serial, run_log_file)
                    self.run_adb(["shell", "pm", "clear", pkg], serial=serial)
                    time.sleep(2)
                    self.ui_log(f"--- Cycle {i}/{target_val} : Starting App [{pkg}] ---", serial, run_log_file)
                    self.run_adb(["shell", "monkey", "-p", pkg, "-c", "android.intent.category.LAUNCHER", "1"], serial=serial)
                    time.sleep(5) 
                    completed = i

            elif test_type == "Battery Spoofing & Power State":
                for i in range(1, target_val + 1):
                    if self.device_stop_event.get(serial, False): break
                    self.ui_update_progress(serial, test_type, i, target_val, unit)
                    self.ui_log(f"--- Cycle {i}/{target_val} : Spoofing 5% Battery ---", serial, run_log_file)
                    self.run_adb(["shell", "dumpsys", "battery", "unplug"], serial=serial)
                    self.run_adb(["shell", "dumpsys", "battery", "set", "level", "5"], serial=serial)
                    time.sleep(5)
                    self.ui_log(f"--- Cycle {i}/{target_val} : Resetting Battery State ---", serial, run_log_file)
                    self.run_adb(["shell", "dumpsys", "battery", "reset"], serial=serial)
                    time.sleep(5)
                    completed = i

            elif test_type == "Gallery UI Tap":
                self.run_adb(["shell", "input", "keyevent", "224"], serial=serial) 
                for i in range(1, target_val + 1):
                    if self.device_stop_event.get(serial, False): break
                    self.ui_update_progress(serial, test_type, i, target_val, unit)
                    self.ui_log(f"--- Cycle {i}/{target_val} : Launching Gallery ---", serial, run_log_file)
                    self.run_adb(["shell", "monkey", "-p", "com.google.android.apps.photos", "-c", "android.intent.category.LAUNCHER", "1"], serial=serial)
                    time.sleep(4)
                    for action in [("tap", "300 800", 2), ("tap", "500 500", 2), ("tap", "300 2000", 3), ("tap", "500 2000", 2)]:
                        if self.device_stop_event.get(serial, False): break
                        self.run_adb(["shell", "input", action[0]] + action[1].split(), serial=serial)
                        time.sleep(action[2])
                    self.run_adb(["shell", "input", "keyevent", "4"], serial=serial)
                    time.sleep(2)
                    completed = i

            elif test_type == "Storage I/O Stress (1GB dd)":
                paths = [p.strip() for p in kw.get("storage_paths", "/data/local/tmp").split(",") if p.strip()]
                if not paths: paths = ["/data/local/tmp"]
                for i in range(1, target_val + 1):
                    if self.device_stop_event.get(serial, False): break
                    self.ui_update_progress(serial, test_type, i, target_val, unit)
                    self.ui_log(f"--- Cycle {i}/{target_val} : Writing 1GB File to {len(paths)} Storage(s) ---", serial, run_log_file)
                    procs = []
                    for p in paths:
                        file_path = f"{p}/test_1gb_{i}.tmp"
                        self.ui_log(f"⏳ Start writing to: {file_path}", serial, run_log_file)
                        cmd_dd = ["adb", "-s", serial, "shell", f"dd if=/dev/zero of={file_path} bs=1048576 count=1000"]
                        p_dd = subprocess.Popen(cmd_dd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, **get_cflags())
                        procs.append((p_dd, file_path, p))
                        if not kw.get("concurrent_io", False):
                            while p_dd.poll() is None:
                                if self.device_stop_event.get(serial, False): break
                                time.sleep(1)
                            if self.device_stop_event.get(serial, False): break
                            out = p_dd.stdout.read().strip() if p_dd.stdout else ""
                            self.ui_log(f"✅ DD Output [{p}]: {out}", serial, run_log_file)
                            self.run_adb(["shell", "rm", "-f", file_path], serial=serial)
                    if kw.get("concurrent_io", False):
                        self.ui_log(f"⏳ Waiting for all concurrent writes to finish...", serial, run_log_file)
                        while any(p_dd.poll() is None for p_dd, _, _ in procs):
                            if self.device_stop_event.get(serial, False): break
                            time.sleep(1)
                        if self.device_stop_event.get(serial, False): break
                        for p_dd, file_path, p in procs:
                            out = p_dd.stdout.read().strip() if p_dd.stdout else ""
                            self.ui_log(f"✅ DD Output [{p}]: {out}", serial, run_log_file)
                            self.run_adb(["shell", "rm", "-f", file_path], serial=serial)
                    completed = i

            elif test_type in ["Background Download Stress (curl/wget)"]:
                if not dl_url: raise Exception("Download URL cannot be empty!")
                total_bytes = self.get_remote_file_size_pc(dl_url)
                for i in range(1, target_val + 1):
                    if self.device_stop_event.get(serial, False): break
                    self.ui_update_progress(serial, test_type, i, target_val, unit)
                    self.ui_log(f"--- Cycle {i}/{target_val} : Background Downloading File ---", serial, run_log_file)
                    self.run_adb(["shell", "rm", "-f", "/data/local/tmp/dl_stress.tmp"], serial=serial)
                    start_time = time.time()
                    cmd_dl = ["adb", "-s", serial, "shell", f"curl -s -k -L -o /data/local/tmp/dl_stress.tmp {dl_url} || wget -q --no-check-certificate -O /data/local/tmp/dl_stress.tmp {dl_url}"]
                    dl_proc = subprocess.Popen(cmd_dl, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **get_cflags())
                    self.dl_procs[serial] = dl_proc
                    is_timeout = False
                    last_check_time = time.time()
                    while dl_proc.poll() is None:
                        if self.device_stop_event.get(serial, False):
                            try: dl_proc.terminate()
                            except: pass
                            self.run_adb(["shell", "killall", "curl"], serial=serial, capture=False)
                            self.run_adb(["shell", "killall", "wget"], serial=serial, capture=False)
                            break
                        current_time = time.time()
                        if current_time - start_time > dl_timeout:
                            is_timeout = True
                            try: dl_proc.terminate()
                            except: pass
                            self.run_adb(["shell", "killall", "curl"], serial=serial, capture=False)
                            self.run_adb(["shell", "killall", "wget"], serial=serial, capture=False)
                            break
                        if current_time - last_check_time >= 3.0:
                            cur_size = self._get_file_size(serial, "/data/local/tmp/dl_stress.tmp")
                            if total_bytes > 0:
                                pct = min(100.0, (cur_size / total_bytes) * 100)
                                self.ui_log(f"   ... Downloading: {cur_size/(1024*1024):.1f} MB / {total_bytes/(1024*1024):.1f} MB ({pct:.1f}%)", serial, run_log_file)
                            else:
                                self.ui_log(f"   ... Downloading: {cur_size/(1024*1024):.1f} MB", serial, run_log_file)
                            last_check_time = current_time
                        time.sleep(1)
                    if self.device_stop_event.get(serial, False): break
                    if is_timeout: raise Exception(f"Cycle {i} Error: Download timed out after {dl_timeout}s.")
                    size_bytes = self._get_file_size(serial, "/data/local/tmp/dl_stress.tmp")
                    if size_bytes == 0: raise Exception(f"Cycle {i} Error: Download failed or file is 0 bytes.")
                    self.ui_log(f"✅ Downloaded {size_bytes / (1024 * 1024):.2f} MB in {time.time() - start_time:.1f}s", serial, run_log_file)
                    if dl_delete_after:
                        self.ui_log(f"🧹 Cycle {i} finished. Cleaning up downloaded files...", serial, run_log_file)
                        self.run_adb(["shell", "rm", "-f", "/data/local/tmp/dl_stress.tmp"], serial=serial)
                    completed = i

            elif test_type == "Local File Copy Stress":
                src = kw.get("copy_src", "")
                dest = kw.get("copy_dest", "")
                if not src or not dest: raise Exception("Source or Destination path cannot be empty!")
                self.run_adb(["shell", f"mkdir -p {dest}"], serial=serial)

                def _get_dir_kb(path_str):
                    du_out = self.run_adb(["shell", f"du -sk {path_str} 2>/dev/null"], serial=serial).strip()
                    for ln in du_out.splitlines():
                        parts = ln.split()
                        if parts and parts[0].isdigit():
                            return int(parts[0])
                    return 0

                # Pre-check source exists & has real data; auto-create 10MB payload if empty/missing
                src_files_chk = self.run_adb(["shell", f"ls -A {src} 2>/dev/null"], serial=serial).strip()
                src_kb = _get_dir_kb(src)
                if not src_files_chk or src_kb <= 4:
                    self.ui_log(f"⚠️ Source '{src}' missing or empty. Auto-generating 10MB test payload...", serial, run_log_file)
                    self.run_adb(["shell", f"mkdir -p {src}"], serial=serial)
                    dd_out = self.run_adb(["shell", f"dd if=/dev/zero of={src}/copy_test_10mb.bin bs=1048576 count=10"], serial=serial, timeout=30)
                    src_kb = _get_dir_kb(src)
                    if src_kb <= 0:
                        raise Exception(f"Failed to prepare source test file in '{src}'. Output: {dd_out}")
                    self.ui_log(f"✅ Auto-generated test payload in '{src}' ({src_kb} KB).", serial, run_log_file)

                for i in range(1, target_val + 1):
                    if self.device_stop_event.get(serial, False): break
                    self.ui_update_progress(serial, test_type, i, target_val, unit)
                    self.ui_log(f"--- Cycle {i}/{target_val} : Copying from {src} ({src_kb} KB) to {dest} ---", serial, run_log_file)
                    self.run_adb(["shell", f"rm -rf {dest}/*"], serial=serial)
                    start_time = time.time()
                    copy_res = self.run_adb(["shell", f"cp -r {src}/. {dest}/ 2>&1 || cp -r {src} {dest}/ 2>&1"], serial=serial, timeout=60)
                    dest_files_chk = self.run_adb(["shell", f"ls -A {dest} 2>/dev/null"], serial=serial).strip()
                    dest_kb = _get_dir_kb(dest)
                    if not dest_files_chk or dest_kb <= 4:
                        raise Exception(f"Cycle {i} Error: Copy verification failed! Dest '{dest}' is empty ({dest_kb} KB). Output: {copy_res}")
                    self.ui_log(f"✅ Copy verified ({dest_kb} KB) in {time.time() - start_time:.1f}s.", serial, run_log_file)
                    time.sleep(1)
                    self.ui_log(f"🧹 Deleting destination files to prepare for next cycle...", serial, run_log_file)
                    self.run_adb(["shell", f"rm -rf {dest}/*"], serial=serial)
                    time.sleep(1)
                    completed = i

            elif test_type == "Batch APK Installation Stress":
                apk_folder = kw.get("apk_folder", "")
                if not os.path.exists(apk_folder): raise Exception(f"APK folder not found: {apk_folder}")
                apks = [f for f in os.listdir(apk_folder) if f.lower().endswith(".apk")]
                if not apks: raise Exception(f"No APK files found in {apk_folder}")
                
                self.ui_log(f"📦 Found {len(apks)} APKs. Starting Batch Installation Stress...", serial, run_log_file)
                
                # 關閉 Google Play Protect 避免安裝受到背景驗證干擾導致 Timeout
                self.ui_log("🛡️ Disabling Google Play Protect to prevent installation interference...", serial, run_log_file)
                self.run_adb(["shell", "settings", "put", "global", "package_verifier_enable", "0"], serial=serial)
                self.run_adb(["shell", "settings", "put", "global", "verifier_verify_adb_installs", "0"], serial=serial)
                
                for i in range(1, target_val + 1):
                    if self.device_stop_event.get(serial, False): break
                    self.ui_update_progress(serial, test_type, i, target_val, unit)
                    self.ui_log(f"--- Cycle {i}/{target_val} : Batch APK Install ---", serial, run_log_file)
                    for idx, apk_file in enumerate(apks):
                        if self.device_stop_event.get(serial, False): break
                        local_path = os.path.join(apk_folder, apk_file)
                        self.ui_log(f"   [{idx+1}/{len(apks)}] Installing {apk_file}...", serial, run_log_file)
                        
                        # 延長 Timeout 至 240 秒
                        install_res = self.run_adb(["install", "-r", "-d", "-g", local_path], serial=serial, timeout=240)
                        
                        if "Success" not in install_res:
                            self.ui_log(f"⚠️ Install failed/interrupted for {apk_file}. Retrying in 5s...", serial, run_log_file)
                            time.sleep(5)
                            install_res = self.run_adb(["install", "-r", "-d", "-g", local_path], serial=serial, timeout=240)
                            
                        if "Success" not in install_res:
                            self.ui_log(f"❌ Installation failed for {apk_file}. Error: {install_res}", serial, run_log_file)
                            raise Exception(f"APK Install Error: {apk_file}")
                        else:
                            self.ui_log(f"   ✅ Success: {apk_file}", serial, run_log_file)
                    completed = i

            elif test_type == "Multi-App Background & One-Click Clean":
                out = self.run_adb(["shell", "pm", "list", "packages", "-3"], serial=serial)
                pkgs = [p.replace("package:", "") for p in out.splitlines() if p.startswith("package:")]
                if len(pkgs) < 10:
                    self.ui_log(f"⚠️ Warning: Less than 10 third-party apps found. Falling back to system apps.", serial, run_log_file)
                    out = self.run_adb(["shell", "pm", "list", "packages"], serial=serial)
                    pkgs = [p.replace("package:", "") for p in out.splitlines() if p.startswith("package:")]
                target_apps = pkgs[:15]
                for i in range(1, target_val + 1):
                    if self.device_stop_event.get(serial, False): break
                    self.ui_update_progress(serial, test_type, i, target_val, unit)
                    self.ui_log(f"--- Cycle {i}/{target_val} : Launching {len(target_apps)} Apps into Background ---", serial, run_log_file)
                    for pkg in target_apps:
                        if self.device_stop_event.get(serial, False): break
                        self.run_adb(["shell", "monkey", "-p", pkg, "-c", "android.intent.category.LAUNCHER", "1"], serial=serial)
                        time.sleep(2)
                    if self.device_stop_event.get(serial, False): break
                    self.ui_log(f"🧹 Triggering One-Click Clean (Simulated via am kill-all & Recents clear)...", serial, run_log_file)
                    self.run_adb(["shell", "input", "keyevent", "187"], serial=serial)
                    time.sleep(2)
                    self.run_adb(["shell", "am", "kill-all"], serial=serial)
                    time.sleep(1)
                    self.run_adb(["shell", "input", "keyevent", "3"], serial=serial)
                    self.ui_log(f"✅ Clean up done. Waiting 5s to check for freeze...", serial, run_log_file)
                    time.sleep(5)
                    if "alive" not in self.run_adb(["shell", "echo", "alive"], serial=serial):
                        raise Exception("System Freeze detected after One-Click Clean!")
                    completed = i

            elif test_type == "MDM Framework Stress (Work Profile)":
                if kw["install_mdm"]:
                    self.ui_log("🛡️ Disabling Google Play Protect to bypass 'Install Anyway' prompt...", serial, run_log_file)
                    self.run_adb(["shell", "settings", "put", "global", "package_verifier_enable", "0"], serial=serial)
                    self.run_adb(["shell", "settings", "put", "global", "verifier_verify_adb_installs", "0"], serial=serial)
                    self.ui_log(f"📦 Auto-Installing MDM APK (-g -d -t): {kw['mdm_apk']}...", serial, run_log_file)
                    install_out = self.run_adb(["install", "-r", "-t", "-d", "-g", kw["mdm_apk"]], serial=serial, timeout=120)
                    if "Success" not in install_out: raise Exception(f"Failed to install MDM APK. ADB Output: {install_out}")
                    self.ui_log("✅ MDM APK Installed and Runtime Permissions auto-granted successfully.", serial, run_log_file)

                pkg_name = kw["mdm_comp"].split("/")[0] if "/" in kw["mdm_comp"] else "com.mdm.client"
                dp_check = self.run_adb(["shell", "dumpsys", "device_policy"], serial=serial)
                if kw["mdm_comp"] in dp_check and "Device Owner:" in dp_check:
                    self.ui_log("🧹 [Android Restriction Bypass] Detected existing Device Owner. Removing it to unlock Work Profile creation...", serial, run_log_file)
                    self.run_adb(["shell", "dpm", "remove-active-admin", kw["mdm_comp"]], serial=serial)
                    time.sleep(3)

                if kw["set_owner"]:
                    self.ui_log("🔍 [Smart Check] Verifying 'testOnly' flag in installed package...", serial, run_log_file)
                    pkg_dump = self.run_adb(["shell", "dumpsys", "package", pkg_name], serial=serial)
                    if "TEST_ONLY" not in pkg_dump and "testOnly=true" not in pkg_dump.replace(" ", "") and "test_only" not in pkg_dump.lower():
                        self.ui_log("⚠️ [Warning] 'testOnly' flag not found. (Safe to ignore if system app or platform signed)", serial, run_log_file)

                out_users = self.run_adb(["shell", "pm", "list", "users"], serial=serial)
                for line in out_users.splitlines():
                    if "MDM_Stress" in line:
                        try:
                            uid = line.split("{")[1].split(":")[0].strip()
                            self.run_adb(["shell", "am", "stop-user", "-f", uid], serial=serial) # 先強制停止
                            self.run_adb(["shell", "pm", "remove-user", uid], serial=serial)
                            time.sleep(4) # 等待系統非同步刪除
                        except: pass

                self.ui_log(f"🔑 Granting READ_LOGS permission to {pkg_name}...", serial, run_log_file)
                self.run_adb(["shell", "pm", "grant", pkg_name, "android.permission.READ_LOGS"], serial=serial)
            
                for i in range(1, target_val + 1):
                    if self.device_stop_event.get(serial, False): break
                    self.ui_update_progress(serial, test_type, i, target_val, unit)
                    self.ui_log(f"--- Cycle {i}/{target_val} : Setting up Managed Work Profile ---", serial, run_log_file)
                    
                    out = self.run_adb(["shell", "pm", "create-user", "--profileOf", "0", "--managed", "MDM_Stress"], serial=serial)
                    
                    # v4.4.4: Auto-recovery for system_server soft reboot + Zombie Profile cleanup
                    if "Can't find service" in out or "error: closed" in out or "DeadSystemException" in out or "Exception" in out or "error" in out.lower() or not out.strip():
                        self.ui_log("🚨 [OOM/Crash] system_server died! Waiting for Soft Reboot (up to 120s)...", serial, run_log_file)
                        
                        self.expected_disconnect[serial] = True 
                        try:
                            for wait_sec in range(0, 120, 5):
                                if self.device_stop_event.get(serial, False): break
                                time.sleep(5)
                                
                                if ":" in serial:
                                    try:
                                        subprocess.run(["adb", "connect", serial], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=3, **get_cflags())
                                    except: pass
                                
                                check = self.run_adb(["shell", "pm", "list", "users"], serial=serial, timeout=5)
                                if "Users:" in check:
                                    self.ui_log(f"🔄 System recovered after {wait_sec+5}s. Preparing cleanup & retry...", serial, run_log_file)
                                    break
                        finally:
                            self.expected_disconnect[serial] = False

                        # Force-remove zombie MDM_Stress profiles left over from interrupted teardown (prevents Error Code 6)
                        self.ui_log("🧹 Clearing zombie profiles before retrying...", serial, run_log_file)
                        check_users = self.run_adb(["shell", "pm", "list", "users"], serial=serial)
                        for line in check_users.splitlines():
                            if "MDM_Stress" in line:
                                try:
                                    uid = line.split("{")[1].split(":")[0].strip()
                                    self.run_adb(["shell", "am", "stop-user", "-f", uid], serial=serial)
                                    self.run_adb(["shell", "pm", "remove-user", uid], serial=serial)
                                    self.ui_log(f"   ... Removed zombie profile User ID: {uid}", serial, run_log_file)
                                    time.sleep(3)
                                except: pass
                        
                        out = self.run_adb(["shell", "pm", "create-user", "--profileOf", "0", "--managed", "MDM_Stress"], serial=serial)

                    if "Success: created user id" not in out:
                        if "no_add_managed_profile" in out:
                            raise Exception(f"Cycle {i} Error: Android blocked Work Profile creation.\nReason: 'no_add_managed_profile' is enabled.\n💡 Solution: Please FACTORY RESET the device, skip all account logins, and try again!\nOutput: {out}")
                        else:
                            raise Exception(f"Cycle {i} Error: Failed to create Managed Profile. Output: {out}")
                            
                    try: user_id = out.split("id")[1].strip()
                    except: raise Exception(f"Cycle {i} Error: Could not parse User ID from: {out}")
                        
                    self.ui_log(f"✅ Work Profile created with User ID: {user_id}. Starting user...", serial, run_log_file)
                    # 加入 -w 參數，強制等待 User 啟動完成，避免後續指派權限失敗
                    self.run_adb(["shell", "am", "start-user", "-w", user_id], serial=serial)
                    time.sleep(3)
                    
                    if kw["set_owner"]:
                        self.ui_log(f"📦 Installing MDM payload into new Work Profile (User {user_id})...", serial, run_log_file)
                        self.run_adb(["shell", "pm", "install-existing", "--user", user_id, pkg_name], serial=serial)
                        time.sleep(2)
                        self.ui_log(f"👑 Setting Profile Owner for Work Profile (User {user_id})...", serial, run_log_file)
                        dpm_out = self.run_adb(["shell", "dpm", "set-profile-owner", "--user", user_id, kw["mdm_comp"]], serial=serial)
                        if "Success" not in dpm_out and "already" not in dpm_out.lower():
                            self.ui_log(f"⚠️ Failed to set Profile Owner. Output: {dpm_out}", serial, run_log_file)
                    
                    self.ui_log(f"⏳ Holding MDM state active for {sleep_sec}s...", serial, run_log_file)
                    for _ in range(sleep_sec):
                        if self.device_stop_event.get(serial, False): break
                        time.sleep(1)
                        
                    if self.device_stop_event.get(serial, False): break
                    self.ui_log(f"🧹 Tearing down Work Profile (User ID: {user_id})...", serial, run_log_file)
                    self.run_adb(["shell", "am", "stop-user", "-f", user_id], serial=serial)
                    time.sleep(3)
                    self.run_adb(["shell", "pm", "remove-user", user_id], serial=serial)
                    self.ui_log(f"⏳ Waiting 15s for system_server memory GC and I/O cleanup...", serial, run_log_file)
                    for _ in range(15):
                        if self.device_stop_event.get(serial, False): break
                        time.sleep(1)
                    completed = i

            elif test_type == "[APM] Burn-in (Video Streaming)":
                vid_url = kw.get("vid_url", "")
                if not vid_url: raise Exception("Video URL is required!")
                
                self.ui_log(f"🧹 Bypassing Chrome FRE...", serial, run_log_file)
                self.run_adb(["shell", "echo 'chrome --disable-fre --no-default-browser-check --no-first-run' > /data/local/tmp/chrome-command-line"], serial=serial)
                
                for i in range(1, target_val + 1):
                    if self.device_stop_event.get(serial, False): break
                    self.ui_update_progress(serial, test_type, i, target_val, "Cycle")
                    self.ui_log(f"--- Cycle {i}/{target_val} : Launching Video Streaming ---", serial, run_log_file)
                    self.ui_log(f"🧹 Force-stopping YouTube and Chrome to ensure fresh launch...", serial, run_log_file)
                    self.run_adb(["shell", "am", "force-stop", "com.google.android.youtube"], serial=serial, capture=False)
                    self.run_adb(["shell", "am", "force-stop", "com.android.chrome"], serial=serial, capture=False)
                    time.sleep(2)
                    
                    self.run_adb(["shell", "pm", "grant", "com.android.chrome", "android.permission.POST_NOTIFICATIONS"], serial=serial, capture=False)
                    
                    if "youtube.com" in vid_url or "youtu.be" in vid_url:
                        self.ui_log(f"🎥 Launching via YouTube App...", serial, run_log_file)
                        self.run_adb(["shell", "am", "start", "-a", "android.intent.action.VIEW", "-d", f"\"{vid_url}\"", "-p", "com.google.android.youtube"], serial=serial)
                        time.sleep(5)
                    else:
                        self.ui_log(f"🌐 Launching via Chrome...", serial, run_log_file)
                        self.run_adb(["shell", "am", "start", "-n", "com.android.chrome/com.google.android.apps.chrome.Main", "-a", "android.intent.action.VIEW", "-d", f"\"{vid_url}\""], serial=serial)
                        time.sleep(5)
                        
                    self.ui_log(f"▶️ Pressing Play on screen center...", serial, run_log_file)
                    cx, cy = "500", "600"
                    try:
                        wm_size = self.run_adb(["shell", "wm", "size"], serial=serial)
                        if "Physical size:" in wm_size:
                            dims = wm_size.split(":")[1].strip().split("x")
                            cx, cy = str(int(dims[0])//2), str(int(dims[1])//2)
                    except: pass
                    
                    # 雙重點擊畫面確保獲得焦點，並送出 MEDIA_PLAY
                    self.run_adb(["shell", "input", "tap", cx, cy], serial=serial, capture=False)
                    time.sleep(1)
                    self.run_adb(["shell", "input", "tap", cx, cy], serial=serial, capture=False)
                    time.sleep(1)
                    self.run_adb(["shell", "input", "keyevent", "126"], serial=serial, capture=False) # KEYCODE_MEDIA_PLAY
                    time.sleep(5)
                    
                    target_seconds = int(kw.get("vid_hours", 2) * 3600)
                    self.ui_log(f"⏳ Streaming for {kw.get('vid_hours', 2)} hours...", serial, run_log_file)
                    for s in range(target_seconds):
                        if self.device_stop_event.get(serial, False): break
                        
                        if s > 0 and s % 60 == 0:
                            self.run_adb(["shell", "input", "keyevent", "126"], serial=serial, capture=False) # KEYCODE_MEDIA_PLAY
                            
                        if s % 600 == 0 and s > 0: self.ui_log(f"   ... Streamed {s/60:.0f} mins", serial, run_log_file)
                        time.sleep(1)
                            
                    if self.device_stop_event.get(serial, False): break
                    self.run_adb(["shell", "input", "keyevent", "3"], serial=serial)
                    
                    pause_mins = kw.get("vid_pause", 5)
                    self.ui_log(f"⏸️ Pausing for {pause_mins} mins...", serial, run_log_file)
                    for _ in range(int(pause_mins * 60)):
                        if self.device_stop_event.get(serial, False): break
                        time.sleep(1)
                    completed = i

            if self.device_adb_fail.get(serial, False):
                raise Exception("ADB CONNECTION LOST during test execution. Device went offline.")

            if completed == 0 and not self.device_stop_event.get(serial, False):
                raise Exception("Test completed 0 cycles/mins. Logical execution failed.")
            else:
                status = "PASS"

        except Exception as e:
            status = "FAIL"
            err_msg = str(e)
            self.ui_log(f"❌ Exception: {err_msg}", serial, run_log_file)
            
        finally:
            if self.device_stop_event.get(serial, False) and status != "FAIL":
                status = "STOPPED"
                
            self.device_progress[serial] = f"Status: {status}"
                
            if serial in self.logcat_procs:
                p, f = self.logcat_procs[serial]
                try: p.terminate()
                except: pass
                try: f.close()
                except: pass

            if test_type in ["Background Download Stress (curl/wget)"]:
                self.ui_log("🧹 Force cleaning downloaded files before exit...", serial, run_log_file)
                self.run_adb(["shell", "rm", "-f", "/data/local/tmp/dl_stress.tmp"], serial=serial, capture=False)
            elif test_type in ["Browser Download Stress (Intent)", "[APM] Data I/O (Browser Download)"]:
                self.ui_log("🧹 Force cleaning browser downloaded files before exit...", serial, run_log_file)
                if dl_file:
                    base_name = os.path.splitext(dl_file)[0]
                    self.run_adb(["shell", "rm", "-f", f"/sdcard/Download/{base_name}*"], serial=serial, capture=False)
            elif test_type == "Storage Fake OOM Fill (%)":
                self.ui_log("🧹 Force cleaning OOM payload before exit...", serial, run_log_file)
                self.run_adb(["shell", "rm", "-f", "/data/local/tmp/oom_fill*"], serial=serial, capture=False)
            elif test_type == "Storage I/O Stress (1GB dd)":
                paths = [p.strip() for p in kw.get("storage_paths", "/data/local/tmp").split(",") if p.strip()]
                for p in paths:
                    self.run_adb(["shell", "rm", "-f", f"{p}/test_1gb*.tmp"], serial=serial, capture=False)
            elif test_type == "MDM Framework Stress (Work Profile)":
                self.ui_log("🧹 Force cleaning leftover Managed Profiles before exit...", serial, run_log_file)
                out = self.run_adb(["shell", "pm", "list", "users"], serial=serial)
                for line in out.splitlines():
                    if "MDM_Stress" in line:
                        try:
                            uid = line.split("{")[1].split(":")[0].strip()
                            self.run_adb(["shell", "am", "stop-user", "-f", uid], serial=serial, capture=False)
                            self.run_adb(["shell", "pm", "remove-user", uid], serial=serial, capture=False)
                            self.ui_log(f"   ... Removed leftover user {uid}", serial, run_log_file)
                        except: pass

            try:
                if orig_stay_on and orig_stay_on != "null":
                    self.run_adb(["shell", "settings", "put", "global", "stay_on_while_plugged_in", orig_stay_on], serial=serial, capture=False)
                else:
                    self.run_adb(["shell", "settings", "put", "global", "stay_on_while_plugged_in", "0"], serial=serial, capture=False)
                    
                if orig_screen_timeout and orig_screen_timeout != "null" and orig_screen_timeout.isdigit():
                    self.run_adb(["shell", "settings", "put", "system", "screen_off_timeout", orig_screen_timeout], serial=serial, capture=False)
                else:
                    self.run_adb(["shell", "settings", "put", "system", "screen_off_timeout", "60000"], serial=serial, capture=False) 
            except Exception: pass

            for p in self.cpu_procs.get(serial, []):
                try: p.terminate()
                except: pass
            self.run_adb(["shell", "killall", "cat"], serial=serial, capture=False)
            self.run_adb(["shell", "killall", "md5sum"], serial=serial, capture=False)
            self.run_adb(["shell", "dumpsys", "battery", "reset"], serial=serial, capture=False)
            
            self.run_adb(["shell", "am", "force-stop", "com.tpm.osd"], serial=serial, capture=False)
            self.run_adb(["shell", "am", "force-stop", "com.google.android.youtube"], serial=serial, capture=False)

            try:
                if test_type.startswith("Audio -"):
                    audio_remote = kw.get("audio_remote_path", "").strip()
                    if audio_remote:
                        self.run_adb(["shell", "rm", "-f", audio_remote], serial=serial, capture=False)
                if "Local Video" in test_type:
                    self.run_adb(["shell", "rm", "-rf", "/sdcard/Movies/stress_vids"], serial=serial, capture=False)
            except: pass

            if device_ready:
                self.ui_log("⏳ Fetching Bugreport...", serial, run_log_file)
                bugreport_file = os.path.join(LOG_DIR, f"{log_prefix}_{status}_{timestamp}_bugreport.zip")
                self.run_adb(["bugreport", bugreport_file], serial=serial, capture=False, timeout=300)
                
            self.ui_log("==========================================", serial, run_log_file)
            self.ui_log("             TEST SUMMARY                 ", serial, run_log_file)
            self.ui_log(f"RESULT    : {status}", serial, run_log_file)
            self.ui_log(f"COMPLETED : {completed}/{target_val}", serial, run_log_file)
            self.ui_log("==========================================", serial, run_log_file)

            final_log_file = os.path.join(LOG_DIR, f"{log_prefix}_{status}.txt")
            if os.path.exists(run_log_file): os.rename(run_log_file, final_log_file)

            self.device_testing_state[serial] = False
            self.device_stop_event[serial] = False
            self.devices_status[serial] = "Idle"
            self.root.after(0, self.update_listbox_display)

    def stop_test(self):
        selections = self.device_listbox.curselection()
        if not selections: return
        target_serials = [self._get_serial_from_listbox_text(self.device_listbox.get(i)) for i in selections]
        
        stopped_count = 0
        for serial in target_serials:
            if self.device_testing_state.get(serial, False):
                self.ui_log(f"🛑 Stopping test on device [{serial}]... (Waiting for background tasks to finish)")
                self.device_stop_event[serial] = True 
                self.devices_status[serial] = "Stopping..."
                
                if serial in self.monkey_procs:
                    try: self.monkey_procs[serial].terminate()
                    except: pass
                if serial in self.dl_procs:
                    try: self.dl_procs[serial].terminate()
                    except: pass
                    
                threading.Thread(target=lambda s=serial: self.run_adb(["shell", "killall", "dd"], serial=s, capture=False), daemon=True).start()
                threading.Thread(target=lambda s=serial: self.run_adb(["shell", "killall", "com.android.commands.monkey"], serial=s, capture=False), daemon=True).start()
                threading.Thread(target=lambda s=serial: self.run_adb(["shell", "killall", "curl"], serial=s, capture=False), daemon=True).start()
                threading.Thread(target=lambda s=serial: self.run_adb(["shell", "killall", "wget"], serial=s, capture=False), daemon=True).start()
                
                threading.Thread(target=lambda s=serial: self.run_adb(["shell", "am", "force-stop", "com.android.chrome"], serial=s, capture=False), daemon=True).start()
                threading.Thread(target=lambda s=serial: self.run_adb(["shell", "am", "force-stop", "com.android.browser"], serial=s, capture=False), daemon=True).start()
                threading.Thread(target=lambda s=serial: self.run_adb(["shell", "am", "force-stop", "org.mozilla.firefox"], serial=s, capture=False), daemon=True).start()
                threading.Thread(target=lambda s=serial: self.run_adb(["shell", "am", "force-stop", "com.google.android.youtube"], serial=s, capture=False), daemon=True).start()
                
                threading.Thread(target=lambda s=serial: self.run_adb(["shell", "input", "keyevent", "127"], serial=s, capture=False), daemon=True).start()
                threading.Thread(target=lambda s=serial: self.run_adb(["shell", "input", "keyevent", "86"], serial=s, capture=False), daemon=True).start()
                
                stopped_count += 1
                
        if stopped_count > 0:
            self.update_listbox_display()
            self.ui_log(f"✅ Interrupt signals sent to {stopped_count} device(s).")
        else:
            self.ui_log("⚠️ Selected devices are currently idle. Nothing to stop.")

if __name__ == "__main__":
    root = tk.Tk()
    app = ADBStressGUI(root)
    root.mainloop()