"""Plan quoted, indivisible connection batches for one shared backhaul group.

Capacity ranges and demand reservations are operator inputs in integer Mbps.
Use the lower end of every capacity range. No default throughput, costs or
regulatory performance threshold is assumed. Candidate pools must be disjoint
across sectors; options within a sector are mutually exclusive alternatives.
"""

import argparse
import hashlib
import itertools
import json
from dataclasses import dataclass
from datetime import date
from fractions import Fraction
from pathlib import Path

DIRECTIONS = ("down", "up")


def integer(value, label):
    if type(value) is not int or value < 0:
        raise ValueError(f"{label} must be a nonnegative integer")
    return value


def demand(value, label):
    if not isinstance(value, dict) or any(value.get(d) is None for d in DIRECTIONS):
        return None
    return tuple(integer(value[d], label) for d in DIRECTIONS)


def capacity_floor(value):
    if not isinstance(value, dict) or any(value.get(d) is None for d in DIRECTIONS):
        return None
    floor = []
    for d in DIRECTIONS:
        bounds = value[d]
        if not isinstance(bounds, list) or len(bounds) != 2:
            raise ValueError("capacity requires [low, high] for each direction")
        low, high = (integer(x, "capacity") for x in bounds)
        if low > high:
            raise ValueError("capacity lower bound exceeds upper bound")
        floor.append(low)
    return tuple(floor)


def fits(load, limit):
    return all(used <= available for used, available in zip(load, limit, strict=False))


@dataclass(frozen=True)
class Choice:
    sector: str
    option: str
    addresses: int
    cost: int
    load: tuple


def describe(choices):
    return {
        "additional_addresses": sum(c.addresses for c in choices),
        "public_cost_usd": sum(c.cost for c in choices),
        "reserved_load_mbps": {
            d: sum(c.load[i] for c in choices) for i, d in enumerate(DIRECTIONS)
        },
        "decisions": {c.sector: c.option for c in choices},
    }


def fingerprint(value):
    encoded = json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    return hashlib.sha256(encoded).hexdigest()


def named_addresses(values, label):
    if not isinstance(values, list) or any(not isinstance(v, str) or not v.strip() for v in values):
        raise ValueError(f"{label} requires a list of nonempty pseudonymous address IDs")
    if len(values) != len(set(values)):
        raise ValueError(f"{label} contains duplicate addresses")
    return frozenset(values)


def compare_same_service(spec, sectors, eligible_menus, feasible):
    """Find the minimum screened quote for exactly the preregistered addresses and service."""
    target = named_addresses(spec["required_address_ids"], "required_address_ids")
    promise = spec["service_promise"]
    promise_id = promise["id"]
    if not isinstance(promise_id, str) or not promise_id.strip():
        raise ValueError("missing service promise ID")
    for key in (
        "down_mbps",
        "up_mbps",
        "max_latency_ms",
        "max_monthly_bill_cents",
        "min_uptime_basis_points",
    ):
        value = integer(promise[key], key)
        if (key in ("down_mbps", "up_mbps", "max_latency_ms") and value == 0) or (
            key == "min_uptime_basis_points" and value > 10000
        ):
            raise ValueError(f"{key} outside valid range")
    if date.fromisoformat(promise["delivery_by"]).isoformat() != promise["delivery_by"]:
        raise ValueError("delivery_by must be an ISO calendar date")
    if integer(promise["service_term_months"], "service_term_months") == 0:
        raise ValueError("service_term_months must be positive")
    promise_hash = fingerprint(promise)
    baseline_ids = spec["baseline_decisions"]
    if set(baseline_ids) != {s["id"] for s in sectors}:
        raise ValueError("baseline_decisions must identify an option in every sector")

    owners = set()
    named_menus = []
    unavailable = []
    for sector, menu in zip(sectors, eligible_menus, strict=True):
        footprints = {"keep": frozenset()}
        sector_addresses = set()
        for quote in sector.get("options", []):
            quote_id = quote["id"]
            values = quote.get("address_ids")
            addresses = None if values is None else named_addresses(values, quote_id)
            if addresses is not None:
                if len(addresses) != quote["addresses"]:
                    raise ValueError(f"{quote_id}: named addresses disagree with quoted count")
                sector_addresses.update(addresses)
            verified = quote.get("promise_verified", False)
            cost_verified = quote.get("full_term_public_cost_verified", False)
            if type(verified) is not bool or type(cost_verified) is not bool:
                raise ValueError(f"{quote_id}: invalid promise or public cost verification")
            offer_evidence = quote.get("offer_evidence_ref")
            if (
                addresses is None
                or not verified
                or not cost_verified
                or quote.get("offer_status") != "executable"
                or not isinstance(offer_evidence, str)
                or not offer_evidence.strip()
                or quote.get("service_promise_id") != promise_id
                or quote.get("service_promise_sha256") != promise_hash
            ):
                unavailable.append({"sector": sector["id"], "option": quote_id})
            elif addresses <= target:
                footprints[quote_id] = addresses
        if len(sector_addresses) > sector["candidate_count"] or owners & sector_addresses:
            raise ValueError("named candidate pools must be disjoint and fit the sector count")
        owners.update(sector_addresses)
        # Sector candidate pools are disjoint, so exact matching also works at the sector level.
        required = target & sector_addresses
        named_menus.append([c for c in menu if footprints.get(c.option) == required])

    address_hash = fingerprint(sorted(target))
    result = {
        "target_address_count": len(target),
        "address_set_sha256": address_hash,
        "service_promise_id": promise_id,
        "service_promise_sha256": promise_hash,
        "unverified_scope_or_promise": unavailable,
        "baseline": None,
        "lowest_screened_quote_plan": None,
        "baseline_minus_lowest_public_quote_usd": None,
    }
    if target - owners:
        return dict(result, status="no_screened_plan_for_required_addresses")
    best = None
    best_rank = None
    for choices in itertools.product(*named_menus):
        if not feasible(choices):
            continue
        cost = sum(c.cost for c in choices)
        rank = cost, tuple(c.option for c in choices)
        if best_rank is None or rank < best_rank:
            best_rank, best = rank, choices
        if all(c.option == baseline_ids[c.sector] for c in choices):
            result["baseline"] = describe(choices)
    if best is None:
        return dict(result, status="no_screened_plan_for_required_addresses")
    result["lowest_screened_quote_plan"] = describe(best)
    if result["baseline"] is None:
        return dict(result, status="baseline_unverified_or_infeasible")
    result["baseline_minus_lowest_public_quote_usd"] = (
        result["baseline"]["public_cost_usd"] - best_rank[0]
    )
    return dict(result, status="compared")


