"""Run the fixed ColO-RAN downlink admission comparison in README.md."""

import argparse
import csv
import hashlib
import itertools
import json
import sys
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from sources import COLO_REV, digest, fetch, radio_path  # noqa: E402


def design():
    return {
        "fit": list(itertools.product(range(3), (0, 8, 16, 24), [1], range(1, 8))),
        "calibrate": list(itertools.product(range(3), (0, 8, 16, 24), [5], range(1, 8))),
        "test": list(itertools.product(range(3), (2, 10, 18, 26), [3], (2, 6))),
    }


def paths(session):
    return [radio_path(session[:3], session[3], slot) for slot in range(6)]


def source_inventory(split, sessions, cache, download):
    manifest = json.loads((ROOT / "input_hashes.json").read_text())
    recorded = Path(__file__).with_name("results.json")
    pinned = (
        json.loads(recorded.read_text()).get("sources", {}).get(split)
        if recorded.exists()
        else None
    )
    base = f"https://raw.githubusercontent.com/wineslab/colosseum-oran-coloran-dataset/{COLO_REV}/"
    names = sorted(name for session in sessions for name in paths(session))
    if split == "test" and any(n in manifest for n in names):
        raise ValueError("Test inputs overlap the previous experiment manifest")

    def acquire(name):
        if split != "test":
            expected = manifest[name]
            if expected is None:
                return name, None
        else:
            expected = None
        if download:
            return fetch((cache, name, base + name, expected))
        local = cache / name
        if not local.is_file():
            if split == "test" and pinned:
                return name, None  # complete path/hash inventory is verified below
            raise FileNotFoundError(f"Missing {name}. Run once with --fetch.")
        actual = digest(local)
        if expected is not None and actual != expected:
            raise ValueError(f"Data changed: {name}")
        return name, actual

    with ThreadPoolExecutor(max_workers=10) as pool:
        found = dict(pool.map(acquire, names))
    signature = hashlib.sha256(json.dumps(found, sort_keys=True).encode()).hexdigest()
    summary = {
        "candidate_files": len(found),
        "present_files": sum(bool(d) for d in found.values()),
        "inventory_sha256": signature,
    }
    if pinned and summary != pinned:
        raise ValueError(f"{split} input inventory differs from published results; check the cache")
    return found, summary


def user_windows(path):
    bins = defaultdict(list)
    with path.open() as handle:
        reader = csv.reader(handle)
        fields = next(reader)
        t, r, c = (fields.index(k) for k in ("Timestamp", "tx_brate downlink [Mbps]", "dl_cqi"))
        for row in reader:
            try:
                ts, rate, quality = int(row[t]), float(row[r]), float(row[c])
            except (IndexError, ValueError):
                continue
            if ts > 0 and rate >= 0 and np.isfinite((rate, quality)).all():
                bins[ts // 30000].append((ts, rate, quality))
    result = {}
    for index, rows in bins.items():
        rows.sort()
        if len(rows) < 60 or rows[-1][0] - rows[0][0] < 20000:
            continue
        array = np.asarray(rows)
        rates = array[:, 1]
        result[index] = (
            rates.mean(),
            np.quantile(rates, 0.1),
            rates.std(),
            array[:, 2].mean(),
            rates[-20:].mean() - rates[:20].mean(),
        )
    return result


def episodes(users):
    shared = sorted(set.intersection(*(set(user) for user in users)))
    data = {k: np.array([user[k] for user in users]) for k in shared}
    for k in shared:
        if k + 1 in data:
            observed = data[k][:, 0].sum()
            features = np.r_[data[k].ravel(), observed]
            yield features, observed, data[k + 1][:, 0].sum()


def load_sessions(sessions, cache, inventory):
    rows = []
    for session in sessions:
        names = paths(session)
        if not all(inventory[n] for n in names):
            continue
        windows = [user_windows(cache / name) for name in names]
        rows.extend((session, *row) for row in episodes(windows))
    if not rows:
        raise ValueError("No eligible adjacent cell windows in split")
    return rows


def arrays(rows):
    return tuple(np.asarray([row[i] for row in rows]) for i in (1, 2, 3))


def score(predictions, actual, target):
    accepted = np.asarray(predictions) >= target
    enough = np.asarray(actual) >= target
    n, admitted = len(accepted), int(accepted.sum())
    missed = int((accepted & ~enough).sum())
    return {
        "decisions": n,
        "accepted": admitted,
        "successful": admitted - missed,
        "false_safe": missed,
        "coverage": round(admitted / n, 6),
        "false_safe_risk": round(missed / admitted, 6) if admitted else None,
    }


def compare(data, sources):
    from sklearn.linear_model import Ridge
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler

    x, _, y = arrays(data["fit"])
    x_cal, previous_cal, y_cal = arrays(data["calibrate"])
    x_test, previous_test, y_test = arrays(data["test"])
    target = float(np.median(y))
    model = make_pipeline(StandardScaler(), Ridge(alpha=10)).fit(x, y)
    prior = {
        "persistence": (previous_cal, previous_test),
        "multi_device_ridge": (model.predict(x_cal), model.predict(x_test)),
    }
    report = {
        "revision": COLO_REV,
        "sources": sources,
        "target_mbps": round(target, 6),
        "split_sizes": {
            s: {"decisions": len(rows), "station_sessions": len({r[0] for r in rows})}
            for s, rows in data.items()
        },
        "observed_at_or_above_target": int((y_test >= target).sum()),
        "methods": {},
    }
    groups = [r[0][:2] for r in data["test"]]
    for name, (cal, test) in prior.items():
        correction = float(np.quantile(y_cal - cal, 0.1, method="lower"))
        pred = test + correction
        summaries = {}
        for group in sorted(set(groups)):
            mask = np.array([g == group for g in groups])
            summaries[f"sched{group[0]}_tr{group[1]}"] = score(pred[mask], y_test[mask], target)
        report["methods"][name] = {
            "calibration_correction_mbps": round(correction, 6),
            "all": score(pred, y_test, target),
            "groups": summaries,
        }
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path, help="ColO-RAN root, outside the source tree")
    parser.add_argument(
        "--test-cache", type=Path, help="optional separate cache for the new test traces"
    )
    parser.add_argument("--fetch", action="store_true", help="download from the pinned source")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    data, sources = {}, {}
    for split, sessions in design().items():
        cache = args.test_cache if split == "test" and args.test_cache else args.cache
        inventory, sources[split] = source_inventory(split, sessions, cache, args.fetch)
        data[split] = load_sessions(sessions, cache, inventory)
    text = json.dumps(compare(data, sources), indent=2) + "\n"
    if args.output:
        args.output.write_text(text)
    else:
        sys.stdout.write(text)


if __name__ == "__main__":
    main()
