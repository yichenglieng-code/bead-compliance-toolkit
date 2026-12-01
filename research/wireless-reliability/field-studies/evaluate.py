"""Freeze operational field forecasts, then score the saved probabilities."""

import argparse
import csv
import hashlib
import json
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np
from cohorts import EPOCH, buffalo, slovakia, verify
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits

ROOT = Path(__file__).resolve().parent
STUDIES = {
    "buffalo": ("ny-cbrs/kpi/kpi_data_buffalo.zip", buffalo),
    "slovakia": ("sk-ran/Dataset_01.zip", slovakia),
}


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n")


def fit_models(train_x, train_y, x, nonlinear):
    model = make_pipeline(StandardScaler(), LogisticRegression(C=1, max_iter=1000))
    yield "logistic", model.fit(train_x, train_y).predict_proba(x)[:, 1]
    if nonlinear:
        tree = HistGradientBoostingClassifier(
            max_iter=100,
            max_leaf_nodes=15,
            learning_rate=0.05,
            min_samples_leaf=30,
            l2_regularization=2,
            early_stopping=False,
            random_state=1703,
        )
        yield "boost", tree.fit(train_x, train_y).predict_proba(x)[:, 1]


def best_method(losses, names):
    return min(names, key=lambda name: (losses[name], name))


def freeze(data, folder):
    folder.mkdir(parents=True, exist_ok=True)
    manifest = json.loads((ROOT.parent / "data-library/files.json").read_text())
    with threadpool_limits(limits=1):
        for name, (relative, factory) in STUDIES.items():
            verify(data / relative, next(f["sha256"] for f in manifest if f["path"] == relative))
            cohort = factory(data / relative)
            tr = (cohort.split == 0) & np.isfinite(cohort.y)
            va = (cohort.split == 1) & np.isfinite(cohort.y)
            te = cohort.split == 2
            x, y = cohort.x, cohort.y
            curves = {"prior": np.full(len(x), y[tr].mean())}
            columns = {
                "rule": [cohort.rule_column],
                "own": list(range(cohort.own_columns)),
                "full": list(range(x.shape[1])),
            }
            for family, cols in columns.items():
                for kind, prob in fit_models(x[tr][:, cols], y[tr], x[:, cols], family != "rule"):
                    curves[f"{family}_{kind}"] = prob
            losses = {k: float(np.mean((p[va] - y[va]) ** 2)) for k, p in curves.items()}

            names = {
                "baseline": best_method(losses, [k for k in curves if not k.startswith("full_")]),
                "candidate": best_method(losses, [k for k in curves if k.startswith("full_")]),
                "own_only": best_method(losses, [k for k in curves if k.startswith("own_")]),
            }
            arrays = {k: curves[m][te] for k, m in names.items()}
            arrays["time"] = cohort.time[te]
            np.savez(folder / f"{name}-forecasts.npz", **arrays)
            lock = {
                "methods": names,
                "calibration_brier": losses,
                "alert_thresholds": {
                    k: float(np.quantile(curves[m][va], 0.9)) for k, m in names.items()
                },
                "counts": {
                    "training": int(tr.sum()),
                    "validation": int(va.sum()),
                    "test_candidates": int(te.sum()),
                },
                "audit": cohort.audit,
                "forecasts_sha256": digest(folder / f"{name}-forecasts.npz"),
                "protocol_sha256": digest(ROOT / "PROTOCOL.md"),
            }
            write_json(folder / f"{name}-lock.json", lock)
            # Isolate ground truth from the selection and prediction stages.
            np.save(folder / f"{name}-outcomes.npy", y[te])
            print(f"Frozen {name} forecasts", flush=True)


def metrics(y, prob, threshold):
    alert = prob >= threshold
    tp = int(np.sum(alert & (y == 1)))
    return {
        "brier": float(np.mean((prob - y) ** 2)),
        "average_precision": float(average_precision_score(y, prob)),
        "alerts": int(alert.sum()),
        "true_alerts": tp,
        "false_alerts": int(alert.sum()) - tp,
        "missed": int(y.sum()) - tp,
        "recall": tp / int(y.sum()) if y.sum() else None,
        "precision": tp / int(alert.sum()) if alert.sum() else None,
    }


