# Rev 1.2 Low-Cost Fabrication

Date: 2026-12-03 (Asia/Tokyo). Budgetary comparison. No order placed.

[Configuration backup](../../03_Hardware/KiCad/Rev1/Rev1.2_Pre_Low_Cost_Config.zip) |
[KiCad DRC](Rev1.2_Low_Cost_DRC.json)

## Price And Order Options

The [JLCPCB instant quote](https://cart.jlcpcb.com/quote) showed these web prices
for five 50 x 25 mm bare boards: four layers, 0.8 mm standard FR-4, green mask,
1 oz outer and 0.5 oz inner copper, 0.30 mm minimum via drill, untented vias,
one design, single-board delivery, regular production and stack-up not specified.
No production files were sent. Prices exclude shipping, tax, stencil and assembly.
Repeat the quote for the final files and delivery country.

| Finish | Five boards (USD) | Per board (USD) |
| --- | ---: | ---: |
| Lead-free HASL | 13.10 | 2.62 |
| ENIG, default option | 24.80 | 4.96 |
| Leaded HASL | Not selectable for this quote | N/A |

Select lead-free hot-air solder levelling (HASL), the lower-priced finish
of the two available finishes compared. Difference: **USD 11.70** per
five-board order. Via covering showed USD 0.00 for the quoted untented
option. The 25 mm side is in JLCPCB's published small-side surcharge band
of 15 to 30 mm. The [surcharge guide](https://jlcpcb.com/help/article/in-what-cases-will-there-be-charged-extra)
lists USD 0.02 per board; do not add it again to the displayed price.

Use the standard order option **Not Specified**. No controlled-impedance
test service, stack-up selection surcharge, 2 oz copper, microvias, filled
or capped vias, edge plating, rush processing, or panel service was selected.
Do not treat the web price as a production DFM approval.

## Stack-Up And RF

Use the default 7628 construction as the design model, **JLC04081H-7628**,
not the 1.6 mm JLC04161H series. The [JLCPCB calculator](https://jlcpcb.com/pcb-impedance-calculator)
shows 0.77 +/- 0.10 mm finished thickness for this standard construction
in the nominal 0.8 mm order class. With Not Specified, JLCPCB can substitute
its normal construction. No impedance tolerance is ordered or guaranteed.

Board Setup uses 0.035 mm outer copper, 0.0152 mm inner copper, 0.2104 mm
7628 prepreg each side (published Dk 4.4), and a 0.25 mm FR-4 core. It keeps
L2 for continuous ground except at the antenna keep-out. L3 remains available
for power or ground. No copper zone was created or changed.

| Masked, single-ended L1 over L2, nominal 50 ohms | Width (mm) | Side gap (mm) |
| --- | ---: | ---: |
| Microstrip | 0.3586 | No nearby L1 ground |
| Grounded coplanar waveguide | 0.3058 | 0.20 on each side |

These are calculator values for the selected model, not measurements.
The preferred RF_50R routing width is 0.3058 mm. Use the uniform width
only on the feed, not on matching lands or inside the antenna keep-out.
The explicit L1 clearance rule sets a 0.20 mm minimum between RF_50 and
GND copper. It does not create the ground or hold a maximum gap. The board
has an unfilled L2 ground zone and no L1 ground zone. For coplanar routing,
place ground on both sides of the L1 feed, set the local gap to 0.20 mm and
connect the side grounds to L2. Check the gap after filling. Do not extend
ground into the antenna keep-out.

## Low-Cost Rules And Holds

- Default and minimum through via: 0.60 mm pad / 0.30 mm drill. Retain
  0.80/0.40 as an alternative. Remove the smaller via preset. Minimum
  via annular ring is 0.15 mm. Keep the 0.15 mm minimum track and copper
  clearance, 0.20 mm normal net clearance, green 0.10 mm mask web and
  existing local U6 pad-pair rule. See [JLCPCB rigid capabilities](https://jlcpcb.com/capabilities/pcb-ca-).
- The outer-layer rule keeps 0.20 mm physical clearance from untented
  vias to pads and other vias, including the same net. Check that no
  unmasked tracks approach an open via. See [JLCPCB via covering](https://jlcpcb.com/help/article/pcb-via-covering).
- HASL is not the previous ENIG finish at J3. Confirm clip contact and
  wear on the less-flat prototype finish. Keep the battery insulated from
  exposed bottom lands and vias. Confirm fine-pitch assembly at U4, U5 and
  U6 before ordering; ENIG remains the priced fallback if pad flatness or
  contact reliability requires it.
- The existing 0.8 mm references remain a legend exception. Check the
  production preview for missing print. Preserve the SW1 and H3 release holds.

## Verification

A byte comparison confirmed that only stack-up and via-covering board
settings changed, with all placement, geometry, tracks and zones preserved.
KiCad reports the same 15 board findings (one J2/C3 courtyard error and
14 warnings), 111 unrouted connections and 18 schematic parity notices.
No fabrication issue was waived and no global preference was changed.

The [RF follow-up DRC](Rev1.2_CPWG_DRC.json) has the same counts.
KiCad 10.0.8 loaded all 31 explicit net assignment patterns and both via
sizes in the active project. In Board Setup, check **Design Rules > Net
Classes** and **Design Rules > Pre-defined Sizes**. A scratch test reported
the named coplanar rule at a 0.190 mm L1 gap. The active PCB and project
files match the backup byte for byte; only the custom rules changed in
this follow-up.
