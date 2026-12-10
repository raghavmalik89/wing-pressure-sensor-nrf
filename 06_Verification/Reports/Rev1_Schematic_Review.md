# Rev 1 schematic review

External-charge research prototype. Not released for layout, purchase or flight.
Open the [KiCad project](../../03_Hardware/KiCad/Rev1/Wing_Rev1.kicad_pro),
[Rev 1.2 schematic PDF](../../03_Hardware/KiCad/Rev1/Wing_Rev1.2.pdf), and
[consolidated BOM](../../03_Hardware/KiCad/Rev1/Assembly_BOM.csv).

The human [Rev 1.a PDF](../../03_Hardware/KiCad/Rev1/Wing_Rev1.a.pdf) and
[editable archive](../../03_Hardware/KiCad/Rev1/Wing_Rev1.a_KiCad.zip) were saved
before AI edits. Rev 1.1 uses sheet-local labels for XC1, XC2, XL1 and XL2.
It preserves the human layout. The netlist comparison found no electrical or
population difference. Rev 1.1 ERC has zero errors and the two expected
erratum 138 warnings.

Rev 1.2 is the accepted schematic baseline as of 2026-12-03. It supersedes the
[Rev 1.1 editable archive](../../03_Hardware/KiCad/Rev1/Wing_Rev1.1_KiCad.zip).
Rev 1.2 adds J3 pad 6 to GND and the provisional six-pad land pattern. The SW1
value field records the stocked switch body size; the circuit is unchanged.
The approved order is VTref, GND, SWDIO, SWCLK, nRESET and GND. See the
[placement review](Rev1.2_Placement_Review.md) for the board datum and fit holds.

## Electrical Verification

- [Rev 1.2 ERC](../../03_Hardware/KiCad/Rev1/Rev1.2.erc.rpt): 0 errors and 2 expected warnings in KiCad 10.0.8. Both are for the grounded GPIOs under erratum 138. No new suppressions.
- [Rev 1.2 netlist](../../03_Hardware/KiCad/Rev1/Rev1.2.net.xml) compared with [Rev 1.1](../../03_Hardware/KiCad/Rev1/Rev1.1.net.xml): 59 component records, 57 pin groups and 174 pin entries. Only J3 connectivity changed. All 148 connected pins match capture intent.
- The BOM has 40 fitted PCB parts, down from 59. It excludes the battery, fasteners, board features and the DNP external low-frequency clock (Y2, C38, C39). No second-person review or hardware test was performed.

## Intentional Changes

