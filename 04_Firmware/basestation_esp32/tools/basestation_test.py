"""Exercise the USB JSON command interface on the ESP32-S3 base station."""

import argparse
from base64 import b64decode
import json
from pathlib import Path
import struct
from time import monotonic, sleep
import zlib

import serial


class Console:
    def __init__(self, port, evidence):
        self.port = port
        self.evidence = evidence
        self.request_id = 0

    def command(self, command, *, ok=True):
        self.request_id += 1
        self.port.write(f"{self.request_id} {command}\n".encode("ascii"))
        self.port.flush()
        deadline = monotonic() + 5
        while monotonic() < deadline:
            raw = self.port.readline()
            if not raw.lstrip().startswith(b"{"):
                continue
            try:
                response = json.loads(raw)
            except (ValueError, UnicodeError):
                continue
            if response.get("id") != self.request_id:
                continue
            self.evidence.write(json.dumps({"command": command, "response": response}) + "\n")
            self.evidence.flush()
            require(response.get("ok") is ok, f"Unexpected result for {command}: {response}")
            return response
        raise TimeoutError(f"No response to {command!r}")

    def capture(self, path, *, saved=False):
        self.request_id += 1
        command = "ui capture saved" if saved else "ui capture"
        self.port.write(f"{self.request_id} {command}\n".encode("ascii"))
        self.port.flush()
        chunks = {}
        deadline = monotonic() + 40
        while monotonic() < deadline:
            raw = self.port.readline()
            if not raw.lstrip().startswith(b"{"):
                continue
            try:
                part = json.loads(raw)
            except (ValueError, UnicodeError):
                continue
            if part.get("capture") == self.request_id:
                try:
                    chunks[part["offset"]] = b64decode(part["data"], validate=True)
                except ValueError:
                    continue
            elif part.get("id") == self.request_id:
                require(part["ok"] and part["format"] == "rgb565le", f"Capture failed: {part}")
                require((part["width"], part["height"]) == (640, 172), f"Wrong capture size: {part}")
                data = self.complete_capture(chunks, part)
                self.command("ui capture release")
                save_png(path, data, part["width"], part["height"])
                self.evidence.write(json.dumps({"command": command, "file": str(path), "response": part}) + "\n")
                self.evidence.flush()
                return
        raise TimeoutError("No completion for ui capture")

    def complete_capture(self, chunks, frame):
        data = bytearray()
        row_bytes = 2 * frame["width"]
        for y in range(frame["height"]):
            for x in range(0, row_bytes, frame["chunk_bytes"]):
                offset = y * row_bytes + x
                length = min(frame["chunk_bytes"], row_bytes - x)
                chunk = chunks.get(offset, b"")
                if len(chunk) != length:
                    for attempt in range(3):
                        try:
                            retransmit = self.command(f"ui capture chunk {offset}")
                            chunk = b64decode(retransmit["data"], validate=True)
                            if retransmit["offset"] == offset and len(chunk) == length:
                                break
                        except (ValueError, TimeoutError):
                            continue
                    else:
                        raise RuntimeError(f"Could not recover capture bytes at offset {offset}")
                data.extend(chunk)
        return data


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def save_png(path, data, width, height):
    require(len(data) == width * height * 2, "Capture byte count does not match its dimensions")
    rgb = bytearray()
    for i, (pixel,) in enumerate(struct.iter_unpack("<H", data)):
        if i % width == 0:
            rgb.append(0)
        r, g, b = pixel >> 11, (pixel >> 5) & 63, pixel & 31
        rgb.extend(((r << 3) | (r >> 2), (g << 2) | (g >> 4), (b << 3) | (b >> 2)))

    def chunk(tag, payload):
        return (struct.pack(">I", len(payload)) + tag + payload +
                struct.pack(">I", zlib.crc32(tag + payload)))

    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"\x89PNG\r\n\x1a\n" +
                     chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)) +
                     chunk(b"IDAT", zlib.compress(rgb)) + chunk(b"IEND", b""))


def capture_gui(console, output):
    fixtures = (
        ("01_flight_overview", "healthy", "overview"), ("02_critical_alert", "critical", "overview"),
        ("03_sensor_pressure_trend", "trend_ref", "trend"), ("04_sensor_binding", "healthy", "binding"),
        ("05_discovery", "healthy", "discovery"),
    )
    for folder, scenario, screen in fixtures:
        console.command(f"ui scenario {scenario}")
        console.command(f"ui screen {screen}")
        console.capture(output / folder / "actual.png")
    for scenario, screen in (("extremes", "overview"), ("disconnected", "overview"),
                             ("unused", "overview"), ("invalid_ref", "trend"), ("stale", "trend")):
        console.command(f"ui scenario {scenario}")
        console.command(f"ui screen {screen}")
        console.capture(output / "variants" / f"{scenario}.png")
    console.command("ui scenario healthy")
    console.command("ui screen overview")
    return {"passed": True, "reference_captures": len(fixtures), "state_captures": 5, "output": str(output)}


