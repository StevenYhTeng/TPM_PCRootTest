# 📋 Release Notes / 版本更新日誌

## 🚀 v4.5.1 (English)
- **[UI/UX] High-Contrast Segmented Tab Bar:** Replaced the low-contrast Windows `vista`-theme `ttk.Notebook` tab headers with a custom high-contrast segmented tab bar (HP Blue `#0096D6` active fill, bold white text, and `#FFD700` 4px gold bottom indicator; `#CFD8DC` slate gray for inactive tabs) while hiding the native tab strip (`Hidden.TNotebook.Tab`) and preserving full `ttk.Notebook` page-switching compatibility.
- **[Packaging & QA] Portable Windows EXE & Mock Verification:** Verified with `test_mock_suite_v451.py` (7/7 offline mock tests passing, covering GDPR consent/exit, high-contrast tab state switching, legacy 36-test regression, and all 6 A17 PV gates) and packaged as a standalone Python-free Windows portable executable (`TPM_APM_PC_v4.5.1.exe`).

## 🚀 v4.5.0 (English)
- **[Architecture] Dual-Tab Shared Dashboard:** Upgraded the left control panel into a dual-tab layout (`APM Stress Console` + `Android 17 POS/Tablet`) sharing a pinned multi-device `Connected Devices Dashboard` at the top.
- **[Android 17 (API 37) Validation Suite] Embedded `A17ValidationSuite` & `A17ValidationTab`:** Added 6 automated PV Gate validation sub-tests with a live progress bar and traffic-light status badges (`IDLE`, `RUNNING`, `PASS`, `FAIL`, `STOPPED`, `ERROR`):
  - **ApM-01 (Cold Start Latency):** 20x cold-start loop (`am start -W` with `ActivityTaskManager Displayed` fallback); Pass Gate: `P50 <= 800 ms` & `P90 <= 1200 ms`.
  - **ApM-02 (DeliQueue Smoothness & Reflection Audit):** 20 fast swipes + `dumpsys gfxinfo` + `logcat` reflection scan; Pass Gate: `Janky < 1.0%`, `P95 < 16.67 ms` (60Hz) / `< 8.33 ms` (120Hz), `Reflection == 0`.
  - **ApM-03 (Long-Run Memory & Widget Cap Monitor):** 4-hour default (with `PV 24h` shortcut) sampling `TOTAL PSS`, `appwidget`, and Dropbox OOM events; exports `*_MemSeries.csv`; Pass Gate: `PSS Delta < 5.0 MB` & `OOM == 0`.
  - **ApM-04 (Power, Wakelock & ANR Gate):** Supports `Tablet` (`<= 1.0%/hr` standby drain) and `POS` (AC mode); Pass Gate: `ANR == 0` & `Partial Wakelock > 60s == 0`.
  - **TC-HW-02 / UI-01 (Hardware I/O & Large-Screen Audit):** Audits `dmesg` (non-root fallback to `logcat -b kernel -d`) for USB4/Type-C & Kernel Panics, `dumpsys usb`/`display`, `smallestScreenWidthDp >= 600dp`, and 4-way rotation (`0/1/2/3`) zero-letterboxing compliance.
  - **APK-Bridge (`com.tpm.a17validator`):** Installs/launches standalone validator APK (`--es auto_mode all|lan|hid`) and automatically pulls result JSON/logs.
- **[Reporting] Consolidated Excel-Ready CSV & TXT Export:** Auto-exports UTF-8 BOM CSV (`A17_Validation_Report_*.csv`, Excel-compatible without garbled Traditional Chinese) and TXT summary reports to `PC_Test_Logs/`.

## 🚀 v4.4.6 (English)
- **[Microphone / Audio] Fixed False MP3 Asset Validation:** Narrowed audio-file checks, UI panel toggling, and post-test cleanup from `"Audio" in test_type` to `test_type.startswith("Audio -")`, unblocking Microphone Audio HAL Stress (`tinycap`) from requiring a local MP3 file.
- **[Fingerprint Mode 4] Added SELinux-Safe `dumpsys usb` Fallback:** Expanded `_get_usb_devices()` to a 3-tier detection flow (`lsusb` -> `/sys/bus/usb/devices` -> `adb shell dumpsys usb`), parsing decimal and hex `mVendorId/mProductId`, `vendor_id/product_id`, and `idVendor/idProduct` for non-root Android 14–16 builds.
- **[Browser Download] Modern Chrome FRE Bypass & URL Re-Trigger:** Rewrote `_check_and_click_download_prompt()` with attribute-order-independent XML node parsing, prioritized resource-ID matching (`signin_fre_dismiss_button`, `ack_button`, `terms_accept`), EN/ZH FRE button text matching (`Use without an account`, `Got it`, `不使用帳戶`, `我知道了`), and automatic `VIEW` intent re-triggering if Chrome FRE swallows the initial download URL.
- **[Local File Copy Stress] Anti-False-PASS Verification:** Auto-generates a 10MB test payload (`copy_test_10mb.bin`) when the source path is missing or empty, and verifies non-zero destination output via `du -sk` and `ls -A` on every cycle.
- **[Compliance & QA Suite] Preserved GDPR Popup & Full 36-Test Automation:** Retained the mandatory startup GDPR consent dialog in `adb_stress_tools_v4.4.6.py` and paired it with updated `smoke_test_runner_v446.py`, `ab_test_runner_v446.py`, `test_mock_suite_v446.py`, and `test_config_v446_full.json`.

