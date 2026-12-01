import unittest

from wi_contracts import join_contracts, letter_rows


class ContractEventTests(unittest.TestCase):
    def setUp(self):
        self.awards = [
            {
                "name": "Bug Tussel A Fixed Wireless",
                "project_id": "W1",
                "bead_award_usd": 50,
                "planned_locations": 3,
            },
            {
                "name": "Bug Tussel B Fixed Wireless",
                "project_id": "W2",
                "bead_award_usd": 60,
                "planned_locations": 4,
            },
        ]
        self.reports = {
            str(i): {
                "name": a["name"],
                "recipient_award_spend_usd": 0,
                "recipient_match_spend_usd": 0,
            }
            for i, a in enumerate(self.awards)
        }
        self.rows = [(a["name"], "W1", a["bead_award_usd"]) for a in self.awards]

    def test_duplicate_printed_id_is_visible_and_no_row_is_lost(self):
        result = join_contracts(self.awards, self.rows, self.reports)
        self.assertEqual(result["id_conflicts"], 1)
        self.assertEqual(result["june_planned_locations"], 7)
        self.assertEqual(result["public_disbursed_by_letter_date_usd"], 0)
        self.assertIsNone(result["savings_attributable_to_platform_usd"])

    def test_award_amount_and_progress_report_required(self):
        with self.assertRaises(ValueError):
            join_contracts(self.awards, [(self.rows[0][0], "W1", 600)], self.reports)
        with self.assertRaises(ValueError):
            join_contracts(self.awards, self.rows, {})

    def test_empty_or_changed_disbursement_statement_does_not_create_zero(self):
        with self.assertRaises(ValueError):
            letter_rows("hereby terminates the BEAD Grant Agreements in Table 1")
