# Rev 1.3 firmware pin map changes

See the [complete Rev 1.3 and Holyiot comparison](custom_pcb_rev1.3/README.md).

See the [hardware design and firmware interface](../02_System_Design/Rev1.3_Hardware_Design_and_Firmware_Interface.md)
for the complete wiring diagram, electrical specification and bench setup.

| Net | nRF52832 GPIO | QFAA pad | Function |
| --- | --- | --- | --- |
| UART_TX | P0.27 | 39 | UART transmit from the sensor to TP20. |
| UART_RX | P0.28 | 40 | UART receive into the sensor from TP21. |
| BUTTON_N | P0.04 | 6 | Active-low SW1. Retain the internal pull-up. |
| GND | P0.25 and P0.26 | 37 and 38 | Reserved. Do not drive; both pins are grounded for erratum 138. |

Use a 3 V logic interface. Use TP7 for adapter ground.
Do not connect a 5 V interface or use the adapter to power the board.
Keep UART disabled unless needed. Disconnect UART pin selection and return
these GPIOs to their low-power states before entering System OFF. Verify no
backfeed from an attached debug adapter.

## U6 coordinate transformation

Use the component-side view with the antenna at the left and USB-C at the
right. Define board +X toward USB-C, board +Y toward the upper edge, and
board +Z out of the component side. This is a right-handed frame. KiCad
coordinates increase to the right and down in this view.

U6 is on F.Cu at 0 degrees. In millimetres, pad 1 is at (128.1125, 111.925),
pad 4 is at (128.1125, 113.425), and pad 10 is at (129.6375, 111.925).
Mirror the [ST DS11811 Rev 9, Figure 2 bottom view](https://www.st.com/resource/en/datasheet/lis2dw12.pdf#page=4)
to compare with the board top view. The marked pin-1 corner is opposite both
positive in-plane axes in the ST perspective drawing. With +Z out of the
package, +X follows pad 1 toward pad 4, and +Y follows pad 1 toward pad 10.
The PCB arrows mark the **sensor** axes, not the board frame.

For calibrated sensor readings, transform into board coordinates:

```text
a_board_x =  a_sensor_y
a_board_y = -a_sensor_x
a_board_z =  a_sensor_z
```

This is a -90 degree rotation about board +Z. Apply it after decoding and
scaling the signed samples. Use the same transform in data logs.
Verify both signs on each axis with a six-face static test after assembly.
The transform does not define the enclosure or wing axes.

Retain firmware debounce and long-press control. Wait until the button is
released and the input is high before entering System OFF. Configure
P0.04 as input with pull-up and low-level SENSE. A press asserts DETECT and
wakes the MCU with a reset. Test short press, long press and held-button
entry with the debugger disconnected. C59 is fitted in the default
Rev 1.3 assembly.

References: Nordic [QFAA pin map](https://docs.nordicsemi.com/r/bundle/ps_nrf52832/page/pin.html),
[UART](https://docs.nordicsemi.com/r/bundle/ps_nrf52832/page/uart.html),
[GPIO](https://docs.nordicsemi.com/r/bundle/ps_nrf52832/page/gpio.html),
and [erratum 138](https://docs.nordicsemi.com/r/bundle/errata_nrf52832_rev3/page/err/nrf52832/rev3/latest/anomaly_832_138.html).
