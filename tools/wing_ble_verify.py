"""Validate a Wing Sensor peripheral with Bleak and preserve the wire capture."""
import argparse
import asyncio
import base64
import csv
from datetime import datetime, timezone
import json
from pathlib import Path
import struct
import time

HEADER = struct.Struct("<BBBBIIQHH")
DIAGNOSTIC = struct.Struct("<25I")
SERVICE = "67fd9100-31d7-42a1-8bc9-09735fcb7210"
INFO, DATA, DIAG, CONFIG, CONTROL = [
    SERVICE.replace("9100", f"910{i}", 1) for i in range(1, 6)
]
DIS = {label: f"00002a{suffix}-0000-1000-8000-00805f9b34fb" for label, suffix in [
    ("manufacturer", "29"), ("model", "24"), ("serial", "25"),
    ("hardware", "27"), ("firmware", "26"),
]}
COUNTERS = (
    "state valid reset battery_valid battery_mv acquired_p acquired_a "
    "deadlines_p deadlines_a i2c_p i2c_a queued_p queued_a overflows boundary_discarded "
    "notifications tx_errors enqueued_p enqueued_a sent_p sent_a lost_p lost_a faults stream"
).split()
MASK = (1 << 32) - 1


def frame(data):
    major, minor, kind, flags, packet, session, us, count, length = HEADER.unpack_from(data)
    payload = memoryview(data)[HEADER.size:]
    if (major, minor) != (1, 0) or len(payload) != length:
        raise ValueError("unsupported version or invalid payload length")
    return kind, flags, packet, session, us, count, payload


def read_diag(data):
    kind, _, _, _, _, count, payload = frame(data)
    if kind != 4 or count:
        raise ValueError("invalid diagnostics value")
    return dict(zip(COUNTERS, DIAGNOSTIC.unpack(payload)))


class Reception:
    def __init__(self, index, raw, csv_writer):
        self.index = index
        self.raw = raw
        self.csv = csv_writer
        self.done = asyncio.Event()
        self.metrics = {"P": {"count": 0}, "A": {"count": 0}}
        self.session = None
        self.packet = 0
        self.packet_gaps = 0
        self.sample_gaps = 0
        self.malformed = 0
        self.final = None

    def notification(self, sender, data):
        arrival = time.monotonic_ns()
        self.raw.write(json.dumps({
            "connection": self.index, "arrival_ns": arrival, "characteristic": sender.uuid,
            "payload_b64": base64.b64encode(data).decode("ascii")
        }) + "\n")
        try:
            kind, flags, packet, session, base, count, payload = frame(data)
            if kind == 5:
                if self.session is not None or packet or count or flags or len(payload) != 9:
                    raise ValueError("invalid opening state frame")
                state, p, a = struct.unpack("<BII", payload)
                if state != 1:
                    raise ValueError("unexpected stream state")
                self.session = session
                self.metrics["P"]["last_seq"] = p
                self.metrics["A"]["last_seq"] = a
            if self.session != session:
                raise ValueError("unexpected stream session")
            self.packet_gaps += (packet - self.packet) & MASK
            self.packet = (packet + 1) & MASK

            if kind in (2, 3):
                if not count or len(payload) != 14 * count:
                    raise ValueError("invalid sample frame")
                sensor = "P" if kind == 2 else "A"
                metrics = self.metrics[sensor]
                for offset in range(0, len(payload), 14):
                    seq, delta = struct.unpack_from("<II", payload, offset)
                    us = base + delta
                    self.sample_gaps += (seq - metrics["last_seq"] - 1) & MASK
                    metrics["last_seq"] = seq
                    metrics.setdefault("first_us", us)
                    if metrics["count"] and us <= metrics["last_us"]:
                        raise ValueError("nonmonotonic acquisition timestamp")
                    metrics["last_us"] = us
                    metrics["count"] += 1
                    if sensor == "P":
                        t = int.from_bytes(payload[offset+8:offset+11], "little", signed=True)
                        p = int.from_bytes(payload[offset+11:offset+14], "little")
                        fields = [t, p, "", "", "", p / 64, t / 65536, "", "", ""]
                    else:
                        x, y, z = struct.unpack_from("<hhh", payload, offset + 8)
                        factor = 0.000061 * 9.80665
                        fields = ["", "", x, y, z, "", "", x*factor, y*factor, z*factor]
                    self.csv.writerow([self.index, session, packet, sensor, seq, us, arrival, *fields])
            elif kind == 4:
                status = read_diag(data)
                if flags & 1:
                    self.final = status
                    self.done.set()
            elif kind != 5:
                raise ValueError("unknown notified message")
        except (ValueError, struct.error, IndexError, KeyError) as exc:
            self.malformed += 1
            if self.malformed <= 3:
                print(f"Decode error: {exc}", flush=True)

    def summary(self, elapsed):
        for metrics in self.metrics.values():
            if metrics["count"] > 1:
                metrics["mcu_hz"] = (metrics["count"] - 1) * 1e6 / (
                    metrics["last_us"] - metrics["first_us"]
                )
                metrics["host_count_hz"] = metrics["count"] / elapsed
        return {
            "connection": self.index, "session": self.session, "host_stream_seconds": elapsed,
            "packet_gaps": self.packet_gaps, "sample_gaps": self.sample_gaps,
            "malformed": self.malformed, "sensors": self.metrics, "final": self.final,
        }


