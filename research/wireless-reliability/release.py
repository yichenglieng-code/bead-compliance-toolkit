"""Freeze three-run release forecasts, then score the exact predictions separately."""

import argparse
import csv
import json
from pathlib import Path

import numpy as np
from common import paired_gain, write_json, write_rows
from sklearn.ensemble import RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sources import RAN_SHA, ROOT, digest

COLS = (
    "target_rate_mbps",
    "avg_rsrp",
    "avg_snr",
    "avg_dl_bler",
    "avg_ul_bler",
    "dlsch_round_1",
    "avg_throughput_mbps",
)
SPLIT_SHA = "c77318fc90182510170c57603f1928826562964271918edb1b27872ea40db0e4"


def load(cache):
    assert digest(cache / "ran.csv") == RAN_SHA
    assert digest(ROOT / "release_split.json") == SPLIT_SHA
    manifest = json.loads((ROOT / "release_split.json").read_text())["versions"]
    with (cache / "ran.csv").open() as f:
        rows = {r["log_id"]: r for r in csv.DictReader(f)}
    assert len(rows) == 8611
    versions = {
        p: [r for r in manifest if r["eligible_for_primary"] and r["partition"] == p]
        for p in ("development", "calibration", "held_out")
    }
    assert [len(v) for v in versions.values()] == [28, 10, 15]
    return rows, versions


def matrix(rows, ids):
    return np.array([[float(rows[i][k]) if rows[i][k] else np.nan for k in COLS] for i in ids])


def outcome(rows, version):
    rates = [float(rows[i]["avg_throughput_mbps"]) for i in version["later_outcome_log_ids"]]
    assert np.isfinite(rates).all()
    return int(sum(np.array(rates) < 27)), len(rates)


def early_features(a):
    eff = a[:, -1] / a[:, 0]
    channel = [
        float(np.mean(v[np.isfinite(v)])) if np.isfinite(v).any() else np.nan for v in a[:, :5].T
    ]
    return [*channel, eff.mean(), eff.min(), eff[-1] - eff[0], (eff < 0.9).mean()]


def scale():
    return make_pipeline(
        SimpleImputer(strategy="median", keep_empty_features=True), StandardScaler()
    )


def nearest(train, query, y, k):
    scaler = scale().fit(train)
    distance = ((scaler.transform(query)[:, None] - scaler.transform(train)[None, :]) ** 2).sum(2)
    return y[np.argsort(distance, axis=1, kind="stable")[:, :k]].mean(1)


def residuals(rows, early, training):
    ids = [i for r in training for i in r["early_input_log_ids"] + r["later_outcome_log_ids"]]
    a = matrix(rows, ids)
    forest = make_pipeline(
        SimpleImputer(strategy="median", keep_empty_features=True),
        RandomForestRegressor(n_estimators=100, min_samples_leaf=5, random_state=81, n_jobs=1),
    )
    forest.fit(a[:, :-1], a[:, -1])
    summaries = []
    for values in early:
        residual = (values[:, -1] - forest.predict(values[:, :-1])) / values[:, 0]
        summaries.append([residual.mean(), residual.min()])
    return np.array(summaries)


