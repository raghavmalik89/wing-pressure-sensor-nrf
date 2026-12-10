# Phase 2C baseline, RAM, stability and power

## Baseline release

The local baseline commit is `bd91e8c080a2539be9c5aa6c029c1d03d42b0037`
on `master`. It contains the validated firmware, board configuration,
protocol, host tools, controller RTT and compact wireless evidence. The
working copy retains the larger raw binary and decoded captures. The checkout
now tracks origin/main. GitHub main and tag v0.2.0-holyiot-ble both resolve to the baseline commit.

The reference firmware reports **122,524 B flash**, **51,152 B static RAM
(78.05%)**, and **14,384 B free RAM** in the linker region. The original
122.038 s physical test, including samples received and reconnect results,
is in [firmware progress](firmware_progress.md). Its HEX SHA-256 is in the
[verified baseline RTT transcript](holyiot_phase2_air_rtt.txt).

## Baseline RAM

Values are from the validated ELF symbol table and section addresses, with
Zephyr Kconfig confirmation. The groups below are non-overlapping except
for the illustrative sub-items expressly described as part of a group.

| Allocation | Bytes | Interpretation |
| --- | ---: | --- |
| Acquisition rings | 13,500 | 250 pressure and 500 acceleration records, 18 B each. Five-second working set at nominal rates. |
| Known thread and interrupt stacks | 12,128 | Includes 1,128 B acquisition main, 1,792 B BLE worker, 2,048 B ISR, 2,048 B system workqueue, 2,048 B RTIO workers, 1,024 B Bluetooth RX, 696 B Bluetooth TX work, 1,024 B MPSL work and 320 B idle. |
| HCI RX, ACL TX and ATT pools | 6,972 | Payloads plus net_buf objects. HCI RX shares storage with control events. ACL TX uses 6 payload buffers. Negotiated block size is 251 B. |
| RTT section | 4,280 | Includes 4,096 B upstream, 16 B downstream, 168 B control block and alignment. Zephyr LOG is disabled. |
| SoftDevice controller pool | 2,828 | Measured `sdc_mempool`. Controller/MPSL stack memory is in the stack row. |
| Named Bluetooth host state | 1,048 | Host device, connection, per-connection TX metadata and ATT/GATT control state. Other small host symbols remain in the residual. |
| Sensor RTIO SQE/CQE arrays and work slab | 1,824 | Static TWIM and BMP581 driver pools. This group excludes RTIO threads and control objects. |
| Named kernel object sections | 244 | Slab, mutex, semaphore, queue and FIFO sections. Other thread objects and system bookkeeping remain in the residual. |
| Application diagnostics and queue descriptors | 440 | Main and BLE diagnostic snapshots plus two ring descriptors. |
| Remaining linked allocation | 7,888 | Other kernel, BLE host and controller state, HCI event pools, initialized data and linker padding. Do not treat this as free RAM. |
| **Total static RAM** | **51,152** | Physical RAM is 65,536 B. |

Telemetry holds one pending notification separately from the sensor rings.
Its 244 B wire buffer and metadata occupy approximately 256 B in the BLE
worker stack, already counted. Diagnostic/GATT temporary serialization
buffers also live on thread stacks. Selected RTIO and Bluetooth allocations
are fixed pools. `CONFIG_HEAP_MEM_POOL_SIZE=0` reserves no Zephyr system heap
area. A small heap descriptor in the ELF does not represent heap payload.

Baseline stack high-water checks left at least **440 B acquisition** and
**1,000 B BLE worker** unused. No stack reduction is justified for the first
candidate. The measured transport stack includes normal streaming only.
Retain the ACL/ATT sizes and counts initially so bandwidth and MTU stay
comparable. SMP, central role, extended advertising and Zephyr LOG are
already off.

The focused RAM candidate is to keep one head sequence number per ring
and derive it for consecutive retained samples, with explicit rollover and
session-boundary tests. Keeping timestamps and raw values intact reduces
record storage from 18 to 14 B and is expected to save 3,000 B. A 1,024 B
normal RTT upstream buffer would save another 3,072 B while keeping 4,096 B
in the detailed bench configuration. The combined estimate is about
45,080 B (68.8%) before linker alignment and added bookkeeping. This is a
projection, not an implemented resource measurement.

## Reset investigation