def stage(events, name, **fields):
    now = datetime.now(timezone.utc).isoformat()
    events.write(json.dumps({"event": "power_stage", "stage": name, "utc": now,
                             "monotonic_ns": time.monotonic_ns(), **fields}) + "\n")
    events.flush()
    print(f"{now} {name}", flush=True)


async def discover(args):
    from bleak import BleakScanner

    async with BleakScanner() as scanner:
        async with asyncio.timeout(90 if args.standby_cycles else 25):
            async for device, adv in scanner.advertisement_data():
                if SERVICE in adv.service_uuids and (adv.local_name or device.name) == args.name:
                    return device, adv


async def connect_and_capture(args, index, seconds, raw, csv_writer, events):
    from bleak import BleakClient

    device, adv = await discover(args)
    events.write(json.dumps({"event": "advertisement", "connection": index, "name": args.name,
                             "service": SERVICE, "rssi_dbm": adv.rssi,
                             "arrival_ns": time.monotonic_ns()}) + "\n")
    events.flush()
    print(f"Discovered {args.name}, RSSI {adv.rssi} dBm", flush=True)
    if args.power_profile:
        stage(events, "connect_requested" if index == 1 else "reconnect_requested",
              connection=index)

    lost = asyncio.Event()

    async def wait_connected(seconds):
        try:
            await asyncio.wait_for(lost.wait(), timeout=seconds)
        except TimeoutError:
            return
        raise ConnectionError("unexpected connection loss")

    def disconnected(client):
        lost.set()
        events.write(json.dumps({"event": "disconnect", "connection": index,
                                 "arrival_ns": time.monotonic_ns()}) + "\n")
        events.flush()

    async with BleakClient(device, disconnected_callback=disconnected, timeout=20) as client:
        raw_info = await client.read_gatt_char(INFO)
        kind, _, _, _, _, _, info = frame(raw_info)
        device_id, capabilities, fw1, fw2, fw3 = struct.unpack("<QIBBB", info)
        if kind != 1 or device_id != args.device_id:
            raise ValueError(f"Wrong permanent ID {device_id:016X}")
        device_info = {
            k: bytes(await client.read_gatt_char(v)).decode("utf-8")
            for k, v in DIS.items()
        }
        if device_info["serial"] != f"{device_id:016X}":
            raise ValueError("DIS serial disagrees with permanent ID")
        cfg = frame(await client.read_gatt_char(CONFIG))
        if cfg[0] != 6:
            raise ValueError("Wrong configuration frame type")
        settings = struct.unpack("<HHHHHIIBB", cfg[-1])
        initial_frame = await client.read_gatt_char(DIAG)
        initial = read_diag(initial_frame)
        boot_uptime_us = frame(initial_frame)[4]
        mtu = client.mtu_size
        events.write(json.dumps({"event": "connected", "connection": index, "mtu": mtu,
                                 "id": f"{device_id:016X}", "capabilities": capabilities,
                                 "firmware": [fw1, fw2, fw3], "dis": device_info,
                                 "config": settings, "initial": initial}) + "\n")
        events.flush()
        print(f"Connected {device_id:016X}, MTU {mtu}, DIS {device_info}, actual rates {settings[3:5]}",
              flush=True)
        if args.connect_only:
            return {"connection": index, "initial": initial, "mtu": mtu,
                    "firmware": [fw1, fw2, fw3]}
        if args.power_profile:
            stage(events, "connected_idle_start", connection=index, mtu=mtu)
            await asyncio.sleep(args.stage_seconds)
            if not client.is_connected:
                raise ConnectionError("connection lost during connected idle")
            stage(events, "connected_idle_end", connection=index)
        if mtu < HEADER.size + DIAGNOSTIC.size + 3:
            raise RuntimeError(f"ATT MTU {mtu} is below the required 127 bytes")
        rx = Reception(index, raw, csv_writer)
        await client.start_notify(DATA, rx.notification)
        await client.start_notify(DIAG, rx.notification)
        start = time.monotonic()
        await client.write_gatt_char(CONTROL, b"\x01", response=True)
        if args.power_profile:
            stage(events, "streaming_start", connection=index)
        print(f"Streaming for {seconds:g} seconds", flush=True)
        deadline = time.monotonic() + seconds
        if args.power_profile and seconds > 60:
            stage(events, "research_window_start", connection=index)
            await wait_connected(60)
            stage(events, "research_window_end", connection=index)
        while (remaining := deadline - time.monotonic()) > 0:
            await wait_connected(min(300, remaining))
            if remaining > 300:
                counters = {sensor: data["count"] for sensor, data in rx.metrics.items()}
                events.write(json.dumps({"event": "stream_checkpoint", "connection": index,
                                         "elapsed_s": time.monotonic() - start,
                                         "received": counters, "packet_gaps": rx.packet_gaps,
                                         "sample_gaps": rx.sample_gaps, "malformed": rx.malformed}) + "\n")
                events.flush()
        elapsed = time.monotonic() - start
        if args.power_profile:
            stage(events, "streaming_end", connection=index)
        await client.write_gatt_char(CONTROL, b"\x02", response=True)
        await asyncio.wait_for(rx.done.wait(), timeout=15)
        summary = rx.summary(elapsed)
        summary["initial"] = initial
        summary["boot_uptime_us"] = boot_uptime_us
        events.write(json.dumps({"event": "summary", **summary}) + "\n")
        events.flush()
        raw.flush()
        print(json.dumps(summary), flush=True)
        return summary


