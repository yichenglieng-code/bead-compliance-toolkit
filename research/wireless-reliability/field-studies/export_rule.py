"""Recover the portable rule from training only and check it against frozen forecasts."""

import argparse
import csv
import io
import json
import math
import zipfile
from collections import defaultdict
from datetime import datetime
from pathlib import Path

import numpy as np
from cohorts import EPOCH, buffalo, verify
from evaluate import ROOT, write_json
from peer_alert import predict
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler


def export(archive, locked, out):
    files = json.loads((ROOT.parent / "data-library" / "files.json").read_text())
    verify(
        archive, next(f["sha256"] for f in files if f["path"] == "ny-cbrs/kpi/kpi_data_buffalo.zip")
    )
    cohort = buffalo(archive)
    keep = (cohort.split == 0) & np.isfinite(cohort.y)
    x = cohort.x[keep, cohort.rule_column, None]
    scale = StandardScaler().fit(x)
    model = LogisticRegression(C=1, max_iter=1000).fit(scale.transform(x), cohort.y[keep])
    weight = float(model.coef_[0, 0] / scale.scale_[0])
    bias = float(model.intercept_[0] - weight * scale.mean_[0])
    lock = json.loads((ROOT / "frozen" / "buffalo-lock.json").read_text())
    if lock["methods"]["baseline"] != "rule_logistic":
        raise ValueError("Unexpected baseline in frozen protocol")
    params = {
        "intercept": bias,
        "slope": weight,
        "alert_threshold": lock["alert_thresholds"]["baseline"],
    }
    # Independent station-hour streaming implementation, compared to batch test predictions.
    groups = defaultdict(list)
    with (
        zipfile.ZipFile(archive) as z,
        io.TextIOWrapper(z.open("KPI_Data_Buffalo.csv"), encoding="utf-8-sig") as f,
    ):
        clocks = {}
        for r in csv.DictReader(f):
            s = r["coll_time_round"]
            if s not in clocks:
                clocks[s] = datetime.strptime(s, "%m/%d/%Y %H:%M").isoformat(timespec="minutes")
            groups[clocks[s]].append(
                {
                    "source_hour": clocks[s],
                    "serving_id": r["serving_enb_id"],
                    "device_key": r["serial"],
                    "rsrp_dbm": r["mean_AvgRsrp"],
                }
            )
    verify(locked / "buffalo-forecasts.npz", lock["forecasts_sha256"])
    with np.load(locked / "buffalo-forecasts.npz", allow_pickle=False) as reference:
        expected = sorted(
            zip(
                reference["time"],
                cohort.stations[cohort.split == 2],
                reference["baseline"],
                strict=True,
            )
        )
    raw = (r for t in sorted(groups) for r in groups[t])
    predictions = []
    for signal in predict(raw, params):
        t = datetime.fromisoformat(signal["source_hour"])
        if t.date().isoformat() >= lock["audit"]["test_start"]:
            predictions.append(
                (
                    int((t - EPOCH).total_seconds() // 60),
                    signal["serving_id"],
                    signal["risk_next_hour"],
                )
            )
    actual = sorted(predictions)
    if len(actual) != len(expected) or any(
        (t, sid) != (s, expected_sid) or not math.isclose(a, b, abs_tol=1e-12)
        for (t, sid, a), (s, expected_sid, b) in zip(actual, expected, strict=True)
    ):
        raise ValueError("Portable results differ from frozen forecasts")
    write_json(out, params)
    print(f"Verified {len(actual)} forecast probabilities against the locked table.")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("archive", type=Path)
    p.add_argument("locked", type=Path)
    p.add_argument("output", type=Path)
    args = p.parse_args()
    export(args.archive, args.locked, args.output)
