# Holyiot firmware progress

## Phase 2C stability and power

The validated baseline is `bd91e8c` on GitHub `main`, tagged
`v0.2.0-holyiot-ble`. Phase 2C changes are local. Ten baseline full resets
passed POST, advertising and GATT identity. The preserved fault-test
capture shows first-attempt recovery of both sensors and a watchdog reset
after an injected acquisition stall.

The normal polling candidate is firmware 0.2.1 with no fault injection.
A full system reset adopts the retained nRF52832 watchdog and boots without
a second reset. The verified polling image uses 125,412 B flash and 45,376 B
RAM. Its short stream received all 1,248 pressure and 2,503 acceleration
samples in 25.032 s. All 59 RTT audit samples matched. The pressure and
acceleration output rates remain approximately 50/100 Hz.

The first cold check passed with debug closed and its leads still
connected. Use the Otii Desktop recorder manually for power checkpoints.
The quiet RTT firmware passed two BLE streams at 49.85/100.04 Hz in the
first session, with zero missed deadlines, I²C errors and stream losses.
The 30-minute BLE stream received all 89,732 pressure and 180,078
samples at 49.851/100.045 Hz. No I2C errors, packet gaps or stream losses
were recorded. The reconnect stream passed. All five cold boots
are verified. The manual Otii export and bench tests of the opt-in DC/DC
and BLE 2M builds are pending. See the [Phase 2C report](phase2c_optimisation.md)
and [Otii procedure](holyiot_power_procedure.md).

The TWIM runtime PM candidate `153176fb` passed flash readback and
60 s streaming at 49.853/100.045 Hz, with zero I2C errors and stream
gaps. Register snapshots show TWIM disabled between transactions.
The recovery image `ea4a750d` remains archived. The operator reported
12.719 mA at 3.30016 V standalone. Live DCDCEN readback was 0.
DC/DC candidate 1914c199 programmed, read DCDCEN=1 and passed BLE.
Standalone DC/DC current was 3.665 mA advertising and 3.847 mA
streaming, with 15.737 s at zero volts during the cold cycle.

The 30-minute release regression passed on archived image `1914c199`.
The 1,800.031 s stream delivered 89,731 pressure and 180,073
acceleration samples at 49.852 and 100.045 Hz. Zero communication
errors, stream losses and malformed frames. The 15.046 s reconnect
delivered 750 pressure and 1,504 acceleration samples.
[Soak events](holyiot_phase2c_twim_dcdc_release/events.jsonl) |
[Raw BLE notifications](../06_Verification/Test_Data/Raw/BLE_1914c199_release_soak.zip)

## Phase 2A/2B BLE connectivity and binary telemetry

Bench test on 2026-12-10 (JST), Holyiot YJ-16013, firmware **0.2.0**.
The `-Ble` build uses the existing application, drivers and BMP581 I²C
write fix. The BLE overlay enables the high-frequency crystal for radio
operation and LFRC calibration. It keeps the internal low-frequency RC
clock. The separate Phase 1C profile rebuilt at 36,160 B flash and
13,400 B static RAM. The original validated image remains separate.

### Hardware results

Windows discovered the advertised service and name **WING-73817271**, read
permanent ID **9F8829D773817271**, and verified all five standard Device
Information fields. The central reported ATT MTU **247**. Zephyr logged
ATT TX/RX limits **527/247** and capped notifications at 244 bytes. Both
directions negotiated **251-byte data length**. The link settled at a
**45 ms** connection interval, **0** peripheral latency and **4 s**
supervision timeout. Legacy advertising used 250 ms and configured 0 dBm.
Scan RSSI was −62 dBm on the first connection and −61 dBm on the second.

| First stream, 122.038 s host time | Acquired into session | Received | MCU rate | Host count rate | Inferred acquisition misses |
| --- | ---: | ---: | ---: | ---: | ---: |
| BMP581 | 6,085 | 6,085 | 49.854 Hz | 49.862 Hz | 0 |
| LIS2DW12 | 12,210 | 12,210 | 100.041 Hz | 100.051 Hz | 0 |

No packet gaps, sample gaps, malformed frames, I²C errors, notification
submission errors or healthy-stream overflow drops occurred. One polling
deadline per sensor had been skipped before Start. The counters stayed
unchanged during streaming. Stop drained both queues. Samples acquired after
the stop boundary continued the sensor sequences outside this session.
The receiver saw 1,462 notifications, including the final diagnostic.

