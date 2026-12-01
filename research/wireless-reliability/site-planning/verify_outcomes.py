"""Describe quality-confirmed new service and public spending in two frozen cohorts."""

import argparse
import calendar
import json
from collections import Counter, defaultdict
from datetime import date
from math import isfinite
from pathlib import Path


def require(condition, message):
    if not condition:
        raise ValueError(message)


def day(value):
    parsed = date.fromisoformat(value)
    require(parsed.isoformat() == value, f"expected ISO date: {value}")
    return parsed


def month_keys(first, last):
    current = first.replace(day=1)
    while current <= last:
        yield current.strftime("%Y-%m")
        current = date(current.year + (current.month == 12), current.month % 12 + 1, 1)


def unique(rows, fields):
    result = {}
    for row in rows:
        key = tuple(row[field] for field in fields)
        require(
            all(isinstance(value, str) and value.strip() for value in key), f"invalid key: {key}"
        )
        if key in result:
            require(
                json.dumps(result[key], sort_keys=True) == json.dumps(row, sort_keys=True),
                f"conflicting duplicate: {key}",
            )
        result[key] = row
    return result


def number(value):
    return type(value) in (int, float) and isfinite(value) and value >= 0


LIMITS = ("down_mbps", "up_mbps", "latency_ms", "uptime_pct")


def quality(row, limits, bill_cap):
    """Each bill covers the monthly total, including listed equipment and fees."""
    if row is None:
        return "unknown"
    require(
        all(type(row[key]) is bool for key in ("complete", "verified")),
        "invalid monthly evidence flags",
    )
    require(row["active"] is None or type(row["active"]) is bool, "invalid subscription status")
    bill, bill_verified = row.get("billed_total_cents"), row.get("bill_verified", False)
    require(type(bill_verified) is bool, "invalid bill verification")
    require(bill is None or (type(bill) is int and bill >= 0), "invalid billed total in cents")

    for key in LIMITS:
        require(row.get(key) is None or number(row[key]), f"invalid service measure: {key}")
    require(row.get("uptime_pct") is None or row["uptime_pct"] <= 100, "invalid uptime")
    if bill_verified and bill is not None and bill > bill_cap:
        return "fail"
    if row["verified"]:
        if row["active"] is False:
            return "fail"
        for key in LIMITS:
            value = row.get(key)
            if value is None:
                continue
            outside_limit = value > limits[key] if key == "latency_ms" else value < limits[key]
            if outside_limit:
                return "fail"

    verified_service = row["complete"] and row["verified"] and row["active"] is True
    known_measures = all(row.get(key) is not None for key in LIMITS)
    return (
        "pass"
        if verified_service and known_measures and bill_verified and bill is not None
        else "unknown"
    )


