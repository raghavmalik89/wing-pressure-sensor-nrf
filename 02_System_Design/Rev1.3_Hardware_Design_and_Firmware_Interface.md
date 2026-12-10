# Rev 1.3 Hardware Design and Firmware Interface

**Date:** 2026-12-07 (Asia/Tokyo). **Baseline:** frozen Rev 1.3, default
external-charge assembly. **Scope:** board wiring, design decisions,
electrical limits and the firmware handoff. This document does not grant
manufacturing, charger or flight approval.

Use the [complete schematic](../08_Release/Rev1.3/Verification/20261206_Final_Approval/Schematic_Final.pdf)
for individual electrical connections and the [frozen assembly BOM](../08_Release/Rev1.3/Wing_Rev1.3_BOM.csv)
for the full part list and population. The connections below were checked
against a fresh netlist from the active schematic.

## Design decisions

| Decision | Implemented in Rev 1.3 | Firmware consequence |
| --- | --- | --- |
| [DEC-001](../00_Project/Decision_Log.md) | Bare nRF52832-QFAA-R with Bluetooth Low Energy (BLE). No external flash. | Program through Serial Wire Debug (SWD). There is no USB programming or USB console. Keep experimental samples in a bounded RAM buffer. The receiver records data. |
| DEC-005, DEC-008 | Detachable single-cell pack, a 3.0 V regulator and a passive battery monitor. The USB-C charger is not fitted by default. | Use the external-charge configuration. Do not implement a charger-dependent boot or operating state. Do not treat firmware cutoff as pack protection. |
| DEC-006 | P0.25 and P0.26 are physically grounded for the project erratum 138 measure. | Apply [FW-001](../01_Requirements/Firmware_Requirements.md). Leave both pins high impedance without pulls. Do not use them for outputs or peripheral functions. |
| DEC-007, DEC-009 | Six-pad SWD clip interface and separate UART test pads. SW1 is active-low. C59 is fitted in the final BOM. | Use the board connections below. Retain software debounce. Do not configure a press duration or wake policy as an approved value until tested. |
| Frozen sensor selection | BMP581 measures absolute pressure. LIS2DW12 detects motion. Both use the same I2C bus and separate interrupt lines. | Read both device IDs at bring-up. The board does not measure differential pressure by itself. |
| Frozen clock population | Y1 is fitted. Y2 and its load capacitors are not fitted. | Use the internal low-frequency resistor-capacitor (LFRC) clock for the default build. Verify BLE timing and clock calibration with the selected stack. |

## Wiring diagram

Component references and names match the schematic. All GNDs below
connect to board ground.

```text
Protected 1-cell pack or battery simulator
  + -> J2.1 VBAT -> JP2 0 ohm -> SYS_IN -> U2 MCP1700 -> VDD 3.0 V
  - -> J2.2 GND                   |
                                  +-> R9 1 M -> VBAT_ADC -> U4 P0.02/AIN0
                                                   |
                                             R10 1 M -> GND

VDD -> U4 nRF52832
    -> U5 BMP581 VDD   through R52 10 ohm; C50 to GND
    -> U5 BMP581 VDDIO through R54 10 ohm; C51 to GND
    -> U6 LIS2DW12 VDD and VDDIO
    -> R50 4.7 k -> SDA           -> U4 P0.06, U5.4, U6.4, TP10
    -> R51 4.7 k -> SCL           -> U4 P0.07, U5.2, U6.1, TP11
    -> R53 1.5 k -> D3 anode; D3 cathode -> U4 P0.11 LED_N

U5.7 INT  -> U4 P0.08 PRESS_INT
U6.12 INT1 -> U4 P0.05 ACC_INT
U4 P0.04 BUTTON_N -> SW1.3; SW1.2 -> GND; C59 to GND
U4 P0.27 UART_TX -> TP20; U4 P0.28 UART_RX <- TP21
J3 -> U4 SWDIO, SWCLK, nRESET, VDD sense and GND
```

The complete circuit and optional USB-C block are on sheets 01 through 05
of the linked schematic. Leave the entire charger population uninstalled,
including J1, U1, R65, and the pack thermistor. TP22 and TP23 are bare
charger temperature and return lands, not a power or programming interface.

## Electrical specification

