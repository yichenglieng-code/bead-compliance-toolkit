"""Cross-state CAF II Auction deployment milestone replay, with offline source views."""

import argparse
import csv
import hashlib
import io
import json
import sys
from collections import defaultdict
from pathlib import Path
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from wi_awards import sheet_rows  # noqa: E402

PREDICTOR_SHA = "ed96dcd3fb9cbe3e8b3ea8e4ad6c819e5c97bca1fbccd62fd00a6171ee9470ca"
OUTCOME_SHA = "14830c7af05aa82ebb61c5a0aa03c64074032dffe9a8a749c8a9f0097eb0858c"
PREDICTOR = "usac_2022_features.csv"
OUTCOME = "usac_2025_labels.csv"
UNIT = ["state", "sac", "speed_tier"]
FEATURE_FIELDS = [*UNIT, "holding_company", "published_status"]
OUTCOME_FIELDS = [*UNIT, "obligated_locations", "certified_locations"]


def csv_text(rows, fields):
    output = io.StringIO()
    writer = csv.DictWriter(output, fieldnames=fields, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return output.getvalue()


def verify_digest(path, digest):
    if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
        raise ValueError(f"Source differs from pinned version: {path}")


def unit(row):
    return tuple(row[field] for field in UNIT)


def import_sources(workbook, query_csv):
    verify_digest(workbook, PREDICTOR_SHA)
    verify_digest(query_csv, OUTCOME_SHA)
    predictors = []
    with ZipFile(workbook) as archive:
        for row in sheet_rows(archive, "Report"):
            if row.get("A") != "CAF II Auction":
                continue
            if row["B"] != "2022" or row["C"] != "Interim" or float(row["D"]) != 0.4:
                raise ValueError("Unexpected interim milestone")
            predictors.append(
                dict(
                    zip(
                        FEATURE_FIELDS,
                        [row["I"], row["F"], row["E"], row["H"], row["J"]],
                        strict=True,
                    )
                )
            )
    labels = []
    with query_csv.open(newline="") as stream:
        for row in csv.DictReader(stream):
            if (row["fund"], row["filing_year"], row["milestone_percentage"]) != (
                "CAF II Auc",
                "2025",
                "100%",
            ):
                raise ValueError("Unexpected outcome cohort")
            labels.append(
                dict(
                    zip(
                        OUTCOME_FIELDS,
                        [
                            row["state"],
                            row["study_area_code"],
                            row["obligated_speed_tier"].removeprefix("Total "),
                            row["milestone_locations_obligation"],
                            row["locations_deployed_cumulative"],
                        ],
                        strict=True,
                    )
                )
            )
    (HERE / PREDICTOR).write_text(csv_text(sorted(predictors, key=unit), FEATURE_FIELDS))
    (HERE / OUTCOME).write_text(csv_text(sorted(labels, key=unit), OUTCOME_FIELDS))


def read_unique(name):
    with (HERE / name).open(newline="") as stream:
        rows = list(csv.DictReader(stream))
    keyed = {unit(row): row for row in rows}
    if len(rows) != len(keyed):
        raise ValueError(f"Duplicate state / SAC / speed tier in {name}")
    return keyed


def compare(rows, flag, label):
    positive = [r for r in rows if r[flag]]
    others = [r for r in rows if not r[flag]]
    total_short = sum(r[label] for r in rows)
    return {
        "flagged": len(positive),
        "flagged_short": sum(r[label] for r in positive),
        "unflagged": len(others),
        "unflagged_short": sum(r[label] for r in others),
        "equal_budget_random_expected_short": round(len(positive) * total_short / len(rows), 4),
    }


def replay(features, outcomes):
    # Construct both rules entirely from the prior sheet before joining any outcome.
    prior = {k: r for k, r in features.items() if r["state"] != "WI"}
    flagged_states = defaultdict(set)
    for row in prior.values():
        if row["published_status"].startswith("Non-compliant"):
            flagged_states[row["holding_company"]].add(row["state"])
        elif row["published_status"] != "Compliant":
            raise ValueError(f"Unrecognized published status: {row['published_status']}")
    result = []
    for key, row in sorted(prior.items()):
        own_flag = row["published_status"] != "Compliant"
        sibling = bool(flagged_states[row["holding_company"]] - {row["state"]})
        record = {**row, "own_warning": own_flag, "other_state_warning": sibling}
        later = outcomes.get(key)
        if later is None:
            result.append(
                dict(
                    record,
                    obligated_locations="",
                    certified_locations="",
                    shortfall="",
                    greater_than_5pct_shortfall="",
                )
            )
            continue
        needed = int(later["obligated_locations"])
        built = int(later["certified_locations"])
        if needed <= 0 or built < 0:
            raise ValueError(f"Invalid outcome counts for {key}")
        result.append(
            dict(
                record,
                obligated_locations=needed,
                certified_locations=built,
                shortfall=built < needed,
                greater_than_5pct_shortfall=100 * built < 95 * needed,
            )
        )
    matched = [r for r in result if r["shortfall"] != ""]
    compliant = [r for r in matched if not r["own_warning"]]
    summary = {
        "fund": "CAF II Auction",
        "predictor_snapshot_http_last_modified": "2024-03-12",
        "decision_as_of_utc": "2024-09-02T17:45:33Z",
        "archived_payload_sha1_base32": "C3GIK4FXOBM5YZEGBHZM6E2EE7MZYQPA",
        "outcome_filing_year": 2025,
        "outcome_data_glossary_date": "2026-08-07",
        "unit": "state x study area code x obligated speed tier, excluding WI",
        "prior_national": len(features),
        "prior_outside_wi": len(prior),
        "matched": len(matched),
        "missing_outcome": len(prior) - len(matched),
        "missing_previously_flagged": sum(r["own_warning"] for r in result if r["shortfall"] == ""),
        "outcome_only_outside_wi": len({k for k in outcomes if k[0] != "WI"} - prior.keys()),
        "matched_states": len({r["state"] for r in matched}),
        "prior_official_warning": compare(matched, "own_warning", "shortfall"),
        "prior_official_warning_strict_over_5pct_gap": compare(
            matched, "own_warning", "greater_than_5pct_shortfall"
        ),
        "other_state_warning_among_previously_compliant": compare(
            compliant, "other_state_warning", "shortfall"
        ),
    }
    return {
        "results.json": json.dumps(summary, indent=2) + "\n",
        "adjudication.csv": csv_text(result, list(result[0])),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--import-sources", type=Path, nargs=2, metavar=("HISTORIC_XLSX", "SODA_CSV")
    )
    parser.add_argument(
        "--check", action="store_true", help="verify tracked results without writes"
    )
    args = parser.parse_args()
    if args.import_sources:
        if args.check:
            parser.error("--check cannot rewrite source views")
        import_sources(*args.import_sources)
    for name, content in replay(read_unique(PREDICTOR), read_unique(OUTCOME)).items():
        if args.check:
            if (HERE / name).read_text() != content:
                raise SystemExit(f"Replay differs: {name}")
        else:
            (HERE / name).write_text(content)
    print("Verified CAF II Auction replay." if args.check else "Wrote CAF II Auction replay.")


if __name__ == "__main__":
    main()
