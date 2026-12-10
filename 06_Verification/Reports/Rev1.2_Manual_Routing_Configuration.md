# Rev 1.2 Manual Routing Configuration

Date: 2026-12-03 (Asia/Tokyo). This is not a fabrication release.

[Original configuration and PCB](../../03_Hardware/KiCad/Rev1/Rev1.2_Pre_Manual_Routing_Config.zip) |
[Before DRC](Rev1.2_Pre_Manual_Routing_DRC.json) |
[After DRC](Rev1.2_Manual_Routing_DRC.json)

## Fabrication And Stack-Up

Select JLCPCB standard FR-4, ENIG, green solder mask, four layers, nominal
0.8 mm order thickness, 1 oz outer and 0.5 oz inner copper. Use mechanically
drilled through vias and a routed outline. The [JLCPCB calculator](https://jlcpcb.com/pcb-impedance-calculator)
lists JLC04081H-7628 and JLC04081H-3313 as standard constructions in that
order class. Controlled-impedance results also list 7628A, 7628B, 2116,
2116A, 2116B, 1080 and 1080A under the JLC04081H prefix. Do not assume a
no-requirement order uses the selected construction.

Use **JLC04081H-2116B**. The calculator lists **0.78 +/- 0.10 mm** finished
thickness for this construction in the 0.8 mm class. The board nominal
thickness is still 0.8 mm. Board Setup records:

| Layer or material | Thickness (mm) | Allocation or property |
| --- | ---: | --- |
| L1 | 0.0350 | Components, RF, critical signals and local power |
| 2116 prepreg | 0.1164 | RC54%; calculator dielectric constant 4.58 |
| L2 | 0.0152 | Dedicated ground reference except the antenna keep-out |
| Nan Ya NP-155F FR-4 core | 0.4500 | JLCPCB general core dielectric constant 4.6; confirm if needed for internal impedance |
| L3 | 0.0152 | Power and ground fill, subject to review |
| 2116 prepreg | 0.1164 | Same construction as L1 to L2 |
| L4 | 0.0350 | Secondary signals, programming and ground; battery connection allocation is for review |
| Green mask, each side | 0.01524 | 0.6 mil over copper in the calculator guide; dielectric constant 3.8 |

The stack table uses the listed foil thickness. The [calculator guide](https://jlcpcb.com/help/article/user-guide-to-the-jlcpcb-impedance-calculator)
uses effective external copper of 1.6 mil (0.04064 mm) and models mask
and etch. Do not force the listed material thicknesses to sum to the
nominal order thickness. Exact loss tangent for this construction was not
specified by the calculator. J2 remains on L1. No placement or copper
zones were added, moved, changed or refilled.

## 50 Ohm Feed

JLCPCB calculator results for masked, single-ended 50 ohm traces on L1
with L2 as reference, using JLC04081H-2116B:

| Geometry | Trace width (mm) | L1 side gap (mm) |
| --- | ---: | ---: |
| Microstrip | 0.1814 | Not applicable. Do not add close coplanar ground. |
| Grounded coplanar waveguide | 0.1707 | 0.20 on each side (calculator display 0.1999) |

Both use 0.1164 mm dielectric height, dielectric constant 4.58 and
0.035 mm listed outer copper. The project uses the coplanar width as the
RF_50R routing default. Confirm ground geometry and impedance tolerance with the
fabricator at order review. Do not apply this width to the matching lands
or antenna keep-out. Use the Nordic QFAA and Johanson reference layouts
linked in the [placement review](Rev1.2_Placement_Review.md).

## Rules And Routing Sizes

All dimensions are in mm. Compare with [JLCPCB fabrication capabilities](https://jlcpcb.com/capabilities/pcb-ca-).

| Rule | Configured value and note |
| --- | --- |
| Copper | Track minimum 0.15, copper clearance minimum 0.15, net clearance 0.20. JLCPCB lists 0.09 mm 1 oz multilayer track/space and 0.15 mm different-net SMD pad spacing. |
| Via | Minimum diameter/drill 0.45/0.20; annular ring 0.125. 0.20 is the published preferred minimum drill and 0.45 meets the preferred diameter margin and the published low-cost threshold for this drill. |
| Hole spacing | 0.25 via hole-to-hole; 0.20 via hole to unrelated copper; 0.45 pad-hole spacing; 0.30 non-plated through-hole (NPTH) to copper. The plated component pad rule remains 0.30 to other copper. |
| Edge setback | 0.30 copper to routed edge. Do not use this allowance for V-cut. |
| Mask | 0.10 web, zero expansion, 0.09 to neighbouring copper. Through vias are tented on both sides by default, not plugged or filled. Keep J3 lands exposed. |
| Legend | 0.15 stroke and 0.15 pad clearance. Footprint references retain their approved 0.8 mm text. JLCPCB publishes 1.0 mm; verify the production preview. |
| U6 | Keep the 0.15 mm exception only for pad pairs on the accepted LIS2DW12 footprint. It does not lower pad-to-track spacing. No other fine-pitch exception was added. The existing U5 shared mask opening remains. |

Preset track widths: 0.15, 0.20, 0.25, 0.30, 0.40, 0.50, 0.75 and 1.00.
Preset vias: 0.45/0.20 (default), 0.60/0.30 and 0.80/0.40.
Blind, buried and microvias remain disallowed by the custom rule.

## Net Classes

These are preferred routing widths, not mandatory geometry. The global
minimum remains mandatory. KiCad checked all 31 explicit names against
Rev 1.2 and the loaded PCB. `Default` is KiCad's required fallback and
uses the same 0.20 mm width as SIGNAL.

| Class | Width (mm) | Nets |
| --- | ---: | --- |
| SIGNAL | 0.20 | GND, ACC_INT, BUTTON_N, LED_N, LED_A, PRESS_INT, VBAT_ADC |
| I2C | 0.20 | SDA, SCL |
| SWD | 0.20 | SWDIO, SWCLK, nRESET |
| XTAL | 0.15 | XC1, XC2, XL1, XL2 |
| DECOUPLING | 0.25 | DEC1, DEC3 |
| DCDC | 0.25 | DCC, DCDC_MID, DEC4 |
| SENSOR_PWR | 0.25 | PRESS_IOV, PRESS_V |
| VDD | 0.40 | VDD |
| BATTERY_PWR | 0.50 | VBAT, SYS_IN |
| RF_MATCH | Reference geometry | ANT_RF, ANT_FEED, RF_TUNE_IN, RF_TEE; inherits the generic width selector until the reference is applied |
| RF_50R | 0.1707 | RF_50; preferred on the uniform L1 coplanar segment only |

Use **Net Class Sizes** and through-via transitions. Metric display, user
grid presets (0.10, 0.05 and 0.025 mm), Shove, 45-degree routing and
Remove Redundant Tracks are editor preferences, not portable rules in this
KiCad project. Set them interactively as needed. Global and personal
project preferences were not changed.

## Verification

Only the physical stack-up and mask web changed in the native board;
all bytes outside those settings match the backup. KiCad reads 55 footprints,
four existing zones or rule areas and no routed tracks. The schematic and
electrical connectivity did not change.

KiCad 10.0.8 loaded the custom rules. The result is 15 board findings:
one J2/C3 courtyard error, seven footprint-library notices and seven
silkscreen warnings (five overlaps and two hole/mask conflicts at H1 and H2).
These items were already present. No new copper, drill or mask-web
violation was reported. There are 111 expected unrouted connections and
18 separate schematic parity notices, including the unresolved SW1 contacts.
Do not release with unresolved fit, parity or fabrication checks.
