"""Reconstruct a 2020 FCC auction review queue and score later published default notices."""

import argparse
import csv
import hashlib
import io
import json
import re
import subprocess
from collections import Counter
from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path
from zipfile import ZipFile

from review_queue import cents, unit_support

AUCTION = "https://auctiondata.fcc.gov/public/projects/auction904/static_files/"
DOCS = "https://docs.fcc.gov/public/attachments/"
NOTICES = {
    "DA-21-910A2.txt": (
        "07/26/2021",
        "fc227d2cd1ab4a569c94796edc5a7d4db913d659ed60a23ca2bc03fe2500a23a",
    ),
    "DA-21-1582A3.txt": (
        "12/16/2021",
        "f71d71c7e8ec4221ab59bfc3950132de16f8320a883f16c4d6364b84d7e31107",
    ),
    "DA-22-185A3.txt": (
        "03/10/2022",
        "058bd9f66f9b16e214357e0d957f262fa3363620c47cdf3f3d66b3766514a636",
    ),
    "DA-22-483A3.txt": (
        "05/03/2022",
        "f5a6c6bb02027160f1f7c1ff78b93d6e5344264a47cd26e4fdb8a9433e3b8a76",
    ),
    "DA-22-581A3.txt": (
        "05/25/2022",
        "759c926d31550e662cb4f258e3bf781f4282bf34a1f2ed6a6c938e95796ebc14",
    ),
    "DA-22-911A3.txt": (
        "08/31/2022",
        "401c5939999fabb9a0cd304867a25c47a2c11910c5a5eeba219a940fd91b34e5",
    ),
}
SOURCES = {
    "all_items.zip": (
        AUCTION + "all_items.zip/download",
        "1532ef62759ba0c617965456b860bdea0e9334ebe12e4abd573badb1f98fc95f",
    ),
    "assigned_bids.zip": (
        AUCTION + "assigned_bids.zip/download",
        "54f8f3f73043c81893242534b45344776be85d882b9d4b90f7d9bb30c00573ae",
    ),
    **{name: (DOCS + name, digest) for name, (_, digest) in NOTICES.items()},
}
ITEM = re.compile(r"[A-Z]{2}-\d{3}-\d{7}")
OUTCOME = re.compile(r"\s([\d,]+)\s+([\d,]+)\s+([\d,]+)\s+\$\s*([\d,]+\.\d{2})\s*$")


def source(cache, name, fetch):
    url, expected = SOURCES[name]
    path = cache / name
    download = fetch and not path.exists()
    if download:
        content = subprocess.check_output(
            ["curl", "-fsSL", "--retry", "2", "--max-time", "60", url]
        )
    else:
        content = path.read_bytes()
    if hashlib.sha256(content).hexdigest() != expected:
        raise ValueError(f"Source changed: {name}")
    if download:
        cache.mkdir(exist_ok=True, parents=True)
        path.write_bytes(content)
    return content


def rows(content, member):
    with (
        ZipFile(io.BytesIO(content)) as archive,
        archive.open(member) as compressed,
        io.TextIOWrapper(compressed) as stream,
    ):
        yield from csv.DictReader(stream)


@dataclass(frozen=True)
class Bid:
    item: str
    bidder: str
    locations: int
    support: int
    reserve: int


def bids_at_close(cache, fetch):
    item_rows = rows(source(cache, "all_items.zip", fetch), "all_items.csv")
    areas = {}
    for row in item_rows:
        if row["auction_id"] != "904" or row["item"] in areas:
            raise ValueError("Unexpected or duplicated auction area")
        areas[row["item"]] = int(row["locations"]), cents(row["reserve_price"])
    result = {}
    excluded = Counter()
    for row in rows(source(cache, "assigned_bids.zip", fetch), "assigned_bids.csv"):
        if row["auction_id"] != "904":
            raise ValueError("Unexpected auction ID")
        if row["package_flag"] == "Y":
            excluded["joint_package_bids"] += 1
            continue
        item = row["item"]
        if row["package_flag"] or not ITEM.fullmatch(item) or item in result:
            raise ValueError("Unrecognized or duplicated single-area bid")
        locations, reserve = areas[item]
        if locations <= 0 or reserve <= 0:
            excluded["no_locations_or_reserve"] += 1
            continue
        result[item] = Bid(
            item, row["frn"], locations, cents(row["assigned_support_amount"]), reserve
        )
    return result, dict(excluded)


def priorities(bids):
    def order(key):
        return sorted((key(b), b.item) for b in bids.values())

    return {
        "low_support_over_reserve": order(lambda b: Fraction(b.support, b.reserve)),
        "low_support_per_location": order(lambda b: unit_support(b.support, b.locations)),
        "largest_assigned_support": order(lambda b: -b.support),
    }


