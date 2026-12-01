"""Rank comparable broadband funding bids for human review using an as-of snapshot."""

import argparse
import csv
import json
from datetime import date
from decimal import Decimal
from fractions import Fraction
from pathlib import Path

FIELDS = (
    "bid_id",
    "available_on",
    "planned_locations",
    "public_support_usd",
    "comparison_group",
    "source_ref",
)


def cents(amount):
    number = Decimal(amount.replace(",", "")) * 100
    if not number.is_finite() or number < 0 or number != number.to_integral_value():
        raise ValueError(f"Invalid nonnegative currency amount: {amount}")
    return int(number)


def unit_support(cents_of_support, locations):
    if locations <= 0:
        raise ValueError("Number of planned locations must be positive")
    return Fraction(cents_of_support, locations)


def build_queue(stream, cutoff, limit):
    if limit < 0:
        raise ValueError("Review limit must be nonnegative")
    records = csv.DictReader(stream)
    if tuple(records.fieldnames or ()) != FIELDS:
        raise ValueError(f"Expected these CSV columns: {', '.join(FIELDS)}")
    ranked = []
    seen = set()
    groups = set()
    for row in records:
        if date.fromisoformat(row["available_on"]) > cutoff:
            continue
        key = row["bid_id"].strip()
        if not key or key in seen:
            raise ValueError(f"Expected one dated snapshot row per bid: {key!r}")
        if not row["source_ref"].strip() or not row["comparison_group"].strip():
            raise ValueError(f"Missing source or comparison group for bid {key!r}")
        seen.add(key)
        groups.add(row["comparison_group"].strip())
        locations, support = int(row["planned_locations"]), cents(row["public_support_usd"])
        ranked.append((unit_support(support, locations), key, dict(row, bid_id=key)))
    if len(groups) > 1:
        raise ValueError("Compare bids within one program, funding basis and support term")
    ranked.sort(key=lambda entry: (entry[0], entry[1]))
    return {
        "available_by": cutoff.isoformat(),
        "comparison_group": next(iter(groups), None),
        "eligible_bids": len(ranked),
        "review_slots": limit,
        "queue": [row for _, _, row in ranked[:limit]],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", type=Path)
    parser.add_argument("--as-of", type=date.fromisoformat, required=True)
    parser.add_argument("--limit", type=int, required=True)
    args = parser.parse_args()
    with args.csv.open(encoding="utf-8", newline="") as stream:
        print(json.dumps(build_queue(stream, args.as_of, args.limit), indent=2))


if __name__ == "__main__":
    main()