def clean(summary):
    final = summary["final"]
    return not (
        summary["packet_gaps"] or summary["sample_gaps"] or summary["malformed"] or
        final["battery_valid"] or final["i2c_p"] or final["i2c_a"] or
        final["faults"] or final["tx_errors"] or final["lost_p"] or final["lost_a"] or
        final["queued_p"] or final["queued_a"] or
        any(summary["sensors"][s.upper()]["count"] != final[f"enqueued_{s}"]
            or final[f"sent_{s}"] != final[f"enqueued_{s}"] for s in "pa")
    )


def audit_rtt(rtt_path, csv_path):
    from collections import Counter

    expected = {}
    for line in rtt_path.read_text(encoding="utf-8").splitlines():
        fields = line.split(maxsplit=6)[1:]
        if len(fields) not in (5, 6) or fields[0] not in ("P", "A"):
            continue
        sensor = fields[0]
        try:
            seq, us, *raw = map(int, fields[1:])
        except ValueError:
            continue
        expected[sensor, seq, us] = raw
    matched, mismatched = Counter(), Counter()
    with csv_path.open(encoding="utf-8", newline="") as stream:
        for row in csv.DictReader(stream):
            sensor = row["sensor"]
            raw = expected.get((sensor, int(row["sample"]), int(row["timestamp_us"])))
            if raw is None:
                continue
            if sensor == "P":
                received = [int(row["raw_temp"]) & 0xFFFFFF, int(row["raw_pressure"])]
            else:
                received = [int(row[f"raw_{axis}"]) for axis in "xyz"]
            (matched if received == raw else mismatched)[sensor] += 1
    return {"matched": dict(matched), "mismatched": dict(mismatched)}


def verify_audit(args, decoded, events):
    if not args.rtt:
        return True
    decoded.flush()
    audit = audit_rtt(args.rtt, args.output / "measurements.csv")
    events.write(json.dumps({"event": "rtt_audit", **audit}) + "\n")
    print(f"RTT audit {audit}", flush=True)
    return all(audit["matched"].get(sensor) for sensor in "PA") and not audit["mismatched"]


