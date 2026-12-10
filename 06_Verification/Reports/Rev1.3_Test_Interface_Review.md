# Rev 1.3 test interface review

Removed TP6, TP8, TP12 and TP13 from the schematic and PCB. Removed
the duplicate UART footprint copies. Kept one schematic-linked land
for each UART net. No additional PCB test points were added.

The bottom bench group has five exposed 1.5 mm lands at 2.54 mm pitch:
TP7 GND, TP10 SDA, TP11 SCL, TP20 UART_TX and TP21 UART_RX. The lands
have no paste. Reference and signal text belong to each footprint.
TP17 and the J3 programming interface are unchanged.

The seven removed PRESS_INT track segments formed one branch from U4
to TP13. The saved board had no connection from that branch to U5.
The schematic PRESS_INT net still connects U4 and U5; complete the
main connection during manual routing. The other 83 saved tracks and
vias are identical to the checkpoint. The retained SDA and SCL
branches still contact their enlarged lands. No new copper was added.

The existing TP22 and TP23 pads are retained at their saved positions.
Their schematic symbols and paths now identify the CHG_TS and GND
connections. The PCB still needs routing and a physical thermistor
check. Do not enable onboard charging until those checks are complete.

Electrical rules check (ERC): 0 errors and 2 existing warnings.
Design rules check (DRC): 21 violations and 111 unconnected items.
No new violations. The prior design had 22 violations and 116
unconnected items.