Advertising resumed 15 ms after the first disconnect in the RTT trace. Between
the first final diagnostic and the next initial read, acquisition advanced
by 519 pressure and 1,042 acceleration samples. The rings retained 750
and counted 811 overflow drops in that interval. The reconnected central
started a distinct session and received all 401 pressure and 806 acceleration
samples with no gaps. The audit matched acquisition timestamps and every raw
field for 102 pressure and 204 acceleration samples across both streams.

Phase 1C host rates were 49.85 Hz and 100.03 Hz. BLE host and MCU estimates
were close on this bench run. Radio-profile LFRC calibration was enabled.
Independent clock characterization remains open. The radio uses the
high-frequency crystal as specified by the SoC vendor.
[Nordic clock specification](https://docs.nordicsemi.com/r/bundle/ps_nrf52832/page/clock.html?section=frontpage_clock)

The BLE image uses **122,524 B flash (23.37%)** and **51,152 B static RAM
(78.05%)**, increases of **86,384 B flash and 37,752 B RAM** over the
validated Phase 1C baseline. Remaining linker regions are **401,764 B flash**
and **14,384 B RAM**. The sensor rings occupy **13,500 B** for 250 pressure
and 500 acceleration records. Minimum observed unused stack was **440 B** for acquisition and **1,000 B** for transport.

### Implementation and reproduction

- `04_Firmware/holyiot_dev/src/wing_ble.[ch]` adds the native Zephyr
  peripheral, GATT services, session control and lower-priority transmission.
  The bounded rings retain the newest data during disconnection. A clean
  Start boundary discards history. Stop drains that session and sends its
  final diagnostic. The normal image reports battery unavailable.
- `shared_protocol/wing_protocol.h` and the [wire specification](../shared_protocol/README.md)
  define the stable UUIDs, little-endian layout, raw units, sequence rules,
  timestamps and receiver-side naming conventions. ATT MTU below 127 bytes
  rejects streaming. An allowed application batch can use several complete
  notifications.
- `tools/wing_ble_verify.py` uses Bleak 3.1.0 in an isolated temporary
  environment and records raw notifications, decoded samples, RSSI and
  arrival timestamps. The decoder also passed focused signed-value, short
  frame, sequence-wrap and 64-bit-time checks.
- Build with `04_Firmware/holyiot_dev/build.ps1 -Ble -BuildDir <path>`.
  Flash and capture RTT with `tools/holyiot_bench.py <build> <trace> --system-reset --seconds 184`.
  A core-only debugger reset after the first download produced a boot bus
  fault. A true nRF system reset booted the same verified image. The RTT
  capture logs every 64th sample for comparison. Use `-BleVerbose` for
  detailed acquisition troubleshooting.
- Run `wing_ble_verify.py <new-output-dir> --seconds 122 --rtt <trace>`
  with a Bleak-enabled Python. The optional reconnect test runs by default.
- The lab GATT service supports Start/Stop and read-only configuration.
  Pairing, authorised commissioning, persistent settings and receiver clock
  synchronization remain deferred. Next, implement the Phase 2C commissioning
  and configuration path on the versioned protocol.

[RTT trace](holyiot_phase2_air_rtt.txt) ·
[Central events and summary](holyiot_phase2_air/events.jsonl) ·
[Raw notifications](holyiot_phase2_air/notifications.jsonl) ·
[Decoded measurements](holyiot_phase2_air/measurements.csv)


## Phase 1C device management and diagnostics

Holyiot YJ-16013 bench firmware **0.1.2**, protocol **1.0**. The factory
DEVICEID is **9F8829D773817271**, encoded as 16 uppercase hexadecimal digits
with DEVICEID[1] first and leading zeros preserved. The generated name is
**WING-73817271**. J-Link readback matched the application ID. A hardware
SYSRESETREQ retained the ID and produced RESETREAS **0x00000004**. Startup
captures the raw reason before clearing those flags. After the operator cycled target power, a reset-free J-Link attach recovered a fresh boot banner with RESETREAS **0x00000000** and the same FICR ID and name. Both sensors passed POST. The voltage monitor did not record the off interval.

Power-on self-test checked identity, configuration, I²C, both sensor IDs and
configuration readback, and the enabled ADC diagnostic. Both sensors reached
READY and RUNNING. Holyiot capability, enabled, and final valid masks were
0x00000007 for pressure, temperature and acceleration. POST can enter DEGRADED
and poll the remaining functional sensor when only one initializes. The
single-sensor failure path was inspected and compiled. A physical single-sensor fault was not injected.

### Regression on the normal image

Host RTT elapsed time **123.625 s**. MCU uptime elapsed **128.000 s**.

| Sensor | Samples | Host rate | MCU rate | I²C errors | Failed reads | Estimated missed samples | Skipped poll deadlines |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| BMP581 | 6,163 | 49.85 Hz | 48.15 Hz | 0 | 0 | 0 | 1 |
| LIS2DW12 | 12,367 | 100.03 Hz | 96.62 Hz | 0 | 0 | 0 | 1 |

Phase 1B host rates were 49.86 Hz and 100.02 Hz. Every reported sequence was
present. The deadline counter measures skipped polling slots. The missing
sample estimate uses data-ready spacing. Host rates use sample sequences and
RTT arrival times, and MCU rates use the common sample timestamp clock.
Final diagnostics reported zero fault flags. A controlled tilt in the operator-defined −X direction passed on the repeat capture. One-second mean sensor X rose from +0.070 g to +0.735 g while Z fell from +1.013 g to +0.730 g. The gravity vector rotated about 41° and returned within about 0.5° of the starting vector. Stationary magnitude was about 1.019 g. The raw sensor reading moved toward +X for this operator-labelled direction. The installation coordinate transform was not established by this test. Keep the 45° limit on this probe setup.

The normal image used **36,140 B flash (6.89%)** and **13,400 B RAM (20.45%)**,
an increase of **1,820 B flash** and **208 B RAM** from Phase 1B. The separate
ADC diagnostic image used 42,520 B flash and 13,664 B RAM.

### Voltage measurement

Netlist export from the Rev 1.3 schematic verified SYS_IN → R9 → VBAT_ADC →
U4 pad 4 (P0.02/AIN0), with R10 from VBAT_ADC to GND. R9 and R10 are each
1 MΩ, 1%. The source impedance is nominally 500 kΩ. Nordic permits up to
800 kΩ at 40 µs. Use 12-bit single-ended conversion, 0.6 V internal reference,
gain 1/6 and initial offset calibration. The nominal input full scale is 3.6 V.
Divider scaling comes from devicetree. The measured node is SYS_IN. Battery
warning thresholds are disabled.

The Holyiot opt-in diagnostic measured the internal VDD channel at **3,254
to 3,256 mV**, raw counts 3,703 and 3,705, versus **3,317 mV** J-Link VTref.
This exercised SAADC acquisition and conversion. External AIN0 wiring and
the divider were not measured. The normal Holyiot image was restored with
battery ADC unavailable and measurement validity false. The normal profile
has no voltage input node or ADC driver. See the [Nordic SAADC specification](https://docs.nordicsemi.com/r/bundle/ps_nrf52832/page/saadc.html?section=register.ENABLE).

### Implementation and next task

- `04_Firmware/common/wing_device.[ch]` holds identity, version, capability,
  configuration, diagnostics and lossless sample types.
- `04_Firmware/common/wing_battery.[ch]` holds ADC readiness, calibration,
  raw count, voltage conversion, timestamps, validity, warning flags and errors.
- `04_Firmware/holyiot_dev/` ties POST and health to the existing acquisition
  loop. The raw P/A fields, polling schedule, board definition and BMP581
  write fix carry forward. The optional `adc_vdd.overlay` selects the diagnostic.
- `tools/holyiot_bench.py` verifies the image and factory ID and supports
  software reset and cold attachment. `AGENTS.md` records transmitter and
  receiver ownership.
- Schema 1 settings are in RAM. The 49 Hz pressure request and zero battery
  interval were rejected with EINVAL. The validated hardware profile accepts
  50/100 Hz, and interval values can be changed through the application
  update API. Readback verifies actual hardware settings separately.
- Settings/NVS, controlled sensor reinitialization, hardware watchdog
  activation and BLE transport are deferred. The acquisition heartbeat and
  last-success timestamps are available for a watchdog supervisor. Next,
  validate the physical divider against a known voltage on the custom PCB and
  test degraded boot and recovery with one sensor disconnected.

[Regression capture](holyiot_phase1c_regression.txt) ·
[ADC capture](holyiot_phase1c_adc.txt) ·
[Normal image restoration](holyiot_phase1c_restored.txt) ·
[Hardware system reset](holyiot_phase1c_sysreset.txt) ·
[Cold-boot RTT attach](holyiot_phase1c_negx_attach.txt) ·
[Controlled −X tilt capture](holyiot_phase1c_tilt_negx.txt)

Build a separate normal image with `build.ps1 -BuildDir <path>`. Add
`-AdcDiagnostic` in a separate build directory for the internal VDD profile.
Use the existing RTT tool with `--seconds 142` for the full regression, or
`--readback-only --system-reset` for a SYSRESETREQ capture of the flashed image.


## Phase 1B dual-sensor validation

The Holyiot YJ-16013 bench setup retained the Phase 1A board definition, 100 kHz
I²C bus, BMP581 startup sequence, 50 Hz output data rate and single-transaction
write fix. The native LIS2DW12 driver configured address 0x19 at 100 Hz in
high-performance mode, ±2 g. Register readback was CTRL1=0x54, CTRL2=0x0C and
CTRL6=0x00. The probe also confirmed BMP581 ID 0x50 and LIS2DW12 ID 0x44.

Each sensor has its own polling deadline and data-ready check on the shared bus.
Both use one monotonic MCU timestamp in microseconds and separate sequence
numbers. The test reads complete register bursts and writes each sample to RTT.
There is no application filtering. The sensor bandwidth settings use their
defaults.

| Sensor | Samples | Host rate | MCU rate | Missed estimates | I²C errors | Failed reads |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| BMP581 | 6,163 | 49.86 Hz | 48.15 Hz | 0 | 0 | 0 |
| LIS2DW12 | 12,364 | 100.02 Hz | 96.59 Hz | 0 | 0 | 0 |

Host elapsed time between test markers was **123.609 s**, and MCU elapsed
time was **128.000 s**. The host rate uses sample sequence progression and RTT
arrival time. The MCU rate uses the corresponding sample timestamps. The
missed count estimates losses from intervals between observed data-ready
events. The host received every reported sequence in this capture.

The first 5 s of stationary LIS2DW12 data gave mean XYZ of
(0.0726, 0.0654, 1.0136) g and mean magnitude **1.0183 g** (9.99 m/s²).
The Phase 1B capture showed no sustained change in the gravity vector. See the Phase 1C repeat capture for the controlled tilt result.

Linker use was **34,320 B flash (6.55%)** and **13,192 B RAM (20.13%)**.
The [raw transcript](holyiot_phase1b_capture.txt) includes the verified HEX
SHA-256, register readback, timestamps, samples and run counters.

### Reproduce Phase 1B

```powershell
$build = Join-Path $env:TEMP 'wing-holyiot-phase1b'
pwsh -NoProfile -File ./04_Firmware/holyiot_dev/build.ps1 -BuildDir $build
$python = 'C:/ncs/toolchains/dcbdc366a1/opt/bin/python.exe'
$trace = "reports/holyiot_phase1b_$(Get-Date -Format yyyyMMdd_HHmmss).txt"
& $python -u tools/holyiot_bench.py $build $trace --seconds 143
```

Each RTT sample line starts with its host arrival time. Firmware sample fields
are `P sequence timestamp_us temperature_u24 pressure_u24` and
`A sequence timestamp_us x_s16 y_s16 z_s16`. Sign-extend the BMP581
temperature word and divide it by 65,536 for °C. Divide the unsigned pressure
word by 64 for Pa. Divide the signed LIS2DW12 words by 4 to recover the
14-bit counts, then multiply by 0.244 mg per count.

## Phase 1A pressure-only validation


Bench test on 2026-12-10 (JST). Stages A–C passed on the Holyiot YJ-16013.
At that milestone the LIS2DW12 had passed identification. Its acquisition and movement
test were pending.

## Bench configuration and results

| Item | Result |
| --- | --- |
| Module | Holyiot YJ-16013, nRF52832-QFAA AAE0, external 3.3 V |
| Programming | J-Link 69660487, SWD at 1 MHz, 3.317 V VTref during final run |
| Clock and output | Internal low-frequency RC oscillator, RTT channel 0 |
| Shared bus | I²C at 100 kHz, SDA P0.06, SCL P0.07. Sensor interrupts have no MCU connection. |
| BMP581 ID | Address 0x47, register 0x01 read 0x50 |
| LIS2DW12 ID | Address 0x19, register 0x0F read 0x44 |
| BMP581 mode | Normal, nominal 50 Hz, ODR_CONFIG readback 0xBD. Poll data-ready status over I²C. |
| Timed window | 60.844 s between host RTT markers, 62.001 s reported by MCU uptime |
| Acquisition | 2,986 data-ready events and 2,986 successful pressure/temperature samples |
| Measured rate | About 49.8 samples/s from sequence progression during steady host-monotonic capture. The full-window MCU calculation is 48.16 samples/s. |
| Errors | 0 communication errors, 0 failed sample reads, 0 inferred missed samples in the timed window |
| RTT reporting | 620 sample lines in the timed window, about 10.2 lines/s by host time |
| Reported values | 101,933–101,940 Pa and 20.196–20.243 °C |
| Memory | 28,528 B flash (5.44%) and 13,072 B RAM (19.95%) |

The missed-sample count estimates gaps from the spacing between data-ready
events and the nominal 20 ms period. It is not a sensor hardware counter.
The RTT transcript keeps the approximately 10 Hz subset of unfiltered driver
readings. The synchronous Zephyr driver truncates BMP581 pressure to whole
pascals. Raw pressure register words and every acquired sample are not archived
by this bench image. Host timestamps are RTT arrival times. Use the two clocks
as separate estimates until the target time base is characterized.

- [Sensor-only startup and ID trace](holyiot_probe_20261210.txt)
- [Completed sampling trace with flash image SHA-256](holyiot_bmp581_20261210d.txt)

## Implementation and known issues

- `04_Firmware/holyiot_dev/` contains the board, probe and pressure application,
  devicetree configuration and Windows build script. The build script stages
  sources outside the space-containing repository path for SDK Kconfig.
- `04_Firmware/common/acquisition.[ch]` holds native Zephyr pressure and
  temperature acquisition.
- `tools/holyiot_bench.py` verifies programmed HEX segments, clears the old
  RTT signature while halted, resets to the image vector, and starts RTT before
  releasing the core. It requires the new Holyiot startup banner.
- `AGENTS.md` records the repository conventions and recovery checkout.
- The early tests returned zero data-ready events or failed driver startup.
  The Holyiot build now wraps the SDK BMP581 synchronous write helper so the
  nRF52832 TWIM sends each register and payload together. The installed SDK
  is untouched. Recheck the workaround when upgrading the SDK. The build
  reports the SDK's experimental I2C_RTIO warning.
- The firmware configures the BMP581 data-ready status in standby before
  returning to normal mode. No MCU interrupt is used. See the
  [Bosch BMP581 datasheet](https://www.bosch-sensortec.com/media/boschsensortec/downloads/datasheets/bst-bmp581-ds004.pdf).

## Reproduce from the repository root

```powershell
$build = Join-Path $env:TEMP 'wing-holyiot-pressure'
pwsh -NoProfile -File ./04_Firmware/holyiot_dev/build.ps1 -BuildDir $build
$python = 'C:/ncs/toolchains/dcbdc366a1/opt/bin/python.exe'
$trace = "reports/holyiot_bmp581_$(Get-Date -Format yyyyMMdd_HHmmss).txt"
& $python -u tools/holyiot_bench.py $build $trace --seconds 72
```

Use a fresh transcript path for each run. Add `--readback-only` to verify and
capture the image already on the board without reprogramming. To run only the
ID probe, build with `-ProbeOnly` in a separate build directory and capture for
5 seconds. The environment handover and recovery firmware are in the separate
`Agent Wiki` checkout.

## Phase 2D P0.04 bench checkpoint

On 2026-12-11 JST, the Holyiot-only INT1 probe saw both GPIO
levels with data-ready. The active-high latched motion source at
approximately 125 mg asserted P0.04, a source read cleared it, and
return motion reasserted it. The custom PCB pin map is unchanged.

Bench build `54dfc2c4` (10-second standby) used 134,284 B flash and
45,920 B static RAM. With J-Link detached, a wake reported
`RESETREAS.OFF=0x00010000`. Its 20-second BLE stream held the
connection past the standby timeout and delivered 49.856 Hz pressure
and 100.042 Hz acceleration with zero sample gaps, I2C errors or
firmware faults. The acceleration deadline counter increased by one.
The initial diagnostic was read 2.545 s into the boot.

After disconnect, advertising ceased. Further tilts raised current,
but the 90-second BLE rediscovery timed out. The operator later reported ten stable manual wake cycles. The automated
trace does not verify those cycles. The branch remains experimental and
the final 600-second regression was deferred. Exact continuous build
`1914c199` was restored and passed a short BLE stream and reconnect.
See the [handover](firmware_handover.md#phase-2d-bench-status) and
[power measurements](holyiot_power_procedure.md#phase-2d-p004-measurement).
