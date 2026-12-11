# Real sensor discovery and SD test

The live SENSOR BINDING screen starts an active BLE scan when the user taps a wing position. It lists connectable advertisements for the Wing Sensor service. SELECT connects to the selected result and verifies the full ID over GATT. SAVE stores the verified ID. The test discarded its draft and left the saved position unassigned.

| Check | Result |
| --- | --- |
| Advertised device | WING-73817271 |
| Verified GATT ID | 9F8829D773817271 |
| ATT MTU | 247 bytes |
| Live stream | 665 pressure and 1,336 acceleration samples. Receiver and transmitter totals matched with zero gaps or RX queue drops. |
| Mounted card | Ready |
| Closed CSV | W4235934.CSV in the card root, 750 samples, 67,636 bytes and zero recorder drops |
| Battery | The transmitter reported battery validity false. The UI shows BAT —. |

The [scan screenshot](real-scan-results.png) came from the board. [USB acceptance evidence](real-scan-acceptance-usb-summary.json) covers discovery, staging and recording. The [firmware bundle](firmware) contains the flashed application, ELF, flash arguments and source hashes.
