# ESP32-S3 base station

- [Development report](Base_Station_Development_Report.pdf) covers the firmware, hardware checkout and bench results.
- [Illustrated user manual](Base_Station_Illustrated_User_Manual.pdf) shows power-up, sensor binding, trends and SD recording using screen captures from the board.
- [Application source and build instructions](../../04_Firmware/basestation_esp32/docs/BUILD.md) cover ESP-IDF 5.5.3 and LVGL 9.3.0.

## Bench evidence

| Check | Record |
| --- | --- |
| Hardware baseline and handover | [Development state](DEVELOPMENT_STATE.md) |
| Touchscreen visual review | [Acceptance report](GUI_ACCEPTANCE.md), [screen comparisons](gui/review.png) and [metrics](gui/metrics.json) |
| Sustained BLE and SD controls | [Recording validation](RECORDING_VALIDATION.md) |
| Real discovery and card-present recording | [Discovery validation](real-discovery/VALIDATION.md) |
| Binding persistence and post-reboot recording | [Reboot validation](reboot-binding/VALIDATION.md) |
| Automatic streaming and absolute pressure display | [Live pressure validation](absolute-pressure/VALIDATION.md) |

Build and source SHA-256 manifests are included with the bench evidence. Full serial logs, flash images and ELF files are retained in the local bench archive.
