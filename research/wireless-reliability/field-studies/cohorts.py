"""Turn operational radio observations into time-ordered forecasting examples."""

import csv
import hashlib
import io
import math
import warnings
import zipfile
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timedelta
from functools import lru_cache
from pathlib import Path

import numpy as np

EPOCH = datetime(1970, 1, 1)


@lru_cache(maxsize=100000)
def minute(stamp, pattern):
    return int((datetime.strptime(stamp, pattern) - EPOCH) // timedelta(minutes=1))


def number(value):
    try:
        n = float(value)
        return n if math.isfinite(n) else np.nan
    except (ValueError, TypeError):
        return np.nan


@dataclass
class Cohort:
    time: np.ndarray
    x: np.ndarray
    y: np.ndarray
    split: np.ndarray
    audit: dict
    own_columns: int
    rule_column: int
    stations: np.ndarray | None = None


def cutoffs(stamps):
    days = np.unique(np.fromiter(stamps, dtype=int) // 1440)
    return days[[len(days) * 6 // 10, len(days) * 8 // 10]] * 1440


def clock_features(t):
    angle = (t % 1440) * 2 * math.pi / 1440
    return math.sin(angle), math.cos(angle)


def assemble(
    times, features, outcomes, bounds, horizon, audit, own_columns, rule_column, stations=None
):
    t = np.array(times, dtype=int)
    part = np.searchsorted(bounds, t, side="right")
    interior = part == np.searchsorted(bounds, t + horizon, side="right")
    audit["excluded_across_split_boundary"] = int((~interior).sum())
    audit["validation_start"], audit["test_start"] = (
        (EPOCH + timedelta(minutes=int(v))).date().isoformat() for v in bounds
    )
    return Cohort(
        t[interior],
        np.asarray(features)[interior],
        np.array(outcomes)[interior],
        part[interior],
        audit,
        own_columns,
        rule_column,
        stations=np.asarray(stations)[interior] if stations is not None else None,
    )


def verify(path, expected):
    with Path(path).open("rb") as f:
        actual = hashlib.file_digest(f, "sha256").hexdigest()
    if actual != expected:
        raise ValueError(f"Unexpected data snapshot for {path.name}")


def history_levels(levels):
    # Output at time t uses the 24 clock slots strictly before t.
    references = np.full_like(levels, np.nan)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        for k, series in enumerate(levels.T):
            windows = np.lib.stride_tricks.sliding_window_view(series[:-1], 24)
            previous = np.nanmedian(windows, axis=1)
            previous[np.isfinite(windows).sum(axis=1) < 12] = np.nan
            references[24:, k] = previous
    return references


def buffalo(path):
    observed = defaultdict(lambda: defaultdict(dict))
    stamps = set()
    n_raw = 0
    with (
        zipfile.ZipFile(path) as z,
        io.TextIOWrapper(z.open("KPI_Data_Buffalo.csv"), encoding="utf-8-sig") as f,
    ):
        for row in csv.DictReader(f):
            n_raw += 1
            t = minute(row["coll_time_round"], "%m/%d/%Y %H:%M")
            if t % 60:
                raise ValueError("Buffalo source clock is not hourly")
            stamps.add(t)
            station = row["serving_enb_id"].strip()
            device = row["serial"].strip()
            value = number(row["mean_AvgRsrp"])
            if station and device and -160 <= value <= -30:
                history = observed[station][device]
                if t in history:
                    raise ValueError("Repeated eligible device hour")
                history[t] = value
    start, end = min(stamps), max(stamps)
    bounds = cutoffs(stamps)
    size = (end - start) // 60 + 1
    times, features, labels = [], [], []
    stations = []
    for station, devices in observed.items():
        if len(devices) < 4:
            continue
        readings = np.full((size, len(devices)), np.nan)
        for j, device in enumerate(sorted(devices)):
            for t, value in devices[device].items():
                readings[(t - start) // 60, j] = value
        references = history_levels(readings)
        drops = references - readings
        changes = np.full_like(readings, np.nan)
        changes[1:] = readings[:-1] - readings[1:]
        eligible = np.isfinite(drops) & np.isfinite(changes)
        for h in np.flatnonzero(eligible.sum(axis=1) >= 4):
            ids = np.flatnonzero(eligible[h])
            focal = ids[np.argmax(drops[h, ids])]
            if drops[h, focal] < 3:
                continue
            peers = ids[ids != focal]
            peer_drops = drops[h, peers]
            fraction = np.mean(peer_drops >= 3)
            t = start + 60 * int(h)
            features.append(
                [
                    *clock_features(t),
                    readings[h, focal],
                    references[h, focal],
                    drops[h, focal],
                    changes[h, focal],
                    fraction,
                    len(peers),
                    np.median(peer_drops),
                    peer_drops.std(),
                    peer_drops.max(),
                    np.median(changes[h, peers]),
                    np.mean(changes[h, peers] >= 3),
                ]
            )
            need = max(2, math.ceil(len(peers) / 3))
            later = readings[h + 1, peers] if h + 1 < size else np.full(len(peers), np.nan)
            count = np.sum((references[h, peers] - later) >= 3)
            missing = np.isnan(later).sum()
            label = 1.0 if count >= need else 0.0 if count + missing < need else np.nan
            times.append(t)
            labels.append(label)
            stations.append(station)
    return assemble(times, features, labels, bounds, 60, {"input_rows": n_raw}, 6, 6, stations)


def slovakia(path):
    sites = defaultdict(dict)
    stamps = set()
    repeated = set()
    n_raw = 0
    member = "Dataset_01/Baseband_02/Dataset_01_LTE_2100.csv"
    with zipfile.ZipFile(path) as z, io.TextIOWrapper(z.open(member), encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            n_raw += 1
            t = minute(row["Timestamp"], "%Y-%m-%d %H:%M:%S")
            stamps.add(t)
            site = (row["Base station"], row["Sector"])
            if t in sites[site]:
                repeated.add((site, t))
            sites[site][t] = tuple(
                number(row[k])
                for k in (
                    "4G RB utilization",
                    "4G RRC users",
                    "4G active users DL",
                    "4G max active users DL",
                )
            )
    for site, t in repeated:
        del sites[site][t]
    times, features, labels = [], [], []
    bounds = cutoffs(stamps)
    unscored_sites = gaps = 0
    for series in sites.values():
        history = [
            v[0] for t, v in series.items() if t < bounds[0] and np.isfinite(v[0]) and v[0] >= 0
        ]
        if len(history) < 100:
            unscored_sites += 1
            continue
        upper = np.quantile(history, 0.9)
        for t, values in series.items():
            if t - 15 not in series or t + 15 not in series:
                gaps += 1
                continue
            current, *users = values
            prev = series[t - 15][0]
            future = series[t + 15][0]
            if not np.isfinite([*values, prev, future]).all() or min(*values, prev, future) < 0:
                continue
            times.append(t)
            # Center relative to the training-only sector threshold.
            features.append(
                [
                    *clock_features(t),
                    current,
                    prev,
                    current - prev,
                    current - upper,
                    float(current > upper),
                    *users,
                ]
            )
            labels.append(float(future > upper))
    return assemble(
        times,
        features,
        labels,
        bounds,
        15,
        {
            "input_rows": n_raw,
            "sector_keys": len(sites),
            "duplicate_keys": len(repeated),
            "below_minimum_training_sites": unscored_sites,
            "excluded_without_exact_neighbors": gaps,
        },
        7,
        6,
    )