| Circuit | Implemented electrical configuration | Limit or verification status |
| --- | --- | --- |
| J2 and JP2 | J2 pad 1 is VBAT positive; pad 2 is GND. J2 is a horizontal two-pin SH interface, 1.0 mm pitch. JP2 pad 1 is VBAT; pad 2 is SYS_IN. JP2 is fitted as 0 ohm. | The 602030 pack is nominally 3.7 V and 300 mAh. Confirm pack identity, protection, polarity and allowed operating range before connection. There is no board-level reverse-polarity protection in this path. |
| U2 regulator | MCP1700T-3002E/TT, 3.0 V nominal. Pin 1 GND, 2 VDD output, 3 SYS_IN input. C3 and C4 are 2.2 uF, 16 V, 0805, to GND. | The component's 250 mA rating is not the project current budget. Verify C4 has at least 1 uF effective capacitance. Measure regulator headroom and VDD droop under load before setting the low-cell cutoff. Do not treat the regulator input rating as a board input limit. |
| U4 supply | VDD pins 13, 36 and 48. Ground pins 31 and 45 and exposed pad 49. C30/C31 are 100 nF; C32 is 4.7 uF. DEC1 has C33 100 nF; DEC3 has C34 100 pF; DEC4 has C35 1 uF. DEC2 is open. Each installed capacitor is shunt to GND. | DCC connects to DEC4 through L1 10 uH and L2 15 nH. Check L1's part rating and verify startup, ripple and transient behavior before enabling the internal DC/DC converter in firmware. |
| Battery measurement | R9 and R10 are 1 MOhm, 1%. Nominal AIN0 voltage is SYS_IN/2. The effective source resistance is 500 kOhm. At SYS_IN = 4.10 V, AIN0 is 2.05 V nominal and the connected divider draws 2.05 uA, including in System OFF. | This is a calculation, not a bench result. Measure SYS_IN, not raw VBAT when JP2 is open. Start with 40 us acquisition, single-ended mode, no input pulls, and a range that covers the input; the internal 0.6 V reference at gain 1/6 gives a nominal 3.6 V full scale. Keep AIN0 within the actual supply rails. Calibrate against a meter under load. |
| U5 BMP581 | VDD and VDDIO each receive a separate 10 ohm series feed with a 100 nF shunt capacitor. CSB ties high to VDDIO and SDO ties low. I2C address: `0x46` (7-bit). INT goes to P0.08. | Bosch device ranges: VDD 1.71 to 3.6 V; VDDIO 1.08 to 3.6 V. The board uses nominal 3.0 V. Expected CHIP_ID is `0x50` at register `0x01`. Confirm at bring-up. Report absolute pressure in Pa and sensor temperature in degrees C. |
| U6 LIS2DW12TR | VDD and VDDIO connect to VDD. C52/C54 are 100 nF and C53 is 10 uF. CS and SA0 tie high. RES ties to GND. I2C address: `0x19` (7-bit). INT1 goes to P0.05. INT2 is not connected. | ST device supply range is 1.62 to 3.6 V. Expected WHO_AM_I is `0x44` at register `0x0F`. The board's acceleration axes are in the [firmware pin map](../04_Firmware/Pin_Map.md#u6-coordinate-transformation). Verify all signs with a six-face test. |
| I2C bus | SDA and SCL have independent 4.7 kOhm pull-ups to VDD. There is no level shifter. | Start at 100 kHz as a bring-up setting, not an approved bus limit. Check rising edges and noise before increasing the rate. Do not attach a 5 V adapter or pull the bus up to 5 V. |
| SW1 and LED | P0.04 has a 100 nF C59 shunt. SW1 pad 2 is GND, pad 3 is BUTTON_N. Pads 1 and 4 have no external connection. P0.11 sinks D3 current through R53 1.5 kOhm; logic low turns it on. | Enable the input pull-up. Verify press and release timing with C59 fitted. Start with the LED off; actual current depends on the fitted LED forward voltage. Disable unnecessary indication during current tests. |
| Clocks and RF | Y1 YSX211SL, 32 MHz, 8 pF load, +/-10 ppm initial tolerance. C36/C37 are 12 pF each to GND. Y2/C38/C39 are DNP (do not populate). The Nordic match is C40 0.8 pF shunt and L3 3.9 nH series. R30 is the 0 ohm RF link. Antenna match: C41 1.0 pF series, L4 2.7 nH shunt, L5 3.9 nH series, then AE1 Johanson 2450AT18A100E. | Crystal lot, frequency and startup are bench checks. Matching values are a starting point, not proof of final RF impedance or range. Confirm the radio with the pack and enclosure fitted. |
| Optional charger, not released | J1 is 5 V power only. CC1/CC2 each use a separate 5.1 kOhm to GND. USB data and SBU are unconnected. J1 shield is grounded. U1 BQ25170 targets 50 mA and 4.10 V nominal. R65 connects charger output to VBAT only when fitted. | Leave it disabled. The 4.10 V charger setting is not the pack's approved charge limit. Pack compatibility, thermistor behavior, and termination with the system load remain unverified. |

## Firmware signal map

GPIO means general-purpose input/output. Directions are relative to U4.

| Net | nRF52832 connection | Direction and use |
| --- | --- | --- |
| VBAT_ADC | P0.02 / AIN0, pad 4 | Analog input. |
| BUTTON_N | P0.04, pad 6 | Active-low input and button wake source. |
| ACC_INT | P0.05, pad 7 | Input from U6 INT1. Select a sensor interrupt mode that can wake the MCU. |
| SDA | P0.06, pad 8 | I2C bidirectional open-drain data. |
| SCL | P0.07, pad 9 | I2C open-drain clock. |
| PRESS_INT | P0.08, pad 10 | Input from U5. Polling is acceptable initially; interrupt mode is a firmware choice. |
| LED_N | P0.11, pad 14 | Active-low output. |
| nRESET | P0.21 / nRESET, pad 24 | J3 pin 5. Verify the project's reset-pin configuration. |
| SWCLK, SWDIO | Dedicated pads 25, 26 | J3 pins 4 and 3, respectively. |
| UART_TX, UART_RX | P0.27 and P0.28, pads 39 and 40 | Output to TP20 and input from TP21, respectively. UART is for bench service. |
| Reserved | P0.25 and P0.26, pads 37 and 38 | Physically grounded. Follow FW-001. |

