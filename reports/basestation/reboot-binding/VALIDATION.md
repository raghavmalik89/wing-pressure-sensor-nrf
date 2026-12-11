# Saved binding and SD recording after reboot

The existing L TIP assignment persisted across an ESP32 hardware reset. Its full saved ID was 9F8829D773817271 before and after the reset. The recorded uptime fell from 13,585,023 ms to 2,568 ms, and the reset reason was 11.

The receiver started idle. An explicit connect using the saved ID returned the same GATT identity, and the overview mapped the connected sensor to L TIP. The app waits for LIVE SENSOR after boot.

After reconnecting, the installed card accepted a five-second recording. STOP synchronized and closed W2893289.CSV with 750 live samples, 66,133 bytes and zero recorder drops. The transmitter and receiver both counted 347 pressure samples and 695 acceleration samples across the full stream, with zero sample gaps, packet gaps or receiver queue drops. The transmitter marked its battery voltage unavailable.

[Before reboot](before.png) · [After reboot](after-reboot.png) · [Reconnected overview](reconnected-overview.png) · [JSON result](summary.json)
