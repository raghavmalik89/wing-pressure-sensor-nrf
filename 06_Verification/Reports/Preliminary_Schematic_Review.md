# Pre-capture electrical review

2026-11-28. Result: **not verified**. The [schematic plan](../../03_Hardware/Schematic_Plan.md) and [draft bill of materials](../../03_Hardware/Prototype_BOM.md) describe the design intent. No schematic or netlist was available. No approved requirements or acceptance limits were available. This review does not pass either formal schematic review. All values below are reference values or proposals, not measured results.

## Battery and power

| Finding | Evidence and required action |
| --- | --- |
| Charge voltage: do not enable charging yet | The [EEMB LP602030-PCM-LD specification](https://macrogroup.ru/upload/iblock/949/sdw9fd7c7wn14aqfpszrj5vdsn760dz5/LP602030.pdf), section 2.7, gives 4.200 V +/- 0.020 V. The [TI BQ25170](https://www.ti.com/lit/ds/symlink/bq25170.pdf), sections 6.5 and 7.3.1.2, uses 27 kOhm (1%) for nominal 4.20 V. The upper limit is 4.221 V at 25 deg C junction and 4.234 V over the specified junction range. Neither guarantees the 4.220 V pack limit. Confirm the actual pack suffix. Obtain pack-maker approval for a reduced-voltage profile (e.g. 4.10 V with 36 kOhm), or select a charger with compatible guaranteed limits. Do not use pack protection as normal charge control. |
| Charge current and termination | For the 300 mAh reference only: 4.99 kOhm (1%) on ISET gives 60.1 mA nominal and about 6.0 mA nominal termination. TI's current factor and resistor tolerance give about 53.6 to 66.8 mA fast charge. The pack specifies 300 mA maximum and 6 mA end current. A nominal match does not verify termination. Obtain the allowed end-current range. Do not transfer these settings to the unidentified 500 mAh pack. |
| Temperature and load | The reference pack allows charge from 0 to 45 deg C and exposes two power leads. Use a cell-coupled negative temperature coefficient (NTC) thermistor, e.g. the TI 10 kOhm 103AT-2 reference. Check worst-case hot/cold trip points, attachment and open/short faults. A fixed resistor defeats temperature sensing. The charger measures system plus cell current at OUT. Isolate the system during charge or demonstrate termination and timer margin with the worst concurrent load. Use a separate power path if simultaneous operation needs it. |
| Charger and connector | Fit at least 1 uF effective locally on IN and OUT. Ground the exposed pad per TI. Use 10 kOhm pull-ups to the logic rail on STAT and PG if read. Select a keyed battery connector or soldered leads with strain relief; verify polarity on the physical sample. Ground-test USB attach, unplug, depleted pack and no-pack cases. |
| System rail | Prefer the stocked 3.0 V [MCP1700](https://ww1.microchip.com/downloads/aemDocuments/documents/APID/ProductDocuments/DataSheets/MCP1700-Data-Sheet-20001826F.pdf) over 3.3 V for more battery headroom. Start with local 1 uF input and at least 1 uF effective output; check capacitor bias, stability and peak load. Calculate minimum loaded pack voltage against dropout and the minimum supply for every device. Measure the rail during radio bursts at low pack voltage. No raw battery or USB supply on logic pins. |

## Radio and clocks

Use the [Nordic nRF52832 QFAA reference](https://docs.nordicsemi.com/r/bundle/ps_nrf52832/page/ref_circuitry.html), **Figure 1 and Table 1**, for internal low-dropout regulator operation. The designators below are Nordic's. They do not identify parts on a project schematic.

| Circuit | Starting point | What remains open |
| --- | --- | --- |
| Controller decoupling | C4/C5/C8: each 100 nF X7R; C7: 100 pF C0G; C9: 4.7 uF X5R; C10: 1 uF X7R; C6: not fitted. | Check each supply and DEC pin separately against Figure 1, including grounds and exposed pad. Preserve placement and return paths. Do not fit the 15 nH and 10 uH converter inductors or enable the internal switching converter in this configuration. |
| High-frequency crystal | Nordic uses a 32 MHz, 8 pF load crystal and two 12 pF C0G capacitors. | Confirm exact stock part, pad map, equivalent series resistance, drive and total frequency tolerance over temperature and ageing. Verify startup and carrier frequency on hardware without loading the crystal pins. |
| Low-frequency crystal | Nordic uses 32.768 kHz, 9 pF load and two 12 pF C0G capacitors. | Stock part load is unknown. Effective load is approximately C1*C2/(C1+C2) plus effective stray capacitance. With equal 12 pF parts the external contribution is 6 pF, not 12 pF. Select the pair for the actual crystal and board. Check startup and sleep-clock accuracy. Select the matching clock source in firmware. |
| Radio output to 50 ohm feed | Use Nordic C3 = 0.8 pF C0G and L1 = 3.9 nH, both 0402. Copy the reference geometry, including the C3 return via VSS pin 31. | Confirm radio-frequency (RF) quality factor, self-resonance and package of the stocked inductor. Calculate feed width and gap from the actual board stack. No ordinary probe stub on this line. |
| Feed to antenna | For the [Johanson antenna, Rev 4, p. 3](https://www.johansontechnology.com/docs/3827/Antenna-2450AT18A0100001E-Rev4.0.pdf), reserve a series-shunt-series network. Copy the evaluation drawing: 1.0 pF and 3.9 nH in the series arms, 2.7 nH to ground. Pin 1 is feed; solder pin 2 to its isolated anchor pad. | These are evaluation-board values only. Provide a removable feed link and adjacent coax ground. Measure the isolated antenna with a calibrated vector network analyzer. Compare the untuned and reference fits. Tune with battery, magnets, backing, fasteners and enclosure installed. Record reflection across 2.402 to 2.480 GHz, then measure packet loss versus distance and orientation. A good impedance match alone does not prove range. |

## Sensors and interfaces

- Select one [BMP581](https://www.bosch-sensortec.com/media/boschsensortec/downloads/datasheets/bst-bmp581-ds004.pdf) or [BMP585](https://www.bosch-sensortec.com/media/boschsensortec/downloads/datasheets/bst-bmp585-ds003.pdf) before assigning pads. Check VDD and VDDIO bypass parts against that variant's connection diagram. Verify address and interface straps, reserved pins, package orientation and pressure-port clearance. Test pressure offset and response with the enclosure fitted, away from charger heating.
- For the [LIS2DW12](https://www.st.com/resource/en/datasheet/lis2dw12.pdf), follow Figure 6: local 100 nF ceramic and 10 uF on VDD; bypass VDD_IO separately. Use the specified 12-land package. Tie CS high for the two-wire bus (I2C). Set the address strap. Route INT1 to a wake-capable input. Keep the sensor powered in sleep. Verify interrupt polarity, clear behavior and wake after prolonged sleep; movement alone is not proof of launch.
- Start the short I2C bus at 100 kHz with one 4.7 kOhm pull-up per line to the sensor logic rail. Check sink current and measured rise time. For 50 pF assumed bus capacitance, calculated rise time is 199 ns; at 100 pF it is 398 ns. Do not assume the latter meets the 300 ns fast-mode limit. [NXP I2C specification](https://www.nxp.com/docs/en/user-guide/UM10204.pdf).
- For USB-C charge-only, provide **two independent 5.1 kOhm (1%) pull-downs**, CC1 and CC2 to ground. Verify all power contacts, connector pad numbering, shield connection, electrostatic discharge protection and both plug orientations. Do not treat the seller's 5 A rating as permission to draw 5 A. The nRF52832 has no native USB device interface: a laptop needs an external USB-to-Serial Wire Debug (SWD) probe for initial flashing and debug. Confirm this meets the intended workflow. [USB Type-C sink model](https://www.usb.org/sites/default/files/USB%20Type-C%20Spec%20R2.0%20-%20August%202019.pdf).

## Test access

| Access to reserve | Purpose |
| --- | --- |
| VBUS, VBAT, regulated supply and adjacent grounds | Verify attach, charging, dropout and radio-burst droop. Include a removable supply link for sleep and peak current. Prevent backfeed from probes. |
| SWDIO, SWCLK, target voltage reference, ground and reset | Use a keyed or mechanically retained fixture. Label pin 1. Treat target reference as sense, not a second supply. Test flash, halt, reset and recovery on the assembled board. |
| SDA, SCL, INT1; charger STAT, PG and TS | Diagnose bus, motion wake, charge completion and thermal faults without contacting fine-pitch pins. Use high-impedance instrumentation on TS. |
| Isolatable 50 ohm feed with adjacent ground | Measure each side separately with suitable RF equipment. Do not attach a long test-point branch. |

## Verification disposition

No electrical rules check (ERC), pin-to-pad audit or bench test passed in this review. No hardware was measured. Keep all experimental goals unverified until criteria are approved. In particular:

1. Define the required pressure range, uncertainty, sample rate and enclosure response time. The proposed one-second Bluetooth Low Energy (BLE) reporting interval is not a sensor sampling requirement.
2. Test node ID, sample timestamp, sequence number, memory-buffer overflow and receiver loss detection end to end. Preserve raw samples. A future differential measurement also needs a common-pressure offset check and aligned sample times.
3. Check two-hole mounting, pouch and screw clearance, connector insertion load, magnet retention and unobstructed pressure inlet before field use. Bench work does not establish suitability for flight.
4. After gate approval, capture a named schematic revision. Run ERC on that revision. Have a second reviewer compare the same netlist, symbol pins, footprint pads and component values against the exact manufacturer drawings. Resolve findings before layout.
