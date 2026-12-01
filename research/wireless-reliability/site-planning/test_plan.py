import json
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


if __name__ == "__main__":
    unittest.main()
