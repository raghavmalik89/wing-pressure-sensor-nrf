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


async def connect_and_capture(args, index, seconds, raw, csv_writer, events):
    from bleak import BleakClient, BleakScanner

    async with BleakScanner() as scanner:
        async with asyncio.timeout(25):
            async for device, adv in scanner.advertisement_data():
                if SERVICE in adv.service_uuids and (adv.local_name or device.name) == args.name:
                    break
    events.write(json.dumps({"event": "advertisement", "connection": index, "name": args.name,
                             "service": SERVICE, "rssi_dbm": adv.rssi,
                             "arrival_ns": time.monotonic_ns()}) + "\n")
    events.flush()
    print(f"Discovered {args.name}, RSSI {adv.rssi} dBm", flush=True)

    def disconnected(client):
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
        initial = read_diag(await client.read_gatt_char(DIAG))
        mtu = client.mtu_size
        events.write(json.dumps({"event": "connected", "connection": index, "mtu": mtu,
                                 "id": f"{device_id:016X}", "capabilities": capabilities,
                                 "firmware": [fw1, fw2, fw3], "dis": device_info,
                                 "config": settings, "initial": initial}) + "\n")
        events.flush()
        print(f"Connected {device_id:016X}, MTU {mtu}, DIS {device_info}, actual rates {settings[3:5]}",
              flush=True)
        if mtu < HEADER.size + DIAGNOSTIC.size + 3:
            raise RuntimeError(f"ATT MTU {mtu} is below the required 127 bytes")
        rx = Reception(index, raw, csv_writer)
        await client.start_notify(DATA, rx.notification)
        await client.start_notify(DIAG, rx.notification)
        start = time.monotonic()
        await client.write_gatt_char(CONTROL, b"\x01", response=True)
        print(f"Streaming for {seconds:g} seconds", flush=True)
        await asyncio.sleep(seconds)
        elapsed = time.monotonic() - start
        await client.write_gatt_char(CONTROL, b"\x02", response=True)
        await asyncio.wait_for(rx.done.wait(), timeout=15)
        summary = rx.summary(elapsed)
        summary["initial"] = initial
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
        final["lost_p"] or final["lost_a"] or final["queued_p"] or final["queued_a"] or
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


async def run(args):
    args.output.mkdir(parents=True, exist_ok=False)
    with (args.output / "notifications.jsonl").open("w", encoding="utf-8") as raw, \
         (args.output / "measurements.csv").open("w", encoding="utf-8", newline="") as decoded, \
         (args.output / "events.jsonl").open("w", encoding="utf-8") as events:
        events.write(json.dumps({"event": "start", "utc": datetime.now(timezone.utc).isoformat()}) + "\n")
        writer = csv.writer(decoded)
        writer.writerow("connection session packet sensor sample timestamp_us arrival_ns raw_temp raw_pressure "
                        "raw_x raw_y raw_z pressure_pa temp_c x_ms2 y_ms2 z_ms2".split())
        first = await connect_and_capture(args, 1, args.seconds, raw, writer, events)
        if not args.reconnect_seconds:
            audit_ok = verify_audit(args, decoded, events)
            return 0 if clean(first) and audit_ok else 1
        await asyncio.sleep(args.idle_seconds)
        second = await connect_and_capture(args, 2, args.reconnect_seconds, raw, writer, events)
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
    parser.add_argument("--name", default="WING-73817271")
    parser.add_argument("--device-id", type=lambda s: int(s, 16), default=0x9F8829D773817271)
    parser.add_argument("--seconds", type=float, default=122)
    parser.add_argument("--idle-seconds", type=float, default=8)
    parser.add_argument("--reconnect-seconds", type=float, default=8)
    args = parser.parse_args()
    try:
        status = asyncio.run(run(args))
    except (TimeoutError, ValueError, RuntimeError, OSError) as exc:
        parser.exit(1, f"BLE verification failed: {exc or type(exc).__name__}\n")
    raise SystemExit(status)


if __name__ == "__main__":
    main()
