# Rev 1.2 JLCPCB Configuration

Date: 2026-12-03 (Asia/Tokyo). The human engineer owns placement and routing.
This configuration is not a fabrication release.

[Project](../../03_Hardware/KiCad/Rev1/Wing_Rev1.kicad_pro) |
[Custom rules](../../03_Hardware/KiCad/Rev1/Wing_Rev1.kicad_dru) |
[Configuration backup](../../03_Hardware/KiCad/Rev1/Rev1.2_Pre_JLCPCB_Config.zip) |
[Baseline DRC](Rev1.2_Pre_JLCPCB_DRC.json) |
[Configured DRC](Rev1.2_JLCPCB_DRC.json)

## Manufacturing Constraints

Use JLCPCB standard FR-4, four copper layers, 0.8 mm finished thickness,
electroless nickel immersion gold (ENIG), green solder mask, nominal 1 oz
outer copper, 0.5 oz inner copper and conventional through vias. Use a routed
outline, not V-cut at the 0.30 mm copper setback.

| Item | Project setting or release check | JLCPCB published basis |
| --- | --- | --- |
| Track and copper | 0.15 mm minimum track and copper clearance; 0.25 mm default track and 0.20 mm default net clearance | 0.09 mm track/space for 1 oz multilayer; 0.15 mm different-net surface-mount pad spacing |
| Routed edge | 0.30 mm to copper | 0.20 mm minimum; V-cut requires 0.40 mm |
| Via geometry | 0.60 mm diameter, 0.30 mm drill, 0.15 mm radial annular ring; no blind, buried or microvias | Published standard multilayer minimum is 0.25/0.15 mm diameter/drill; preferred diameter minus drill is at least 0.15 mm |
| Drill spacing | 0.25 mm minimum edge-to-edge; 0.45 mm pad hole to pad hole | 0.20 mm via hole spacing, 0.45 mm pad hole spacing |
| Hole to copper | 0.25 mm general, 0.30 mm plated-pad hole to other net copper; 0.20 mm minimum ring for plated through-hole component pads | 0.20 mm via hole or non-plated hole to track; 0.28 mm minimum plated hole to track, 0.30 mm on inner layers; 0.20 mm recommended multilayer plated-pad ring |
| Mask | Use 0 mm expansion (confirmed on the board); 0.09 mm minimum opening-to-other-copper configured in project. Check for a 0.10 mm minimum web in the plotted mask. | 1:1 apertures supported; 0.09 mm to neighbouring traces; 0.10 mm minimum web for green 1 oz |
| Legend | 1.0 mm minimum text height, 0.15 mm stroke and 0.15 mm to pads. New project legend text and line defaults use the stated sizes. | 1.0 / 0.15 / 0.15 mm respectively |

