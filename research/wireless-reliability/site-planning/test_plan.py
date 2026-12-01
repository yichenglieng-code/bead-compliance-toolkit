import copy
import itertools
import json
import random
import unittest
from pathlib import Path

from plan import plan


class PlanningTest(unittest.TestCase):
    def setUp(self):
        self.group = json.loads(Path(__file__).with_name("example.json").read_text())

    def test_joint_choice_and_greedy(self):
        result = plan(self.group)
        self.assertEqual(
            result["optimal"],
            {
                "additional_addresses": 10,
                "public_cost_usd": 1620,
                "reserved_load_mbps": {"down": 110, "up": 22},
                "decisions": {"north": "keep", "east": "upgrade-six", "west": "connect-four"},
            },
        )
        self.assertEqual(result["greedy"]["additional_addresses"], 7)
        self.assertEqual(result["screened_out"][0]["option"], "connect-six")

    def test_uplink_and_existing_load(self):
        self.group["backhaul_capacity_mbps"]["up"] = [18, 28]
        self.assertEqual(plan(self.group)["optimal"]["additional_addresses"], 6)
        self.group["backhaul_capacity_mbps"]["up"] = [11, 28]
        self.assertEqual(plan(self.group)["status"], "review_required")

    def test_missing_upgrade_capacity_and_connect_demand(self):
        east, west = self.group["sectors"][1:]
        del east["options"][1]["capacity_mbps"]["down"]
        del west["new_address_load_mbps"]
        self.assertEqual(
            plan(self.group)["optimal"]["decisions"],
            {"north": "connect-seven", "east": "keep", "west": "keep"},
        )

    def test_missing_group_evidence(self):
        del self.group["backhaul_capacity_mbps"]
        self.assertEqual(plan(self.group)["status"], "review_required")

    def test_binding_commitment_survives_optimization(self):
        self.group["sectors"][0]["minimum_new_addresses"] = 7
        result = plan(self.group)
        self.assertEqual(result["optimal"]["decisions"]["north"], "connect-seven")
        self.group["sectors"][1]["minimum_new_addresses"] = 6
        self.assertEqual(plan(self.group)["status"], "review_required")

    def test_quote_revision_changes_fingerprint(self):
        first = plan(self.group)["input_sha256"]
        self.group["sectors"][0]["options"][0]["public_cost_usd"] += 1
        self.assertNotEqual(plan(self.group)["input_sha256"], first)

    def test_budget_and_no_cost_inference(self):
        self.group["budget_usd"] = 700
        self.assertEqual(plan(self.group)["optimal"]["additional_addresses"], 4)
        del self.group["sectors"][2]["options"][0]["public_cost_usd"]
        self.assertEqual(plan(self.group)["optimal"]["additional_addresses"], 0)

    def test_lower_public_spend_breaks_tie(self):
        north_quote = self.group["sectors"][0]["options"][0]
        self.group["sectors"][0]["options"].append(
            dict(north_quote, id="cheaper", public_cost_usd=400)
        )
        self.group["budget_usd"] = 1100
        self.assertEqual(plan(self.group)["optimal"]["public_cost_usd"], 400)

    def test_duplicate_or_oversized_batch_rejected(self):
        self.group["sectors"][0]["options"][0]["addresses"] = 8
        with self.assertRaises(ValueError):
            plan(self.group)


