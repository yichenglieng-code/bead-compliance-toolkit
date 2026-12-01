import json
import unittest
from pathlib import Path

from replay import replay


class PublicBidReplay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.record = json.loads(Path(__file__).with_name("othello.json").read_text())

    def test_bid_open_contains_no_later_outcome(self):
        before = replay(self.record, "2025-11-04")
        self.assertEqual(before["bid_status"], {})
        opened = replay(self.record, "2025-11-05")
        self.assertEqual(len(opened["bid_status"]), 5)
        self.assertEqual(set(opened["bid_status"].values()), {"submitted"})
        self.assertEqual(opened["lowest_submitted_quote_cents"], 474905735)
        self.assertEqual(opened["second_minus_lowest_submitted_quote_cents"], 209471350)
        self.assertIsNone(opened["approved_bidder"])
        self.assertFalse(
            replay(self.record, "2025-12-18")["lower_quotes_documented_as_unavailable"]
        )

    def test_documented_approved_bid_and_unavailable_alternative(self):
        result = replay(self.record, "2025-12-19")
        self.assertEqual(result["approved_construction_award_cents"], 684377085)
        self.assertEqual(result["approved_bidder"], "North Sky Communications")
        self.assertEqual(
            result["lower_quotes_documented_as_unavailable"],
            [{"bidder": "Blue Mountain", "approved_minus_unavailable_quote_cents": 209471350}],
        )
        self.assertEqual(result["bid_status"]["Cannon Construction"], "submitted")
        self.assertEqual(
            result["household_service_cost_comparison"], "insufficient_public_evidence"
        )


if __name__ == "__main__":
    unittest.main()
