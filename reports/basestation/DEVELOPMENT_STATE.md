# ESP32-S3 base station development state

## Phase 0 — Preflight

- Repository `Wing Pressure sensor nRF`, branch `main`, base `d116de3192ee08cf71c6bd9d3eb14efae2d4c15a`. Existing untracked engineering files are present. Receiver application location is `04_Firmware/basestation_esp32`.
- Read the local Wing Sensor BLE 1.0 protocol. The full 64-bit hardware ID is authoritative. BLE work starts after GUI approval.
- COM8 identified the ESP32-S3 QFN56 rev v0.2 with MAC `7C:0C:5F:54:BD:B8`, a 40 MHz crystal, 8 MB embedded PSRAM and 16 MB flash. Secure Boot and flash encryption are disabled.
- Factory recovery image `C:/Espressif/backups/Waveshare_V2_Factory.bin` verified at 16,777,216 bytes with SHA-256 `2CFCB99A40DFA494AC5A4F1D4FDFA98AD949649358603463DBEC076AB8725E41`.
- Verified ESP-IDF 5.5.3, Python 3.14.3, esptool 4.14.0, CMake 3.30.2, Ninja 1.12.1 and Xtensa GCC 14.2.0. Stock `export.ps1` rejects the installed `dfu-util`. Direct process-local paths load the existing build tools. Windows sandbox blocked direct COM8 and compiler access, so the hardware queries and host build used approved host access.
- Reviewed the attached Rev 0.1 Markdown, all three PDF pages and the four 640 × 172 local JPEGs. The named WEBPs are missing. Confirm the JPEGs as comparison inputs or locate the WEBPs before GUI acceptance.

## Phase 1 — Hardware baseline

- Supplier SHA `1c157e6e8e68b89fd4dc400f46bf1724cb64a57e`. Built and flashed the unmodified `ESP-IDF/10_LVGL_V9_Test` from a temporary copy. Build used compiler caching and the supplier's LVGL 9.5.0 lock. The base station requirement remains LVGL 9.3.0.
- Stock USB check passed for 60 s. The 8 MB PSRAM test passed, panel and LVGL initialization ran, `app_main` returned, and no faults or extra boot banners appeared. Flash verified all three images. Stock application size was 819,376 bytes.
- Built a second image incrementally using the supplier's `USER_DISP_ROT_90` switch. Its application size is 821,168 bytes. Flashed and verified the application after confirming its bootloader and partition table match the stock build. It passed the same 60 s USB check with zero faults and no extra boot banners. Restored the header in the temporary source. The supplier checkout is clean.
- The stock landscape option did not respond to touch. Its branch clamped the 640-pixel controller X axis to 172 and gave LVGL the wrong input axes. The fixed landscape callback converts to native portrait pixels before LVGL applies the display rotation. The user confirmed touch works across the screen. The 75 s press capture recorded 17 press starts, 64 pressed samples and zero I²C errors.
- The controller repeatedly reports count `0x29`, event `0`, and X/Y `0x929` at rest on this board. A 15 s idle capture recorded 198 such polls and no presses or I²C errors. This exact signature stays released and is counted separately. Unexpected out-of-range reports still count as invalid. The final bench patch is `reports/basestation/touch-fixed.patch`.
- The board runs the final landscape touch image. Its 15 s idle test passed with 198 idle reports, zero unexpected samples, zero false presses and zero I²C errors. The artifact is in `%LOCALAPPDATA%/Temp/wing-v2-1c157e6-baseline/touch-fixed-artifacts`. The original supplier source stayed unchanged.
- Phase 1 accepted. The user confirmed upright landscape, normal colours, steady backlight and touch across the screen.
- Evidence files in `reports/basestation/` include native USB summaries, flash logs, build logs, image SHA-256 and source fixture hashes. Bench binaries and ELF files are in `%LOCALAPPDATA%/Temp/wing-v2-1c157e6-baseline/{stock-artifacts,landscape-artifacts}`.

## Phase 2 — Foundation

- Board support, single-owner LVGL loop, USB JSON console, health counters and deterministic simulation implemented with ESP-IDF 5.5.3 and LVGL 9.3.0. BLE stays disabled.
- COM8 build, flash and 16-command test passed. The first console probe timed out immediately after opening USB. A settled connection with flushed requests passed. At the last sample, PSRAM free was 7,720,488 bytes, internal heap free was 273,355 bytes, UI stack watermark was 4,860 bytes, and 1,870 touch polls recorded no I²C errors or unexpected reports.
- The four JPEG files match the four corresponding embedded PDF streams byte for byte. The PDF's fifth image is a lossless 640 × 172 embedded discovery fixture.