The earlier fault trace reported a precise bus fault, BFAR
`0x0B8F6FF7`, PC `0x0001830A` and LR `0x00018369`. The baseline ELF maps
PC to `mpsc_pop` in Zephyr's lock-free queue and LR to
`rtio_cqe_pool_alloc`. That address was outside nRF52832 SRAM. The first
download used SEGGER reset type 1, which applies VECTRESET to the core and
preserves peripheral state. An explicit SYSRESETREQ boot of the same HEX
logged RESETREAS 0x00000004, passed both sensor checks, and advertised and
connected. The exact cause of the RTIO queue corruption remains unproven.
Treat full system reset as the supported programming operation.
[SEGGER reset strategy definitions](https://kb.segger.com/J-Link_Reset_Strategies)

## Power and next validation

The [power procedure](holyiot_power_procedure.md) describes the 3.30 V
complete-assembly setup, stage markers and export requirements. No
metered current, peak or energy figure is available yet. Keep the measured
baseline separate from estimated savings, and characterize the bench before
changing the regulator, LF clock source or link parameters.

Acquisition currently schedules two 2 ms polls on the shared bus, and the
BLE worker wakes about every 8 ms even when a connected link is idle.
Measure current and use an event or batch deadline for the transport wait
before changing sensor timing. Research retains the validated 50/100 Hz
profile and raw protocol. Cruise target is about 10/25 Hz. Standby would
require verified wake-up hardware on the custom board. The Holyiot has no
wired sensor interrupts.

Bounded sensor recovery, hardware watchdog injection, candidate builds,
and the 30-minute wireless run remain outstanding in this handover.

## Validated candidates and resumed stability

The initial RAM candidate built at **122,568 B flash and 45,088 B RAM
(68.80%)**. The sequence-compacted rings occupy 10,500 B, retain 250 pressure
and 500 acceleration samples, and preserve every timestamp and raw field.
Normal RTT upstream is 1,024 B. Detailed `-BleVerbose` retains 4,096 B.
The RAM candidate passed two stream sessions, reacquisition after
disconnection, UTC power-stage marks and 47 exact RTT sample comparisons.

All ten baseline SYSRESETREQ cycles passed reset reason, sensor POST,
advertising and GATT identity. The Phase 2C diagnostic image then injected
three read failures per sensor. Both real sensors were reconfigured on their
first bounded attempt. The other sensor maintained about 100.06 Hz during
pressure recovery and 49.85 Hz during accelerometer recovery, as estimated
from the surrounding RTT audit records. A deliberate acquisition stall
produced RESETREAS 0x00000002 approximately 2.8 s later. POST, advertising
and central connection worked after that reset. Fault injection is available
only with `-FaultTest`.

The first restored normal image was verified by flash hash, but rebooted
once before advertising. Its SYSRESETREQ left the nRF52832 watchdog
running. The old 3 s boot wait outlasted the inherited timeout. The
correction removed the BLE boot wait and reloads a matching inherited RR0
watchdog once during early boot. Normal servicing depends on the acquisition
loop and, when streaming, transmit-worker progress. Two subsequent full
resets of the corrected image reached advertising with reason 0x00000004
and no extra watchdog reset. This confirmed issue is separate from the
earlier RTIO queue fault after a SEGGER core-only reset.
[Nordic reset behavior](https://docs.nordicsemi.com/r/bundle/ps_nrf52832/page/power.html?section=register.RESETREAS)

The interrupted prior soak reached the 900 s checkpoint with zero gaps
or malformed frames. It had no end summary. The resumed candidate uses the
verified watchdog fix and no injection flag.

### Polling-efficiency candidate

The `-Ble -PowerPoll` image uses **125,412 B flash and 45,376 B static
RAM (69.24%)**, with 20,160 B physical RAM headroom. Readback SHA-256 is
`6641b440db1a0f8e499432e37fc24000d5f8d56565c77166b2d3b3fb5993bd32`.
The image keeps 2 ms sampling polls in a guard window ahead of the next
expected conversion and sleeps between windows. Both output data rates,
monotonic timestamp semantics and the protocol remain unchanged.

The attached test received all **1,248 pressure and 2,503 acceleration**
samples in 25.032 s at **49.85/100.04 Hz MCU rate**. Zero communication
errors, packet gaps, malformed packets and stream drops. All 59 sampled
RTT comparisons matched. The recorded 4,416 pressure and 7,385 acceleration
status requests in 25.094 s correspond to about **470 total requests/s**,
compared with the previous fixed schedule's nominal 1,000/s. This measures
polling work, not electrical current. Minimum unused stack was 432 B in
acquisition and 1,016 B in BLE transport. The BLE worker also waits on
connection/control events or its batch deadline during idle intervals.

### Preliminary Otii observations and facility status

Operator provided graph estimates at nominal 3.30 V. With J-Link attached,
background was 48.4 mW or 14.67 mA and periodic peaks were about 80 mW.
With J-Link detached, background was 30.5 mW or 9.24 mA and peaks about
51 mW. Both traces had approximately 250 ms peak spacing. The observed
difference is about 17.9 mW, 5.42 mA or 37%. Equivalent firmware and
conditions are unverified. These are complete-assembly readings.
The measurements do not establish a fixed debugger offset or isolate
breakout LEDs, regulators, CPU sleep, or a particular current path.

Otii 3.7.2 is installed and includes server 18.5.0. Windows reports USB
serial COM7. The operator confirmed Otii is the only assembly supply at
3.30 V. Local TCP 1905 was closed and Automation Toolbox entitlement was
unconfirmed. No serial instrument commands were used. Manual CSV
post-processing is available with `tools/wing_otii_analyse.py`; the
procedure documents P01–P06 and configurations A/B/C. No statistically
selected power export has been supplied. The DC/DC and LFRC settings
remain the validated settings. No current reduction is claimed for firmware.

At the provisional 9.24 mA disconnected advertising background, simple
nominal-capacity estimates are 10.8 h for 100 mAh, 16.2 h for 150 mAh,
21.6 h for 200 mAh and 27.1 h for 250 mAh. These do not describe
streaming endurance or account for conversion losses and usable capacity.

### Manual measurement decision

Use Otii Desktop recordings and exported data for Phase 2C. Leave the
validated LDO setting in the currently flashed polling candidate. The
published YJ-16013 design schematic shows the 10 µH DC/DC inductor network.
Confirm it is populated on this particular module before building and
measuring a DC/DC-only variant. Change neither the regulator nor the
output data rates during the controlled comparison of this candidate.
[YJ-16013 schematic](https://manuals.plus/m/15faaf9a10e88a07ca8010125d51942db3780651a94fc5788f6d23bcdd1e2258)

### Staged manual power validation

1. CPU sleep, logging and peripherals. The BLE worker already sleeps until
   a control event or batch deadline. The `-Ble -PowerPoll -QuietRtt`
   candidate also removes periodic raw sample formatting and RTT writes.
   Startup, fault and stream-summary diagnostics remain available. The BLE
   stream still carries each raw sample. Verified HEX SHA-256
   `ea4a750de089c496f267934de59f2e99f479e5d015289edd7136de3a655a6186`.
   Linker use is 125,292 B flash and 45,376 B static RAM. Both sensors
   passed POST, and reconnect produced a new stream session. In 20.031 s,
   the central received 999 pressure and 2,003 acceleration samples at
   49.85 and 100.04 Hz. The reconnect stream received 402 and 806.
   Both runs had zero missed deadlines, I²C errors, packet gaps, malformed
   frames and stream losses. See [BLE events](holyiot_phase2c_quiet/events.jsonl)
   and [flash and POST evidence](holyiot_phase2c_quiet_rtt.txt).
2. Regulator and clocks. `-Dcdc` selects the DC/DC regulator through an
   opt-in overlay. Use the same quiet profile for comparison. Confirm the
   module's DC/DC components before flashing. Retain calibrated LFRC
   and the BLE high-frequency crystal configuration.
3. Sensor acquisition. Reuse the validated PowerPoll result above. The
   quiet profile already includes it. The stage 1 measurement therefore
   provides the combined sleep, logging and polling reference.
4. BLE transmission. Compare link settings against the same measured
   operating windows. Preserve the 50/100 Hz stream and binary layouts.

Use manual Otii exports at 3.30 V with the J-Link physically detached.
Record Main current and Main voltage at startup, advertising, connected
idle and streaming. The earlier graph estimates are historical context.

The DC/DC build SHA-256 is
`4bacbe00b46cacbda1b03ac9e12285e489137f774a6723e3f94acb087338d3b7`.
It uses 125,292 B flash and 45,376 B static RAM. Kconfig matches the quiet
build. The ELF writes DCDCEN in early Nordic SoC init. Board validation
and the paired Otii measurement are pending.

The `-Ble2M` build uses SDK peripheral PHY negotiation and logs the
negotiated PHY. Use `-Ble -PowerPoll -QuietRtt -Ble2M` for comparison
against the quiet LDO build. Linker use is 126,368 B flash and 45,376 B
static RAM. HEX SHA-256 is
`e34ae21a343a9d9f0f5f8ca49dfefb384d2cb0c24396eaa4f111576cb6cff2fb`.
Disabling 2M in the same build directory reproduced the flashed quiet
build hash. Verify actual PHY and sustained streaming on the bench.

### Quiet-build cold boot and soak

The manual target cycle produced BLE link loss and reset reason
`0x00000000`. The new session reported the same permanent device ID,
both sensors valid and 2.446 s uptime at the diagnostic read. Three cold
boots are now confirmed by BLE across Phase 2C. The two earlier boots
used the polling build with J-Link still attached.
[Cold-cycle events](holyiot_phase2c_quiet_cold/events.jsonl)

After the cycle, the central marked the advertising, idle and first 60 s
streaming windows. The research window ran from 05:36:40.648 to
05:37:40.662 UTC on 2026-12-10. The Otii export and measurement analysis
are pending. [BLE and Otii alignment events](holyiot_phase2c_quiet_power/events.jsonl)

The 30-minute quiet-build soak completed in 1,800.092 s. The central
received all 89,732 pressure and 180,078 acceleration samples at
49.851 and 100.045 Hz by MCU timestamps. There were zero I2C errors,
malformed notifications, packet gaps, sample-sequence gaps and stream
drops. The acceleration poll-deadline counter rose from one on
connection to nine at stream stop. No sample interval reached the
firmware's inferred-loss threshold. Maximum pressure and acceleration
sample intervals were 21.912 and 12.665 ms. Reconnection passed and
received another 2,995 pressure and 6,010 acceleration samples in
60.097 s without gaps or errors. [Soak events](holyiot_phase2c_quiet_power/events.jsonl)

Cold-boot count is 3 of 5. The listener armed after the soak did not
observe another power cycle before its five-minute timeout. The Otii
export, minimum off-voltage and confirmation of physical J-Link
disconnection for the quiet-build recording are pending. The quiet
LDO build remains on the DUT. The DC/DC and BLE 2M candidates are
build-verified only.

### Validated image and incremental power checkpoints

The quiet LDO/1M image `ea4a750d` is the stability reference. The
[archived HEX](firmware_artifacts/quiet-ea4a750d/zephyr/zephyr.hex)
and [matching ELF](firmware_artifacts/quiet-ea4a750d/zephyr/zephyr.elf)
match the original build by SHA-256. Use the archive for restoration.

The fourth-boot attempt connected to the verified device and armed
the disconnect callback at 15:09:08.754 JST on 2026-12-10. No
link-loss event arrived during the 300 s observation window.
Discovery after power-on was never reached. There is no synchronized
rail trace for this attempt. Whether the rail dropped, and for how long,
remains unverified. For the retry, hold Main voltage below 0.30 V for
at least 12 s and wait for the cold-boot verdict before the next cycle.
The hold covers the 9.6 s supervision timeout seen in earlier link
negotiation. Confirm the actual off interval in the Otii recording.
[Timeout trace](holyiot_phase2c_quiet_cold_final/events.jsonl)

| Checkpoint | Build | Regulator | PHY | Advertising current | Streaming current |
| --- | --- | --- | --- | --- | --- |
| Stability reference | ea4a750d | LDO | 1M | 12.524 mA (20 s) | 12.942 mA (32 s) |
| Regulator only | 4bacbe00 | DC/DC | 1M | Pending | Pending |
| PHY only | e34ae21a | LDO | 2M requested | Pending | Pending |

Use identical 3.30 V supply, Otii settings, complete assembly,
debugger disconnection and RF placement. Compare 30 s advertising and
60 s streaming separately with the verifier's stage markers and
the same guards. Record the negotiated PHY, link interval, sample
rates, stream gaps and I2C errors for each trial. Keep 1M as default
until a measured streaming benefit and reliable operation are shown.

The module schematic shows L2 (10 uH), L3 (15 nH) and the DEC4
decoupling as required by Nordic's QFN48 reference circuit. Confirm
those parts are fitted on the bench module from board-specific
assembly evidence before flashing the DC/DC build.
[Nordic QFN48 reference circuit](https://docs.nordicsemi.com/r/bundle/ps_nrf52832/page/ref_circuitry.html) | [Holyiot module schematic](https://manuals.plus/m/15faaf9a10e88a07ca8010125d51942db3780651a94fc5788f6d23bcdd1e2258)

### Cold-boot closure

The quiet-build retry started in the same diagnostic session as the
timed-out attempt. MCU uptime advanced from 2,017.497 s to 4,170.206 s
over 2,152.848 s of host time. This rules out an intervening reboot.
The earlier timeout did not reach the advertising or POST checks.
The available evidence cannot distinguish an unattempted cycle from
a switch-off that did not remove target power.

Boots 4 and 5 passed at 15:47:20 and 15:49:15 JST. Both caused observed
link loss, returned reset reason zero, opened a new session and reported
both sensors valid on device `9F8829D773817271`. Five out of five
cold boots are now confirmed by BLE across Phase 2C.
[Retry events](holyiot_phase2c_quiet_cold_retry/events.jsonl)

### Otii cold-cycle export and DC/DC wiring

The operator's `2stRun_1548_10_12_26.zip` contains independent Main
current and Main voltage CSVs. Channels overlap for 52.330 s. Main
voltage reaches 0.000 V and stays below 0.30 V for 18.761 s and 6.000 s
in the two off intervals. From 25 to 45 s, measured mean voltage is
3.301 V, mean current 12.477 mA, peak current 24.972 mA and mean power
41.190 mW. These samples have no matched advertising or streaming
markers. Use them as cold-cycle evidence. A separate quiet RTT run
records the stage-aligned baseline.

The photo identifies the module as YJ-16013-nRF52832 and shows populated
passives near the regulator pins. The Holyiot schematic puts the two
inductors on the DCC-to-DEC4 path and the 1 uF capacitor at DEC4.
The photo alone cannot identify both inductor values and all net
connections. The breadboard carries the 3.30 V supply and debug wiring.
Keep the DC/DC filter at the module. Use Otii as the sole supply
for the comparison, with J-Link detached at the cable side to
avoid moving the probe pins. Verify the as-built regulator filter
before flashing the DC/DC configuration.

### Quiet RTT measured power baseline

Source archive `2stRun_1556_10_12_26.zip` contains 98.184 s of overlapping
current and voltage data. The operator confirmed readiness for Otii-only
3.30 V operation with the J-Link cable disconnected. The Otii CSVs use
relative time. Select steady windows from the trace, aligned to the
BLE sequence of advertising, idle and streaming. The shorter exported
trace ends during the 60 s BLE stream. Use these same window lengths
for candidate power comparisons.

| State | Export interval (s) | Mean voltage (V) | Mean current (mA) | Peak current (mA) | Mean power (mW) |
| --- | --- | --- | --- | --- | --- |
| Advertising | 4-24 | 3.3004 | 12.524 | 25.137 | 41.341 |
| Connected idle | 32-56 | 3.3002 | 12.547 | 18.794 | 41.418 |
| Connected streaming | 63-95 | 3.3001 | 12.942 | 28.514 | 42.720 |

The voltage crossed 3.0 V at 1.007 s and startup peaked at 74.563 mA
at 1.015 s. Startup is excluded from the steady windows. Mean power
uses time-aligned voltage times current. The 60.099 s BLE run
received 2,995 pressure and 6,011 acceleration samples at
49.854 and 100.052 Hz with zero I2C errors or stream gaps. The short
reconnect stream passed. [BLE timing and verification](holyiot_phase2c_quiet_power_baseline/events.jsonl)

### TWIM runtime PM trial

The original quiet recovery HEX `ea4a750d` and matching ELF remain
archived. The 12.52 mA advertising and 12.94 mA streaming figures had
SWD probes electrically connected, as clarified by the operator. The
9.24 mA standalone figure is a preliminary graph estimate. J-Link can
back-power the target. For a genuine cold boot disconnect the debugger
from the target at the cable and verify 0.00 V on Otii Main voltage
before restoring 3.30 V. Confirm the same debugger and supply state
for both measurements before attributing a difference to firmware.

The quiet build uses a tickless RTC kernel. UART/serial, Zephyr logging,
ADC and FPU are disabled. RTT console and PRINTK remain, with periodic
raw sample output removed. Acquisition waits for its poll deadlines.
BLE waits for work or a batch deadline. The watchdog runs during
sleep. No application continuous busy wait or constant-latency
request was found. HFCLKSTAT was 0x10000 in the diagnostic snapshots,
with the RC source selected. The register snapshots are not a clock
residency trace.

The installed TWIM RTIO driver acquires runtime PM before transfer and
releases it at the end of the queue. The suspend handler disables TWIM
and applies the sleep pinctrl state. Enable runtime PM on I2C0 only.
On the board, the idle diagnostic read TWIM ENABLE=0x6 on
`d0840ac3` and ENABLE=0x0 on `153176fb` between transactions.
Two 10 s advertising windows on each firmware showed about 93.5%
and 93.4% scheduler idle residency respectively. IRQ work can be
charged to the idle thread. Both builds read DCDCEN=0.

The candidate programmed and passed readback with SHA-256
`153176fbf540b73020aca952a9c16ee6b28b50d00dd0d6a6f4b5df2a6099e9ec`.
Sensor POST passed. In 60.044 s BLE received 2,992 pressure and 6,005
acceleration samples at 49.853 and 100.045 Hz. Zero I2C errors,
sequence gaps, packet gaps, malformed frames or stream drops. The
accelerometer poll-deadline counter rose from three to five in the
first connection. The 8.042 s reconnect passed and received 400
pressure and 803 acceleration samples. The candidate remains on the
target for manual measurement. Electrical savings are unmeasured.
[Idle trace](holyiot_phase2c_idle_audit_rtt.txt) |
[TWIM trace](holyiot_phase2c_twim_audit_rtt.txt) |
[BLE regression](holyiot_phase2c_twim_audit/events.jsonl)

The existing HAL applies the anomaly 89 workaround in TWIM disable.
Anomaly 109 protection is enabled. The bus is still at 100 kHz, outside
anomaly 219's 400 kHz condition. No application TIMER driver is
enabled and Nordic's nrfx timer disable uses SHUTDOWN where supported.
MPSL owns radio timing. Anomaly 87 requires FPU use. Anomaly 88
requires the watchdog to pause during sleep. Anomaly 101 concerns the
LF crystal, while this build uses calibrated LFRC. SAADC is disabled,
so anomaly 241's post-disable condition is not exercised here. No
manual errata writes were added. DC/DC validation remains pending
physical confirmation of the fitted module filter.
[Nordic Revision 2 errata](https://docs.nordicsemi.com/r/bundle/errata_nrf52832_rev2/)

### Standalone TWIM measurement and regulator check

Operator-reported result, Holyiot at 3.30 V, J-Link physically
disconnected, TWIM candidate `153176fb`. Recording 175.269 s. Off at
11.159 s and on at 25.419 s, with 14.260 s at zero voltage.
Steady window 30 to 175.269 s averaged 3.30016 V, 12.719 mA and
41.984 mW. Startup peak 70.856 mA. Steady peak 25.714 mA. Total
recorded energy 1.878 mWh. Median periodic peak interval 255 ms.
This aggregate current does not isolate advertising from streaming.
The local archive `2stRun_1647_10_12_26.zip` has 148.202 s of channel
overlap. It cannot independently reproduce the reported 175.269 s
result. Keep the aggregate as operator-reported.
[Cold-boot telemetry](holyiot_phase2c_twim_cold/events.jsonl) |
[BLE power-stage timing](holyiot_phase2c_twim_power/events.jsonl)

Firmware read NRF_POWER->DCDCEN=0 in the running TWIM candidate.
The installed Nordic header maps that member to POWER base
0x40000000 plus offset 0x578. The checked-in board selects LDO.
The separate `4bacbe00` build has regulator-initial-mode=1 and its
early init writes DCDCEN. The module photo shows fitted passives,
but exact filter population and connections remain unverified.
Confirm the as-built filter before flashing. After initialisation,
read POWER.DCDCEN=1, perform a short BLE regression, and collect a
matched standalone Otii trace before deciding whether a System OFF
diagnostic is needed. Keep the quiet recovery image `ea4a750d`.

Direct SWD read on device `9F8829D773817271` confirmed
`POWER.DCDCEN[0x40000578] = 0x00000000`, VTref 3361 mV. The session
closed after the register read. For the regulator comparison, use
`-Ble -PowerPoll -QuietRtt -IdleAudit -TwimPm -Dcdc` once fitted
filter compatibility is confirmed. The earlier DC/DC artifact lacks
TWIM runtime PM and is not the matched comparison for `153176fb`.

### Matched DC/DC trial

The exact YJ-16013 schematic specifies a DCC pin 47 to DEC4 pin 46
inductive path through L2 (10 uH) and L3 (15 nH), with C7 (1 uF) on
DEC4. The operator supplied a microscope photo of the labeled module.
The 32 MHz crystal locates the high-frequency crystal pins and orients
the package. The photo shows fitted passives at the adjacent DCC/DEC4
corner, consistent with the specified network. The hardware check uses
the exact schematic and visual population. Component values and
continuity were not independently measured on the fragile fixture.

The matched DC/DC candidate reuses the staged sources and Kconfig
of the verified TWIM LDO image `153176fb`. The generated devicetree
diff changes only regulator-initial-mode from 0 to 1. TWIM runtime
PM remains enabled. Candidate HEX SHA-256 is
`1914c199c0e4724988aac38743d58667ecc007a322b6988c6e7b192272a53f85`.
The archived `153176fb` LDO and `ea4a750d` recovery images are verified.
First flash is pending the operator watching Otii current at 3.30 V.

The operator monitored Otii for the first boot. Candidate `1914c199`
passed flash readback and both sensor POST checks. Initial register
snapshot measured DCDCEN=1 and TWIM ENABLE=0 between transactions.
The original sensor configuration, 250 ms nominal advertising
interval and 1M PHY remain in use.

The 20.042 s regression delivered 998 pressure and 2,004 acceleration
samples at 49.856 and 100.045 Hz. There were zero I2C errors,
sequence gaps, packet gaps, malformed frames or stream drops. An
8.042 s reconnect delivered 400 pressure and 803 acceleration samples
with zero errors or gaps. The verified LDO images remain archived.
[Flash and regulator trace](holyiot_phase2c_twim_dcdc_rtt.txt) |
[BLE regression](holyiot_phase2c_twim_dcdc/events.jsonl)

The standalone manual cycle produced BLE link loss and a new boot
session at 19:25:04 JST, with reset reason zero and both sensors
valid. The 60-second stream received 2,994 pressure and 6,010
acceleration samples at 49.848 and 100.045 Hz without I2C errors or
sequence gaps. Measurement windows on 2026-12-10 JST are advertising
19:25:08.183 to 19:25:38.191 and streaming
19:26:11.980 to 19:27:12.003. Confirm
the electrical off interval and calculate current from the Otii
export when available.
[Cold cycle](holyiot_phase2c_twim_dcdc_cold/events.jsonl) |
[Power timing](holyiot_phase2c_twim_dcdc_power/events.jsonl)

### DC/DC standalone Otii result

Source: `2stRun_1924_DCDC_ON`, Main current and Main voltage.
The common channel duration is 182.988 s. All recorded voltage
samples from 5.353 to 21.090 s read 0.000 V, a 15.737 s interval.
The output first crossed 3.0 V at 21.091 s. Startup peak current
was 57.346 mA at 21.098 s. Total recorded energy was 0.575 mWh.
BLE independently confirmed reset reason zero and both sensors valid.

The CSV timestamps are relative. Align the rising voltage edge to
the reported MCU boot time, then apply a 2 s guard at each end of
the UTC BLE state windows. The resulting windows are approximate.

| State | CSV interval (s) | Mean voltage (V) | Mean current (mA) | Peak current (mA) | Mean power (mW) |
| --- | --- | --- | --- | --- | --- |
| Advertising | 30.263-56.270 | 3.3006 | 3.665 | 9.359 | 12.106 |
| Connected idle | 63.741-89.756 | 3.3006 | 3.704 | 7.342 | 12.234 |
| Connected streaming | 94.060-150.082 | 3.3004 | 3.847 | 11.166 | 12.708 |

The powered interval from 25.091 to 182.988 s averaged 3.747 mA at
3.30041 V and 12.376 mW. It was 8.972 mA lower (70.5%) than the
operator-reported 12.719 mA TWIM/LDO aggregate. The two aggregates
contain different amounts of each BLE state. Per-state savings
require confirmed LDO state windows. The DC/DC+TWIM candidate
remains on the board. Both LDO recovery images remain archived.

Build `1914c199` is the validated power-optimised baseline.
The 30-minute regression, reconnect, final memory use and exact
artifact recovery are recorded in the [development handover](firmware_handover.md).
