📋 Release Notes / 版本更新日誌

🚀 v4.5.1
[UI/UX] High-Contrast Segmented Tab Bar: Replaced the low-contrast Windows vista-theme ttk.Notebook tab headers with a custom high-contrast segmented tab bar (HP Blue #0096D6 active fill, bold white text, and #FFD700 4px gold bottom indicator; #CFD8DC slate gray for inactive tabs) while hiding the native tab strip (Hidden.TNotebook.Tab) and preserving full ttk.Notebook page-switching compatibility.
[Packaging & QA] Portable Windows EXE & Mock Verification: Verified with test_mock_suite_v451.py (7/7 offline mock tests passing, covering GDPR consent/exit, high-contrast tab state switching, legacy 36-test regression, and all 6 A17 PV gates) and packaged as a standalone Python-free Windows portable executable (TPM_APM_PC_v4.5.1.exe).

🚀 v4.5.0
[Architecture] Dual-Tab Shared Dashboard: Upgraded the left control panel into a dual-tab layout (APM Stress Console + Android 17 POS/Tablet) sharing a pinned multi-device Connected Devices Dashboard at the top.
[Android 17 (API 37) Validation Suite] Embedded A17ValidationSuite & A17ValidationTab: Added 6 automated PV Gate validation sub-tests with a live progress bar and traffic-light status badges (IDLE, RUNNING, PASS, FAIL, STOPPED, ERROR):
- ApM-01 (Cold Start Latency): 20x cold-start loop (am start -W with ActivityTaskManager Displayed fallback); Pass Gate: P50 <= 800 ms & P90 <= 1200 ms.
- ApM-02 (DeliQueue Smoothness & Reflection Audit): 20 fast swipes + dumpsys gfxinfo + logcat reflection scan; Pass Gate: Janky < 1.0%, P95 < 16.67 ms (60Hz) / < 8.33 ms (120Hz), Reflection == 0.
- ApM-03 (Long-Run Memory & Widget Cap Monitor): 4-hour default (with PV 24h shortcut) sampling TOTAL PSS, appwidget, and Dropbox OOM events; exports *_MemSeries.csv; Pass Gate: PSS Delta < 5.0 MB & OOM == 0.
- ApM-04 (Power, Wakelock & ANR Gate): Supports Tablet (<= 1.0%/hr standby drain) and POS (AC mode); Pass Gate: ANR == 0 & Partial Wakelock > 60s == 0.
- TC-HW-02 / UI-01 (Hardware I/O & Large-Screen Audit): Audits dmesg (non-root fallback to logcat -b kernel -d) for USB4/Type-C & Kernel Panics, dumpsys usb/display, smallestScreenWidthDp >= 600dp, and 4-way rotation (0/1/2/3) zero-letterboxing compliance.
- APK-Bridge (com.tpm.a17validator): Installs/launches standalone validator APK (--es auto_mode all|lan|hid) and automatically pulls result JSON/logs.
[Reporting] Consolidated Excel-Ready CSV & TXT Export: Auto-exports UTF-8 BOM CSV (A17_Validation_Report_*.csv, Excel-compatible without garbled Traditional Chinese) and TXT summary reports to PC_Test_Logs/.

🚀 v4.4.6
[Microphone / Audio] Fixed False MP3 Asset Validation: Narrowed audio-file checks, UI panel toggling, and post-test cleanup from "Audio" in test_type to test_type.startswith("Audio -"), unblocking Microphone Audio HAL Stress (tinycap) from requiring a local MP3 file.
[Fingerprint Mode 4] Added SELinux-Safe dumpsys usb Fallback: Expanded _get_usb_devices() to a 3-tier detection flow (lsusb -> /sys/bus/usb/devices -> adb shell dumpsys usb), parsing decimal and hex mVendorId/mProductId, vendor_id/product_id, and idVendor/idProduct for non-root Android 14–16 builds.
[Browser Download] Modern Chrome FRE Bypass & URL Re-Trigger: Rewrote _check_and_click_download_prompt() with attribute-order-independent XML node parsing, prioritized resource-ID matching (signin_fre_dismiss_button, ack_button, terms_accept), EN/ZH FRE button text matching (Use without an account, Got it, 不使用帳戶, 我知道了), and automatic VIEW intent re-triggering if Chrome FRE swallows the initial download URL.
[Local File Copy Stress] Anti-False-PASS Verification: Auto-generates a 10MB test payload (copy_test_10mb.bin) when the source path is missing or empty, and verifies non-zero destination output via du -sk and ls -A on every cycle.
[Compliance & QA Suite] Preserved GDPR Popup & Full 36-Test Automation: Retained the mandatory startup GDPR consent dialog in adb_stress_tools_v4.4.6.py and paired it with updated smoke_test_runner_v446.py, ab_test_runner_v446.py, test_mock_suite_v446.py, and test_config_v446_full.json.

==================================================

🚀 v4.5.1（繁體中文）
[介面優化] 高對比分段分頁標籤列： 解決 Windows 預設 vista 主題下 ttk.Notebook 分頁標籤灰白扁平、不易辨識當前頁面的問題。改採自訂高對比分段標籤列（選中為 HP 藍底 #0096D6、純白粗體字搭配 4px 金黃指示條 #FFD700；未選中為冷灰 #CFD8DC），同時隱藏原生標籤列並完整保留原本分頁切換架構。
[免安裝打包與自測] Windows 單檔 EXE 與離線 Mock 驗證： 通過 test_mock_suite_v451.py 全部 7/7 離線自測（涵蓋 GDPR 同意／拒絕退出、高對比標籤切色、既有 36 測項回歸與 A17 全部 PV Gate），並支援打包為免 Python 的 Windows 免安裝單檔執行檔（TPM_APM_PC_v4.5.1.exe）。

🚀 v4.5.0（繁體中文）
[架構升級] 雙分頁共用裝置儀表板： 左側控制區升級為雙分頁架構（APM Stress Console ＋ Android 17 POS/Tablet），上方固定共用多機 Connected Devices Dashboard，切換分頁時保留已勾選裝置。
[Android 17 (API 37) 驗證套件] 內嵌 A17ValidationSuite 與 A17ValidationTab： 新增 6 項自動化 PV Gate 驗證子測項，搭配即時進度條與紅綠燈狀態徽章（IDLE / RUNNING / PASS / FAIL / STOPPED / ERROR）：
- ApM-01（冷啟動延遲）： 執行 20 次冷啟動（am start -W 搭配 Displayed 備援），門檻為 P50 <= 800 ms 且 P90 <= 1200 ms。
- ApM-02（DeliQueue 流暢度與反射稽核）： 執行 20 次快速滑動並解析 dumpsys gfxinfo 與 logcat 反射異常，門檻為 Janky < 1.0%、60Hz P95 < 16.67 ms（120Hz < 8.33 ms）、反射異常 = 0。
- ApM-03（長時記憶體與 Widget 監控）： 預設 4 小時（內建 PV 24h 快捷鍵）定時採樣 TOTAL PSS、appwidget 與 Dropbox OOM 紀錄，匯出時間序列 *_MemSeries.csv，門檻為 PSS 淨增長 < 5.0 MB 且 OOM == 0。
- ApM-04（功耗、喚醒鎖與 ANR 門檻）： 支援 Tablet（待機掉電 <= 1.0%/hr）與 POS（AC 插電模式），門檻為 ANR == 0 且超過 60 秒之 Partial Wakelock = 0。
- TC-HW-02 / UI-01（硬體 I/O 與大螢幕旋轉稽核）： 掃描 dmesg（非 Root 自動退回 logcat -b kernel -d）之 USB4/Type-C 與 Kernel Panic、dumpsys usb/display、sw >= 600dp 及四方向旋轉（0/1/2/3）零黑邊（Letterboxing）驗證。
- APK-Bridge（com.tpm.a17validator 橋接）： 一鍵安裝並啟動獨立驗證 APK（--es auto_mode all|lan|hid），自動輪詢並拉回結果檔。
[報表匯出] Excel 直開整合報表： 自動於 PC_Test_Logs/ 匯出 UTF-8 BOM 編碼之 CSV（A17_Validation_Report_*.csv，Windows Excel 雙擊開啟繁體中文不亂碼）與 TXT 摘要報表。

🚀 v4.4.6（繁體中文）
[麥克風 / 音訊] 修正 Microphone Audio HAL Stress 誤判需選 MP3： 將主程式的 UI 面板切換、開測參數檢查與結束清理條件由 "Audio" in test_type 改為 test_type.startswith("Audio -")，避免使用 tinycap 錄音的麥克風測項被誤擋。
[指紋模式 4] 新增 dumpsys usb 三層偵測防呆： 將 _get_usb_devices() 擴充為三層機制（lsusb → /sys/bus/usb/devices → adb shell dumpsys usb），支援解析十進位與十六進位 VID:PID，解決非 Root Android 14–16 裝置受 SELinux 權限阻擋的問題。
[瀏覽器下載] 強化新版 Chrome FRE 繞過與重觸發： 改寫 _check_and_click_download_prompt() 為不依賴屬性順序的 XML 節點解析，優先點擊 signin_fre_dismiss_button、ack_button、terms_accept 與中英文現代歡迎頁按鈕（Use without an account、Got it、不使用帳戶、我知道了）；若通過歡迎頁後首次下載 Intent 被吃掉，將自動重送下載網址。
[本機複製壓測] 補齊防空跑驗證： 來源目錄不存在或為空時自動建立 10MB 測試檔（copy_test_10mb.bin），每圈複製後以 du -sk 與 ls -A 驗證目標端確實寫入資料，杜絕空跑假 PASS。
[法遵與自動化測試] 保留 GDPR 彈窗並升級配套腳本： 主程式完整保留啟動時強制 GDPR 同意彈窗，並同步提供 36 測項完整設定檔（test_config_v446_full.json）與對應的 Smoke / A/B / Mock 測試腳本。

==================================================

🚀 v4.4.5
[Fingerprint HAL Stress] Added Mode 4 (USB / Vendor SDK Stress (No Enroll)) / 新增模式 4（POS 外掛 USB / Vendor SDK 免註冊指紋壓測、雙路徑 USB 列舉與 Vendor App 生命週期驗證）。

🚀 v4.4.4
[MDM Framework Stress] system_server Soft-Reboot Recovery & Zombie Profile Cleanup / 軟重啟 120 秒自動復原與殭屍 MDM_Stress Profile 清理。
[Fingerprint HAL Stress] Multi-Mode Biometric Testing (Modes 1–3) / 新增多模式生物辨識壓測（Mode 1–3）。
[System Restart & Shutdown Stress] Watchdog Protection Deferral & Post-Boot Wi-Fi Auto-Reconnect / 延後斷線守門員判定與開機後 Wi-Fi ADB 自動重連。

🚀 v4.4.3 – v1.0.1
（完整歷史版本紀錄與先前 ReadMe.txt 相同：含 v4.4.3–v4.4.1 MDM OOM 復原與下載防誤判、v4.3.9–v4.3.7 Chrome FRE 與 Play Protect 關閉、v4.3.4–v4.3.2 雙 Console 與 Watchdog、v4.2.5–v4.0.4 本機影音與 User Build 相容、v3.9.29–v3.8.2 APM 套件與 GDPR/防休眠/OSD 浮水印、v2.1.0–v1.0.1 多機併發與基礎壓測。）