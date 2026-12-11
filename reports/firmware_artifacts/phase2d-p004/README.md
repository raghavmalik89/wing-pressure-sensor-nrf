# Experimental Holyiot motion standby

Phase 2D is partially validated. P0.04 supersedes P0.05 for the Holyiot
fixture only. Rev 1.3 custom PCB P0.04 is BUTTON_N.

The candidate uses the Holyiot build flags
`-Ble -PowerPoll -QuietRtt -TwimPm -Dcdc -MotionStandby -StandbySeconds 10`.
The exact standby and independent INT1 audit HEX and ELF are below this
directory. The audit used the same candidate tree with the two C files
under `audit-source/` substituted in `04_Firmware/holyiot_dev/src/`.
Use the Holyiot flash tool with the appropriate artifact parent directory.

| Image | SHA-256 of HEX |
| --- | --- |
| Bench standby 10 s | `54dfc2c47d9c5180f7dd244a24b4980b703d71ba6a1cb8f3276bf891e9553b5f` |
| INT1 audit | `066dabb7ddd3749f50a1cca4cf060454a53d5c26fb19ad60f3a0e25c9c49c09f` |

The P0.04 audit confirmed active-high, latched INT1 at approximately
125 mg, clearing on the source read, and reassertion after further motion.
One System OFF reset restored BLE and clean sensor streaming. A stationary
20-second recording stayed active beyond the 10-second inactivity threshold.
Later motion changed Otii current, but automated BLE rediscovery timed out.

The operator subsequently reported ten stable manual wake cycles. These are
operator observations. The automated verifier confirmed one System OFF wake.
The standby plateaus measured 10.64–11.00 mA across the complete fixture.
See the [power report](../../holyiot_power_procedure.md#phase-2d-p004-measurement)
and [BLE events](../../holyiot_phase2d_p004_wake_live/events.jsonl).

On `main`, Holyiot was restored to continuous image `1914c199`.