---

## 🚀 v4.5.1（繁體中文）
- **[介面優化] 高對比分段分頁標籤列：** 解決 Windows 預設 `vista` 主題下 `ttk.Notebook` 分頁標籤灰白扁平、不易辨識當前頁面的問題。改採自訂高對比分段標籤列（選中為 HP 藍底 `#0096D6`、純白粗體字搭配 4px 金黃指示條 `#FFD700`；未選中為冷灰 `#CFD8DC`），同時隱藏原生標籤列並完整保留原本分頁切換架構。
- **[免安裝打包與自測] Windows 單檔 EXE 與離線 Mock 驗證：** 通過 `test_mock_suite_v451.py` 全部 7/7 離線自測（涵蓋 GDPR 同意／拒絕退出、高對比標籤切色、既有 36 測項回歸與 A17 全部 PV Gate），並支援打包為免 Python 的 Windows 免安裝單檔執行檔（`TPM_APM_PC_v4.5.1.exe`）。

## 🚀 v4.5.0（繁體中文）
- **[架構升級] 雙分頁共用裝置儀表板：** 左側控制區升級為雙分頁架構（`APM Stress Console` ＋ `Android 17 POS/Tablet`），上方固定共用多機 `Connected Devices Dashboard`，切換分頁時保留已勾選裝置。
- **[Android 17 (API 37) 驗證套件] 內嵌 `A17ValidationSuite` 與 `A17ValidationTab`：** 新增 6 項自動化 PV Gate 驗證子測項，搭配即時進度條與紅綠燈狀態徽章（`IDLE` / `RUNNING` / `PASS` / `FAIL` / `STOPPED` / `ERROR`）：
  - **ApM-01（冷啟動延遲）：** 執行 20 次冷啟動（`am start -W` 搭配 `Displayed` 備援），門檻為 `P50 <= 800 ms` 且 `P90 <= 1200 ms`。
  - **ApM-02（DeliQueue 流暢度與反射稽核）：** 執行 20 次快速滑動並解析 `dumpsys gfxinfo` 與 `logcat` 反射異常，門檻為 `Janky < 1.0%`、60Hz `P95 < 16.67 ms`（120Hz `< 8.33 ms`）、反射異常 `= 0`。
  - **ApM-03（長時記憶體與 Widget 監控）：** 預設 4 小時（內建 `PV 24h` 快捷鍵）定時採樣 `TOTAL PSS`、`appwidget` 與 Dropbox OOM 紀錄，匯出時間序列 `*_MemSeries.csv`，門檻為 `PSS 淨增長 < 5.0 MB` 且 `OOM == 0`。
  - **ApM-04（功耗、喚醒鎖與 ANR 門檻）：** 支援 `Tablet`（待機掉電 `<= 1.0%/hr`）與 `POS`（AC 插電模式），門檻為 `ANR == 0` 且超過 60 秒之 Partial Wakelock `= 0`。
  - **TC-HW-02 / UI-01（硬體 I/O 與大螢幕旋轉稽核）：** 掃描 `dmesg`（非 Root 自動退回 `logcat -b kernel -d`）之 USB4/Type-C 與 Kernel Panic、`dumpsys usb`/`display`、`sw >= 600dp` 及四方向旋轉（`0/1/2/3`）零黑邊（Letterboxing）驗證。
  - **APK-Bridge（`com.tpm.a17validator` 橋接）：** 一鍵安裝並啟動獨立驗證 APK（`--es auto_mode all|lan|hid`），自動輪詢並拉回結果檔。
- **[報表匯出] Excel 直開整合報表：** 自動於 `PC_Test_Logs/` 匯出 UTF-8 BOM 編碼之 CSV（`A17_Validation_Report_*.csv`，Windows Excel 雙擊開啟繁體中文不亂碼）與 TXT 摘要報表。

