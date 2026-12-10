# Rev 1.2 Functional Grouping

Date: 2026-12-03 (Asia/Tokyo). Final placement and routing remain with the human engineer.

[Active PCB](../../03_Hardware/KiCad/Rev1/Wing_Rev1.kicad_pcb) |
[Editable checkpoint](../../03_Hardware/KiCad/Rev1/Rev1.2_Pre_Grouping.kicad_pcb) |
[Functional block image](../../03_Hardware/KiCad/Rev1/Rev1.2_Functional_Blocks.png) |
[DRC report](Rev1.2_Functional_Grouping_DRC.json)

## Changes

- Edited the existing board in place. Replaced loose footprint references with native footprint fields. Each footprint has one native silkscreen reference and one fabrication reference. Where a 1.0 mm reference did not fit on silkscreen, it is hidden and shown in the assembly image.
- Attached the battery connector polarity mark to J2 and pad numbers to J3. Board revision, serial number and mechanical guide labels remain board items.
- Created 11 unlocked native groups. The MCU and RF, MCU supply/DC-DC, high- and low-frequency clocks, pressure, accelerometer, battery power, divider, shared communication, user interface and programming groups can move separately. Use **Enter Group** to edit one footprint without moving the others. See [KiCad Groups](https://docs.kicad.org/10.0/en/pcbnew/pcbnew.html#pcb-groups).
- Moved R10 by 1.00 mm towards the upper straight edge to align it with R9. The common divider node faces across their adjoining lands. No other footprint moved or changed orientation.
- The outline, mounts, bottom programming pads, antenna rule areas, pressure inlet datum, J2 orientation and plug reserve are unchanged. Preserve those constraints when moving groups. The grouping pass does not verify physical fit.

## Sensor Datum

In the top view, the nose is left and J2 is at the rear. U6 remains on the
top side at 0 degrees, with pin 1 at the upper end of its left pad row.
Using [ST Figure 2](https://www.st.com/resource/en/datasheet/lis2dw12.pdf#page=4),
sensor +X points towards the lower long edge, +Y towards the rear and +Z
out of the component side. Recheck the mapping after final placement and
confirm the reported signs by a gravity test on the prototype.

## Verification And Holds

Checked all 54 footprints after saving and reopening the PCB. Native fields,
pads and graphics followed footprint moves. Representative U4, J2 and J3
rotation and flip tests passed. Each group moved independently in a
temporary in-memory check. Footprint identities and pad-to-net assignments
match the checkpoint. No tracks or vias were added. No schematic or bill
of materials changed.

KiCad 10.0.8 reports zero design-rule violations, 111 unrouted connections
and three unchanged schematic parity notices: the PCB-only U5 footprint
and two missing SW1 pads. SW1 remains a body reserve until the measured
land pattern is available. Final clip, battery and inlet fit are open.
The previous STEP is a placement checkpoint and does not show the R10 move.
