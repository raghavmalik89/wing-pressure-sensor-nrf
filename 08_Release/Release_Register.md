# Release register

| Revision | Date (Asia/Tokyo) | Active native baseline | Disposition |
| --- | --- | --- | --- |
| Rev 1.3 | 2026-12-06 | 03_Hardware/KiCad/Rev1/Wing_Rev1.kicad_pro and the same-stem PCB/schematic | Ready for human manufacturing approval. No upload or order before approval. |

See the [pre-release report](Rev1.3/Wing_Rev1.3_PreRelease_Report.pdf) and
[SHA-256 manifest](Rev1.3/Checksums_SHA256.csv).

Use the [combined PCB and top stencil ZIP](Rev1.3/Wing_Rev1.3_JLCPCB_With_Top_Paste.zip)
for the JLCPCB combined quote. Use the [bare-board ZIP](Rev1.3/Wing_Rev1.3_JLCPCB.zip)
for boards only and the [top stencil ZIP](Rev1.3/Wing_Rev1.3_Top_Stencil.zip)
for a separate stencil order.

The outline is an exact 60.000 x 25.000 mm closed CAD and Gerber
centerline. Final checks found no ERC or DRC errors, no open connections,
and no parity issues. All CAM payloads were rendered and inspected.
See the [CAM layer plots](Rev1.3/Verification/20261206_Final_Approval/CAM_Contact.png).

The human engineer accepted the seven bottom-silkscreen clipping
warnings: the decorative polygon, TP7 GND, TP10 SDA, TP11 SCL,
TP20 UART_TX, TP21 UART_RX and TP22 CHG_TS. The ten previously verified
library warnings remain. Two text-height warnings require human
disposition: the unchanged 0.8 mm CHG_TS and GND markings are now
non-reference legend and fall below the 1.0 mm rule. No warnings were
suppressed.

Use external charging only. The default stencil and BOM omit the charger
and optional clock. Do not rely on native DNP flags alone. Get assembler
acceptance of the exposed pad via and stencil process before assembly.

The [archive index](Archive/Rev1.3_PreRelease/Archive_Index.csv) records
each historical item moved or copied. Files used by historical links and
scripts remain at their original locations.
