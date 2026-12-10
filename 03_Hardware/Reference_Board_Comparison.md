# nRF52832 reference board comparison

2026-11-28. Desk review only. No board was measured. These references guide
schematic capture. They do not approve a part or change the project gate.

| Known board | Battery and system supply | Radio-frequency (RF) path |
| --- | --- | --- |
| [Nordic Thingy:52, PCA20020](https://www.nordicsemi.com/Products/Development-hardware/Nordic-Thingy-52/Download) | The [Nordic hardware guide, power supply](https://docs.nordicsemi.com/r/bundle/ug_thingy52/page/ug/thingy52/hw_description/power_supply.html) shows USB charging for a nominal 1440 mAh pack, a board thermistor, and a 3.3 V buck regulator. The [published Nordic schematics, Figures 5 and 19](https://cdn.sparkfun.com/assets/0/3/3/e/1/16821-Nordic_Semiconductor_Thingy52_IoT_Sensor_Development_Kit-User_Guide.pdf) identify the XC6804A4E1 charger. The system and charger share the battery node. | Bare nRF52832-QFAA. Use it as a cross-check for Nordic's 0.8 pF and 3.9 nH chip-side match. Its downstream match uses a 2.2 pF series capacitor with an optional shunt inductor. Its Johanson **2450AT18B100** is not our **2450AT18A100E**. |
| [Adafruit Feather nRF52 Bluefruit, Rev G schematic](https://raw.githubusercontent.com/adafruit/Adafruit-nRF52-Bluefruit-Feather-PCB/master/Adafruit%20nRF52%20Bluefruit%20Feather%20rev%20G.sch) | MCP73831T-2ACI/OT with 10 kOhm on PROG, nominal 100 mA. USB has priority through a diode and a MOSFET changeover circuit. An AP2112 supplies 3.3 V. The [Microchip charger](https://www.microchip.com/en-us/product/mcp73831) has no cell-temperature sense input. | Uses a [Raytac MDBT42Q module](https://learn.adafruit.com/bluefruit-nrf52-feather-learning-guide/downloads). The module performs the radio match. The carrier board does not give a bare-chip layout to copy. |
| [Nordic nRF52 DK, PCA10040](https://docs.nordicsemi.com/r/bundle/ug_nrf52832_dk/page/ug/dk/kit_content.html) | [USB, external supply or coin cell](https://docs.nordicsemi.com/r/bundle/ug_nrf52832_dk/page/ug/dk/hw_power_supply.html). Not a rechargeable lithium-pack reference. | Useful as a radio and debug baseline on the bench. Use the package-specific Nordic reference layout for capture. |

## Battery path recommendation

1. Do not copy either nominal 4.20 V charger into this design. The [EEMB reference pack](https://macrogroup.ru/upload/iblock/949/sdw9fd7c7wn14aqfpszrj5vdsn760dz5/LP602030.pdf) lists a 4.220 V upper charge limit. [Torex](https://product.torexsemi.com/system/files/series/xc6804.pdf) lists a 4.230 V upper regulation limit at its specified nominal test condition. [Microchip](https://www.microchip.com/content/dam/mchp/documents/APID/ProductDocuments/DataSheets/MCP73831-Family-Data-Sheet-DS20001984H.pdf) specifies +/-0.75% for the Feather charger, giving about 4.232 V upper at the 4.20 V setting. The Thingy charge-current resistor network is for its larger pack.
2. If acquisition can stop during charge, retain the BQ25170 candidate with a hardware system disconnect. Evaluate its 4.10 V setting only after the pack maker confirms the reduced-voltage profile. Check termination with the residual load disconnected or accounted for.
3. If acquisition must continue during charge, use the [TI BQ25185 evaluation board schematic and layout](https://www.ti.com/lit/ug/sluucs1/sluucs1.pdf), Figure 4-1 and section 4, as the power-path reference. Connect the pack to BAT. Feed the proposed 3.0 V regulator from SYS, not from BAT. Do not connect SYS directly to logic. The [TI datasheet](https://www.ti.com/lit/ds/symlink/bq25185.pdf), Table 6-1, pairs 4.10 V with a 500 mA or 1100 mA programmed input limit, not 100 mA. Check total load, inrush and source allowance; the programmed limit is not permission to draw that current. Recheck the pack profile, termination, thermistor thresholds and regulator limits before schematic sign-off.

## RF path recommendation

1. Copy the [Nordic QFAA internal linear regulator reference](https://docs.nordicsemi.com/r/bundle/ps_nrf52832/page/ref_circuitry.html), Figure 1, Table 1 and PCB layout example, from the ANT pin to the 50 ohm feed. Copy the short 0.8 pF capacitor return through VSS pin 31 and the 3.9 nH series inductor placement. Do not copy the Thingy internal switching regulator into this circuit.
2. Use the [Johanson 2450AT18A0100001E layout](https://www.johansontechnology.com/docs/3827/Antenna-2450AT18A0100001E-Rev4.0.pdf), page 3, for the stock antenna family. Keep its board-edge placement, copper clearance and series-shunt-series tuning pads. Verify the reel part number. The reference fit is 1.0 pF and 3.9 nH in the series arms, with 2.7 nH to ground. Do not use the Thingy antenna matching values.
3. Calculate the feed width and spacing for the actual layer stack. Measure and tune the assembled antenna with the enclosure, battery, two mounting fasteners, magnets and backing fitted. Check over-the-air packet loss as well as impedance.

No schematic changes. Before charger selection, confirm the pack part number
and whether acquisition must continue on USB. The
[pre-capture review](../06_Verification/Reports/Preliminary_Schematic_Review.md)
contains the remaining circuit checks.
