# Wing Sensor BLE protocol 1.0

Use Bluetooth Low Energy legacy connectable advertising on the 1 Mbps PHY.
A device advertises the custom service UUID and places its generated name in
the scan response. A central associates measurements with the 64-bit FICR ID
from the Device Information value. One central can connect at a time.

| GATT item | UUID | Access |
| --- | --- | --- |
| Wing Sensor service | `67fd9100-31d7-42a1-8bc9-09735fcb7210` | Discover |
| Device information | `67fd9101-31d7-42a1-8bc9-09735fcb7210` | Read |
| Sensor telemetry | `67fd9102-31d7-42a1-8bc9-09735fcb7210` | Notify |
| Diagnostics and stream state | `67fd9103-31d7-42a1-8bc9-09735fcb7210` | Read, notify |
| Configuration | `67fd9104-31d7-42a1-8bc9-09735fcb7210` | Read |
| Control | `67fd9105-31d7-42a1-8bc9-09735fcb7210` | Write with response |

Standard Device Information Service `0x180A` provides manufacturer, model,
serial, hardware and firmware strings. Serial is the 16-digit uppercase
hardware ID. Phase 2A/2B is an unauthenticated bench interface. Configuration
writes and pairing are outside this profile.

## Frame header

Values are little-endian. Types `u8/u16/u32/u64` are unsigned integers of
the corresponding bit width. Layouts are packed on the wire. Never send a
compiler structure verbatim.

| Offset | Type | Value |
| ---: | --- | --- |
| 0 | u8 | Protocol major, 1 |
| 1 | u8 | Protocol minor, 0 |
| 2 | u8 | Message type |
| 3 | u8 | Flags. Bit 0 marks a final diagnostic. Other bits are reserved. |
| 4 | u32 | Packet sequence |
| 8 | u32 | Stream session |
| 12 | u64 | Timestamp reference in microseconds |
| 20 | u16 | Sample count, zero for non-sample frames |
| 22 | u16 | Payload length in bytes |

One notification carries one complete frame. The sender splits application
batches into complete frames sized from negotiated ATT MTU minus three.
The largest supported ATT MTU is 247 bytes. A stream requires MTU ≥ 127
bytes so a complete diagnostic frame fits. An unsupported MTU or missing
subscription returns ATT Value Not Allowed on Start. There is no
application-layer fragmentation or reassembly. Consumers check header and
payload length, reject unknown major versions and parse the documented minor
version. Receivers may skip unknown future message types only when their
version and lengths are understood.

Timestamps use the common Zephyr tick counter and are expressed in
microseconds rounded down. The nRF52832 uses its 32.768 kHz low-frequency
clock, with approximately 30.5 µs tick granularity at the configured tick
rate. Capture records the observed data-ready time in the acquisition thread.
The base and deltas preserve individual observation times. The 64-bit base
does not wrap over a flight and restarts at boot. Do not use arrival time
as acquisition time. The MCU clock scale needs independent characterization.

Packet sequence starts at zero for each explicit stream. It advances on
accepted notification submissions across both characteristics, including
state and diagnostics. Reads use packet zero and do not affect notification
ordering. Per-sensor sequence starts at one on boot and continues between
streams. Sequence counters and 32-bit diagnostic counters advance modulo
2³². Consumers compare modulo 2³² and scope sessions to the connection and
device ID. The transmitter seeds its session counter at boot and increments
it on each Start. A new connection always starts a new recording association.

## Payloads

| Type | Layout after the header |
| ---: | --- |
| 1, device information | Hardware ID u64, hardware capabilities u32, firmware major/minor/patch u8 each. Timestamp and session zero. |
| 2, pressure and temperature | Repeated 14-byte records with sample sequence u32, timestamp delta u32, signed temperature i24 and unsigned pressure u24. |
| 3, acceleration | Repeated 14-byte records with sample sequence u32, timestamp delta u32, X/Y/Z i16 each. |
| 4, diagnostics | The 25 u32 words below. Timestamp is MCU uptime in microseconds. |
| 5, stream start | Stream state u8 (1), previous pressure sequence u32 and previous acceleration sequence u32. |
| 6, configuration | Schema, requested pressure Hz, requested acceleration Hz, actual pressure Hz, actual acceleration Hz (u16 each), batch and battery intervals in ms (u32 each), operating mode and filter flag (u8 each). |

For sensor frames, add the delta to the header timestamp in microseconds.
Pressure uses exactly 1/64 Pa per BMP581 register count. Temperature uses
exactly 1/65,536 °C per signed count. The wire codec adds no quantization.
Acceleration retains the three signed, left-aligned LIS2DW12 register
words. Divide each by four for the 14-bit count. In this ±2 g high-performance
profile the nominal conversion is 0.244 mg per 14-bit count. A full-scale
reading indicates the sensor range limit. No filtering, clamping, or
installation-axis remapping is added by the application.

Type 4 words, in order:

| Words | Fields |
| --- | --- |
| 0–4 | Operating state, current measurement validity mask, reset reason, battery validity, battery mV |
| 5–10 | Latest pressure and acceleration sample sequences, pressure and acceleration polling deadline misses, pressure and acceleration I²C errors |
| 11–16 | Pressure and acceleration queued counts, lifetime overflow drops, lifetime boundary discards, accepted notifications and notification errors |
| 17–24 | Pressure and acceleration samples enqueued in stream, pressure and acceleration samples accepted for sending, pressure and acceleration overflow drops in stream, system fault bits, stream state |

Measurement bits match the common capability flags. On Holyiot the battery
validity bit is zero and its voltage field is invalid. The stream state
values are stopped (0), streaming (1), draining (2). A final diagnostic
contains the counts after draining and before its own notification submission.
A pending data frame is retained separately from the ring until accepted by
the stack. Stack acceptance is independent of reception by the central.

## Stream lifecycle

Read identity and configuration. Subscribe to telemetry and diagnostic
notifications. Write one byte, `01`, to Start. Start clears old buffered
data and emits a state frame identifying the new acquisition boundary.
Acquisition continues while disconnected or stopped. Rings retain about
five seconds, discard oldest samples when full, and count the losses.
Each transmission batch releases samples through a common cutoff. Sensor
frames are separate and ordered within each sensor.

Write `02` to Stop. It closes the stream boundary, drains already queued
samples, then emits the final diagnostic flag. New acquisitions during
drain are outside that session. A disconnect abandons the stream and
advertising restarts. The next Start has a clean boundary. Receiver
arrival timestamps and scan RSSI are recorded on the host.

The receiver owns installation metadata. Use examples `W001` for a wing,
`S01` for a sensor number, and `YYYYMMDD-NNN` for a flight session ID.
The receiver maintains a persistent registered-device list keyed by the
full 64-bit ID, such as `9F8829D773817271`. The corresponding name is
`WING-73817271`. Wing, sensor number and position are receiver labels.
