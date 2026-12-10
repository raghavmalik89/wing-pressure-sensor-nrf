"""Analyze exported Otii channels using recorded BLE stage boundaries."""
import argparse
from bisect import bisect_left, bisect_right
import csv
from datetime import datetime
import json
import math
from pathlib import Path


def instant(value):
    value = datetime.fromisoformat(value)
    if value.tzinfo is None:
        raise ValueError("supply a time zone on recording and event timestamps")
    return value.timestamp()


def read_channels(args):
    names = [args.current, args.voltage] + ([args.power] if args.power else [])
    channels = {name: [] for name in names}
    with args.csv.open(encoding="utf-8-sig", newline="") as stream:
        rows = csv.DictReader(stream, delimiter=args.delimiter)
        missing = set(names + [args.time]) - set(rows.fieldnames or ())
        if missing:
            raise ValueError(f"missing CSV columns {sorted(missing)}; found {rows.fieldnames}")
        for row in rows:
            elapsed = float(row[args.time]) * args.time_scale
            if not math.isfinite(elapsed):
                raise ValueError("nonfinite timestamp")
            for name in names:
                cell = (row[name] or "").strip()
                if not cell:
                    continue
                value = float(cell)
                series = channels[name]
                if not math.isfinite(value):
                    raise ValueError(f"nonfinite reading in {name}")
                if series and elapsed <= series[-1][0]:
                    if series[-1] == (elapsed, value):
                        continue
                    raise ValueError(f"non-increasing timestamps in {name}")
                series.append((elapsed, value))
    if any(len(v) < 2 for v in channels.values()):
        raise ValueError("each requested channel needs at least two readings")
    factors = [args.current_scale, args.voltage_scale, args.power_scale]
    return [([t for t, _ in channels[name]], [v * scale for _, v in channels[name]])
            for name, scale in zip(names, factors)]


def interpolate(series, t):
    times, values = series
    i = bisect_left(times, t)
    if i < len(times) and times[i] == t:
        return values[i]
    if i == 0 or i == len(times):
        raise ValueError(f"measurement does not cover window boundary {t:.6f} s")
    left, right = times[i - 1], times[i]
    return values[i - 1] + (values[i] - values[i - 1]) * (t - left) / (right - left)


def window_stats(channels, start, end):
    if end <= start:
        raise ValueError("empty measurement interval")
    current, voltage = channels[:2]
    power = channels[2] if len(channels) == 3 else None
    timestamps = {start, end}
    for times, _ in channels:
        timestamps.update(times[bisect_right(times, start):bisect_left(times, end)])
    t = sorted(timestamps)
    i = [interpolate(current, x) for x in t]
    v = [interpolate(voltage, x) for x in t]
    p = [interpolate(power, x) for x in t] if power else [a * b for a, b in zip(i, v)]

    def integral(y):
        return math.fsum((t[j] - t[j - 1]) * (y[j] + y[j - 1]) / 2
                         for j in range(1, len(t)))

    duration = end - start
    energy = integral(p)
    return {
        "start_s": start, "end_s": end, "duration_s": duration,
        "mean_v": integral(v) / duration, "mean_ma": 1000 * integral(i) / duration,
        "peak_ma": 1000 * max(i), "mean_mw": 1000 * energy / duration,
        "peak_mw": 1000 * max(p), "energy_j": energy, "energy_mwh": energy / 3.6,
        "power_source": "recorded channel" if power else "synchronized voltage x current",
    }


def windows(args):
    for item in args.window:
        label, span = item.split("=", 1)
        start, end = map(float, span.split(":"))
        yield label, start, end
    if args.events:
        anchor = instant(args.recording_start)
        pending = {}
        for line in args.events.read_text(encoding="utf-8-sig").splitlines():
            event = json.loads(line)
            if event["event"] != "power_stage":
                continue
            name = event["stage"]
            label, _, edge = name.rpartition("_")
            key = (label, event.get("connection"))
            if edge == "start":
                pending[key] = instant(event["utc"]) - anchor
            elif edge == "end" and key in pending:
                start = pending.pop(key)
                end = instant(event["utc"]) - anchor
                guard = 0 if label == "cold_startup" else args.guard
                suffix = f"_{key[1]}" if key[1] is not None else ""
                yield label + suffix, start + guard, end - guard


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", type=Path)
    parser.add_argument("--time", required=True, help="exact exported time column")
    parser.add_argument("--current", required=True, help="exact Main current column")
    parser.add_argument("--voltage", required=True, help="exact Main voltage column")
    parser.add_argument("--power", help="exact Main power column, if exported")
    parser.add_argument("--delimiter", default=",")
    parser.add_argument("--time-scale", type=float, default=1, help="seconds per CSV time unit")
    parser.add_argument("--current-scale", type=float, default=1, help="amperes per CSV current unit")
    parser.add_argument("--voltage-scale", type=float, default=1, help="volts per CSV voltage unit")
    parser.add_argument("--power-scale", type=float, default=1, help="watts per CSV power unit")
    parser.add_argument("--window", action="append", default=[], metavar="LABEL=START_S:END_S")
    parser.add_argument("--events", type=Path, help="BLE events.jsonl with UTC stage marks")
    parser.add_argument("--recording-start", help="ISO 8601 timestamp with offset")
    parser.add_argument("--guard", type=float, default=2, help="seconds trimmed at each steady edge")
    parser.add_argument("--stage", action="append", default=[], help="only analyze named complete windows")
    parser.add_argument("--output", type=Path, help="write a new JSON result")
    args = parser.parse_args()
    if args.events and not args.recording_start:
        parser.error("--events requires --recording-start")
    if not args.events and not args.window:
        parser.error("provide --events or at least one --window")
    if len(args.delimiter) != 1 or args.guard < 0 or min(
        args.time_scale, args.current_scale, args.voltage_scale, args.power_scale
    ) <= 0:
        parser.error("invalid delimiter, guard or unit scale")
    try:
        channels = read_channels(args)
        results = {}
        for label, start, end in windows(args):
            if args.stage and label not in args.stage:
                continue
            if label in results:
                raise ValueError(f"duplicate window label {label}")
            results[label] = window_stats(channels, start, end)
        if set(args.stage) - results.keys():
            raise ValueError(f"missing complete stage(s): {sorted(set(args.stage) - results.keys())}")
        if not results:
            raise ValueError("no complete measurement windows")
    except (ValueError, KeyError, OSError) as exc:
        parser.exit(1, f"Otii analysis failed: {exc}\n")
    content = json.dumps(results, indent=2) + "\n"
    if args.output:
        with args.output.open("x", encoding="utf-8") as stream:
            stream.write(content)
    print(content, end="")


if __name__ == "__main__":
    main()