| Function | Change |
| --- | --- |
| Charger | Remove J1, U1, JP1, D1, C1, C2, R1-R8 and Q1/Q2. Hold onboard USB-C charging for future product work. |
| Battery feed | J2 supplies VBAT. Fit JP2 between VBAT and SYS_IN for current measurement or isolation. Retain MCP1700-3002 and C3/C4. Remove the pack before external charging. Remove the pack or open JP2 before bench injection at TP6/TP7. |
| Battery monitor | Remove Q3/Q4/R11/R12. Fit 1 MOhm, 1% R9/R10 in 0603. Connect the divider to SYS_IN after JP2. Release P0.03. |
| Programming | Preserve the TP1-TP5 functions in one J3 lands-only symbol. Pin numbering is approved; fit on the new board is not yet verified. No permanent connector. |
| Test and radio | Remove TP9 and TP14-TP16. Remove the separate RF signal pad TP18. Remove R30 for antenna measurement and use its antenna-side land with short adjacent ground (TP17); no permanent stub. Keep the existing radio matching network. |
| Nordic erratum 138 | Ground U4 pads 37 (P0.25) and 38 (P0.26). No added parts. Reserve both in firmware per FW-001. [Nordic erratum](https://docs.nordicsemi.com/r/bundle/errata_nrf52832_rev3/page/err/nrf52832/rev3/latest/anomaly_832_138.html) and [alternative workaround](https://devzone.nordicsemi.com/f/nordic-q-a/64229/ble-beacon-2-4ghz-pcb-antenna-layout-for-soc-nordic-nrf52832/262545). |

## Final Part and Net Checks

| Check | Result |
| --- | --- |
| Clock and DC/DC crossings | Pass in exported netlist. U4.47 DCC connects through L1 then L2 to DEC4, U4.46 and C35. XC1, XC2, XL1 and XL2 are four distinct nets. Both crystal paths have the intended load capacitors. No crossed wires joined those nets to each other or to ground. |
| 32 MHz crystal Y1 | Schematic and candidate 2016 pad numbers match: 1/3 carry XC1/XC2, 2/4 are ground. Stock match remains open. The inventory gives only 32 MHz, 2016, 8 pF and 10 ppm. Get the exact part data for terminal orientation, specified load, shunt capacitance, equivalent series resistance, drive level and total tolerance including temperature and ageing. [Nordic HFXO limits](https://docs.nordicsemi.com/r/bundle/ps_nrf52832/page/clock.html): +/-40 ppm total for Bluetooth Low Energy, up to 12 pF load, up to 7 pF shunt, 60/80/100 Ohm maximum series resistance at 7/5/3 pF shunt respectively, 100 uW drive limit. |
| Optional 32.768 kHz Y2 | Two-pad 3215 footprint retained. Y2/C38/C39 remain DNP. |
| Pressure sensor U5 | Schematic pin map checked against Bosch Table 28. The [Bosch BMP581 package drawing](https://www.bosch-sensortec.com/media/boschsensortec/downloads/datasheets/bst-bmp581-ds004.pdf#page=69) shows a 2 x 2 mm, ten-land package and a specific land pattern. No stock reel or marking evidence. Confirm the exact sensor and pin-1 orientation before assigning the footprint. |
| Battery connector J2 | Human hardware check closed on 2026-12-03. The [JST SH drawing](https://www.jst-mfg.com/product/pdf/eng/eSH.pdf) is the footprint reference. KiCad pad 1 is VBAT, pad 2 is GND, and MP is mechanical. Fit and removal in the enclosure remain open. |
| SWD clip J3 | Human hardware check closed on 2026-12-03. The 2.00 mm handheld probe is not the board interface. The PCB pad order was verified in the battery-side view. Tip position and jaw fit on the new outline remain open. |
| Tactile switch SW1 | Human hardware check closed on 2026-12-03. The measured land coordinates and pad-to-contact record are not in the project. No pads were assigned from body size alone. |

## Battery and ADC

- Use a verified protected pack. The available Fullymax 602030 description does not establish its permitted discharge voltage, current, temperature range, or protection circuit. Verify over-discharge, overcurrent and short-circuit protection independently. If not present, use a verified protected pack or add independent protection before battery use. Check the actual SH connector fit, pin 1 marking and measured harness polarity before mating.
- The divider gives a nominal 0.5 ratio and 500 kOhm source resistance, or 505 kOhm at the high tolerance limit. The [Nordic SAADC table](https://docs.nordicsemi.com/r/bundle/ps_nrf52832/page/saadc.html) allows up to 800 kOhm at 40 us. Use 40 us, internal 0.6 V reference, 1/6 gain and both internal input resistors bypassed. Disconnect the digital input buffer, with no pull. Disable the ADC between readings. Check errata for the installed silicon revision.
- At 4.20 V input, the nominal divider draws 2.10 uA even in System OFF. The divider ratio alone gives up to +/-42 mV battery-referred error at that voltage for opposing 1% errors. The ADC gain error can add +/-3% before calibration. Each 1 nA of effective input or board leakage shifts the battery estimate by about 1 mV. These values are calculated, not measured.
- Use a current-limited programmable source, not a cell, for initial validation. Compare measured ADC values to the source over the approved battery span, both idle and transmitting. Measure OFF-state drain. Scope AIN0 and VDD during bench disconnect, a slow supply ramp and simulated protection trip. Verify normal AIN0 stays below VDD and all transients stay within [Nordic absolute limits](https://docs.nordicsemi.com/r/bundle/ps_nrf52832/page/abs_max_ratings.html). Opening JP2 with no bench feed disconnects both divider and regulator from the pack. Verify no back-power via the debugger or I/O. Do not release if leakage or voltage excursions invalidate the measurement or exceed limits.
- **Firmware requirement:** Select a shutdown threshold and hysteresis only after obtaining the pack's discharge limit and measuring regulator headroom under transmit load. Include ADC error and transient sag margin. Debounce low readings, stop new data, report low battery as practical and enter System OFF with motion wake disabled. Verify recovery only when the supply is above the restart threshold. This firmware is not implemented in the schematic task and does not replace hardware protection.

## Layout, Assembly and Fit Holds

- Preserve the [Nordic QFAA DC/DC reference](https://docs.nordicsemi.com/r/bundle/ps_nrf52832/page/ref_circuitry.html) and [Johanson antenna match](https://www.johansontechnology.com/docs/3827/Antenna-2450AT18A0100001E-Rev4.0.pdf). Keep the 0.8 pF return at VSS pin 31. Keep 0402 for RF/reference-layout passives. Prefer stocked 0603 elsewhere. No 0201. Verify the exact crystal, inductor parameters and BMP581 ordering code. Follow manufacturer stencil and exposed-pad guidance.
- See the [placement review](Rev1.2_Placement_Review.md) for J2, SW1, J3 and the board markings.
- Retain 50 x 25 x 0.8 mm, two board holes, top-side assembly, and the battery underneath. The [editable fit model](../../05_Mechanical/Rev1/fit.scad) removes the USB-C opening and reserves a bottom hatch for removing the battery without moving the board. Place hook-and-loop clear of the hatch. Connector reach, lead slack, hatch retention, fit and seals are unverified. Retain the recessed button, LED opening, pressure inlet and RF clearance.
- Verify stock of the 2.7 nH inductor and sub-pF capacitors. One BMP581 may be missing for five boards if the four reported are all available. Confirm the protected battery/harness and SH connector. Check 1 MOhm 1% 0603 stock. No charger, USB-C receptacle or clamp purchase is required.
- Preliminary placement is complete. Hold for human review before routing.
