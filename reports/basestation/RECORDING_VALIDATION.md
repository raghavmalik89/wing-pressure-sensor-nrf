# Recording controls and live telemetry validation

The overview provides manual START REC and STOP REC, the microSD state and per-sensor battery readings. The SD recorder creates new files only for live measurements. The selected design uses one bounded FIFO in acquisition order.

## Hardware result

| Check | Result |
| --- | --- |
| Board | Waveshare ESP32-S3 Touch LCD 3.49 V2 on COM8 |
| Hardware ID | 9F8829D773817271, verified through the custom GATT Device Information value |
| ATT MTU | 247 bytes |
| Live run | 120 seconds, with the trend screen open for the last 10 seconds |
| Pressure | 49.852 Hz, 6,071 of 6,071 samples |
| Acceleration | 100.072 Hz, 12,189 of 12,189 samples |
| Loss | Zero packet gaps, sample gaps, malformed frames and RX queue drops |
| STOP | Final diagnostics received and sample totals reconciled |
| Reconnection | Second stream completed with 162 pressure samples and 325 acceleration samples and zero packet gaps |
| Per-sensor battery | The transmitter sent diagnostic data with battery validity false. The display used BAT —. |
| Empty microSD slot | NO SD. START REC was rejected and the filename stayed empty. |
| Card-present recording | Pending a microSD card. File creation, content and clean stop still require a card-present test. |

The [physical stream evidence](recording-acceptance-usb-summary.json) records the sustained run. A [short final regression](recording-final-usb-summary.json) verifies the firmware after the status-label correction. See the [live overview](recording-live-overview.png) and the [SIM battery-label preview](recording-battery-fixture.png).

The ESP-IDF 5.5.3 firmware uses LVGL 9.3.0. Source and image hashes, the application binary, ELF, and flash arguments are in [firmware-recording](firmware-recording). The receiver source remains uncommitted on project base d116de3192ee08cf71c6bd9d3eb14efae2d4c15a.