async def cold_cycles(args, events):
    from bleak import BleakClient

    client = None
    previous_session = None
    try:
        for cycle in range(args.cold_cycles + 1):
            lost = asyncio.Event()
            device, _ = await discover(args)
            client = BleakClient(device, disconnected_callback=lambda _, event=lost: event.set(), timeout=20)
            await client.connect()
            _, _, _, _, _, _, payload = frame(await client.read_gatt_char(INFO))
            device_id = struct.unpack("<QIBBB", payload)[0]
            diag = await client.read_gatt_char(DIAG)
            _, _, _, boot_session, boot_us, _, _ = frame(diag)
            status = read_diag(diag)
            if device_id != args.device_id:
                raise ValueError(f"Wrong permanent ID {device_id:016X}")
            if cycle and (status["reset"] != 0 or boot_session == previous_session or
                          not 0 < boot_us <= 30_000_000 or status["valid"] != 7 or status["faults"]):
                raise ValueError(f"Cycle {cycle}: invalid cold boot evidence {status}")
            stage(events, "cold_boot_verified" if cycle else "cold_check_connected",
                  cycle=cycle, reset=status["reset"], boot_us=boot_us,
                  session=boot_session, device_id=f"{device_id:016X}", valid=status["valid"])
            previous_session = boot_session
            if cycle < args.cold_cycles:
                stage(events, "cold_cycle_armed", cycle=cycle + 1)
                try:
                    await asyncio.wait_for(lost.wait(), timeout=args.cold_wait_seconds)
                except TimeoutError as exc:
                    raise TimeoutError(f"No BLE link loss during armed cold cycle {cycle + 1}") from exc
                stage(events, "cold_link_lost", cycle=cycle + 1)
                await client.disconnect()
                client = None
        return 0
    finally:
        if client and client.is_connected:
            await client.disconnect()


async def standby_cycles(args, raw, writer, events):
    from bleak import BleakScanner

    def target(device, adv):
        return SERVICE in adv.service_uuids and (adv.local_name or device.name) == args.name

    async def stream(index, seconds):
        summary = await connect_and_capture(args, index, seconds, raw, writer, events)
        sensors = summary["sensors"]
        if (not clean(summary) or
                not 48 <= sensors["P"]["mcu_hz"] <= 52 or
                not 96 <= sensors["A"]["mcu_hz"] <= 104 or
                summary["final"]["valid"] != 7):
            raise RuntimeError(f"Stream after boot {index} failed validation")
        return summary

    # Hold a stationary stream longer than the inactivity timeout.
    first = await stream(1, max(args.seconds, args.standby_seconds + 5))
    if first["initial"]["reset"] not in (0, 1 << 16):
        raise RuntimeError("The test did not start from a cold power-on reset")
    sessions = {first["session"]}
    for cycle in range(1, args.standby_cycles + 1):
        stage(events, "standby_wait", cycle=cycle)
        await asyncio.sleep(args.standby_seconds + 2)
        if await BleakScanner.find_device_by_filter(target, timeout=2):
            raise RuntimeError(f"Cycle {cycle}: board still advertises after the idle timeout")
        stage(events, "standby_advertising_absent", cycle=cycle)
        summary = await stream(cycle + 1, 4)
        reset = summary["initial"]["reset"]
        boot_us = summary["boot_uptime_us"]
        if reset != (1 << 16) or summary["session"] in sessions or not 0 < boot_us < 30_000_000:
            raise RuntimeError(f"Cycle {cycle}: expected System OFF reset, got 0x{reset:08x}")
        sessions.add(summary["session"])
        stage(events, "standby_wake_verified", cycle=cycle, reset=reset,
              session=summary["session"], wake_to_gatt_us=boot_us)
    return 0


