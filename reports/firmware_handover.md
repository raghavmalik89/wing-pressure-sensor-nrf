# Holyiot transmitter development handover

## Build, verification and recovery

Use nRF Connect SDK 3.4.0 with its bundled Zephyr 4.4.0 and SDK
toolchain. Use J-Link 9.24a at 1 MHz SWD, RTT channel 0, 3.30 V
target supply and a Bleak-enabled Python environment. The repository
does not carry the global SDK or installed tool binaries.
The Windows build script stages the source to a space-free path.

```powershell
$build = Join-Path $env:TEMP 'wing-holyiot-release'
./04_Firmware/holyiot_dev/build.ps1 -BuildDir $build -Ble -PowerPoll -QuietRtt -IdleAudit -TwimPm -Dcdc
```

The exact reference is the [release HEX and ELF](firmware_artifacts/dcdc-1914c199/zephyr).
Both LDO recovery images are available in the same artifact directory.
Use `tools/holyiot_bench.py` with an artifact parent directory and
`--system-reset --external-supply` for verified flashing. Use
`tools/wing_ble_verify.py` for streaming and the existing
[Otii procedure](holyiot_power_procedure.md) for manual recording.
Disconnect J-Link from the target before an electrical cold boot.
Confirm the rail is at zero volts before restoring power.

| Image | HEX SHA-256 |
| --- | --- |
| Quiet RTT LDO | `ea4a750de089c496f267934de59f2e99f479e5d015289edd7136de3a655a6186` |
| TWIM runtime PM LDO | `153176fbf540b73020aca952a9c16ee6b28b50d00dd0d6a6f4b5df2a6099e9ec` |
| TWIM runtime PM DC/DC | `1914c199c0e4724988aac38743d58667ecc007a322b6988c6e7b192272a53f85` |

## ESP32-S3 receiver preparation

Use the existing
[ESP32-S3 Display DataLogger](https://github.com/raghavmalik89/ESP32-S3-Display-DataLogger)
as the receiver host. Its main branch uses ESP-IDF 6.1, with local
sensor acquisition in `main/acq`, a filter bank and USB session
capture. SD recording is documented as unverified on hardware.
Keep local vario acquisition independent of the wing BLE stream.
The integration boundary is the BLE service and
[binary protocol](../shared_protocol/README.md).
Reuse the version checks and decoded captures in
`tools/wing_ble_verify.py` as reference vectors. Preserve device ID,
session identity, per-sensor sequence, monotonic sample timestamps
and raw fields when handing samples to the datalogger. The receiver
owns flight metadata and time alignment. Implementation is deferred.

## Release verification

The source rebuild reproduced the archived DC/DC HEX SHA-256.
Linker use is 128,156 bytes flash (24.44% of 512 KiB) and 45,768 bytes
static RAM (69.84% of 64 KiB). About 19,768 bytes of RAM remain outside
the linked image. The existing DC/DC idle sample was 302,387 of
323,243 scheduler ticks, or 93.55% idle during advertising. Interrupt
work can be charged to the idle thread. The snapshot showed TWIM
disabled between transfers and no application busy-wait path was
found. The measured 3.665 mA advertising and 3.847 mA streaming
currents are recorded with the operating windows in the power report.

The Otii CSV pair for `1914c199` is preserved in the
[verification data archive](../06_Verification/Test_Data/Raw/Otii_1914c199_20261210.zip).
The LDO comparison export is archived separately. Its timestamps
cover a shorter interval than the operator's aggregate LDO result.

P0.05 is available on the Holyiot target. The existing devicetree
uses P0.06/P0.07 for I2C and assigns no other bench function to P0.05.
The standby trial routes the operator-wired LIS2DW12 INT1 to P0.05.
The continuous release image keeps the prior acquisition and GPIO
configuration. Standby hardware results are recorded separately.

## Baseline stability

The standalone DC/DC build passed 1,800.031 seconds of continuous
BLE streaming and a 15.046 s reconnect. The acceleration polling
deadline counter advanced from 1 to 41.
The longest intervals between recorded samples were 21.851 ms
pressure and 12.696 ms acceleration, below the 30 ms and 15 ms
inferred-loss thresholds. Every queued sample arrived with zero
sequence gaps, packet gaps, malformed frames or I2C errors.
[Release soak events](holyiot_phase2c_twim_dcdc_release/events.jsonl)

## Phase 2D bench status

The isolated INT1 probe and motion standby images compile.
Bench validation remains pending because J-Link reconnection and
operator motion were unavailable after the baseline soak. The
standby image was not flashed. Independent INT1 generation,
ten wake cycles, watchdog behaviour across System OFF, the
stationary active-recording check and Otii standby measurements
are still open.

The experimental source and images remain in the local project
archive under `08_Release/Archive/Phase2D_Unvalidated`. The research
baseline remains on the Holyiot. The release carries the validated
DC/DC firmware, both LDO recovery images, and the Rev 1.3 native
hardware design and manufacturing review.