Use the [axis mapping](../04_Firmware/Pin_Map.md#u6-coordinate-transformation)
for acceleration data. Do not use board axes as wing axes without an
installed orientation definition.

## Bench wiring

```text
First power:  pack disconnected
              current-limited supply + -> JP2.2 SYS_IN
              current-limited supply - -> TP7 GND

SWD clip, J3 numbered bottom-view lands:
  1 VTref (sense only) | 2 GND | 3 SWDIO | 4 SWCLK | 5 nRESET | 6 GND

3 V UART adapter:
  adapter RX <- TP20 BOARD_TX
  adapter TX -> TP21 BOARD_RX
  adapter GND -- TP7 GND
  adapter VCC: do not connect
```

Do not connect a pack and bench source together. If JP2 is fitted, bench
power on SYS_IN also reaches J2.1. If JP2 is open, J2 is isolated from
SYS_IN, but this does not isolate the regulator output from J3.1.
Confirm J3 pin 1 and actual clip continuity before power. Do not source
power from VTref. Keep all external signals high impedance while the
target is off. Confirm flash and readback on the first board with the
actual clip, then disconnect it for sleep-current measurements.
TP10/TP11 are for high-impedance I2C probing. TP17 is RF probe ground.

## Firmware bring-up and open decisions

1. Verify the assembly population and R65 open circuit. Power the board
   at SYS_IN with J2 empty. Check VDD before programming.
2. Program by SWD. Verify the image and read both sensor IDs over I2C. Use
   the Bosch startup sequence and data-ready/status checks. Record sensor
   IDs, supply voltage and board serial number.
3. Read pressure and temperature. Start with a simple polling path.
   Validate pressure against a reference before selecting oversampling,
   filtering or output data rate.
4. Verify the button, active-low LED and optional UART. Read SYS_IN via
   ADC and compare with a meter across the loaded operating range.
5. Verify motion first in System ON. For System OFF, configure and clear
   the U6 wake source. Match GPIO SENSE polarity to the verified INT1
   active level. Wait for the button to be released and both wake inputs
   to be inactive before entry. Stop active DMA transfers. On wake,
   capture reset cause and read the sensor wake status before clearing
   or reinitializing it. Test with the debugger disconnected.
6. Add BLE telemetry and receiver logging. Start with the project target
   of a configurable transmission interval, initially 1 s. Treat sample
   interval and transmission interval as separate parameters. Record
   sequence numbers and buffer overruns so missing samples are detectable.
   Do not assume the buffer survives reset.
7. Measure startup and peak current, VDD minimum under load, System OFF
   current, wake reliability, pressure offset and radio range. Record
   board revision, firmware revision and test configuration.

**TBD before firmware acceptance:** software stack and bootloader,
telemetry format and receiver interface, sensor sample rate, interrupt
polarity and latching, motion threshold and duration, debounce and
long-press timing, low-battery threshold and hysteresis, battery runtime,
RAM buffer depth and behavior on loss of link. Use measured battery
headroom and the verified pack limits to set the cutoff. Do not use 4.10 V
or the nominal 3.7 V pack label as a shutdown threshold. No flight
readiness or performance is established by this handoff.

## Primary references

- Nordic nRF52832: [reference circuits](https://docs.nordicsemi.com/r/bundle/ps_nrf52832/page/ref_circuitry.html),
  [SAADC](https://docs.nordicsemi.com/r/bundle/ps_nrf52832/page/saadc.html),
  [System OFF](https://docs.nordicsemi.com/r/bundle/ps_nrf52832/page/power.html),
  [erratum 138](https://docs.nordicsemi.com/r/bundle/errata_nrf52832_rev3/page/err/nrf52832/rev3/latest/anomaly_832_138.html).
- [Bosch BMP581 data sheet](https://www.bosch-sensortec.com/media/boschsensortec/downloads/datasheets/bst-bmp581-ds004.pdf)
  and [Bosch BMP5 Sensor API](https://github.com/boschsensortec/BMP5_SensorAPI).
- [ST LIS2DW12 data sheet](https://www.st.com/resource/en/datasheet/lis2dw12.pdf).
- [Microchip MCP1700 data sheet](https://ww1.microchip.com/downloads/en/DeviceDoc/MCP1700-Data-Sheet-20001826F.pdf).
- [TI BQ25170 data sheet](https://www.ti.com/lit/ds/symlink/bq25170.pdf).
- [Johanson antenna reference and evaluation circuit](https://www.johansontechnology.com/docs/3827/Antenna-2450AT18A0100001E-Rev4.0.pdf).