async def run(args):
    args.output.mkdir(parents=True, exist_ok=False)
    with (args.output / "notifications.jsonl").open("w", encoding="utf-8") as raw, \
         (args.output / "measurements.csv").open("w", encoding="utf-8", newline="") as decoded, \
         (args.output / "events.jsonl").open("w", encoding="utf-8") as events:
        events.write(json.dumps({"event": "start", "utc": datetime.now(timezone.utc).isoformat(),
                                 "build_id": args.build_id}) + "\n")
        if args.cold_cycles:
            return await cold_cycles(args, events)
        writer = csv.writer(decoded)
        writer.writerow("connection session packet sensor sample timestamp_us arrival_ns raw_temp raw_pressure "
                        "raw_x raw_y raw_z pressure_pa temp_c x_ms2 y_ms2 z_ms2".split())
        if args.standby_cycles:
            return await standby_cycles(args, raw, writer, events)
        if args.power_profile:
            _, adv = await discover(args)
            stage(events, "advertising_start", rssi_dbm=adv.rssi)
            await asyncio.sleep(args.stage_seconds)
            stage(events, "advertising_end")
        first = await connect_and_capture(args, 1, args.seconds, raw, writer, events)
        if args.connect_only:
            return 0
        if args.power_profile:
            stage(events, "gatt_disconnected", connection=1)
        if not args.reconnect_seconds:
            audit_ok = verify_audit(args, decoded, events)
            return 0 if clean(first) and audit_ok else 1
        if args.power_profile:
            _, adv = await discover(args)
            stage(events, "disconnected_advertising_start", rssi_dbm=adv.rssi)
            await asyncio.sleep(args.stage_seconds)
            stage(events, "disconnected_advertising_end")
        else:
            await asyncio.sleep(args.idle_seconds)
        second = await connect_and_capture(args, 2, args.reconnect_seconds, raw, writer, events)
        if args.power_profile:
            stage(events, "gatt_disconnected", connection=2)
            stage(events, "capture_complete")
        continuity = {
            "sessions_distinct": second["session"] != first["session"],
            "idle_pressure": (second["initial"]["acquired_p"] - first["final"]["acquired_p"]) & MASK,
            "idle_acceleration": (second["initial"]["acquired_a"] - first["final"]["acquired_a"]) & MASK,
            "idle_overflow": (second["initial"]["overflows"] - first["final"]["overflows"]) & MASK,
        }
        events.write(json.dumps({"event": "reconnect", **continuity}) + "\n")
        print(f"Reconnect {continuity}", flush=True)
        audit_ok = verify_audit(args, decoded, events)
        return 0 if clean(first) and clean(second) and all(continuity.values()) and audit_ok else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="new directory for raw and decoded capture")
    parser.add_argument("--rtt", type=Path, help="optional matching RTT sample transcript")
    parser.add_argument("--build-id", help="commit or HEX SHA-256 for the run")
    parser.add_argument("--name", default="WING-73817271")
    parser.add_argument("--device-id", type=lambda s: int(s, 16), default=0x9F8829D773817271)
    parser.add_argument("--seconds", type=float, default=122)
    parser.add_argument("--idle-seconds", type=float, default=8)
    parser.add_argument("--reconnect-seconds", type=float, default=8)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--power-profile", action="store_true", help="mark Otii measurement stages")
    modes.add_argument("--connect-only", action="store_true", help="validate advertising and GATT reads")
    modes.add_argument("--cold-cycles", type=int, default=0, help="verify operator-assisted cold boots")
    modes.add_argument("--standby-cycles", type=int, default=0, help="verify System OFF wake and recovery")
    parser.add_argument("--standby-seconds", type=int, default=10, help="candidate inactivity timeout")
    parser.add_argument("--cold-wait-seconds", type=float, default=180, help="time allowed for each manual power-off")
    parser.add_argument("--stage-seconds", type=float, default=30, help="power profile idle-stage duration")
    args = parser.parse_args()
    if min(args.seconds, args.stage_seconds, args.cold_wait_seconds) <= 0 or min(args.idle_seconds, args.reconnect_seconds, args.cold_cycles) < 0:
        parser.error("invalid stage duration")
    if args.standby_cycles < 0 or args.standby_seconds < 1:
        parser.error("standby cycle count and timeout must be valid")
    if args.power_profile and not args.reconnect_seconds:
        parser.error("power profile requires a reconnect stream")
    try:
        status = asyncio.run(run(args))
    except (TimeoutError, ValueError, RuntimeError, OSError) as exc:
        parser.exit(1, f"BLE verification failed: {str(exc) or type(exc).__name__}\n")
    raise SystemExit(status)


if __name__ == "__main__":
    main()
