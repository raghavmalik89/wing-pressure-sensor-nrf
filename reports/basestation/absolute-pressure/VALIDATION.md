# Live absolute pressure

The saved L TIP sensor 9F8829D773817271 connected and started streaming after the flash reset, before the test requested a connection or sent START. Saving the existing verified binding also restarted streaming while the sensor was connected and stopped.

With no ambient reference, the overview showed 1018.50 hPa in yellow with the ABS hPa label. The trend showed the same absolute units and a yellow trace. The displayed value agreed with the raw BMP581 count conversion. The relative-pressure bar stayed inactive.

The two snapshot runs completed with matching transmitter and receiver sample totals and zero packet gaps, sample gaps, malformed frames or receiver queue drops. The SD card remained ready. The transmitter reported no valid battery voltage.

[Live overview](overview.png) · [Live trend](trend.png) · [USB result](summary.json) · [Firmware](firmware)
