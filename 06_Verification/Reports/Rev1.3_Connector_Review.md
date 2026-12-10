# Rev 1.3 connector review

Status: provisional fit. Do not use for fabrication or connect a battery
to the charger until the open checks are complete.

The active PCB now has the J2 restoration and the J1 land pattern. J1
remains at the saved off-board position (167.075, 104.875 mm). Do not
export fabrication files with J1 parked off-board. The separate
`Connector_Review` project shows the earlier on-board J1 candidate at
(156.815, 106.900 mm). It is not a fabrication copy.

## USB-C J1

Use the Valcon CSP-USC16-TR CAD land pattern as the starting point. The
[supplied SnapEDA ZIP](../../07_References/CSP-USC16-TR_Supplied.zip) has
the same pad layout, drill construction and mask settings as the earlier
public copy. Retain the corrections below. Use the
[Valcon drawing](../../07_References/Valcon_CSP-USC16-TR_Datasheet.pdf)
as the dimensional reference. Stock sources:
[body drawing](../../07_References/Screenshot_20261128_231817.jpg) and
[PCB layout drawing](../../07_References/Screenshot_20261128_231831.jpg).

| Feature | Comparison and implementation |
| --- | --- |
| Body and orientation | Both drawings show an 8.94 x 7.35 mm top-mount body. The stocked drawing shows 3.16 mm height; Valcon shows 3.26 mm. J1 faces the rear. |
| SMT row | The stock drawing matches the Valcon pad order and 0.50 mm pitch through the signal lands. Use eight 0.30 x 1.14 mm signal lands. Keep the four 0.60 mm wide power and ground lands contiguous. They use paired, same-net pad numbers on the PCB. |
| Pegs and heel clearance | Both drawings show 5.78 mm peg spacing. Use 0.60 mm non-plated holes from the Valcon drawing; the stock body drawing gives a 0.50 mm peg. Use the stock drawing's 1.60 mm rear-pad-edge to hole-centre dimension; Valcon shows 1.64 mm. Shorten the peg-side heel of the grouped power and ground lands to 0.98 mm length. This gives 0.32 mm nominal minimum clearance to the drill. Verify terminal coverage on the actual connector. |
| Shell slots | Use the stock 8.65 mm transverse pitch, 4.20 mm row spacing and 1.10 mm offset from the rear land edge to the rear slot row. Valcon shows 4.18 mm row spacing. Use four oval plated slots, not separate board cuts. The finished sizes are 0.60 x 1.70 mm at the rear row and 0.60 x 1.40 mm at the mating row, from Valcon. The stock screenshots do not fully dimension the slot openings. |
| Edge | Use the Valcon board-edge datum provisionally: 0.49 mm mouth overhang at the straight rear edge. The stock images do not specify the PCB edge datum. Check plug and enclosure fit. |
| Fabrication | Use 1:1 solder mask. The minimum different-net signal land gap is 0.20 mm. Each 0.60 mm slot is at least twice as long as it is wide and has 0.20 mm nominal copper annulus. These dimensions meet the published standard 4-layer JLCPCB limits. JLCPCB's plated-slot and hole-position tolerances are not equivalent to the Valcon drawing's +/-0.05 mm layout tolerance. Verify actual fit on 0.8 mm stock. |
| STEP | The supplied Valcon STEP model is linked to the active footprint. KiCad exported the model and confirmed the 8.94 mm width and 3.26 mm above-board height. Treat it as a Valcon fit model, not as a verified model of the stock part. |

VBUS connects to A4/A9/B4/B9. Ground connects to A1/A12/B1/B12 and all
four SH slots. CC1 is A5. CC2 is B5. The individual 5.1 kOhm pull-downs
remain. Data and sideband use (SBU) pins have no functional nets. The
charger remains do not populate (DNP) in the default assembly.

## Battery J2 and checks

- J2 returns to its exact Rev 1.2 top-side position (145.050, 120.375 mm)
  and -90 degree rotation. Pad 1 is VBAT. Pad 2 is ground. The old VBAT
  track connects again. The earlier J2/C3 courtyard overlap returns.
  Check assembly and plug clearance before changing either footprint.
- The board comparison permits only the J1 and J2 footprint objects
  to differ. No tracks, vias, zones, outline, or other footprints changed.
- Design rules check (DRC): 19 violations and 109 unconnected items on the
  active board with J1 parked off-board. The earlier J1 review copy had 103
  unconnected items and no J1 violations. The old dangling VBAT violation is gone. J2/C3 courtyard
  overlap accounts for the replacement violation.
- Electrical rules check (ERC): 0 errors, 3 warnings. Two are for the
  Nordic grounding workaround. The saved CHG_TS net only reaches U1.3.
  Confirm or restore the thermistor connection before enabling charging.

Sources: [SnapEDA part](https://www.snapeda.com/parts/CSP-USC16-TR/Valcon/view-part/),
[Valcon distributor](https://www.toby.co.uk/signal-to-board-connectors/usb-connectors/csp-usc16-tr-valcon-usb-type-c-surface-mount-pcb-socket/CSP-USC16-TR),
[JLCPCB rigid PCB capabilities](https://jlcpcb.com/capabilities/Capabilities?type=1).
