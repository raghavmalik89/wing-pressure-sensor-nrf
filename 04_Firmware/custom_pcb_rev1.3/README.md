# Rev 1.3 custom PCB firmware interface — UNVALIDATED

This is a migration reference for the frozen Rev 1.3 schematic.
It supplies no board registration, build target or firmware image.
Use `main` and the exact `1914c199` image on the Holyiot YJ-16013 fixture.
The project programmer checks the registered Holyiot FICR device ID before
writing. Keep the Rev 1.3 board off that programming path.

Source: [active KiCad schematic](../../03_Hardware/KiCad/Rev1/Wing_Rev1.kicad_sch),
including sheets 01 through 05. Pin connectivity was checked against a
fresh `kicad-cli sch export netlist --format kicadxml` export from that
schematic. Population follows the schematic DNP flags and
[frozen assembly BOM](../../08_Release/Rev1.3/Wing_Rev1.3_BOM.csv).
The [hardware design interface](../../02_System_Design/Rev1.3_Hardware_Design_and_Firmware_Interface.md)
contains power and bench wiring details.

## Signal comparison

U4 pad numbers refer to the Rev 1.3 nRF52832-QFAA-R. Peripheral direction
is relative to U4. I²C addresses are 7-bit.

| Interface | Rev 1.3 custom PCB | Holyiot bench fixture |
| --- | --- | --- |
| I²C SDA | P0.06, pad 8. TP10, U5.4 and U6.4. R50 pulls up to 3.0 V. | P0.06, nominal 3.30 V bench supply. |
| I²C SCL | P0.07, pad 9. TP11, U5.2 and U6.1. R51 pulls up to 3.0 V. SDA and SCL pull-ups are 4.7 kΩ. | P0.07. The validated bus runs at 100 kHz. |
| BMP581 address and mode | `0x46`. U5 SDO pad 5 is grounded and CSB pad 6 is high at PRESS_IOV. Separate 10 Ω feeds R52 and R54 supply VDD and VDDIO. | `0x47`, polled at 50 Hz. |
| BMP581 INT | P0.08, pad 10, from U5.7 (PRESS_INT). Start with polling. | No pressure interrupt in the validated image. |
| LIS2DW12 address and mode | `0x19`. U6 CS pad 2 and SA0 pad 3 are tied high. VDD/VDDIO tie to 3.0 V. | `0x19`, polled at 100 Hz. |
| LIS2DW12 INT1 | P0.05, pad 7, from U6.12 (ACC_INT). | P0.04 was demonstrated by the experimental branch. Continuous firmware polls. |
| LIS2DW12 INT2 | U6.11 is unconnected. | No INT2 used. |
| Battery monitor | P0.02/AIN0, pad 4. R9/R10 are 1 MΩ each, measuring SYS_IN/2. The divider source impedance is 500 kΩ. | No battery divider in the validated fixture profile. The optional Holyiot ADC diagnostic measures internal VDD. |
| User button | P0.04, pad 6, BUTTON_N. SW1.3 to GPIO, SW1.2 to GND, C59 shunts the GPIO to GND. Input pull-up and active-low. | No button assigned in the continuous image. |
| LED | P0.11, pad 14, LED_N. Sinks current through D3 and R53. | No user LED assignment in the continuous image. |
| UART TX | P0.27, pad 39, TX to TP20. | RTT is the bench console. No UART assignment in the continuous image. |
| UART RX | P0.28, pad 40, RX from TP21. Use TP7 for the service adapter ground. | No UART assignment in the continuous image. |
| SWD | J3.1 VTref to 3.0 V VDD, J3.2 and J3.6 GND, J3.3 to dedicated SWDIO pad 26, J3.4 to dedicated SWCLK pad 25, J3.5 to P0.21/nRESET pad 24. | SWDIO/SWCLK contacted with probes. J-Link can back-power the fixture. |
| Reserved grounded pins | P0.25/pad 37 and P0.26/pad 38 connect directly to GND. Leave both high impedance with no pulls. | No equivalent firmware pin assignment. |
| High-frequency clock | Y1 is 32 MHz between XC1 pad 34 and XC2 pad 35. C36 and C37 are 12 pF to GND. | Module carries a 32 MHz crystal. |
| Low-frequency clock | P0.00/XL1 pad 2 and P0.01/XL2 pad 3 route to Y2. Y2 and C38/C39 are DNP. Select internal LFRC for this population. | Continuous BLE build uses LFRC. |
| DC/DC | DCC pad 47 → L1 10 µH → L2 15 nH → DEC4 pad 46. C35 1 µF from DEC4 to GND. U2 supplies the 3.0 V rail. Use internal LDO for initial bring-up and qualify the assembled filter before enabling DC/DC. | Module filter uses L2 10 µH, L3 15 nH and C7 1 µF per the module schematic. DC/DC is validated on the Holyiot and DCDCEN was read as 1. |

Unconnected U4 GPIOs on Rev 1.3 are P0.03, P0.09–P0.10,
P0.12–P0.20, P0.22–P0.24 and P0.29–P0.31. U4 pad 32 (DEC2)
and pad 44 (NC) are open. DEC1 pad 1 and DEC3 pad 33 carry the
schematic decoupling. U4 VDD pads are 13, 36 and 48. VSS pads are 31,
45 and exposed pad 49. U4 ANT pad 30 connects to the Rev 1.3 RF match.

## Template scope

`rev13.overlay.in` is deliberately outside the build and flash paths.
It captures preliminary pinctrl, address and ADC selections. Its sensor,
ADC, UART and I²C nodes are disabled. `rev13.conf.in` records the
initial LFRC choice. Keep the default external-charge assembly and the
charger population disabled. The existing [coordinate transform](../Pin_Map.md#u6-coordinate-transformation)
must be verified on the assembled board before applying it to telemetry.
Use separate custom hardware identification and artifact paths when creating
an executable target.
