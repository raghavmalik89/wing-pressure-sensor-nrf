# Rev 1.2 Placement Review

Date: 2026-12-03 (Asia/Tokyo). Placement only. Not for fabrication or flight.
This report records the placement checkpoint before the
[JLCPCB manufacturing rules](Rev1.2_JLCPCB_Configuration.md).

[KiCad PCB](../../03_Hardware/KiCad/Rev1/Wing_Rev1.kicad_pcb) |
[Top](../../03_Hardware/KiCad/Rev1/Rev1.2_Placement_top.png) |
[Bottom](../../03_Hardware/KiCad/Rev1/Rev1.2_Placement_bottom.png) |
[Top assembly drawing](../../03_Hardware/KiCad/Rev1/Rev1.2_Assembly_top.svg) |
[Assembly STEP](../../03_Hardware/KiCad/Rev1/Rev1.2_Placement.step) |
[OpenSCAD fit model](../../05_Mechanical/Rev1/fit.scad) |
[Preliminary checkpoint](../../03_Hardware/KiCad/Rev1/Rev1.2_Preliminary_Placement.zip)

## Physical Checks

The human engineer accepted the schematic and confirmed the stocked six-pin
clip, horizontal SH battery connector and tactile switch. This closes the
physical component checks. The project does not contain the detailed switch
land measurements or a measured clip service envelope.

| Item | Placement disposition |
| --- | --- |
| J2, 1.00 mm SH | Rotate the accepted side-entry footprint 180 degrees on the top side. The connector now faces inboard. Pad 1 is VBAT; pad 2 is GND. Pack protection, plug reach and cable bend are separate checks. |
| J3, programming clip | Use the approved signal order. The new pad setback, jaw depth and fitted contact are not physically verified on this board. |
| SW1, tactile switch | Reserve a 4 x 3 x 2 mm body. Transfer the verified four-pad dimensions and contact map before assigning copper. |
| U5, BMP581 | Board carries the ten-pad land pattern for Bosch 0 273 017 025. Check the stocked part marking or reel code and pin 1 before approval. The schematic footprint field remains unchanged. |
| Other fitted parts | The board uses Rev 1.2 library assignments. Exact stocked Y1 and remaining candidate part-to-footprint checks are open. No blanket claim of physical fit. |

## Board And Clearance