def analyze(data):
    freeze, start, cutoff = (
        day(data[field]) for field in ("roster_frozen_on", "quality_start", "cutoff")
    )
    months = list(month_keys(start, cutoff))
    require(
        freeze < start
        and start.day == 1
        and len(months) == 12
        and cutoff.day == calendar.monthrange(cutoff.year, cutoff.month)[1],
        "expected a pre-window frozen roster and exactly 12 full calendar months",
    )
    bill_cap = data["max_monthly_bill_cents"]
    require(type(bill_cap) is int and bill_cap >= 0, "invalid frozen monthly bill cap in cents")
    ledger_start = day(data["ledger_start"])
    require(ledger_start.day == 1 and ledger_start <= freeze, "ledger must start by roster freeze")
    fiscal_months = set(month_keys(ledger_start, cutoff))
    limits = data["quality_thresholds"]
    require(
        all(number(limits[key]) for key in LIMITS) and limits["uptime_pct"] <= 100,
        "invalid quality thresholds",
    )
    require(
        type(data["budget_usd_per_arm"]) is int and data["budget_usd_per_arm"] > 0,
        "invalid common budget",
    )
    arms = {key[0]: row for key, row in unique(data["arms"], ["id"]).items()}
    require(
        len(arms) == 2 and len({row["geography"] for row in arms.values()}) == 2,
        "expected two distinct arm geographies",
    )

    homes = {}
    for arm, record in arms.items():
        require(
            isinstance(record["geography"], str) and record["geography"].strip(),
            "missing geography",
        )
        require(
            type(record["activation_register_complete"]) is bool,
            "invalid activation register status",
        )
        require(record["households"], "empty frozen roster")
        for (home,), row in unique(record["households"], ["id"]).items():
            require(home not in homes, f"overlapping household: {home}")
            require(
                row["baseline_unserved"] is None or type(row["baseline_unserved"]) is bool,
                "invalid baseline status",
            )
            homes[home] = (arm, row["baseline_unserved"])

    activations = defaultdict(list)
    for row in unique(data["activations"], ["id"]).values():
        home, activated = row["home"], day(row["date"])
        require(
            home in homes and freeze < activated <= cutoff,
            "activation outside cohort or observation",
        )
        require(type(row["verified"]) is bool, "invalid activation verification")
        activations[home].append((activated, row["verified"]))

    readings = {}
    for (home, month), row in unique(data["service_months"], ["home", "month"]).items():
        require(home in homes and month in months, "service reading outside cohort or observation")
        readings[home, month] = quality(row, limits, bill_cap)

    payments = {key[0]: row for key, row in unique(data["payments"], ["id"]).items()}
    net, refunded = Counter(), Counter()
    for payment_id, row in payments.items():
        arm, amount, posted = row["arm"], row["amount_usd"], day(row["date"])
        require(arm in arms and ledger_start <= posted <= cutoff, "payment outside declared ledger")
        require(type(amount) is int and amount != 0, "payments require signed whole dollars")
        if amount < 0:
            original = payments.get(row.get("refund_of"))
            require(
                original is not None
                and original["arm"] == arm
                and original["amount_usd"] > 0
                and day(original["date"]) <= posted,
                f"unmatched refund: {payment_id}",
            )
            refunded[row["refund_of"]] -= amount
            require(refunded[row["refund_of"]] <= original["amount_usd"], "refund exceeds payment")
        else:
            require(row.get("refund_of") is None, "positive payment marked as refund")
        net[arm] += amount
    closures = unique(data["ledger_months"], ["arm", "month"])
    for (arm, month), row in closures.items():
        require(
            arm in arms and month in fiscal_months and type(row["closed"]) is bool,
            "invalid monthly public-ledger closure",
        )

    output = {}
    for arm, record in arms.items():
        counts = Counter()
        statuses = (
            "baseline_unknown",
            "previously_served",
            "activation_unknown",
            "no_new_activation",
            "followup_incomplete",
            "quality_failed",
            "quality_unknown",
            "quality_confirmed",
        )
        for home, (owner, unserved) in homes.items():
            if owner != arm:
                continue
            events = activations[home]
            verified = [t for t, checked in events if checked]
            if unserved is None:
                status = "baseline_unknown"
            elif not unserved:
                status = "previously_served"
            elif not verified:
                uncertain = events or not record["activation_register_complete"]
                status = "activation_unknown" if uncertain else "no_new_activation"
            elif min(verified) > start:
                status = "followup_incomplete"
            else:
                history = [readings.get((home, month), "unknown") for month in months]
                status = (
                    "quality_failed"
                    if "fail" in history
                    else "quality_unknown"
                    if "unknown" in history
                    else "quality_confirmed"
                )
            counts[status] += 1
        missing = sorted(
            month
            for month in fiscal_months
            if not closures.get((arm, month), {}).get("closed", False)
        )
        confirmed = counts["quality_confirmed"]
        output[arm] = {
            "geography": record["geography"],
            "assigned_households": sum(counts.values()),
            "verified_new_activations": sum(counts[k] for k in statuses[-4:]),
            "households_by_status": {key: counts[key] for key in statuses},
            "over_budget_usd": None if missing else max(0, net[arm] - data["budget_usd_per_arm"]),
            "recorded_net_public_usd": net[arm],
            "unclosed_ledger_months": missing,
            "confirmed_homes_per_million_public_usd": (
                round(confirmed * 1_000_000 / net[arm], 4) if not missing and net[arm] > 0 else None
            ),
        }
    return {
        "quality_start": start.isoformat(),
        "cutoff": cutoff.isoformat(),
        "max_monthly_bill_cents": bill_cap,
        "budget_usd_per_arm": data["budget_usd_per_arm"],
        "arms": output,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    args = parser.parse_args()
    try:
        print(json.dumps(analyze(json.loads(args.input.read_text())), indent=2, allow_nan=False))
    except (KeyError, TypeError, ValueError) as exc:
        parser.exit(2, f"invalid evidence: {exc}\n")
