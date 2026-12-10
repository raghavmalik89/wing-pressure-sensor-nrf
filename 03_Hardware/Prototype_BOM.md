# Prototype BOM and KiCad Readiness

## Rev 1.3 assembly change

Use the [Rev 1.2 assembly BOM](KiCad/Rev1/Assembly_BOM.csv) for unchanged
parts. The table below controls the differences. DNP means do not populate.
The external-charge assembly is the default KiCad population. The
onboard-charge population is a review option, not a released build.

| Reference | Item | External charge | Onboard charge | Stock or action |
| --- | --- | --- | --- | --- |
| J1 | Stock 16-pin USB-C receptacle | DNP | Fit after verification | Reported stock. Exact part and footprint TBD. |
| U1 | TI BQ25170DSGR, WSON-8 | DNP | Fit | Stock not confirmed. |
| R60, R61 | 5.1 kOhm, 1%, 0603 | DNP | Fit | Confirm stock. |
| R62, R63 | 6.00 kOhm, 36.0 kOhm, 1%, 0603 | DNP | Fit | Confirm stock and verify settings on the bench. |
| R64, D4 | 2.2 kOhm and amber LED, 0603 | DNP | Fit | Confirm stock. Charge status only. |
| R65 | 0 Ohm charger-to-battery link, 0603 | DNP | Fit after battery approval | Keep open during initial charger-only checks. |
| C60, C61 | 2.2 uF X7R, 0603 | DNP | Fit | Select parts with at least 1 uF effective at applied bias. |
| C59 | 100 nF X7R, 0603, SW1 filter | DNP | DNP | Fit only for filter tests. |
| TP22, TP23 | Wired 103AT-2 cell thermistor provision | No thermistor | Fit thermistor to cell | Attachment and strain relief TBD. Pads have no fitted connector. |
| TP20, TP21 | 1.5 mm bottom UART lands | Bare copper lands | Bare copper lands | Solder mask openings, no paste. No fitted parts. |
| J2, battery | Stock horizontal SH-type header and 602030 pack | Retain | Retain | J2 moves to bottom. Verify actual pack limits and protection. |

Draft bill of materials (BOM) for one wing sensor. Use suitable stock first.
Quantities below are reported stock, not a physical count. The source workbook
was not available in this session. Do not use this draft as a purchase list.

## Stock and Gaps

| Function | Candidate or item | Per board | Stock status | KiCad symbol and footprint action |
| --- | --- | --- | --- | --- |
| Controller and radio | Nordic nRF52832-QFAA-R | 1 | **Reported in stock: 10** | Installed candidate pair: `MCU_Nordic:nRF52832-QFxx` and `Package_DFN_QFN:QFN-48-1EP_6x6mm_P0.4mm_EP4.6x4.6mm`. Check pin map and exposed pad against the Nordic QFAA drawing. |
| Pressure sensor | Bosch BMP581 | 1, alternative to BMP585 | **Purchase reported.** Earlier count of 4 was an interpretation. Verify reel label and count. | Exact part name absent from installed symbol library. Verify or create the symbol and land pattern from Bosch. |
| Pressure sensor | Bosch BMP585 | 1, alternative to BMP581 | **Purchase reported.** Earlier count of 2 was an interpretation. Verify reel label and count. | Exact part name absent from installed symbol library. Verify or create a separate symbol and land pattern from Bosch. |
| Motion wake-up | ST LIS2DW12TR | 1 | **Reported in stock: 10** | The ST drawing specifies LGA-12L, 2.0 x 2.0 x 0.7 mm maximum height. Verify or create a 12-land footprint and symbol using ST DS11811, Figure 18 and the pin description. |
| Supply regulation | Microchip MCP1700T-3002E/TT or MCP1700T-3302E/TT | 1 if used | **Reported in stock: 30 of each** | Installed candidate symbols `Regulator_Linear:MCP1700x-300xxTT` and `Regulator_Linear:MCP1700x-330xxTT` use `Package_TO_SOT_SMD:SOT-23`. Check dropout, peak load, and minimum usable battery voltage before selection. |
| USB-C charging | 16-pin top-mount USB-C receptacle. Ordered 5 A variant. | 1 | **Order shows 20.** Exact suffix unknown. | Supplied drawing indicates 3 A at 5 V. Verify the actual pin map, slots, locating pegs, and board-edge datum against the drawing and sample. See the [schematic plan](Schematic_Plan.md). |
| Battery charger | TI BQ25170DSGR candidate | 1 | **Purchase candidate.** No stock evidence in the available records. | Exact part name absent from installed symbol library. Check `Package_SON:Texas_DSG0008A_WSON-8-1EP_2x2mm_P0.5mm_EP0.9x1.6mm` against the TI package drawing and exposed-pad assignment. |
| Battery and temperature sensing | Protected single-cell lithium pack. Prefer a pack with a compatible thermistor if required by the cell and charger. | 1 pack | **No confirmed pack.** Select after envelope and load review. | Record the pack drawing, polarity, charge limits, temperature limits, and connector or solder-pad interface. Decide the temperature sensing arrangement before enabling on-board charging. |
| Battery connection | Stock horizontal SH-type, 1.0 mm pitch, two pins | 1 | **Purchase record confirms type.** Previous counts: 20 horizontal, 10 vertical, 10 leads; remaining quantities unverified. | Candidate: `SM02B-SRSS-TB` land pattern. Check terminal and anchor positions and actual harness polarity. |
| Clock | 32 MHz 2016 crystal, listed at 8 pF load and 10 ppm. Evaluate a 32.768 kHz 3215 crystal. | To be determined (TBD) | **Orders show 30 high-frequency and 20 low-frequency candidates.** | Confirm maker, exact part, pad map, frequency tolerance over temperature, load capacitance, and equivalent series resistance. |
| Radio and antenna | Johanson 2450AT18A100E. Candidate inductors include Murata LQG15HS3N9S02D and LQG15HN15NJ02D. | TBD | **Orders show 30 antennas and 50 of each inductor.** | Use the selected Nordic reference circuit and Johanson mounting drawing. Check the antenna clearance with the enclosure, magnets, backing, fasteners, and battery in place. Fit and tune the antenna matching network on the assembled prototype. |
| Passives and protection | Decoupling, regulator and charger parts, USB-C configuration resistors, sensor bus parts, and input protection as applicable | TBD | **Assorted passives reported.** Verify exact values and packages. | Assign after circuit review. Check voltage rating, tolerance, capacitor bias, and radio-frequency part characteristics where applicable. |
| Programming and test access | Six-pin, single-row edge clip, 2.54 mm pitch; 12.70 mm first-to-last | 1 PCB pad set | **Purchase record confirms clip.** Separate four-pin, 2.00 mm handheld probe is not the board interface. | J3 has six provisional exposed 1.5 x 2.5 mm lands without paste. Confirm cable order by continuity, contact geometry, board-edge offset and jaw clearance before release. |
| Pushbutton | Stock 3 x 4 x 2 mm four-pin surface-mount tactile switch | 1 | **Purchase record confirms size and pin count.** Exact part number and quantity TBD. | Physical continuity verified. Use pad 2 for GND and pad 3 for BUTTON_N. Leave pads 1 and 4 unconnected. See the [SW1 check](../06_Verification/Reports/SW1_20261205_144112_559/Verification.md). |
| Mechanical assembly | Rounded-rectangle enclosure, PCB mounting holes and bosses, retained magnets and wing-side backing | 2 PCB mounting holes. Magnet count TBD. | **Concept selected.** Hardware and dimensions open. | Set hole diameters and positions from the fit check. Keep screws and bosses clear of the pouch. Keep magnets, backing, and fasteners clear of the antenna. Confirm USB plug and pressure port clearances. |
| External receiver | Existing ESP32-S3 logger candidate | Shared test equipment | **Reported available.** Confirm hardware and logging firmware. | Track outside the wing-board BOM. |

