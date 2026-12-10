# Rev 1.3 schematic and placement review

Date: 2026-12-04 (Asia/Tokyo). Status: human review. Not for fabrication.

## Electrical review

- The only existing schematic pins with changed nets are U4.39 (UART_TX)
  and U4.40 (UART_RX). U4.37/38 remain grounded. C59 is 100 nF, DNP, from
  BUTTON_N to GND. SW1 stays active-low. See the later
  [SW1 continuity verification](SW1_20261205_144112_559/Verification.md)
  for the verified footprint and open routing action.
- J1 is a 5 V sink with one 5.1 kOhm resistor on each CC pin. Data and SBU
  pins are not connected. The 16-pin stock connector is a drawing-only
  body reserve. Verify all solder lands, anchor slots, pegs, numbering and
  the board-edge datum from a complete drawing or the sample.
- U1 uses 6.00 kOhm at ISET and 36.0 kOhm at VSET for 50 mA and 4.10 V
  nominal. Termination is about 5 mA nominal. Use capacitors with at least
  1 uF effective capacitance on IN and OUT. The exposed thermal pad is
  ground; route the recommended ground connection during manual routing.
- Attach the 103AT-2 negative temperature coefficient thermistor to
  the cell through TP22/TP23. The nominal TI window is 0 to 45 deg C.
  Verify it agrees with the pack data. Test open and short thermistor
  faults. U1 has charge timers and voltage/overcurrent protection. It
  does not replace independent pack charge, discharge and short-circuit
  protection. The exact 602030 pack limits and protection are unconfirmed.
- Leave R65 open until the charger and battery evidence are accepted.
  Test charger voltage, current stability at 50 mA, status, and temperature
  faults on a battery simulator. TI recommends an ISET RC network below
  a 50 mA setting. Check the available capacitance and supply tolerance.
  After pack approval, check termination first with JP2 open. Check
  residual load and backfeed through the battery-sense divider. Check
  termination again with JP2 closed in sleep and active modes; do not
  permit concurrent operation unless those tests pass.

## Placement and test access

- PCB outline: 60 x 25 mm. Existing 3 mm corner radii and antenna nose
  retained. The 0.8 mm four-layer lead-free HASL setup, project rules,
  106 route objects and four zone objects remain unchanged. No routing
  or zone refill was done. Continue with JLC04081H-7628 nominal and no
  paid impedance control.
- J2: bottom. Pad 1 remains VBAT. Pad 2 remains GND. Replace the last
  VBAT segment at the old pad location (147.050, 119.875 mm). Add a GND
  connection for the new bottom pad and check its return. Keep the old
  copper untouched until manual routing review.
- U1, J1 and the charge parts are in the rear extension. New charger,
  button-capacitor and UART connections are not routed. TP20/TP21 use
  1.5 mm exposed bottom pads, with bottom solder mask openings and no
  paste. Use the adjacent existing J3 pad 6 as probe ground. Verify
  physical access after battery removal and insulate the installed pack.
- The preliminary enclosure is 68 x 29 x 19.5 mm. The 35 x 22 x 8 mm
  pack starts 24.5 mm from the nose. Casing height allows a provisional
  cable space under bottom J2. Check the actual plug height, bend radius,
  pull direction, rear USB-C overmold and hatch retention. Do not use an
  H3 boss or screw projecting below the PCB within the pouch reserve.
  H3 remains at its saved position. Verify pressure inlet, heat coupling
  and packaging with physical parts. The enclosure model was not rendered.

## KiCad checks

- Electrical rules check (ERC): 0 errors, 2 existing warnings for the
  grounded GPIO workaround.
- Design rules check (DRC): 19 violations and 94 unconnected items.
  Rev 1.2 baseline: 19 violations and 70 unconnected items. The J2 move
  removes its old courtyard overlap with C3 and leaves one dangling VBAT segment.
- Keep the two assembly populations in the
  [BOM change table](../../03_Hardware/Prototype_BOM.md). Test wake-up
  and confirm the [firmware pin map](../../04_Firmware/Pin_Map.md).

Primary references: TI [BQ25170 datasheet](https://www.ti.com/lit/ds/symlink/bq25170.pdf),
Nordic [nRF52832 pin assignments](https://docs.nordicsemi.com/r/bundle/ps_nrf52832/page/pin.html),
and Nordic [erratum 138](https://docs.nordicsemi.com/r/bundle/errata_nrf52832_rev3/page/err/nrf52832/rev3/latest/anomaly_832_138.html).
