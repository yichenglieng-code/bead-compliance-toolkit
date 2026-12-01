"""Replay hourly fixed-wireless signal readings and emit station-wide risk forecasts."""

import argparse
import csv
import json
import math
import statistics
import tempfile
from collections import defaultdict, deque
from datetime import datetime, timedelta
from pathlib import Path

HOUR = timedelta(hours=1)


def station_alerts(t, current, histories, model):
    by_station = defaultdict(list)
    for (station, device), signal in current.items():
        past = histories[station, device]
        while past and past[0][0] < t - 24 * HOUR:
            past.popleft()
        if len(past) >= 12 and past[-1][0] == t - HOUR:
            drop = statistics.median(v for _, v in past) - signal
            by_station[station].append((drop, device))
        past.append((t, signal))
    for station, observations in sorted(by_station.items()):
        if len(observations) < 4:
            continue
        drops = sorted(observations, key=lambda r: (-r[0], r[1]))
        if drops[0][0] < 3:
            continue
        weak = sum(d >= 3 for d, _ in drops[1:])
        peers = len(drops) - 1
        logit = model["intercept"] + model["slope"] * weak / peers
        risk = 1 / (1 + math.exp(-logit))
        yield {
            "source_hour": t.isoformat(timespec="minutes"),
            "serving_id": station,
            "other_devices": peers,
            "other_devices_weak": weak,
            "risk_next_hour": risk,
            "alert": int(risk >= model["alert_threshold"]),
        }


def predict(records, model):
    histories = defaultdict(deque)
    previous = None
    current = {}
    for r in records:
        stamp = datetime.fromisoformat(r["source_hour"])
        if stamp.minute or stamp.second or stamp.microsecond or stamp.tzinfo is not None:
            raise ValueError(
                "Use hourly timestamps on one consistent, timezone-naive source clock."
            )
        if previous is not None and stamp < previous:
            raise ValueError("Order input by source_hour ascending.")
        if stamp != previous and previous is not None:
            yield from station_alerts(previous, current, histories, model)
            current.clear()
        previous = stamp
        station, device = r["serving_id"].strip(), r["device_key"].strip()
        value = r["rsrp_dbm"].strip()
        if not station or not device or not value:
            continue
        signal = float(value)
        if not -160 <= signal <= -30:
            continue
        if (station, device) in current:
            raise ValueError("Duplicate device/station/hour in input.")
        current[station, device] = signal
    if previous is not None:
        yield from station_alerts(previous, current, histories, model)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.input.resolve() == args.output.resolve():
        parser.error("Input and output paths must differ.")
    model = json.loads((Path(__file__).parent / "peer-rule.json").read_text())
    with tempfile.TemporaryDirectory(dir=args.output.parent) as scratch:
        stage = Path(scratch) / "alerts.csv"
        with (
            args.input.open(newline="", encoding="utf-8-sig") as f,
            stage.open("w", newline="") as out,
        ):
            writer = csv.DictWriter(
                out,
                fieldnames=[
                    "source_hour",
                    "serving_id",
                    "other_devices",
                    "other_devices_weak",
                    "risk_next_hour",
                    "alert",
                ],
                lineterminator="\n",
            )
            writer.writeheader()
            writer.writerows(predict(csv.DictReader(f), model))
        stage.replace(args.output)


if __name__ == "__main__":
    main()