def freeze(cache, out):
    rows, parts = load(cache)
    train = parts["development"]
    query = parts["calibration"] + parts["held_out"]
    all_versions = train + query
    early = [matrix(rows, v["early_input_log_ids"]) for v in all_versions]
    features = np.array([early_features(a) for a in early])
    n = len(train)
    x, test = features[:n], features[n:]
    y = np.array([a / b for a, b in (outcome(rows, v) for v in train)])
    calibration = [a / b for a, b in (outcome(rows, v) for v in parts["calibration"])]
    nc = len(calibration)
    preds = {"prior": np.full(len(query), np.mean(y))}
    # Out-of-release residuals keep the training reference comparable to unseen versions.
    rf_train = np.vstack(
        [residuals(rows, [early[j]], train[:j] + train[j + 1 :]) for j in range(n)]
    )
    rf_query = residuals(rows, early[n:], train)
    for k in (3, 7, 14):
        preds[f"matched_{k}"] = nearest(x[:, :5], test[:, :5], y, k)
        preds[f"env_rf_{k}"] = nearest(rf_train, rf_query, y, k)
    baseline_names = list(preds)
    for c in (0.1, 1.0, 10.0):
        scaler = scale().fit(x)
        z = scaler.transform(x)
        model = LogisticRegression(C=c, solver="lbfgs", max_iter=2000, tol=1e-9)
        model.fit(np.vstack([z, z]), np.r_[np.zeros(n), np.ones(n)], sample_weight=np.r_[1 - y, y])
        preds[f"logistic_{c:g}"] = model.predict_proba(scaler.transform(test))[:, 1]
    cal_mae = {m: float(np.abs(p[:nc] - calibration).mean()) for m, p in preds.items()}
    baseline = min(baseline_names, key=cal_mae.get)
    candidate = min((m for m in preds if m.startswith("logistic")), key=cal_mae.get)
    write_rows(
        out / "release_forecasts.csv",
        [
            {"version": v["git_hash"], **{m: float(p[i + nc]) for m, p in preds.items()}}
            for i, v in enumerate(parts["held_out"])
        ],
    )
    write_json(
        out / "release_lock.json",
        {
            "baseline": baseline,
            "candidate": candidate,
            "calibration_mae": cal_mae,
            "calibration_versions": [v["git_hash"] for v in parts["calibration"]],
            "forecasts_sha256": digest(out / "release_forecasts.csv"),
            "split_sha256": SPLIT_SHA,
            "implementation_sha256": digest(Path(__file__)),
            "development_prior": float(y.mean()),
            "primary_gate_relative": 0.15,
            "bootstrap_draws": 20000,
            "bootstrap_seed": 112030,
        },
    )


def score(cache, out):
    rows, parts = load(cache)
    lock = json.loads((out / "release_lock.json").read_text())
    assert digest(out / "release_forecasts.csv") == lock["forecasts_sha256"]
    assert digest(Path(__file__)) == lock["implementation_sha256"]
    with (out / "release_forecasts.csv").open() as f:
        pred = list(csv.DictReader(f))
    report = []
    for v, forecast in zip(parts["held_out"], pred, strict=True):
        assert forecast["version"] == v["git_hash"]
        bad, total = outcome(rows, v)
        rate = bad / total
        result = {"version": v["git_hash"], "degraded": bad, "runs": total, "observed": rate}
        for label in ("baseline", "candidate"):
            risk = float(forecast[lock[label]])
            result[label] = risk
            result[label + "_mae"] = abs(risk - rate)
            result[label + "_brier"] = rate * (1 - risk) ** 2 + (1 - rate) * risk**2
        report.append(result)
    write_rows(out / "release_test.csv", report)
    summary = {
        m: paired_gain([r["baseline_" + m] for r in report], [r["candidate_" + m] for r in report])
        for m in ("mae", "brier")
    }
    primary = summary["mae"]
    gain = primary["relative_gain"]
    summary.update(
        {
            "passed": bool(gain is not None and gain >= 0.15 and primary["paired_ci95"][0] > 0),
            "baseline": lock["baseline"],
            "candidate": lock["candidate"],
            "low_runs": sum(r["degraded"] for r in report),
            "runs": sum(r["runs"] for r in report),
            "versions_with_low_runs": sum(r["degraded"] > 0 for r in report),
            "zero_risk_sensitivity_mae": float(np.mean([r["observed"] for r in report])),
            "abstained": 0,
        }
    )
    write_json(out / "release_summary.json", summary)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("stage", choices=("freeze", "score"))
    p.add_argument("cache", type=Path)
    p.add_argument("out", type=Path)
    a = p.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    (freeze if a.stage == "freeze" else score)(a.cache, a.out)
