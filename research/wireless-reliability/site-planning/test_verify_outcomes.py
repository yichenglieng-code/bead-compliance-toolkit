import copy
import json
import unittest
from pathlib import Path

from verify_outcomes import analyze


class OutcomeTests(unittest.TestCase):
    def setUp(self):
        self.data = json.loads(Path(__file__).with_name("outcomes_example.json").read_text())

    def arm(self, name="upgrade_first"):
        return analyze(self.data)["arms"][name]

    def test_complete_fixture(self):
        north, south = self.arm(), self.arm("coverage_first")
        self.assertEqual(north["verified_new_activations"], 2)
        self.assertEqual(north["households_by_status"]["followup_incomplete"], 1)
        self.assertEqual(north["recorded_net_public_usd"], 800_000)
        self.assertEqual(north["confirmed_homes_per_million_public_usd"], 1.25)
        self.assertEqual(south["recorded_net_public_usd"], 900_000)
        self.assertEqual(south["confirmed_homes_per_million_public_usd"], 0)
        for status in ("quality_failed", "quality_unknown", "no_new_activation"):
            self.assertEqual(south["households_by_status"][status], 1)

    def test_exact_replays_idempotent(self):
        before = analyze(self.data)
        for table in ("arms", "activations", "payments", "ledger_months", "service_months"):
            self.data[table] += copy.deepcopy(self.data[table])
        self.assertEqual(analyze(self.data), before)

    def test_conflicting_rows_rejected(self):
        for table, field, replacement in (
            ("payments", "amount_usd", 1),
            ("service_months", "active", False),
            ("activations", "verified", False),
            ("ledger_months", "closed", False),
        ):
            with self.subTest(table=table):
                data = copy.deepcopy(self.data)
                data[table].append(dict(data[table][0], **{field: replacement}))
                with self.assertRaisesRegex(ValueError, "conflicting duplicate"):
                    analyze(data)

    def test_incomplete_ledger_suppresses_rate_for_its_arm(self):
        self.data["ledger_months"][0]["closed"] = False
        north = self.arm()
        self.assertEqual(north["unclosed_ledger_months"], ["2024-12"])
        self.assertIsNone(north["confirmed_homes_per_million_public_usd"])
        self.assertEqual(self.arm("coverage_first")["confirmed_homes_per_million_public_usd"], 0)

    def test_nonpositive_denominator(self):
        self.data["payments"] = [p for p in self.data["payments"] if p["arm"] == "coverage_first"]
        self.assertIsNone(self.arm()["confirmed_homes_per_million_public_usd"])

    def test_refunds_integer_money(self):
        for field, value in (
            ("arm", "coverage_first"),
            ("amount_usd", -650001),
            ("amount_usd", -1.5),
            ("date", "2024-12-01"),
            ("refund_of", "missing"),
        ):
            with self.subTest(field=field, value=value):
                data = copy.deepcopy(self.data)
                data["payments"][2][field] = value
                with self.assertRaises(ValueError):
                    analyze(data)

    def test_status_requires_verified_active_months(self):
        for field, value, status in (
            ("complete", False, "quality_unknown"),
            ("verified", False, "quality_unknown"),
            ("active", None, "quality_unknown"),
            ("active", False, "quality_failed"),
            ("up_mbps", None, "quality_unknown"),
            ("latency_ms", 101, "quality_failed"),
            ("down_mbps", 99, "quality_failed"),
            ("uptime_pct", 98, "quality_failed"),
        ):
            with self.subTest(field=field, value=value):
                data = copy.deepcopy(self.data)
                data["service_months"][0][field] = value
                self.assertEqual(
                    analyze(data)["arms"]["upgrade_first"]["households_by_status"][status], 1
                )

    def test_verified_monthly_bill_includes_equipment_and_fees(self):
        row = self.data["service_months"][0]
        row["billed_total_cents"] = self.data["max_monthly_bill_cents"]
        self.assertEqual(self.arm()["households_by_status"]["quality_confirmed"], 1)
        row["billed_total_cents"] += 1
        row["down_mbps"] = None
        row["complete"] = row["verified"] = False
        self.assertEqual(self.arm()["households_by_status"]["quality_failed"], 1)
        row["bill_verified"] = False
        self.assertEqual(self.arm()["households_by_status"]["quality_unknown"], 1)

    def test_unverified_or_missing_bill_stays_unknown(self):
        for changes in (
            {"bill_verified": False},
            {"billed_total_cents": None},
            {"bill_verified": None},
        ):
            with self.subTest(changes=changes):
                data = copy.deepcopy(self.data)
                row = data["service_months"][0]
                if changes == {"bill_verified": None}:
                    del row["bill_verified"]
                else:
                    row.update(changes)
                counts = analyze(data)["arms"]["upgrade_first"]["households_by_status"]
                self.assertEqual(counts["quality_unknown"], 1)

    def test_quality_violation_wins_over_missing_evidence(self):
        row = self.data["service_months"][0]
        row.update(down_mbps=99, up_mbps=None, complete=False, bill_verified=False)
        self.assertEqual(self.arm()["households_by_status"]["quality_failed"], 1)

    def test_budget_overrun_only_for_closed_ledger(self):
        self.data["budget_usd_per_arm"] = 790_000
        self.assertEqual(self.arm()["over_budget_usd"], 10_000)
        self.data["ledger_months"][0]["closed"] = False
        self.assertIsNone(self.arm()["over_budget_usd"])

    def test_bill_and_cap_are_whole_nonnegative_cents(self):
        for key in ("max_monthly_bill_cents", "billed_total_cents"):
            for amount in (-1, 10.1, True):
                data = copy.deepcopy(self.data)
                row = data if key == "max_monthly_bill_cents" else data["service_months"][0]
                row[key] = amount
                with self.subTest(key=key, amount=amount), self.assertRaises(ValueError):
                    analyze(data)

    def test_repeat_activation_counts_once(self):
        before = self.arm()
        self.data["activations"].append(
            dict(self.data["activations"][0], id="reconnect", date="2025-01-01")
        )
        self.assertEqual(self.arm(), before)

    def test_baseline_and_register_verification(self):
        arm = self.data["arms"][1]
        arm["activation_register_complete"] = False
        arm["households"][0]["baseline_unserved"] = None
        arm["households"][2]["baseline_unserved"] = False
        south = self.arm("coverage_first")
        for status in ("activation_unknown", "baseline_unknown", "previously_served"):
            self.assertEqual(south["households_by_status"][status], 1)
        self.data["activations"][0]["verified"] = False
        self.assertEqual(self.arm()["households_by_status"]["activation_unknown"], 1)

    def test_frozen_membership_and_complete_common_window(self):
        self.data["arms"][1]["households"][0]["id"] = "U1"
        with self.assertRaisesRegex(ValueError, "overlapping household"):
            analyze(self.data)
        self.data["arms"][1]["households"][0]["id"] = "unknown"
        with self.assertRaisesRegex(ValueError, "outside cohort"):
            analyze(self.data)
        self.data["cutoff"] = "2025-12-30"
        with self.assertRaisesRegex(ValueError, "12 full calendar months"):
            analyze(self.data)


if __name__ == "__main__":
    unittest.main()