def plan(group):
    budget = integer(group["budget_usd"], "budget_usd")
    backhaul = capacity_floor(group.get("backhaul_capacity_mbps"))
    result = {"group_id": group["group_id"], "input_sha256": fingerprint(group), "screened_out": []}
    if backhaul is None:
        return dict(result, status="review_required", reason="Missing backhaul capacity")
    sectors = group["sectors"]
    if not sectors or len({s["id"] for s in sectors}) != len(sectors):
        raise ValueError("provide nonempty sectors with unique IDs")
    menus = []
    minimums = []
    for sector in sectors:
        name = sector["id"]
        pool = integer(sector["candidate_count"], "candidate_count")
        minimum = integer(sector.get("minimum_new_addresses", 0), "minimum_new_addresses")
        if minimum > pool:
            raise ValueError(f"{name}: obligation exceeds sector candidate count")
        minimums.append(minimum)
        reserved = demand(sector.get("protected_load_mbps"), "protected_load_mbps")
        per_address = demand(sector.get("new_address_load_mbps"), "new_address_load_mbps")
        if reserved is None:
            return dict(result, status="review_required", reason=f"{name}: missing existing load")
        current = capacity_floor(sector.get("current_capacity_mbps"))
        quotes = sector.get("options", [])
        ids = [q["id"] for q in quotes]
        if "keep" in ids or len(set(ids)) != len(ids):
            raise ValueError(f"{name}: option IDs must be unique and cannot be 'keep'")
        options = [{"id": "keep", "kind": "keep", "addresses": 0, "public_cost_usd": 0}, *quotes]
        menu = []
        for quote in options:
            kind = quote["kind"]
            if kind not in ("keep", "connect", "upgrade") or (
                kind == "keep" and quote["id"] != "keep"
            ):
                raise ValueError(f"{name}: invalid option kind")
            count = integer(quote["addresses"], "addresses")
            if count > pool:
                raise ValueError(f"{name}: quoted connections exceed sector candidate count")
            floor = capacity_floor(quote.get("capacity_mbps")) if kind == "upgrade" else current
            cost = quote.get("public_cost_usd")
            reason = None
            if floor is None or cost is None:
                reason = "missing capacity interval or public quote"
            elif count and (per_address is None or min(per_address) <= 0):
                reason = "missing positive demand per new address"
            else:
                cost = integer(cost, "public_cost_usd")
                load = tuple(
                    x + count * y for x, y in zip(reserved, per_address or (0, 0), strict=False)
                )
                if fits(load, floor):
                    menu.append(Choice(name, quote["id"], count, cost, load))
                else:
                    reason = "sector capacity lower bound is insufficient"
            if reason:
                result["screened_out"].append(
                    {"sector": name, "option": quote["id"], "reason": reason}
                )
        menus.append(menu)

    def feasible(choices):
        load = tuple(sum(c.load[i] for c in choices) for i in range(2))
        return sum(c.cost for c in choices) <= budget and fits(load, backhaul)

    def rank(choices):
        return (
            -sum(c.addresses for c in choices),
            sum(c.cost for c in choices),
            tuple((c.option != "keep", c.option) for c in choices),
        )

    # Exhaustive reference for small groups. No quantization of quoted costs.
    eligible_menus = [
        [choice for choice in menu if choice.addresses >= minimum]
        for menu, minimum in zip(menus, minimums, strict=True)
    ]
    if "same_service" in group:
        comparison = compare_same_service(group["same_service"], sectors, eligible_menus, feasible)
        status = (
            "planned" if comparison["lowest_screened_quote_plan"] is not None else "review_required"
        )
        return dict(result, status=status, same_service=comparison)
    best = min(
        (p for p in itertools.product(*eligible_menus) if feasible(p)), key=rank, default=None
    )
    if best is None:
        return dict(
            result,
            status="review_required",
            reason="Budget and capacity cannot serve existing load and required new connections",
        )
    result.update(status="planned", optimal=describe(best))
    # Baseline needs a verified existing-only starting point in every sector.
    initial = [next((c for c in menu if c.option == "keep"), None) for menu in menus]
    if any(c is None for c in initial) or not feasible(initial):
        result["greedy"] = None
        return result
    order = sorted(
        (
            (Fraction(c.cost, c.addresses), i, c.option, c)
            for i, menu in enumerate(menus)
            for c in menu
            if c.addresses
        ),
        key=lambda item: item[:3],
    )
    for _, i, _, choice in order:
        if initial[i].option != "keep":
            continue
        proposal = initial.copy()
        proposal[i] = choice
        if feasible(proposal):
            initial = proposal
    meets_minimums = all(c.addresses >= m for c, m in zip(initial, minimums, strict=True))
    result["greedy"] = describe(initial) if meets_minimums else None
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    args = parser.parse_args()
    print(json.dumps(plan(json.loads(args.input.read_text())), indent=2))