class SameServiceTest(unittest.TestCase):
    def setUp(self):
        self.group = json.loads(Path(__file__).with_name("same_service_example.json").read_text())

    def compare(self):
        return plan(self.group)["same_service"]

    def test_named_delivery_excludes_equal_count_on_cheaper_streets(self):
        comparison = self.compare()
        self.assertEqual(comparison["status"], "compared")
        self.assertEqual(comparison["baseline"]["public_cost_usd"], 196000)
        self.assertEqual(comparison["lowest_screened_quote_plan"]["public_cost_usd"], 144000)
        self.assertEqual(comparison["baseline_minus_lowest_public_quote_usd"], 52000)
        self.assertNotIn("greedy", plan(self.group))

    def test_quote_must_cover_same_scope_and_exact_frozen_service_terms(self):
        east = self.group["sectors"][0]
        east["options"][0]["address_ids"] = ["E3", "E4"]
        comparison = self.compare()
        self.assertEqual(comparison["status"], "baseline_unverified_or_infeasible")
        self.assertIsNone(comparison["baseline_minus_lowest_public_quote_usd"])
        del east["options"][1]["address_ids"]
        self.assertEqual(self.compare()["status"], "no_screened_plan_for_required_addresses")
        east["options"][1]["address_ids"] = ["E1", "E2"]
        self.group["same_service"]["service_promise"]["max_monthly_bill_cents"] -= 1
        self.assertEqual(len(self.compare()["unverified_scope_or_promise"]), 6)
        self.assertIsNone(self.compare()["lowest_screened_quote_plan"])

    def test_service_term_and_full_term_cost_must_match(self):
        quote = self.group["sectors"][0]["options"][0]
        del quote["full_term_public_cost_verified"]
        self.assertEqual(self.compare()["status"], "baseline_unverified_or_infeasible")
        self.assertIsNone(self.compare()["baseline_minus_lowest_public_quote_usd"])
        promise = self.group["same_service"]["service_promise"]
        promise["service_term_months"] += 1
        self.assertIsNone(self.compare()["lowest_screened_quote_plan"])
        promise["service_term_months"] = 0
        with self.assertRaisesRegex(ValueError, "service_term_months"):
            self.compare()

    def test_cancelled_and_undocumented_offers_cannot_establish_a_difference(self):
        quote = self.group["sectors"][0]["options"][0]
        for status in ("conditional", "cancelled", None):
            with self.subTest(status=status):
                quote["offer_status"] = status
                self.assertIsNone(self.compare()["baseline_minus_lowest_public_quote_usd"])
        quote["offer_status"] = "executable"
        quote["offer_evidence_ref"] = " "
        self.assertIsNone(self.compare()["baseline"])

    def test_shared_limits_binding_minimums_and_missing_quote(self):
        self.group["budget_usd"] = 160000
        comparison = self.compare()
        self.assertIsNone(comparison["baseline"])
        self.assertEqual(comparison["lowest_screened_quote_plan"]["public_cost_usd"], 144000)
        self.group["sectors"][0]["options"][1]["public_cost_usd"] = None
        self.assertIsNone(self.compare()["lowest_screened_quote_plan"])
        self.group["budget_usd"] = 230000
        self.group["backhaul_capacity_mbps"]["up"][0] = 37
        self.assertIsNone(self.compare()["lowest_screened_quote_plan"])
        self.group["backhaul_capacity_mbps"]["up"][0] = 38
        self.group["sectors"][1]["minimum_new_addresses"] = 3
        self.assertIsNone(self.compare()["lowest_screened_quote_plan"])

    def test_addresses_and_attestation_validation(self):
        west = self.group["sectors"][1]["options"][0]
        self.group["same_service"]["required_address_ids"].append("missing")
        self.assertIsNone(self.compare()["lowest_screened_quote_plan"])
        self.group["same_service"]["required_address_ids"].append("missing")
        with self.assertRaisesRegex(ValueError, "duplicate"):
            self.compare()
        self.group["same_service"]["required_address_ids"].pop()
        west["address_ids"] = ["E2", "W2"]
        with self.assertRaisesRegex(ValueError, "disjoint"):
            self.compare()

    def test_zero_target_and_stable_tie(self):
        for sector in self.group["sectors"]:
            sector["minimum_new_addresses"] = 0
            sector["options"][0]["public_cost_usd"] = sector["options"][1]["public_cost_usd"]
        self.assertEqual(self.compare()["baseline_minus_lowest_public_quote_usd"], 0)
        for sector in self.group["sectors"]:
            sector["options"].reverse()
        self.assertEqual(
            set(self.compare()["lowest_screened_quote_plan"]["decisions"].values()),
            {"full-replacement"},
        )
        self.group["same_service"]["required_address_ids"] = []
        self.group["same_service"]["baseline_decisions"] = {"east": "keep", "west": "keep"}
        self.assertEqual(self.compare()["lowest_screened_quote_plan"]["public_cost_usd"], 0)

    def test_independent_raw_quote_enumeration(self):
        # Independent oracle builds every raw portfolio before applying the set equality or screens.
        rng = random.Random(796)
        reference = copy.deepcopy(self.group)
        for trial in range(80):
            self.group = copy.deepcopy(reference)
            sectors = self.group["sectors"]
            self.group["budget_usd"] = rng.randrange(100000, 240001)
            self.group["backhaul_capacity_mbps"]["up"][0] = rng.randrange(37, 41)
            for sector in sectors:
                sector["current_capacity_mbps"]["down"][0] = rng.randrange(86, 96)
                sector["minimum_new_addresses"] = rng.randrange(1, 4)
                for quote in sector["options"]:
                    quote["public_cost_usd"] = rng.randrange(30000, 95001)
                    quote["promise_verified"] = rng.random() < 0.8
            target = set(self.group["same_service"]["required_address_ids"])
            valid_costs = []
            for pair in itertools.product(*(sector["options"] for sector in sectors)):
                addrs = set().union(*(q["address_ids"] for q in pair))
                if addrs != target or not all(q["promise_verified"] for q in pair):
                    continue
                charge = sum(q["public_cost_usd"] for q in pair)
                if charge > self.group["budget_usd"]:
                    continue
                if any(
                    q["addresses"] < sec["minimum_new_addresses"]
                    for q, sec in zip(pair, sectors, strict=True)
                ):
                    continue
                feasible = True
                for direction in ("down", "up"):
                    loads = [
                        s["protected_load_mbps"][direction]
                        + len(q["address_ids"]) * s["new_address_load_mbps"][direction]
                        for s, q in zip(sectors, pair, strict=True)
                    ]
                    limits = [
                        q.get("capacity_mbps", s["current_capacity_mbps"])[direction][0]
                        for s, q in zip(sectors, pair, strict=True)
                    ]
                    if (
                        any(a > b for a, b in zip(loads, limits, strict=True))
                        or sum(loads) > self.group["backhaul_capacity_mbps"][direction][0]
                    ):
                        feasible = False
                if feasible:
                    valid_costs.append(charge)
            best = self.compare()["lowest_screened_quote_plan"]
            with self.subTest(trial=trial):
                self.assertEqual(
                    None if best is None else best["public_cost_usd"],
                    min(valid_costs, default=None),
                )


if __name__ == "__main__":
    unittest.main()