## 🚀 v4.4.6（繁體中文）
- **[麥克風 / 音訊] 修正 Microphone Audio HAL Stress 誤判需選 MP3：** 將主程式的 UI 面板切換、開測參數檢查與結束清理條件由 `"Audio" in test_type` 改為 `test_type.startswith("Audio -")`，避免使用 `tinycap` 錄音的麥克風測項被誤擋。
- **[指紋模式 4] 新增 `dumpsys usb` 三層偵測防呆：** 將 `_get_usb_devices()` 擴充為三層機制（`lsusb` → `/sys/bus/usb/devices` → `adb shell dumpsys usb`），支援解析十進位與十六進位 VID:PID，解決非 Root Android 14–16 裝置受 SELinux 權限阻擋的問題。
- **[瀏覽器下載] 強化新版 Chrome FRE 繞過與重觸發：** 改寫 `_check_and_click_download_prompt()` 為不依賴屬性順序的 XML 節點解析，優先點擊 `signin_fre_dismiss_button`、`ack_button`、`terms_accept` 與中英文現代歡迎頁按鈕（`Use without an account`、`Got it`、`不使用帳戶`、`我知道了`）；若通過歡迎頁後首次下載 Intent 被吃掉，將自動重送下載網址。
- **[本機複製壓測] 補齊防空跑驗證：** 來源目錄不存在或為空時自動建立 10MB 測試檔（`copy_test_10mb.bin`），每圈複製後以 `du -sk` 與 `ls -A` 驗證目標端確實寫入資料，杜絕空跑假 PASS。
- **[法遵與自動化測試] 保留 GDPR 彈窗並升級配套腳本：** 主程式完整保留啟動時強制 GDPR 同意彈窗，並同步提供 36 測項完整設定檔（`test_config_v446_full.json`）與對應的 Smoke / A/B / Mock 測試腳本。

---

## 🚀 v4.4.5
**[Fingerprint HAL Stress] Added Mode 4 (USB / Vendor SDK Stress (No Enroll)):** Added dedicated stress testing for POS/embedded devices using USB / Vendor SDK fingerprint sensors without Android Biometric HAL integration or lockscreen enrollment.
**[USB Bus Monitoring] Dual-Path Enumeration Check:** Implemented `_get_usb_devices()` and `_check_usb_fingerprint_present()` (`lsusb` with sysfs fallback), supporting manual VID:PID filtering, automatic common fingerprint VID detection, and baseline USB drop detection across Sleep/Wake cycles.
**[Vendor SDK App Lifecycle] Optional App Stress Integration:** Added a Vendor SDK App Package field to cold-start the vendor app each cycle, verify process liveness via `pidof`, and force-stop to stress USB handle acquisition and teardown.

- **[Fingerprint HAL Stress] 新增模式 4（USB / Vendor SDK Stress (No Enroll)）：** 專為走 USB / Vendor SDK、未接入 Android 原生 Biometric HAL 且不支援鎖屏指紋解鎖的 POS 裝置設計，免設密碼、免註冊指紋即可壓測。
- **[USB 裝置監控] 雙重列舉與掉線偵測：** 新增 `lsusb` 與 sysfs 雙路徑偵測，支援手動指定 VID:PID、自動辨識常見指紋晶片 VID，或以初始 USB 清單為基準監控休眠喚醒前後是否掉線。
- **[Vendor SDK App 壓測] 支援選填專測 App 生命週期驗證：** 新增 Vendor SDK App Package 欄位，每圈自動冷啟動 App 初始化感測器、以 `pidof` 確認未閃退後強制關閉，驗證 USB Handle 釋放穩定度。

## 🚀 v4.4.4
**[MDM Framework Stress] `system_server` Soft-Reboot Recovery & Zombie Profile Cleanup:** Added auto-recovery when `system_server` crashes under OOM (up to 120s wait with Wi-Fi ADB reconnect), automated cleanup of leftover zombie `MDM_Stress` profiles before retrying (preventing Error Code 6), added `-w` to `am start-user` to ensure full startup before Profile Owner assignment, and extended teardown wait to 15s for memory GC and I/O cleanup.
**[Fingerprint HAL Stress] Multi-Mode Biometric Testing (Modes 1–3):**
- Mode 1: Active HAL IPC probing (`cmd fingerprint sync`) combined with Sleep/Wake cycles.
- Mode 2: Standard `BiometricPrompt` functional stress integrated with `TPM_OSD/.BiometricTestActivity`, `TPM_BIOMETRIC_TEST` logcat parsing, and 4s unattended auto-cancel.
- Mode 3: `cmd fingerprint` / Virtual HAL automated Hit/Reject alternation with graceful fallback on physical HAL devices.
**[System Restart & Shutdown Stress] Watchdog Protection Deferral:** Deferred ADB Watchdog disconnection flagging through the post-boot stabilization window to prevent false-positive `ADB Connection Lost` aborts.
**[Wi-Fi ADB Stability] Post-Boot Auto-Reconnect Fallback:** Added periodic `adb connect` recovery logic during post-boot hold intervals to handle transient wireless network instability after device reboot.

