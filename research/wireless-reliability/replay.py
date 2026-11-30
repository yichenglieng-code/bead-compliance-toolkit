"""Semi-synthetic rollout comparisons on measured pre- and post-window load."""

import sys
from collections import defaultdict
from itertools import combinations
from pathlib import Path

import numpy as np
from common import paired_gain, write_json, write_rows
from topology import windows

SCENARIOS = ("healthy", "congestion", "collection_loss", "rollout", "mixed")
METHODS = ("upgraded_only", "fleet_difference", "within_station")
HARMFUL = {"rollout", "mixed"}


def trace_cases(samples):
    bank = defaultdict(dict)
    for w in samples:
        bank[w.group, w.station][w.bucket] = w.measurements[:, 0]
    cases = []
    groups = sorted({group for group, _ in bank})
    for group in groups:
        scheduler, allocation, rep = group
        source = f"{scheduler}-{allocation}-{rep}"
        stations = range(1, 6) if rep == 1 else (6, 7)
        pairs = []
        for a, b in combinations(stations, 2):
            common = sorted(set(bank[group, a]) & set(bank[group, b]))
            valid = [i for i in common if all(i + dt in common for dt in (1, 2, 3))]
            if valid:
                pairs.append((a, b, valid))
        if not pairs:
            continue
        for trial in range(12):
            rng = np.random.default_rng(np.random.SeedSequence([938, *group, trial]))
            a, b, valid = pairs[rng.integers(len(pairs))]
            start = int(rng.choice(valid))
            data = np.array([[bank[group, st][start + t] for st in (a, b)] for t in range(4)])
            upgraded = np.zeros((2, 6), dtype=bool)
            for st in range(2):
                upgraded[st, rng.choice(6, 3, replace=False)] = True
            faulty_station = rng.integers(2)
            congested_station = rng.integers(2)
            slowdown, congestion = rng.uniform(0.25, 0.75, size=2)
            loss_mask = rng.random((2, 6)) < 0.55
            for scenario in SCENARIOS:
                observed = data.copy()
                if scenario in ("congestion", "mixed"):
                    observed[1:, congested_station] *= congestion
                if scenario in HARMFUL:
                    observed[1:, faulty_station, upgraded[faulty_station]] *= slowdown
                if scenario == "collection_loss":
                    observed[1:, loss_mask] = np.nan
                scores = {m: [] for m in METHODS}
                for ts in (1, 2, 3):
                    drop = np.log((observed[0] + 0.02) / (observed[ts] + 0.02))
                    usable = np.isfinite(drop)
                    treated = [drop[i, upgraded[i] & usable[i]] for i in range(2)]
                    controls = [drop[i, ~upgraded[i] & usable[i]] for i in range(2)]
                    if any(len(x) < 2 for x in treated + controls):
                        for m in METHODS:
                            scores[m].append(np.nan)
                        continue
                    up = np.median(np.concatenate(treated))
                    fleet = up - np.median(np.concatenate(controls))
                    paired = max(
                        np.median(t) - np.median(c) for t, c in zip(treated, controls, strict=False)
                    )
                    for m, s in zip(METHODS, (up, fleet, paired), strict=False):
                        scores[m].append(s)
                cases.append(
                    {
                        "source": source,
                        "trial": trial,
                        "repetition": rep,
                        "pair": f"{a},{b}",
                        "bucket": start,
                        "scenario": scenario,
                        "scores": scores,
                    }
                )
    return cases


def rows_at(cases, method, threshold):
    rows = []
    for case in cases:
        values = case["scores"][method]
        alarm = next((30 * (i + 1) for i, s in enumerate(values) if s > threshold), None)
        rows.append(
            {
                **{k: v for k, v in case.items() if k != "scores"},
                "method": method,
                "threshold": float(threshold),
                "harmful": case["scenario"] in HARMFUL,
                "paused": alarm is not None,
                "pause_sec": alarm,
                "abstained": not np.isfinite(values).any(),
            }
        )
    return rows


def metrics(rows):
    safe = [r for r in rows if not r["harmful"]]
    risky = [r for r in rows if r["harmful"]]
    detected = [r["pause_sec"] for r in risky if r["paused"]]
    return {
        "safe": len(safe),
        "harmful": len(risky),
        "false_pauses": sum(r["paused"] for r in safe),
        "missed": len(risky) - len(detected),
        "abstentions": sum(r["abstained"] for r in rows),
        "false_pause_rate": sum(r["paused"] for r in safe) / len(safe),
        "miss_rate": 1 - len(detected) / len(risky),
        "median_detected_delay_sec": float(np.median(detected)) if detected else None,
        "experiments": len({r["source"] for r in rows}),
    }


def operating_point(cases, method):
    safe_max = [
        max([x for x in r["scores"][method] if np.isfinite(x)], default=-np.inf)
        for r in cases
        if r["scenario"] not in HARMFUL
    ]
    # Smallest order statistic meeting <=5% empirical false pauses; comparison is strictly >.
    rank = len(safe_max) - int(0.05 * len(safe_max)) - 1
    threshold = float(sorted(safe_max)[rank])
    return threshold, metrics(rows_at(cases, method, threshold))


def run(samples, out):
    cases = trace_cases(samples)
    dev = [r for r in cases if r["repetition"] == 1]
    test = [r for r in cases if r["repetition"] == 5]
    trained = {m: operating_point(dev, m) for m in METHODS}

    def priority(m):
        r = trained[m][1]
        return r["miss_rate"], r["false_pause_rate"], r["median_detected_delay_sec"] or 120

    baseline = min(METHODS[:2], key=priority)
    scored = {m: rows_at(test, m, trained[m][0]) for m in METHODS}
    write_rows(out / "rollout_test.csv", [r for arr in scored.values() for r in arr])
    sources = sorted({r["source"] for r in test})
    model = "within_station"
    grouped = {
        m: [metrics([r for r in scored[m] if r["source"] == s]) for s in sources] for m in METHODS
    }
    report = {
        "selected_baseline": baseline,
        "training": trained,
        "test": {m: metrics(r) for m, r in scored.items()},
    }
    for metric in ("miss_rate", "false_pause_rate"):
        report[metric + "_comparison"] = paired_gain(
            [x[metric] for x in grouped[baseline]], [x[metric] for x in grouped[model]]
        )
    write_json(out / "rollout_summary.json", report)


if __name__ == "__main__":
    run(list(windows(Path(sys.argv[1]))), Path(sys.argv[2]))
