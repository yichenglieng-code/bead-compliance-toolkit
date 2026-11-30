import csv
import json
from pathlib import Path

import numpy as np


def write_json(path, value):
    Path(path).write_text(json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n")


def write_rows(path, rows):
    with Path(path).open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def paired_gain(baseline, candidate):
    """Percentile paired cluster bootstrap. Arrays contain one loss per group."""
    baseline = np.asarray(baseline, dtype=float)
    candidate = np.asarray(candidate, dtype=float)
    differences = baseline - candidate
    draws = np.random.default_rng(112030).choice(differences, (20000, len(differences)))
    return {
        "groups": len(differences),
        "baseline": float(baseline.mean()),
        "candidate": float(candidate.mean()),
        "absolute_gain": float(differences.mean()),
        "relative_gain": float(differences.mean() / baseline.mean()) if baseline.mean() else None,
        "paired_ci95": np.quantile(draws.mean(axis=1), [0.025, 0.975]).tolist(),
        "wins_ties_losses": [
            int(sum(differences > 1e-12)),
            int(sum(abs(differences) <= 1e-12)),
            int(sum(differences < -1e-12)),
        ],
    }