def test_foundation(console, idle_seconds):
    try:
        info = console.command("sys info")
    except TimeoutError:
        info = console.command("sys info")
    require(info["lvgl"] == "9.3.0" and "5.5.3" in info["idf"], "Runtime dependency version mismatch")
    require(info["ble"], "BLE central is unavailable")
    storage = console.command("record status")
    require(storage["record"] in ("off", "error"), "Finish the current recording before running diagnostics")
    link = wait_for(console, "ble status", lambda s: s["state"] in ("idle", "ready", "streaming", "error"), 25)
    if link["state"] == "streaming":
        console.command("stream stop")
        link = wait_for(console, "ble status", lambda s: s["state"] == "ready" and s["final"], 10)
    if link["state"] == "ready":
        console.command("ble disconnect")
        wait_for(console, "ble status", lambda s: s["state"] == "idle", 8)
    console.command("test self")
    before = console.command("sys health")
    for scenario, count in (("critical", 4), ("disconnected", 3), ("stale", 4), ("unused", 3),
                            ("invalid_ref", 4), ("multiple", 4), ("rec_off", 4), ("healthy", 4)):
        response = console.command(f"ui scenario {scenario}")
        require(response["scenario"] == scenario and response["connected"] == count and response["simulated"],
                f"Incorrect scenario snapshot for {scenario}")
    console.command("ui scenario invalid", ok=False)
    console.command("ui brightness 101", ok=False)
    try:
        console.command("ui brightness 50")
    finally:
        console.command("ui brightness 100")
    sleep(idle_seconds)
    after = console.command("sys health")
    require(after["uptime_ms"] > before["uptime_ms"], "System uptime did not advance")
    require(after["frames"] > before["frames"], "No frames rendered during scenario changes")
    require(after["touch_polls"] > before["touch_polls"], "No touch polling during the run")
    require(after["touch_errors"] == before["touch_errors"] and after["touch_invalid"] == before["touch_invalid"],
            "Touch error counters increased")
    return {"passed": True, "info": info, "health": after}


def wait_for(console, command, condition, seconds):
    deadline = monotonic() + seconds
    last = None
    while monotonic() < deadline:
        try:
            last = console.command(command)
        except TimeoutError:
            continue
        if condition(last):
            return last
        if last.get("state") == "error":
            break
        sleep(0.3)
    raise RuntimeError(f"{command} did not reach the expected state: {last}")


def test_discovery(console, device, preview=None):
    console.command("ui bind scan 4")
    wait_for(console, "ble status", lambda s: s["state"] == "idle", 10)
    before = console.command("ui bind status")
    require(before["count"] > 0, "No physical Wing Sensor was found")
    found = console.command("ble result 1")
    if preview:
        # The UI receives scan completion on its next LVGL poll.
        sleep(0.25)
        console.capture(preview / "real-scan-results.png")
    console.command("ui bind select 1")
    connected = wait_for(console, "ble status", lambda s: s["state"] == "ready", 20)
    require(connected["device"] == device and connected["mtu"] >= 127, "Scan selection verified a different sensor")
    draft = wait_for(console, "ui bind status", lambda s: s["screen"] == "binding", 3)
    require(draft["draft"] == device and draft["saved"] == before["saved"],
            f"Selection did not stage the full GATT identity without saving: {draft}")
    discarded = console.command("ui bind discard")
    require(discarded["draft"] == discarded["saved"] == before["saved"], "Discard changed the saved binding")
    console.command("ui screen overview")
    return {"found": found, "verified": connected["device"], "staged": draft["draft"], "saved": draft["saved"]}


