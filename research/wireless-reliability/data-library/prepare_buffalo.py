"""Aggregate the Buffalo CPE release into device-group hourly signal summaries."""

import argparse
import csv
import io
import math
import statistics
import zipfile
from collections import defaultdict
from datetime import datetime
from pathlib import Path


def median_if_available(rows, field):
    values = [float(r[field]) for r in rows if r[field].strip()]
    values = [v for v in values if math.isfinite(v)]
    return round(statistics.median(values), 3) if values else ""


def prepare(source, output):
    # Input has one row per (device, hour) in the pinned dataset.
    groups = defaultdict(list)
    unique = set()
    skipped = 0
    with (
        zipfile.ZipFile(source) as archive,
        io.TextIOWrapper(archive.open("KPI_Data_Buffalo.csv"), encoding="utf-8-sig") as f,
    ):
        for row in csv.DictReader(f):
            stamp = row["coll_time_round"]
            device = row["serial"].strip()
            if (stamp, device) in unique:
                raise ValueError("Repeated device/hour: recheck upstream granularity")
            unique.add((stamp, device))
            station = row["serving_enb_id"].strip()
            if not station or not device:
                skipped += 1
                continue
            # Keep source clock as provided; the release does not establish UTC here.
            hour = datetime.strptime(stamp, "%m/%d/%Y %H:%M").isoformat(timespec="minutes")
            groups[hour, station].append(
                {key: row[key] for key in ("mean_AvgRsrp", "mean_AvgSinr")}
            )
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", encoding="utf-8", newline="") as target:
        writer = csv.writer(target)
        writer.writerow(
            ["source_hour", "serving_enb_id", "reporting_cpes", "median_rsrp_dbm", "median_sinr_db"]
        )
        for (hour, station), rows in sorted(groups.items()):
            writer.writerow(
                [
                    hour,
                    station,
                    len(rows),
                    median_if_available(rows, "mean_AvgRsrp"),
                    median_if_available(rows, "mean_AvgSinr"),
                ]
            )
    print(f"{len(unique)} input rows, {skipped} missing group keys, {len(groups)} output rows")


if __name__ == "__main__":
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("source", type=Path)
    args.add_argument("output", type=Path)
    options = args.parse_args()
    prepare(options.source, options.output)
