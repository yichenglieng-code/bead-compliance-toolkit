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


def plan(group):
    budget = integer(group["budget_usd"], "budget_usd")
    backhaul = capacity_floor(group.get("backhaul_capacity_mbps"))
    fingerprint = hashlib.sha256(
        json.dumps(group, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    ).hexdigest()
    result = {"group_id": group["group_id"], "input_sha256": fingerprint, "screened_out": []}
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