def paired_interval(y, baseline, candidate, week):
    improvement = (baseline - y) ** 2 - (candidate - y) ** 2
    groups, inv = np.unique(week, return_inverse=True)
    if len(groups) < 2:
        return {"absolute_gain": float(improvement.mean()), "ci95": None, "weeks": len(groups)}
    n = np.bincount(inv)
    changes = np.bincount(inv, weights=improvement)
    indices = np.random.default_rng(1703).integers(len(groups), size=(4000, len(groups)))
    ci = np.quantile(changes[indices].sum(axis=1) / n[indices].sum(axis=1), [0.025, 0.975])
    return {"absolute_gain": float(improvement.mean()), "ci95": ci.tolist(), "weeks": len(groups)}


def score(folder, out):
    out.mkdir(parents=True, exist_ok=True)
    results = {}
    weekly = []

    def first_day(t):
        return (EPOCH + timedelta(minutes=int(t))).date().isoformat()

    for name in STUDIES:
        lock = json.loads((folder / f"{name}-lock.json").read_text())
        verify(folder / f"{name}-forecasts.npz", lock["forecasts_sha256"])
        with np.load(folder / f"{name}-forecasts.npz", allow_pickle=False) as forecasts:
            truth = np.load(folder / f"{name}-outcomes.npy", allow_pickle=False)
            scored = np.isfinite(truth)
            y = truth[scored]
            if len(np.unique(y)) != 2:
                raise ValueError(f"{name}: endpoint has only one class")
            ts = forecasts["time"][scored]
            epoch_minute = int(
                (datetime.fromisoformat(lock["audit"]["test_start"]) - EPOCH)
                // timedelta(minutes=1)
            )
            week = (ts - epoch_minute) // 10080
            tables = {
                k: metrics(y, forecasts[k][scored], lock["alert_thresholds"][k])
                for k in lock["methods"]
            }
            difference = paired_interval(
                y, forecasts["baseline"][scored], forecasts["candidate"][scored], week
            )
            difference["relative_brier_reduction"] = (
                difference["absolute_gain"] / tables["baseline"]["brier"]
            )
            for w in np.unique(week):
                mask = week == w
                row = {
                    "study": name,
                    "week_start": first_day(epoch_minute + w * 10080),
                    "count": int(mask.sum()),
                    "positive": int(y[mask].sum()),
                }
                for k in tables:
                    row[k + "_brier"] = float(np.mean((forecasts[k][scored][mask] - y[mask]) ** 2))
                weekly.append(row)
            results[name] = {
                "test_examples": len(y),
                "unknown": int((~scored).sum()),
                "positive": int(y.sum()),
                "first": first_day(ts.min()),
                "last": first_day(ts.max()),
                "methods": lock["methods"],
                "metrics": tables,
                "comparison": difference,
                "baseline_vs_own": paired_interval(
                    y, forecasts["own_only"][scored], forecasts["baseline"][scored], week
                ),
                "candidate_vs_own": paired_interval(
                    y, forecasts["own_only"][scored], forecasts["candidate"][scored], week
                ),
                "thresholds": lock["alert_thresholds"],
                "audit": lock["audit"],
                "split_counts": lock["counts"],
                "protocol_sha256": lock["protocol_sha256"],
            }
    write_json(out / "scores.json", results)
    with (out / "weekly.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(weekly[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(weekly)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="stage", required=True)
    a = sub.add_parser("freeze")
    a.add_argument("--data", required=True, type=Path)
    a.add_argument("--work", required=True, type=Path)
    b = sub.add_parser("score")
    b.add_argument("--work", required=True, type=Path)
    b.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    if args.stage == "freeze":
        freeze(args.data, args.work)
    else:
        score(args.work, args.output)


if __name__ == "__main__":
    main()