def test_live(console, seconds, device, status_preview=None, record_seconds=None):
    console.command("ui live")
    sd = wait_for(console, "sd status", lambda s: s["sd"] != "checking", 8)
    connected = console.command("ble status")
    if connected["state"] != "ready":
        console.command("ble scan")
        scan = wait_for(console, "ble status", lambda s: s["state"] == "idle", 10)
        require(scan["seen"], "Target Wing Sensor service was absent from scan")
        console.command(f"ble connect {device}")
        connected = wait_for(console, "ble status", lambda s: s["state"] == "ready", 25)
    require(connected["device"] == device and connected["mtu"] >= 127, "Identity or MTU mismatch")
    console.command("stream start")
    wait_for(console, "stream stats",
             lambda s: s["state"] == "streaming" and s["pressure_samples"] > 0 and s["battery_report"], 10)
    if sd["sd"] != "ready":
        rejected = console.command("record start", ok=False)
        require(rejected["record"] == "off" and not rejected["file"], "Recorder opened without a usable SD card")
    recording = None
    if record_seconds:
        require(sd["sd"] == "ready", "Physical recording needs a mounted card")
        console.command("record start")
        wait_for(console, "record status", lambda s: s["record"] == "recording", 6)
        sleep(record_seconds)
        console.command("record stop")
        recording = wait_for(console, "record status", lambda s: s["record"] in ("off", "error"), 6)
        require(recording["record"] == "off" and recording["file"] and recording["samples"] > 0 and
                recording["drops"] == 0 and recording["error"] == 0 and recording["bytes"] > 128,
                f"SD recording did not close cleanly: {recording}")
    trend_seconds = min(10, seconds / 2)
    sleep(seconds - trend_seconds)
    console.command("ui screen trend")
    sleep(trend_seconds)
    console.command("ui screen overview")
    console.command("stream stop")
    result = wait_for(console, "stream stats", lambda s: s["state"] == "ready" and s["final"], 10)
    for field in ("packet_gaps", "pressure_gaps", "acceleration_gaps", "queue_drops", "malformed", "duplicates"):
        require(result[field] == 0, f"{field} changed: {result}")
    require(result["pressure_samples"] == result["tx_pressure"] and
            result["acceleration_samples"] == result["tx_acceleration"], f"Transmitter totals differ: {result}")
    require(49 <= result["pressure_hz"] <= 51 and 98 <= result["acceleration_hz"] <= 102,
            f"Sample rates outside bench tolerance: {result}")
    if status_preview:
        console.capture(status_preview / "recording-live-overview.png")
    console.command("ble disconnect")
    wait_for(console, "ble status", lambda s: s["state"] == "idle", 7)
    if status_preview:
        console.command("ui scenario healthy")
        console.capture(status_preview / "recording-battery-fixture.png")
        console.command("ui live")
    return {"sd": sd, "stream_seconds": seconds, "stats": result, "recording": recording}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", default="COM8")
    parser.add_argument("--idle-seconds", type=float, default=5)
    parser.add_argument("--evidence", type=Path, required=True)
    parser.add_argument("--capture-dir", type=Path, help="Capture the five reference states over USB")
    parser.add_argument("--live-seconds", type=float, help="Run a physical single-sensor stream")
    parser.add_argument("--device", default="9F8829D773817271", help="Full 16-digit hardware ID")
    parser.add_argument("--status-preview", type=Path, help="Save live and SIM recorder overview captures after the run")
    parser.add_argument("--verify-discovery", action="store_true", help="Verify and discard a real binding draft")
    parser.add_argument("--record-seconds", type=float, help="Create one short CSV of actual sensor data on a mounted card")
    args = parser.parse_args()
    if args.idle_seconds < 0:
        parser.error("--idle-seconds must be non-negative")
    if args.live_seconds is not None and args.live_seconds < 2:
        parser.error("--live-seconds must be at least 2")
    if args.record_seconds is not None and (args.live_seconds is None or not 1 <= args.record_seconds <= 15):
        parser.error("--record-seconds needs --live-seconds and a duration of 1 to 15 seconds")
    port = serial.Serial(baudrate=115200, timeout=0.25, write_timeout=1)
    port.port, port.dtr, port.rts = args.port, False, False
    try:
        with port, args.evidence.open("w", encoding="utf-8") as evidence:
            sleep(0.25)
            console = Console(port, evidence)
            status = test_foundation(console, args.idle_seconds)
            if args.capture_dir:
                status["gui"] = capture_gui(console, args.capture_dir)
            if args.verify_discovery:
                status["discovery"] = test_discovery(console, args.device.upper(), args.status_preview)
            if args.live_seconds is not None:
                status["live"] = test_live(console, args.live_seconds, args.device.upper(), args.status_preview,
                                           args.record_seconds)
    except (OSError, RuntimeError, TimeoutError, KeyError) as error:
        print(json.dumps({"passed": False, "error": str(error)}))
        return 1
    print(json.dumps(status))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
