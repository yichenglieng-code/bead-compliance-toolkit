"""Replay one public gateway outage using only pre-incident topology and uptime history."""

import bz2
import csv
import gzip
import pickletools
import sys
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np
from common import write_json, write_rows
from sources import GUIFI_SHA, digest

TOPOLOGY_SHA = "a2bf071c43422935fbf00ca9fc73cae1878142bae60d7b58cf78b8cdd6059903"
DAY = datetime(2021, 4, 14)
ONSET = DAY + timedelta(hours=2)
END = DAY + timedelta(hours=17, minutes=50)


def historic_graph(path):
    """Read inert numeric pickle tokens only; do not instantiate serialized objects."""
    assert digest(path) == TOPOLOGY_SHA
    mode = None
    numbers = []
    adjacency_index = 0
    accumulated = np.zeros((63, 63))
    count = 0
    with bz2.open(path, "rb") as f:
        for op, value, _ in pickletools.genops(f):
            if op.name == "SHORT_BINUNICODE" and value in ("uid", "date", "adj"):
                mode = value
            elif mode == "uid" and op.name in ("BININT1", "BININT2", "BININT"):
                numbers.append(value)
            elif mode == "date" and op.name == "BINBYTES" and len(value) == 7931 * 8:
                dates = np.frombuffer(value, dtype="<i8").astype("datetime64[ns]")
            elif mode == "adj" and op.name == "BINBYTES" and len(value) == 63 * 63:
                stamp = dates[adjacency_index]
                if stamp >= np.datetime64(DAY):
                    break
                if stamp >= np.datetime64(DAY - timedelta(days=1)):
                    graph = np.frombuffer(value, dtype=np.uint8).reshape(63, 63)
                    accumulated += np.maximum(graph, graph.T)
                    count += 1
                adjacency_index += 1
    mapping = dict(zip(numbers[::2], numbers[1::2], strict=True))
    assert len(mapping) == 63 and count > 0 and len(set(mapping.values())) == 63
    return mapping, accumulated / count >= 0.5, count


def read_heartbeats(path):
    assert digest(path) == GUIFI_SHA
    data = []
    with gzip.open(path, "rt") as handle:
        reader = csv.reader(handle)
        header = next(reader)
        fields = {
            int(k.split("-")[1]): i for i, k in enumerate(header) if k.startswith("processes-")
        }
        for r in reader:
            ts = datetime.fromisoformat(r[0])
            if DAY - timedelta(days=1) <= ts <= END:
                data.append(
                    (
                        ts,
                        {
                            n: r[i].strip().lower() not in ("", "nan", "na", "null")
                            for n, i in fields.items()
                        },
                    )
                )
    return data


def run(cache, out):
    mapping, graph, historical_graphs = historic_graph(cache / "guifi-topology.pkl.bz2")
    data = read_heartbeats(cache / "guifi.csv.gz")
    history = [r for t, r in data if t < DAY]
    availability = {n: np.mean([r[n] for r in history]) for n in history[0]}
    eligible = sorted(n for n, v in availability.items() if v >= 0.8 and n in mapping)
    assert 24 in eligible
    streak = dict.fromkeys(eligible, 0)
    timeline = []
    for t, row in data:
        for n in eligible:
            streak[n] = 0 if row[n] else streak[n] + 1
        if t < DAY:
            continue
        missing = [n for n in eligible if streak[n]]

        def topo(n, observed=row):
            peers = [m for m in eligible if m != n and graph[mapping[n], mapping[m]]]
            co_missing = np.mean([not observed[m] for m in peers]) if peers else 0.0
            return (
                availability[n]
                * (1 + float(co_missing))
                * (1 + 0.12 * np.log1p(len(peers)))
                / np.sqrt(streak[n])
            )

        rankings = {
            "one_sample": missing,
            "two_samples": sorted(
                [n for n in missing if streak[n] >= 2], key=lambda n: (-streak[n], n)
            ),
            "topology": sorted(missing, key=lambda n: (-topo(n), n)),
        }
        for method, rank in rankings.items():
            timeline.append(
                {
                    "timestamp": t.isoformat(),
                    "method": method,
                    "top3": " ".join(map(str, rank[:3])),
                    "target_rank": rank.index(24) + 1 if 24 in rank else 0,
                    "missing_eligible": len(missing),
                }
            )
    write_rows(out / "field_replay.csv", timeline)
    report = {}
    for method in rankings:
        before = [
            r for r in timeline if r["method"] == method and r["timestamp"] < ONSET.isoformat()
        ]
        hits = [
            r
            for r in timeline
            if r["method"] == method
            and r["timestamp"] >= ONSET.isoformat()
            and 0 < r["target_rank"] <= 3
        ]
        first = hits[0] if hits else None
        report[method] = {
            "first_top3": first["timestamp"] if first else None,
            "rank": first["target_rank"] if first else None,
            "top3": first["top3"] if first else None,
            "minutes": (datetime.fromisoformat(first["timestamp"]) - ONSET).total_seconds() / 60
            if first
            else None,
            "pre_onset_samples_with_any_alert": sum(bool(r["top3"]) for r in before),
            "pre_onset_samples": len(before),
        }
    write_json(
        out / "field_summary.json",
        {
            "incident_count": 1,
            "eligible_nodes": len(eligible),
            "heartbeat_columns": len(availability),
            "topology_nodes": len(mapping),
            "prior_graphs": historical_graphs,
            "methods": report,
        },
    )


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]))
