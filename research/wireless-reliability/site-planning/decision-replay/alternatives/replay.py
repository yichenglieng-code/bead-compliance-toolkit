"""Replay dated public construction bid and award evidence, using integer cents."""

import argparse
import hashlib
import json
from datetime import date
from pathlib import Path


def replay(record, as_of):
    """Events take effect on the dates the cited documents attest."""
    cutoff = date.fromisoformat(as_of)
    opened = date.fromisoformat(record["bid_opened"])
    bids = {}
    for row in record["bids"]:
        bidder, cents = row["bidder"], row["construction_quote_cents"]
        if bidder in bids or type(cents) is not int or cents <= 0:
            raise ValueError("duplicate bidder or invalid construction quote")
        bids[bidder] = cents
    status = {bidder: "submitted" for bidder in bids if opened <= cutoff}
    for event in sorted(record["events"], key=lambda row: row["date"]):
        announced = date.fromisoformat(event["date"])
        bidder = event["bidder"]
        if announced < opened or bidder not in bids:
            raise ValueError("event outside the procurement or unknown bidder")
        if announced <= cutoff:
            status[bidder] = event["status"]
    prices = sorted(bids[name] for name in status)
    awards = [name for name in status if status[name] == "award_approved"]
    if len(awards) > 1:
        raise ValueError("expected a single approved construction award")
    award = awards[0] if awards else None
    unavailable = [
        {"bidder": name, "approved_minus_unavailable_quote_cents": bids[award] - bids[name]}
        for name, state in status.items()
        if award and state == "could_not_execute" and bids[name] < bids[award]
    ]
    return {
        "project": record["project"],
        "as_of": as_of,
        "bid_status": status,
        "lowest_submitted_quote_cents": min(prices, default=None),
        "second_minus_lowest_submitted_quote_cents": prices[1] - prices[0]
        if len(prices) >= 2
        else None,
        "approved_bidder": award,
        "approved_construction_award_cents": bids.get(award),
        "lower_quotes_documented_as_unavailable": unavailable,
        "household_service_cost_comparison": "insufficient_public_evidence",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("as_of", type=date.fromisoformat)
    parser.add_argument(
        "--source-pdf", type=Path, help="verify the county PDF against the pinned digest"
    )
    args = parser.parse_args()
    record = json.loads(Path(__file__).with_name("othello.json").read_text())
    if args.source_pdf:
        digest = hashlib.sha256(args.source_pdf.read_bytes()).hexdigest()
        if digest != record["source_sha256"]:
            parser.error("county PDF hash differs from the verified four-page record")
    print(json.dumps(replay(record, args.as_of.isoformat()), indent=2))


if __name__ == "__main__":
    main()
