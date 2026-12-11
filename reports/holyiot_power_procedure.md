# Holyiot complete-assembly power measurement

Use the Phase 2A/2B baseline `bd91e8c080a2539be9c5aa6c029c1d03d42b0037`.
Its verified HEX SHA-256 is
`bf6152767947570f0f73bc074a394263828bb01c88e4bfec31e5c54ef6b9de43`.
For a later run, record the candidate commit or HEX hash in the same way.

1. With outputs off, connect the Otii Arc main + and − to the existing
   Holyiot assembly 3.3 V input and ground. Include both sensor breakouts.
   Disconnect the bench supply and all debugger connections to the target.
2. Select Power Box at **3.30 V**. Enable Main current and Main voltage
   recording. Enable Main power if available. Keep the same leads, adapter,
   Otii range and sample-rate settings for both runs.
3. Start one Otii recording. Note its start time including the time zone.
   Turn on the Arc output and leave the assembly still. Tell the test operator
   after the recording is running. Leave the assembly powered for the run.
4. Run the existing verifier from a Bleak-enabled Python.

   ```powershell
   $python = Join-Path $env:TEMP 'wing-ble-verifier/Scripts/python.exe'
   & $python tools/wing_ble_verify.py reports/holyiot_phase2c_power_baseline --power-profile --stage-seconds 30 --seconds 60 --reconnect-seconds 20
   ```

5. Stop the Otii recording after the verifier finishes. Save the project or
   export Main current, Main voltage and Main power to CSV. Include the
   recording start timestamp and each channel's units and sample rate.
   Keep the export with the matching BLE `events.jsonl`.

The verifier marks advertising without a connection, connected idle,
continuous streaming, disconnection and reconnection with UTC and Windows
monotonic time. The disconnect marker is issued after the central has
closed its GATT session. The next advertising stage starts after discovery
confirms the device is advertising. Use the UTC markers with the recording
start timestamp to select the same intervals. Leave a 2 s guard at each end
when calculating steady-state figures. If absolute timing is unavailable,
identify transitions in the recorded trace and state the alignment uncertainty.

For each steady-state window, report duration, mean and peak current,
mean voltage and energy integrated from measured power. If power is
unavailable, integrate voltage multiplied by current on a common time base.
Use identical window durations after optimization. Record sensor rates,
received samples, communication errors and buffer losses from the verifier.
BLE timing and battery validity come from the verifier. The assembly current
comes from Otii. Keep raw data on the bench.

[Qoitech wiring guide](https://docs.qoitech.com/en/user-manual/wiring-up) ·
[Qoitech recording and CSV export](https://docs.qoitech.com/en/user-manual/projects)

## Debugger comparison and manual Phase 2C measurements

Use the same verified HEX, supply, sensor population, BLE state and
measurement duration for all three A/B/C runs.

| Label | Bench configuration |
| --- | --- |
| A | SWD physically connected and debugger or RTT session active. |
| B | SWD physically connected, debugger session closed, then a verified target-only cold power cycle. |
| C | SWD physically removed at a safe connector while the Otii output is off, then a verified cold power cycle. |

Verify the Arc is the only supply at 3.30 V. Use a 50 mA current limit
where supported. With the bench tool, `--external-supply` commands the
J-Link target power output off. Observe Main voltage during power-off
and report if it stays above 0.30 V. Never use COM7 as an Otii automation
interface. A BLE link disappearing does not by itself quantify the rail.

Use the desktop recorder and export the measured channels after the test.
Preserve previous recordings. Record the debugger state, build SHA-256,
operating interval and channel scales alongside each export.

Run the stage harness at 30 s advertising, 30 s connected idle, 60 s
streaming, 30 s disconnected advertising and 60 s reconnected streaming.
For P01, select the first 10 s after the actual rising supply edge in
the export. The BLE reconnect marker helps locate that edge.

```powershell
& $python tools/wing_ble_verify.py reports/holyiot_power_C --power-profile --stage-seconds 30 --seconds 60 --reconnect-seconds 60 --build-id <HEX_SHA256>
python tools/wing_otii_analyse.py <export.csv> --time '<exact time header>' --current '<exact current header>' --voltage '<exact voltage header>' --events reports/holyiot_power_C/events.jsonl --recording-start '<ISO timestamp with offset>'
```

Select explicit channel scale factors when the export uses mA, mV or ms.
Use `--window cold_startup=START_S:END_S` for the observed rising edge and
its next 10 seconds. The analyser reports mean voltage, mean and peak
current, mean and peak power, and integrated energy. Use measured power
via `--power` where available. Otherwise it combines time-aligned current
and voltage. The timing alignment, ADC configuration and wiring should
appear alongside the statistics.

## Quiet RTT checkpoint with the BLE soak

Record Main current and Main voltage from before the manual cold cycle
until the first 60 s of BLE streaming have elapsed. Use 3.30 V, the same
current limit and physical SWD disconnection at a safe connector while
target power is off. Keep the assembly powered and stationary after
stopping the recording so the central can finish the 30-minute soak.

For the combined run, pass `--power-profile --stage-seconds 30 --seconds
1800 --reconnect-seconds 60` to the BLE verifier. The analyser stage
filters for the short recording are `--stage advertising
--stage connected_idle_1 --stage research_window_1`. Use the measured
voltage edge for the separate 10 s cold-start window. Save the export,
the recording start time with time zone and the full HEX SHA-256.

## Phase 2D P0.04 measurement

The manual Otii Arc run `Int01P004_844` captured Main current and Main
voltage for 170.657 s at 3.30 V with J-Link physically detached.
Build SHA-256 `54dfc2c47d9c5180f7dd244a24b4980b703d71ba6a1cb8f3276bf891e9553b5f`.
The export starts at 0 V and power returns at 11.816 s. Cold-start
peak current was 73.986 mA. Timestamps below are relative to export start.

| Window | Range (s) | Mean current (mA) | Mean power (mW) | Peak current (mA) |
| --- | ---: | ---: | ---: | ---: |
| First standby plateau | 25–55 | 10.640 | 35.127 | 10.786 |
| Pre-wake plateau | 75–105 | 10.998 | 36.309 | 11.329 |
| Captured wake transient | 106–108 | 11.780 | 38.895 | 17.415 |
| BLE streaming plateau | 112–127 | 12.465 | 41.156 | 20.359 |
| Post-stream standby plateau | 145–165 | 10.989 | 36.279 | 11.307 |

Mean voltage was 3.301–3.302 V across these windows. Power is the
time-weighted product of the exported current and voltage. Windows use
the trace transitions and observed BLE run order. The CSVs provide
relative time, so they do not give a precise motion-to-connection
timestamp. Current is for the complete fixture and does not isolate
the MCU. The raw exports are archived locally with the candidate.