- **[MDM Framework Stress] `system_server` 軟重啟復原與殭屍 Profile 清理：** 遇 OOM 導致 `system_server` 崩潰時自動等待復原（最長 120 秒並重連 Wi-Fi ADB），重試前自動強制清除殘留的殭屍 `MDM_Stress` Profile（避免 Error Code 6）；`am start-user` 加上 `-w` 確保啟動完成後再指派 Profile Owner，並將拆除後的 GC / I/O 緩衝等待延長至 15 秒。
- **[Fingerprint HAL Stress] 新增多模式生物辨識壓測（Mode 1–3）：** Mode 1 以 `cmd fingerprint sync` 主動驗證 HAL IPC 存活；Mode 2 整合 `TPM_OSD/.BiometricTestActivity` 執行標準 BiometricPrompt 壓測與 4 秒自動取消；Mode 3 支援 Virtual HAL 自動交替模擬並於實體 HAL 平滑降級。
- **[System Restart & Shutdown Stress] 延後斷線守門員判定：** 調整重開機後穩定期內的 Watchdog 保護時機，避免機台剛開機時誤報 `ADB Connection Lost`。
- **[Wi-Fi ADB 穩定度] 開機後自動重連機制：** 在重開機後的等待階段加入定期 `adb connect` 補救與復原邏輯。

---

## 📜 Historical Releases (v1.0.1 – v4.4.3)
*(Preserved from previous README)*

- **v4.4.3:** Fixed Wi-Fi ADB disconnect false alarms during MDM OOM soft reboots (`expected_disconnect = True`), added Wi-Fi ADB auto-reconnect loop, and broadened crash detection conditions.
- **v4.4.2:** Added 120s OOM soft-reboot auto-recovery for MDM Framework Stress and extended post-deletion GC/I/O cool-down to 15 seconds.
- **v4.4.1:** Added `system_server` crash auto-recovery (20s cool-down), extended `pm remove-user` wait to 12s to prevent `vold` crash, and fixed Chrome download button misclick by excluding `Downloads` directory text.
- **v4.3.9:** Enhanced Chrome FRE bypass with 4s XML polling and resource-ID fallback clicking; synchronized MDM Work Profile lifecycle (`am stop-user -f`, `am start-user -w`).
- **v4.3.8:** Introduced UI Automator dynamic prompt detection & precision coordinate tapping for Chrome downloads; disabled Google Play Protect and extended per-APK install timeout to 240s.
- **v4.3.7:** Removed broken Apple CDN stream preset; fixed YouTube/Chrome playback; added Chrome `pm clear` & 15s download stall detection; fixed `pm install` permissions.
- **v4.3.4:** Deferred ADB Watchdog protection through the 60s post-boot stabilization window and added 10s periodic Wi-Fi `adb connect` fallback.
- **v4.3.3:** Unified `[APM] Camera & Media Stress` 4-phase suite; added camera/Chrome prompt bypasses and 60s `KEYCODE_MEDIA_PLAY` streaming keep-alive.
- **v4.3.2:** Added Dual Console PanedWindow layout, 3s ADB Watchdog Engine, Expected Disconnect logic, and Batch APK copy progress logging.
- **v4.2.5 – v4.3.1:** Added Smart Camera Engine, multi-audio playback, optimized on-device Batch APK pipeline, strict Monkey duration validation, and Local Video Playback Stress.
- **v4.0.4 – v4.1.0:** Added Generic VIEW Intent audio playback, Chooser bypass, `stagefright`/Smart WiFi AP Scanner, 3-stage Reboot verification, and 100% User Build compatibility.
- **v3.8.2 – v4.0.4:** Added 6 Enterprise APM Core Suites, Monkey System Apps Blacklist, OSD Watermark (`TPM_OSD.apk`), GDPR Privacy Consent, Windows Insomnia API (`SetThreadExecutionState`), and MDM Work Profile testing.
- **v1.0.1 – v2.1.0:** Initial Pro Edition with 10 stress scenarios evolving into multi-device concurrent control, 100-thread subnet scanner, and automated logcat/bugreport collection.