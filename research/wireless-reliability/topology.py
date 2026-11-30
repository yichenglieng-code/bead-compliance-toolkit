"""Next-30s cell throughput with grouped station and experiment holdouts."""

import csv
import sys
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from common import paired_gain, write_json, write_rows
from predict import FIELDS, forecast
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sources import GROUPS, STATIONS, radio_path


@dataclass
class Window:
    group: tuple
    station: int
    bucket: int
    measurements: np.ndarray  # current-only [UE, summary]


def windows(cache):
    for group in GROUPS:
        for station in STATIONS:
            paths = [cache / radio_path(group, station, i) for i in range(6)]
            if not all(p.is_file() for p in paths):
                continue
            users = []
            for path in paths:
                bins = defaultdict(list)
                with path.open() as handle:
                    reader = csv.reader(handle)
                    header = next(reader)
                    t, r, c = (
                        header.index(n) for n in ("Timestamp", "tx_brate downlink [Mbps]", "dl_cqi")
                    )
                    for row in reader:
                        if not row or len(row) <= max(t, r, c):
                            continue
                        try:
                            ts, rate, cqi = int(row[t]), float(row[r]), float(row[c])
                        except ValueError:
                            continue
                        if ts > 0 and np.isfinite(rate) and rate >= 0 and np.isfinite(cqi):
                            bins[ts // 30000].append((ts, rate, cqi))
                summaries = {}
                for bucket, values in bins.items():
                    a = np.array(sorted(values))
                    if len(a) < 60 or a[-1, 0] - a[0, 0] < 20000:
                        continue
                    rate = a[:, 1]
                    summaries[bucket] = [
                        rate.mean(),
                        np.quantile(rate, 0.1),
                        rate.std(),
                        a[:, 2].mean(),
                        rate[-20:].mean() - rate[:20].mean(),
                    ]
                users.append(summaries)
            for bucket in sorted(set.intersection(*(set(u) for u in users))):
                yield Window(group, station, bucket, np.array([u[bucket] for u in users]))


def stratum(group, station):
    if group[2] == 1:
        return "training" if station <= 5 else "unseen_stations"
    return "unseen_experiments" if station <= 5 else "joint"


def build(samples):
    lookup = {(w.group, w.station, w.bucket): w for w in samples}
    result = []
    for w in samples:
        future = lookup.get((w.group, w.station, w.bucket + 1))
        if future is None:
            continue
        view = w.measurements
        cell = view.mean(axis=0)
        peer = [cell[0], view[:, 0].min(), view[:, 0].max(), view[:, 0].std(), cell[-1]]
        for probe, own in enumerate(view):
            result.append(
                (
                    w.group,
                    w.station,
                    w.bucket,
                    probe,
                    own,
                    np.r_[own, peer],
                    cell,
                    future.measurements[:, 0].mean(),
                    cell[0],
                )
            )
    return result


def score(samples, out):
    rows = build(samples)
    train = [r for r in rows if stratum(r[0], r[1]) == "training"]
    test = [r for r in rows if stratum(r[0], r[1]) != "training"]
    fitted = {}
    for j, name in enumerate(("focal", "topology", "cell_aggregate"), 4):
        model = make_pipeline(StandardScaler(), Ridge(alpha=1.0))
        model.fit([r[j] for r in train], [r[7] for r in train])
        fitted[name] = np.maximum(0, model.predict([r[j] for r in test]))
        if name == "topology":
            scaler, ridge = model.steps[0][1], model.steps[1][1]
            weights = ridge.coef_ / scaler.scale_
            artifact = {
                "weights": weights.tolist(),
                "intercept": float(ridge.intercept_ - weights @ scaler.mean_),
                "horizon_seconds": 30,
                "stations_in_training": [1, 2, 3, 4, 5],
            }
            write_json(out / "cell_model.json", artifact)
            example = {
                "focal_index": 0,
                "devices": [dict(zip(FIELDS, r[4], strict=True)) for r in train[:6]],
            }
            write_json(out / "example_window.json", example)
            for start in range(0, len(test), 6):
                obs = {
                    "devices": [
                        dict(zip(FIELDS, r[4], strict=True)) for r in test[start : start + 6]
                    ]
                }
                for slot in range(6):
                    obs["focal_index"] = slot
                    prediction = forecast(artifact, obs)
                    if abs(prediction - fitted[name][start + slot]) > 1e-8:
                        raise ValueError("Exported predictor differs from held-out prediction")
    fitted["persistence"] = [r[8] for r in test]

    predictions = []
    loss = defaultdict(lambda: defaultdict(list))
    for i, r in enumerate(test):
        group, station, bucket, probe = r[:4]
        scope = stratum(group, station)
        entry = {
            "stratum": scope,
            "scheduler": group[0],
            "allocation": group[1],
            "repetition": group[2],
            "station": station,
            "bucket": bucket,
            "probe_slot": probe,
            "observed_mbps": r[7],
        }
        for name, predictions_for_method in fitted.items():
            pred = float(predictions_for_method[i])
            entry[name] = pred
            loss[(scope, group, station)][name].append(abs(r[7] - pred))
        predictions.append(entry)
    write_rows(out / "topology_predictions.csv", predictions)
    groups = defaultdict(lambda: defaultdict(list))
    for (scope, group, _station), by_method in loss.items():
        for name, values in by_method.items():
            groups[scope, group][name].append(float(np.mean(values)))
    summaries = []
    for (scope, group), by_method in sorted(groups.items()):
        summaries.append(
            dict(
                stratum=scope,
                scheduler=group[0],
                allocation=group[1],
                repetition=group[2],
                **{m: float(np.mean(x)) for m, x in by_method.items()},
            )
        )
    write_rows(out / "topology_experiments.csv", summaries)
    report = {}
    for scope in ("unseen_stations", "unseen_experiments", "joint"):
        selected = [r for r in summaries if r["stratum"] == scope]
        subset = [r for r in test if stratum(r[0], r[1]) == scope]
        report[scope] = {
            "cell_windows": len(subset) // 6,
            "experiments": len(selected),
            "station_sessions": len({(r[0], r[1]) for r in subset}),
            "comparisons": {
                m: paired_gain([r[m] for r in selected], [r["topology"] for r in selected])
                for m in ("focal", "cell_aggregate", "persistence")
            },
        }
    report["training_cell_windows"] = len(train) // 6
    write_json(out / "topology_summary.json", report)


if __name__ == "__main__":
    score(list(windows(Path(sys.argv[1]))), Path(sys.argv[2]))