## Phase 3 — GUI accepted

- Built and flashed the reference overview, critical state, sensor trend, binding and discovery. Captured five reference states and five measurement-validity states as 640 × 172 PNGs rendered by LVGL on COM8. The final host test passed. The USB capture protocol retransmits missing offsets.
- Used DejaVu Sans and Bold after the Montserrat comparison showed a thinner weight. Matched known text anchors and used nearest RGB565 rounding. Masked SSIM was 0.805–0.896 versus the 0.95 target. The user accepted the visual baseline at those scores.
- The vendor demo passed physical touch, orientation, colours and backlight. There is no separate recorded physical navigation result for the Phase 3 GUI.
- Source is under 04_Firmware/basestation_esp32 in the project repository. The ELF, application, bootloader, partition table and source hash manifest are under reports/basestation/firmware. See GUI_ACCEPTANCE.md and gui/metrics.json.

## Single transmitter and recording controls

- Added manual START REC / STOP REC, a microSD status badge and small per-sensor battery readings. Voltage comes from the GATT diagnostic validity and millivolt fields. The Holyiot bench transmitter reported battery validity false. The live UI shows BAT —.
- The SD worker uses the V2 one-bit SDMMC pins from the supplier example and leaves automatic formatting disabled. It stages live samples in a 128-sample FIFO, writes a unique CSV, and drains and synchronizes it on STOP. An absent card was detected and START was rejected with no filename. The later card-present test wrote and closed W4235934.CSV with 750 live samples, 67,636 bytes and zero recorder drops.
- COM8 passed the 120 s stream test with transmitter 9F8829D773817271 and ATT MTU 247. The receiver measured 49.852 Hz pressure and 100.072 Hz acceleration, with matching transmitted and received counts and zero gaps, malformed frames or queue drops. The live trend stayed open for the last ten seconds.
- Same-boot reconnection also passed. The receiver and transmitter agreed on 162 pressure samples and 325 acceleration samples during the repeat stream.
- Updated source remains under 04_Firmware/basestation_esp32. The new binary and ELF are under reports/basestation/firmware-recording. The approved visual baseline binary and images are retained in the original evidence folders.

## Real sensor discovery

- The live binding screen uses active BLE discovery. It lists connectable Wing Sensor advertisements and reads the full hardware ID over GATT on SELECT. SAVE persists the verified ID to the selected position. The live and SIM binding stores are independent.
- The physical test found WING-73817271 and verified hardware ID 9F8829D773817271. It staged the verified ID, checked that the saved position was still unassigned, then discarded the draft. The live transmitter continues to report battery validity false, so the display shows BAT —.
- The discovery build, screenshot, USB test and SD result are under reports/basestation/real-discovery.

## Factory recovery

Confirm COM8 identifies MAC `7C:0C:5F:54:BD:B8` and 16 MB flash. Recheck the backup size and SHA-256 above. With the verified ESP-IDF Python environment, use the following commands only when restoring factory firmware. Physical restoration has not been tested.

```powershell
python -m esptool --chip esp32s3 --port COM8 write_flash --flash_mode keep --flash_freq keep --flash_size keep 0x0 C:/Espressif/backups/Waveshare_V2_Factory.bin
python -m esptool --chip esp32s3 --port COM8 verify_flash --flash_mode keep --flash_freq keep --flash_size keep 0x0 C:/Espressif/backups/Waveshare_V2_Factory.bin
```

## Reboot and L TIP binding test

- L TIP retained hardware ID 9F8829D773817271 after a hardware reset. An explicit reconnect returned that ID and showed it under L TIP.
- The card wrote and closed W2893289.CSV with 750 live samples, 66,133 bytes and zero recorder drops. See reports/basestation/reboot-binding/VALIDATION.md.

## Live absolute pressure

- The saved L TIP sensor starts streaming on boot and after saving a verified binding.
- Without an ambient reference, the overview and trend show yellow absolute pressure in hPa. COM8 showed 1018.50 hPa from the live transmitter. See reports/basestation/absolute-pressure/VALIDATION.md.
