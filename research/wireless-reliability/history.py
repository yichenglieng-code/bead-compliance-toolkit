"""Post hoc sensitivity: allow persistence baselines up to 90 or 150 s of history."""

import csv
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
from common import paired_gain, write_json, write_rows
from topology import windows


def run(samples, out):
    cell = {(w.group, w.station, w.bucket): w.measurements[:, 0].mean() for w in samples}
    with (out / "topology_predictions.csv").open() as f:
        predictions = [r for r in csv.DictReader(f) if r["stratum"] == "joint"]
    by_station = defaultdict(lambda: defaultdict(list))
    for r in predictions:
        group = tuple(int(r[k]) for k in ("scheduler", "allocation", "repetition"))
        st, bucket = int(r["station"]), int(r["bucket"])
        observed = float(r["observed_mbps"])
        local = by_station[group, st]
        local["candidate"].append(abs(float(r["topology"]) - observed))
        for length in (3, 5):
            past = []
            for offset in range(length):
                key = group, st, bucket - offset
                if key not in cell:
                    break
                past.append(cell[key])
            local[f"trailing_{length}"].append(abs(np.mean(past) - observed))
    per_group = defaultdict(lambda: defaultdict(list))
    for (group, _station), methods in by_station.items():
        for m, losses in methods.items():
            per_group[group][m].append(np.mean(losses))
    rows = [
        dict(
            scheduler=g[0],
            allocation=g[1],
            repetition=g[2],
            **{m: float(np.mean(losses)) for m, losses in d.items()},
        )
        for g, d in sorted(per_group.items())
    ]
    write_rows(out / "history_sensitivity.csv", rows)
    write_json(
        out / "history_summary.json",
        {
            m: paired_gain([r[m] for r in rows], [r["candidate"] for r in rows])
            for m in ("trailing_3", "trailing_5")
        },
    )


if __name__ == "__main__":
    run(list(windows(Path(sys.argv[1]))), Path(sys.argv[2]))