- Outline: 50 x 25 mm, four true 3 mm corner arcs, 0.8 mm thick, two 2.2 mm non-plated holes. Electroless nickel immersion gold (ENIG) is specified for fabrication. All fitted electronics are on top. No tracks, copper fills or vias. TP10 (SDA) and TP11 (SCL) are on the bottom, outside the clip reserve. Remove the pack for probe access.
- L1: components, radio frequency (RF) and critical signals. L2: continuous ground except the antenna rule area. L3: power and secondary signals. L4: ground, secondary signals and programming. Get the manufacturer's four-layer stack-up before calculating impedance or setting routing rules.
- AE1 is at the nose. The 6.5 x 6.5 mm corner rule area blocks fills and vias; below L1 it also blocks routing and pads. Reserve L1 for the antenna feed and its lands only in that area. The separate 12 mm nose zone excludes the pack, wiring and hardware. Review ground continuity, antenna geometry beside the rounded edge and unobstructed feed against the [Nordic QFAA layout](https://docs.nordicsemi.com/r/bundle/ps_nrf52832/page/ref_circuitry.html) and [Johanson evaluation board, p. 3](https://www.johansontechnology.com/docs/3827/Antenna-2450AT18A0100001E-Rev4.0.pdf#page=3).
- C40 is next to U4 ANT (30) and VSS (31). The RF components form a short chain from U4 through L3, R30, C41 and L5 to AE1, with L4 at the feed junction. TP17 is about 2 mm from the antenna-side land of R30. It adds no permanent RF signal branch.
- U5 is 2.38 mm from the lower board edge, about 16 mm from U4 and 23 mm from U2 (body centres). Reserve a short indirect inlet from the sidewall into a plenum. Do not aim outside airflow at the sensor port. Check the baffle, seals and pressure response separately. Keep mounting loads off U6. SW1 and D3 are under their lid provisions.
- The footprint bounding-box check found no overlap, out-of-outline placement, or top component in the assumed clip and cable reserves. The smallest courtyard gap is about 0.11 mm near C40. This is not tool clearance. Review hand assembly and rework in the radio group.
- Top and bottom silkscreen references use 0.8 mm nominal characters and 0.12 mm strokes where space permits. Retain J2 polarity, J3 numbering, board revision and serial space. Use the assembly drawing for references that do not fit on silkscreen. Check the selected fabricator's silkscreen limits before release.

### Critical Placement Associations

| Group | Intended connection |
| --- | --- |
| U4 supply | C30 to VDD pin 13; C31 to VDD pin 36; C32 to VDD pin 48. |
| U4 internal regulators | C33 to DEC1 pin 1; C34 to DEC3 pin 33; C35 to DEC4 pin 46. L1 starts at DCC pin 47. L2 returns the converter chain to DEC4. Keep these ground returns short. |
| U4 oscillators | Y1 pads 1 and 3 to U4 XC1/34 and XC2/35, with C36 and C37 respectively. Y2/C38/C39 are not fitted. Verify trace geometry and return paths before routing. |
| U2 regulator | C3 to input pin 3 and C4 to output pin 2. Ground is pin 1. |
| U5 pressure sensor | R52/C50 feed VDD on pin 10. R54/C51 feed VDDIO on pin 1 and CSB on pin 6. |
| U6 accelerometer | C52/C54 provide local bypass for pins 9 and 10 on the shared VDD net. C53 is local bulk capacitance. |

The [Bosch drawing, figures 29 to 32](https://www.bosch-sensortec.com/media/boschsensortec/downloads/datasheets/bst-bmp581-ds004.pdf#page=68)
uses a package-bottom view. The board footprint mirrors that view. Pins 1 and 2
are at X=-0.7625 mm and pins 6 and 7 at X=+0.7625 mm. The top and bottom rows
are at Y=-0.7625 mm and Y=+0.7625 mm respectively. The minimum nominal copper gap
is 0.20 mm. The 2.2 mm square shared mask opening is intentional and allowed at
U5 only. Keep copper traces and vias from under the body except for necessary
pad escape. Review the shared opening, paste and assembly process with the assembler.

## Programming And Battery Fit

CAD coordinates use the board nose and straight upper edge as X=0 and Y=0.
The board file adds 100 mm to X and Y. The STEP origin is the board datum.

| Check | Nominal result or hold |
| --- | --- |
| J3 bottom view | With the clip edge up, left to right: 1 VTref (VDD), 2 GND, 3 SWDIO, 4 SWCLK, 5 nRESET, 6 GND. Mirrored relative to the top view. Numbered bottom silkscreen. |
| J3 lands | Six 1.5 x 2.5 mm exposed lands, 2.54 mm pitch and 12.70 mm span. No paste or fitted connector. The provisional centre setback is 1.80 mm; the nominal copper-to-edge gap is 0.55 mm. Check contact with a blank or coupon. |
| J3 access | Reserve X=28.5 to 46.2 mm and 5.2 mm inboard on both sides. No component or fastener is in this reserve. The pack overlaps it and must be removed. The closed shell leaves only 0.7 mm at the straight board edge. The fit model shows a proposed removable side-service relief in its open view. Check actual jaw length, height and access before fixing the port. |
| J2 cable route | Reserve X=35.6 to 43.1 mm, Y=13.25 to 25 mm. The plug enters from the inboard side. Turn the lead toward the lower long edge, then down to the pack. The closed wall leaves only 0.7 mm beyond the straight edge. Do not assume that is enough for the wire bend. Dry-fit the plug and allow an enclosure relief if needed. If that path fails, review a rounded PCB cutout as a separate change; no cutout or bottom-side header was added. |
| Pack and mounts | 35 x 22 x 7.5 mm, X=17 to 52 mm, centered under the PCB. The pack extends 2 mm beyond the board rear. The nose clearance is 5 mm and the distance from the nominal boss boundary is 0.30 mm. Retain the hole centres (14.5, 3.0) and (14.5, 22.0) mm for this review. Check boss diameter, support stiffness and actual pack tolerance before freezing them. |
| Shell and hatch | Provisional shell: 58 x 29 x 15.5 mm with 1.3 mm walls. Minimum calculated board-to-sidewall gap is about 0.29 mm. Hatch opening: 35.8 x 22.8 mm; nominal lateral clearance is 0.40 mm per side. Provide a removable hatch, finger or tool access, plug withdrawal room and wire slack. Keep the hook-and-loop attachment clear of the service panels. No USB-C opening. |
| Pack insulation | Nominal pack-to-PCB vertical gap: 0.50 mm. A proposed 0.20 mm continuous insulating barrier leaves 0.30 mm before tolerances. Cover J3, TP10 and TP11. Protect the pouch from exposed lands and sharp features. Do not rely on solder mask or this nominal gap alone. Confirm pack tolerance, barrier retention and compression on a mock-up. |
| Cover height | A 3.2 mm top envelope leaves 0.70 mm to the inner lid at nominal dimensions. Use actual component and actuator heights before release. |

## Verification And Stop

KiCad 10.0.8 matched 167 pad-to-net entries to the accepted XML netlist. The
schematic files are byte-for-byte unchanged. Schematic parity reports the
board-only U5 footprint assignment and the two missing SW1 contacts.
The placement design-rule check reports eight U6 pad gaps of 0.15 mm against
the 0.20 mm project default and 111 unrouted items. It reports no board-edge,
courtyard or silkscreen violations. No fabricator is recorded as selected.
Confirm U6 copper and solder-mask capability with the selected fabricator
before approving a local rule or making a footprint change. The global rule is
unchanged.

The STEP contains the board and available library package models. The exact
U4 model is absent from the installed library. U5 has a verified drawing-based
land pattern, but no verified solid model. SW1 has no verified land pattern or
solid model. OpenSCAD shows representative bodies for these parts. The test pads and J3
have no solid models. Stock package models are provisional for unverified parts.
Y2, C38 and C39 models are intentionally omitted. The STEP does not include the
battery, clip, harness, enclosure or fasteners. The two envelope STL meshes passed
closed-mesh and size checks. OpenSCAD rendering and a physical fit were not run.

Review component access, the actual clip and battery, and the RF reference geometry
before authorising routing. Do not release the board with provisional lands or
unresolved fabrication clearances.
