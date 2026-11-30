"""Forecast next-30-second cell throughput for one focal terminal and five peers."""

import argparse
import json
import math
from pathlib import Path
from statistics import fmean, pstdev

FIELDS = ("mean_mbps", "p10_mbps", "sd_mbps", "mean_cqi", "tail_minus_head_mbps")


def forecast(model, observation):
    devices = observation["devices"]
    slot = observation["focal_index"]
    if len(devices) != 6 or type(slot) is not int or not 0 <= slot < 6:
        raise ValueError("Expected six contemporaneous devices and focal_index from 0 through 5")
    measurements = [[float(device[field]) for field in FIELDS] for device in devices]
    if not all(math.isfinite(value) for row in measurements for value in row):
        raise ValueError("All input statistics must be finite")
    rates = [row[0] for row in measurements]
    x = [
        *measurements[slot],
        fmean(rates),
        min(rates),
        max(rates),
        pstdev(rates),
        fmean(row[4] for row in measurements),
    ]
    return max(
        0.0, model["intercept"] + sum(w * v for w, v in zip(model["weights"], x, strict=True))
    )


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("observation", type=Path)
    ap.add_argument(
        "--model", type=Path, default=Path(__file__).parent / "results" / "cell_model.json"
    )
    args = ap.parse_args()
    value = forecast(json.loads(args.model.read_text()), json.loads(args.observation.read_text()))
    print(json.dumps({"next_30s_cell_mean_downlink_mbps": value}))