[JLCPCB rigid board capabilities](https://jlcpcb.com/capabilities/pcb-ca-).
KiCad stores the mask web, finish and physical stack-up in the PCB file.
The current board has a 0 mm mask web setting. When preparing a fabrication
release, set or verify the 0.10 mm web in Board Setup and inspect the exported
mask; KiCad can merge openings rather than flag an undersized web. Preserve
the intentional shared opening at U5. Verify exposed ENIG lands at J3.
The only U6 allowance is 0.15 mm between two front copper surface-mount
pads of the accepted U6 footprint. It does not apply to tracks or other parts.

## Net Classes

All classes use 0.20 mm clearance and the same 0.60 / 0.30 mm through-via
default. Widths are routing defaults, not current or impedance guarantees.

| Class | Nets | Width (mm) |
| --- | --- | ---: |
| Default | General signals and all unassigned nets | 0.25 |
| Power | GND, VBAT, SYS_IN, VDD, PRESS_IOV, PRESS_V | 0.30 |
| I2C | SCL, SDA | 0.25 |
| SWD | SWCLK, SWDIO, nRESET | 0.25 |
| Crystals | XC1, XC2, XL1, XL2 | 0.18 |
| Internal DC-DC | DCC, DCDC_MID, DEC1, DEC3, DEC4 | 0.25 |
| RF | ANT_RF, RF_50, RF_TUNE_IN, RF_TEE, ANT_FEED | 0.20 |

An L1 rule gives RF_50 a provisional 0.23 mm preferred width. Match the
[Nordic QFAA reference](https://docs.nordicsemi.com/r/bundle/ps_nrf52832/page/ref_circuitry.html)
at the oscillator, DC/DC loop and MCU radio launch. Match the
[Johanson antenna reference](https://www.johansontechnology.com/docs/3827/Antenna-2450AT18A0100001E-Rev4.0.pdf#page=3)
at the antenna, matching network and keep-out. Do not apply the uniform line
width through a component land, launch or keep-out.

## Stack-Up And RF Feed

The [JLCPCB stack-up service](https://jlcpcb.com/impedance) returned enabled
0.8 mm, four-layer, 1 oz outer and 0.5 oz inner options for 7628, 3313, 2116B,
1080, 1080A, 2116, 7628A, 7628B and 2116A. The 7628 option was the default.
Select **JLC04081H-2116B** for design calculations because it gives a close L2
reference and a practical feed width. Request this exact construction if
ordering to this geometry. Do not use the default no-requirement stack-up
as a substitute.

| Layer | Function | Nominal material thickness |
| --- | --- | --- |
| L1 | Components, radio frequency (RF), signals | 0.035 mm copper |
| L1 to L2 | One ply 2116 prepreg | 0.1164 mm; published relative permittivity 4.16 |
| L2 | Continuous ground except the antenna keep-out | 0.0152 mm copper |
| L2 to L3 | FR-4 core | 0.4500 mm |
| L3 | Power and secondary signals | 0.0152 mm copper |
| L3 to L4 | One ply 2116 prepreg | 0.1164 mm |
| L4 | Ground, secondary signals and programming pads | 0.035 mm copper |

First-pass **50 ohm grounded coplanar waveguide** on L1 over L2:
**0.23 mm track width, 0.20 mm edge-to-edge gap on each side, 0.1164 mm
dielectric height and 0.035 mm nominal copper**. Solved for width with the
[Ghione/Naldi grounded-line model and finite-thickness correction](https://scikit-rf.readthedocs.io/en/latest/_modules/skrf/media/cpw.html#CPW.analyse_quasi_static):
with the above inputs the model gives 0.2308 mm for 50 ohms. This is a
quasi-static estimate without solder mask, etch shape, ground-via fence or
launch models. The [JLCPCB calculator guide](https://jlcpcb.com/help/article/user-guide-to-the-jlcpcb-impedance-calculator)
uses 1.6 mil (0.04064 mm) effective outer copper and a mask/etch model.
Confirm the final **masked** 50 ohm width in the calculator or with JLCPCB
engineering on this exact construction before freezing the feed.
The physical stack-up is specified here, not written into the protected board.

## KiCad Preferences

The project files carry the rules, classes, and text defaults. Application
preferences and personal project settings were not changed.
In PCB Editor use millimetres, 45-degree rotation increments, and placement
grid presets of 0.25, 0.10, 0.05 and 0.025 mm. Use 0.10 or 0.25 mm for ordinary
placement. Enable footprint pad and anchor snapping. Select Shove mode and
45-degree routing in the interactive router. Enable schematic-to-PCB and
PCB-to-schematic selection/highlight cross-probing. Use readable reference
locations or the assembly drawing rather than reducing legend size.
Back up global preferences and obtain approval before applying global changes.
See the [KiCad PCB Editor manual](https://docs.kicad.org/10.0/en/pcbnew/pcbnew.html).

## Verification

KiCad 10.0.8 loaded the net classes. DRC changed from eight U6 copper clearance
errors to **zero copper clearance errors**. It reports 31 existing legend
height warnings and 32 stroke-width warnings. The 111 unrouted connections are
unchanged and separate from fabrication-rule results. Schematic parity still
reports the PCB-only U5 footprint assignment and the two missing SW1 contacts.
No annotations, routing or artwork were changed to clear warnings.

The board SHA-256 before and after configuration is
`E6F32190B981CDEB2A55E64402B133E66778E2FFABCEE5AFFF5BEF4F004D1E30`.
All schematic file hashes also match. Positions, orientations, geometry,
routing and connectivity are therefore unchanged.