def notice_labels(content, report_date, bids):
    document = content.decode("ascii")
    if "Bids in Default" not in document or f"Date of Report: {report_date}" not in document:
        raise ValueError("Unexpected FCC notice")
    positives, exclusions = set(), Counter()
    for line in document.splitlines():
        if "$" not in line:
            continue
        numeric = OUTCOME.search(line)
        if numeric is None:
            raise ValueError("Unrecognized currency row in FCC notice")
        group_count, _, locations, amount = (v.replace(",", "") for v in numeric.groups())
        names = ITEM.findall(line[: numeric.start()])
        if len(names) > 1:
            raise ValueError("Multiple geographic names in one notice row")
        if not names or int(group_count) != 1:
            exclusions["non_single_area_name_or_group"] += 1
            continue
        item = names[0]
        bid = bids.get(item)
        if bid is None:
            exclusions["no_standalone_bid_for_this_item"] += 1
        elif (bid.locations, bid.support * 10) != (int(locations), cents(amount)):
            exclusions["scope_or_dollar_amount_changed"] += 1
        elif item in positives:
            raise ValueError("Duplicate matched bid in notice")
        else:
            positives.add(item)
    if not positives:
        raise ValueError("Zero outcome matches")
    return positives, dict(exclusions)


def queue_score(ranking, budget, positives, bids):
    selected = {s for _, s in ranking[:budget]}
    hits = positives & selected
    firms = Counter(bids[item].bidder for item in hits)
    threshold = ranking[budget - 1][0]
    strict = {item for value, item in ranking if value < threshold}
    tied = {item for value, item in ranking if value == threshold}
    expected = len(strict & positives) + (budget - len(strict)) * len(tied & positives) / len(tied)
    return {
        "matches": len(hits),
        "original_planned_locations_in_matches": sum(bids[item].locations for item in hits),
        "original_annual_assigned_support_in_matches_cents": sum(
            bids[item].support for item in hits
        ),
        "share_of_notice_matches": round(len(hits) / len(positives), 6) if positives else None,
        "share_of_queue_named": round(len(hits) / budget, 6),
        "original_winning_bidders_with_hits": len(firms),
        "states_with_hits": len({item[:2] for item in hits}),
        "max_hits_for_one_original_bidder": max(firms.values(), default=0),
        "ties_at_boundary": len(tied),
        "boundary_slots": budget - len(strict),
        "expected_hits_uniform_boundary_ties": round(expected, 3),
    }


def score_group(positives, rankings, budget, bids):
    return {
        "unique_matched_areas": len(positives),
        "expected_matches_uniform_random": round(budget * len(positives) / len(bids), 3),
        "methods": {
            key: queue_score(ranked, budget, positives, bids) for key, ranked in rankings.items()
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["screen", "evaluate"])
    parser.add_argument("cache", type=Path)
    parser.add_argument("--fetch", action="store_true", help="download missing official sources")
    args = parser.parse_args()
    bids, exclusions = bids_at_close(args.cache, args.fetch)
    rankings = priorities(bids)
    budget = len(bids) // 10
    if args.mode == "screen":
        queues = {key: [item for _, item in ranked[:budget]] for key, ranked in rankings.items()}
        print(json.dumps(queues, indent=2))
        return
    report = {
        "input_available_by": "2020-12-07",
        "standalone_winning_bids": len(bids),
        "excluded_original_bids": exclusions,
        "review_budget": budget,
        "notices": {},
    }
    development, holdout = set(), set()
    for name, (report_date, _) in NOTICES.items():
        positives, excluded = notice_labels(source(args.cache, name, args.fetch), report_date, bids)
        target = holdout if name.startswith("DA-22-") else development
        target.update(positives)
        report["notices"][name] = {
            "attachment_date": report_date,
            "excluded_notice_rows": excluded,
            **score_group(positives, rankings, budget, bids),
        }

    new_areas = holdout - development
    queue = {item for _, item in rankings["low_support_per_location"][:budget]}
    counts = Counter(bids[item].bidder for item in queue & new_areas)
    most_frequent = min(counts, key=lambda bidder: (-counts[bidder], bidder))
    report["holdout_union"] = {
        "previously_named_in_2021": len(holdout & development),
        **score_group(new_areas, rankings, budget, bids),
        "sensitivity": {
            "excluded_original_bidder_frn": most_frequent,
            **score_group(
                {item for item in new_areas if bids[item].bidder != most_frequent},
                rankings,
                budget,
                bids,
            ),
        },
    }
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
