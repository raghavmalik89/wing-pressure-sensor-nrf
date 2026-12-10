# Rev 1.2 Silkscreen Review

Date: 2026-12-03 (Asia/Tokyo). Manual assembly with a microscope.

[Top plot](../../03_Hardware/KiCad/Rev1/Rev1.2_Silkscreen_top.png) |
[Bottom plot](../../03_Hardware/KiCad/Rev1/Rev1.2_Silkscreen_bottom.png) |
[DRC report](Rev1.2_Silkscreen_DRC.json) |
[Editable checkpoint](../../03_Hardware/KiCad/Rev1/Rev1.2_Pre_Silkscreen.kicad_pcb)

- All 54 native footprint references are visible: 51 on the top and three on
  the bottom. Each uses nominal 0.8 x 0.8 mm text and a 0.15 mm stroke.
  Reference fields move with their footprints. There are no detached copies.
- Selected fields are rotated for clearance. C33 is offset by about 1.5 mm
  from the component body because of the nearby pads. Use the functional
  placement drawing to disambiguate that location during assembly.
- Removed one interfering passive outline stroke each at C31, C50 and C52.
  No pads or courtyard geometry changed. Retained pin 1, polarity, clip
  numbers, board revision and serial number marks.
- The 0.8 mm height is a local exception for footprint references. The
  0.15 mm silkscreen-to-pad clearance and the 1.0 mm height rule for other
  legend text remain. JLCPCB lists a 1.0 mm legend capability. Check that
  its production preview preserves the smaller references before ordering.

KiCad reports no silkscreen clearance or overlap violations. Three library
comparison warnings are due to the intentional outline edits at C31, C50
and C52. They were not suppressed. The 111 unrouted connections and three
schematic parity notices are unchanged.

The native board was saved, reopened and compared with the checkpoint.
Footprint placement, orientation, group membership, board outline, pad
geometry and pad nets were unchanged. No tracks or vias were added. The
schematic and bill of materials were not edited.
