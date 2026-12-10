# Schematic Plan

Draft for review. The project status records the phase gate. Use the
[prototype BOM](Prototype_BOM.md) for part identification and stock evidence.
See the [reference board comparison](Reference_Board_Comparison.md) for the
battery and radio circuits to use as design references.

## Capture Order

| Block | Draft direction | Primary reference |
| --- | --- | --- |
| Controller, clocks, and radio | Start with the nRF52832-QFAA QFN-48 internal linear regulator reference circuit. Retain its radio matching topology. Confirm the on-board supply, exact crystals, and antenna matching provision. | [Nordic reference circuitry](https://docs.nordicsemi.com/r/bundle/ps_nrf52832/page/ref_circuitry.html), Figure 1 and Table 1. [Nordic pin assignments](https://docs.nordicsemi.com/r/bundle/ps_nrf52832/page/pin.html). [Johanson antenna drawing](https://www.johansontechnology.com/datasheets/antennas/2450AT18A100.pdf). |
| Programming and bring-up | Provide Serial Wire Debug (SWD) clock and data, target voltage reference, and ground. Review reset access. Provide accessible system rail and battery test points. | [Nordic external debug connection](https://docs.nordicsemi.com/r/bundle/ug_nrf52832_dk/page/ug/dk/ext_programming_support_p20.html). |
| Motion and pressure | Propose one I2C bus on the regulated rail. Route a wake interrupt from the LIS2DW12TR to the controller. Use one pressure sensor. Verify each device's bus settings, supply pins and package separately. | [ST LIS2DW12 DS11811](https://www.st.com/resource/en/datasheet/lis2dw12.pdf). [Bosch BMP581](https://www.bosch-sensortec.com/media/boschsensortec/downloads/datasheets/bst-bmp581-ds004.pdf). [Bosch BMP585](https://www.bosch-sensortec.com/media/boschsensortec/downloads/datasheets/bst-bmp585-ds003.pdf). |
| Charging and main supply | Use USB-C as a charging input. Review the BQ25170 candidate against the exact protected pack and system load. Verify the regulator and charger configuration before wiring. | [USB-IF Type-C specification](https://www.usb.org/sites/default/files/USB%20Type-C%20Spec%20R2.0%20-%20August%202019.pdf), sink functional model. [TI BQ25170 datasheet](https://www.ti.com/lit/ds/symlink/bq25170.pdf). |

## Inputs to Close

1. Select BMP581 or BMP585 for one inside absolute-pressure channel. Verify the
   reel label and footprint. A future outside node can use the same design.
   Map each node ID to its location. Compare both nodes at common pressure to
   measure offset and drift. Align acquisition times before subtracting samples.
   The outside port location determines whether it measures local surface
   pressure or a suitable ambient static reference.
2. Use the supplied 16-contact top-mount USB-C drawing for draft pin names.
   A5 is CC1 and B5 is CC2. Provide a separate sink pull-down on each.
   Verify the supplied drawing against the actual receptacle before assigning pads.
   The seller lists 5 A. The drawing specifies 3 A at 5 V. Neither sets the
   battery charge current. The supplier's pin map and mounting pattern remain in the local reference archive.
3. Use the protected EEMB LP602030-PCM-LD as the charger design reference.
   Its 300 mAh cell specifies 4.200 V +/- 0.020 V, 300 mA maximum charging
   current, 6 mA end-of-charge current, and charging from 0 to 45 degrees C.
   Section 7 shows two power leads. Confirm the purchased suffix and cell
   temperature sensing method. The BQ25170 typically terminates at 10% of
   programmed fast-charge current. Check voltage and current tolerances and
   termination with the concurrent system load before selecting charger settings.
   Obtain the exact pack specification if the 500 mAh option is selected.
   [EEMB specification, sections 2 and 7](https://macrogroup.ru/upload/iblock/949/sdw9fd7c7wn14aqfpszrj5vdsn760dz5/LP602030.pdf).

Start capture with the controller and SWD blocks after approval. Close the
inputs that affect each remaining block before completing that block.

## Two Review Passes

Review the same named schematic revision in both passes.

1. **KiCad electrical rules check (ERC).** Export the report with all
   severities and exclusions visible. Resolve or document each finding.
   Keep the report and record the KiCad version.
2. **Independent design review.** Another reviewer checks the schematic
   and netlist against the manufacturer references. Check symbol pin
   numbers against the device pin table. Check footprint pad numbers,
   orientation, and exposed pads against the package drawing. Review
   supply limits, charge current and termination, USB-C sink connections,
   clocks, radio matching, sensor wake-up, and debug access. Record each
   finding and its disposition.

Use KiCad 10.0.8 from its `bin` directory or call it by full path:

```powershell
kicad-cli sch erc --severity-all --exit-code-violations --format json --output <report.json> <schematic.kicad_sch>
```

Repeat both checks on the revised schematic if a fix affects a reviewed
circuit. Obtain human approval before starting PCB layout.
