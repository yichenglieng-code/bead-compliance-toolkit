"""Reconcile an actual Wisconsin RDOF carrier payment series to reported deployment."""

import argparse
import csv
import json
import subprocess
from collections import defaultdict
from decimal import Decimal
from pathlib import Path
from urllib.parse import urlencode

HERE = Path(__file__).resolve().parent
SAC = "339067"
YEARS = (2022, 2023, 2024, 2025)
QUERIES = {
    "monthly.csv": (
        "w6qn-gx72",
        "state,fund_type,study_area_code,year,month,amount_disbursed",
        "fund_type='RDOF' AND year >= '2022' AND year <= '2026'",
        "year,month",
    ),
    "filings.csv": (
        "hghw-69cg",
        "state,fund,study_area_code,carrier,filing_year,locations_deployed_in_filing,"
        "locations_deployed_cumulative,support_disbursed_in_filing,support_disbursed_cumulative",
        "fund='RDOF' AND filing_year between '2022' and '2025'",
        "filing_year",
    ),
    "deployment.csv": (
        "99nv-p7fk",
        "state,fund,study_area_code,filing_year,obligated_speed_tier,"
        "locations_deployed_filing_year,locations_deployed_cumulative",
        "fund='RDOF' AND filing_year between '2022' and '2025'",
        "filing_year,obligated_speed_tier",
    ),
}


def fetch(directory):
    responses = {}
    for filename, (dataset, fields, condition, order) in QUERIES.items():
        where = f"state='WI' AND study_area_code='{SAC}' AND {condition}"
        if filename == "monthly.csv":
            where += " AND (year < '2026' OR month <= '10')"
        query = urlencode({"$select": fields, "$where": where, "$order": order, "$limit": 1000})
        url = f"https://opendata.usac.org/resource/{dataset}.csv?{query}"
        responses[filename] = subprocess.check_output(
            ["curl", "-fsSL", "--max-time", "45", "--retry", "2", url]
        )
    directory.mkdir(parents=True, exist_ok=True)
    for filename, response in responses.items():
        (directory / filename).write_bytes(response)


def records(directory, filename):
    with (directory / filename).open(encoding="utf-8", newline="") as source:
        rows = csv.DictReader(source)
        if rows.fieldnames != QUERIES[filename][1].split(","):
            raise ValueError(f"Unexpected schema in {filename}")
        for row in rows:
            if (row["state"], row.get("fund", row.get("fund_type")), row["study_area_code"]) != (
                "WI",
                "RDOF",
                SAC,
            ):
                raise ValueError(f"Unexpected carrier area or fund in {filename}")
            yield row


def by_year(rows):
    result = {}
    for row in rows:
        year = int(row["filing_year"])
        if year in result:
            raise ValueError(f"Ambiguous filing or multiple speed tiers in {year}")
        result[year] = row
    if set(result) != set(YEARS):
        raise ValueError("Missing or unexpected filing year")
    return result


def verify(directory):
    paid_by_year = defaultdict(Decimal)
    months = set()
    for row in records(directory, "monthly.csv"):
        period = (int(row["year"]), int(row["month"]))
        if period in months:
            raise ValueError(f"Duplicate payment month {period}")
        months.add(period)
        paid_by_year[period[0]] += Decimal(row["amount_disbursed"])
    expected = {
        (year, month)
        for year in range(2022, 2027)
        for month in range(1, 13)
        if (2022, 9) <= (year, month) <= (2026, 10)
    }
    if months != expected:
        raise ValueError("Payment months differ from September 2022 through October 2026")

    filings = by_year(records(directory, "filings.csv"))
    deployment = by_year(records(directory, "deployment.csv"))
    cumulative_paid, cumulative_places = Decimal(0), 0
    for year in YEARS:
        filing, tier = filings[year], deployment[year]
        new_places = int(filing["locations_deployed_in_filing"])
        cumulative_places += new_places
        cumulative_paid += paid_by_year[year]
        if (
            new_places != int(tier["locations_deployed_filing_year"])
            or cumulative_places != int(tier["locations_deployed_cumulative"])
            or cumulative_places != int(filing["locations_deployed_cumulative"])
            or tier["obligated_speed_tier"] != "Total 100 Mbps/20 Mbps"
        ):
            raise ValueError(f"Deployment counts or speed category disagree for {year}")
        if paid_by_year[year] != Decimal(
            filing["support_disbursed_in_filing"]
        ) or cumulative_paid != Decimal(filing["support_disbursed_cumulative"]):
            raise ValueError(f"Monthly payments and filing-year disbursements disagree for {year}")

    return {
        "program": "Rural Digital Opportunity Fund",
        "state": "WI",
        "study_area_code": SAC,
        "carrier": filings[2025]["carrier"],
        "filing_year": 2025,
        "payment_months_through_2025": sum(y <= 2025 for y, _ in months),
        "cumulative_net_payments_usd": str(cumulative_paid),
        "cumulative_carrier_reported_deployed_locations": cumulative_places,
        "obligated_speed_tier": deployment[2025]["obligated_speed_tier"],
        "net_paid_usd_per_reported_location": (
            str((cumulative_paid / cumulative_places).quantize(Decimal("0.01")))
            if cumulative_places
            else None
        ),
        "jan_oct_2026_net_payments_usd_without_paired_deployment": str(paid_by_year[2026]),
        "paying_subscribers": None,
        "measured_performance": None,
        "actual_provider_cost_usd": None,
        "technology_at_reported_locations": None,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, nargs="?", help="directory containing CSVs")
    parser.add_argument("--fetch", action="store_true", help="download the limited USAC extracts")
    args = parser.parse_args()
    if args.fetch:
        if args.directory is None:
            parser.error("--fetch requires an output directory")
        fetch(args.directory)
    print(json.dumps(verify(args.directory or HERE / "input"), indent=2))