## Schematic Block Draft

- USB-C power supplies the battery charger. Check charge termination with
  the actual system load before selecting a charger without a separate
  system output.
- The protected pack and regulator supply the controller and sensors. Check
  the full battery voltage range, regulator dropout, and peak radio load.
  Confirm the pack charge voltage, charge current, and temperature limits.
- The controller connects to one pressure sensor and the accelerometer. Confirm
  the sensor bus and accelerometer wake-up interrupt. The first experiment
  measures absolute pressure inside the wing.
- The controller connects to the clock, antenna matching circuit, and SWD pads.
  Use the Nordic package-specific reference schematic and layout.

Before wiring the KiCad schematic, confirm the sensor variant, USB-C receptacle
part number, battery and power architecture. Review each symbol pin number
against the datasheet and each footprint pad against the manufacturer drawing.
Record approval to enter schematic design in the project status.

## Sources

- Reported stock and purchases: [China Components Table](https://chatgpt.com/c/6b0a979f-2ad8-83ea-9977-d62e3aaf892e).
- Order quantities and variants: screenshots in [Branch: Design Wing Sensor Power System](https://chatgpt.com/c/6b0a4ec2-b1e0-83e9-a51d-ec30d7877be3). Remaining stock is uncounted. The orders also show 5 LPS22DFTR pressure sensors as a bench comparison option and 20 USBLC6-2SC6 devices as a USB data protection option.
- Library availability: installed KiCad 10.0 symbol and footprint libraries. Candidate entries still require pin and pad review.
- [Nordic nRF52832 reference circuitry](https://docs.nordicsemi.com/r/bundle/ps_nrf52832/page/ref_circuitry.html)
- [Johanson 2450AT18A100 antenna datasheet](https://www.johansontechnology.com/datasheets/antennas/2450AT18A100.pdf)
- [Bosch BMP581 datasheet](https://www.bosch-sensortec.com/media/boschsensortec/downloads/datasheets/bst-bmp581-ds004.pdf) and [Bosch BMP585 datasheet](https://www.bosch-sensortec.com/media/boschsensortec/downloads/datasheets/bst-bmp585-ds003.pdf)
- [ST LIS2DW12 datasheet](https://www.st.com/resource/en/datasheet/lis2dw12.pdf)
- [Microchip MCP1700 datasheet](https://ww1.microchip.com/downloads/aemDocuments/documents/APID/ProductDocuments/DataSheets/MCP1700-Data-Sheet-20001826F.pdf)
- [TI BQ25170 datasheet](https://www.ti.com/lit/ds/symlink/bq25170.pdf)
