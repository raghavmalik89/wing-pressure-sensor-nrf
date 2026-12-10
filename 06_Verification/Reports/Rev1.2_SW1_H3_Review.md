# Rev 1.2 SW1 and H3 Review

Date: 2026-12-03 (Asia/Tokyo). Do not fabricate this revision.

[Active PCB](../../03_Hardware/KiCad/Rev1/Wing_Rev1.kicad_pcb) |
[Native checkpoint](../../03_Hardware/KiCad/Rev1/Rev1.2_Pre_SW1_H3.kicad_pcb) |
[Switch footprint](../../03_Hardware/KiCad/Rev1/WingRev1.pretty/SW_Tactile_3.50x3.00mm_4Pad_Provisional.kicad_mod) |
[Mechanical model](../../05_Mechanical/Rev1/fit.scad)

## SW1

The footprint uses the dimensions in the engineering request. No separate
manufacturer drawing or contact diagram was available in the session.
The switch stays at (45.725, 12.500) mm and 180 degrees. Its reference
text position is unchanged. The schematic retains logical pin 1
(`BUTTON_N`) and pin 2 (`GND`). The former PCB placeholder had no pads.
The new PCB pads have temporary physical IDs and no nets.

Board top view, with the nose on the left:

| | Left | Right |
| --- | --- | --- |
| Upper row | D | C |
| Lower row | B | A |

Use a continuity meter or provide the manufacturer's contact diagram.
Identify which terminals are common with the switch released. Identify
which terminal groups join when it is pressed. Do not assign `BUTTON_N`
or `GND` to lands until the two contact groups are confirmed.

## H3

A provisional board-only 2.2 mm non-plated hole uses the H1/H2 footprint.
The centre is (47.700, 16.250) mm from the nose and upper straight edge.
Use a nominal 4.4 mm diameter head and boss envelope for this fit check.
This is a size reserve, not a fastener selection.

| Check | Calculated result |
| --- | --- |
| Right board edge | 2.30 mm from centre; 0.10 mm outside the head reserve. |
| SW1 and J2 | About 0.06 mm nominal clearance to each body. The head reserves are smaller than the checked courtyards. This does not allow for tolerances or tools. |
| Cable and programming clip | About 2.4 mm to the existing cable guide and 9.0 mm to the existing clip guide. These guides are nominal; check against the actual plug, lead and clip. |
| Battery and enclosure | The pack projection contains the whole H3 boss envelope. A boss under H3 intersects the pack and its insulation, and falls in the hatch region. No H3 boss was added to the enclosure base. The model shows the collision envelope only. |

## Verification

The byte comparison confirms that only the SW1 footprint block and the new
H3 footprint block differ. Other board data, including reference text
positions outside SW1, groups, RF rule areas and existing nets, is unchanged.
The schematic and BOM were not edited. No tracks or vias were added.

[Baseline DRC](Rev1.2_Pre_SW1_H3_DRC.json) |
[Updated DRC](Rev1.2_SW1_H3_DRC.json)

There are three new board violations: H3 courtyard overlap with SW1, H3
courtyard overlap with J2, and the H3 drill opening clips the existing
`SYS_IN` silkscreen. Schematic parity adds one notice for the PCB-only SW1
footprint assignment; the two unresolved switch connections were already
present. The 111 unrouted items are unchanged. No existing violations
were waived. OpenSCAD rendering and physical fit were not run.

Do not release H3 at this location without resolving the battery, fastener
and label conflicts. Do not release SW1 without the physical contact mapping.
