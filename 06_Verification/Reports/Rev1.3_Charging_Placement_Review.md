# Rev 1.3 charging placement review

Scope: charging components only. Keep all other placement, pads, copper,
zones and existing groups as saved. No routing added.

| Native group | Members |
| --- | --- |
| 12 USB-C and CC | J1, R60, R61 |
| 13 Charge IC and power | U1, C60, C61, R62, R63, R65 |
| 14 Charge status | D4, R64 |
| 15 Pack temperature | TP22, TP23 |

J1 retains the engineer's rear-edge position at (156.800, 112.500 mm).
R60 retains the saved placement beside the CC1 pin. Place the charger
above J1. Set C60 and C61 beside the IN and OUT pins, with approximately
1.5 and 1.7 mm pad-centre separation respectively. Put R65 near J2.
Keep both temperature pads accessible from the top.

Verified 13 native silkscreen references at 0.8 x 0.8 mm with a 0.15 mm
stroke. Values are hidden. References remain independently editable.
Scratch checks verified footprint translation, rotation and flip, and
translation of all four groups. Pads, fabrication and courtyard graphics
remain part of the footprints. Existing standalone board graphics were
not changed.

KiCad design rules check (DRC) reports the same 21 violations as before,
with the same affected objects, and 109 unconnected items. The existing
R60 library mismatch remains. Duplicate C59, TP20 and TP21 footprints
are outside the charging scope and were not changed. Confirm the intended
duplicates before the next schematic-to-PCB update. The thermistor
connection remains an open schematic check; do not enable charging.
