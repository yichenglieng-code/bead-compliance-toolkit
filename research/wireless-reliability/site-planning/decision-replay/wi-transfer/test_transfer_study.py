import unittest

from transfer import joined_outcomes, ranked_queues


class TransferTest(unittest.TestCase):
    def test_low_cost_order_follows_exact_ratios_and_official_id_ties(self):
        rows = [
            {"id": f"P{i:02}", "award": cost, "locations": n}
            for i, (cost, n) in enumerate([(400, 4), (100, 1)] + [(1000, 1)] * 8)
        ]
        self.assertEqual(
            ranked_queues(rows), {"low_award_per_location": ["P00"], "highest_award": ["P02"]}
        )

    def test_exact_named_award_keys_override_duplicate_printed_id(self):
        recipient = "Hilbert Communications LLC"
        rows = [
            {"id": "P1", "name": "Brown", "award": 12, "recipient": recipient},
            {"id": "P2", "name": "Green", "award": 17, "recipient": recipient},
        ]
        terms = [("Brown", "P1", 12), ("Green", "P1", 17)]
        self.assertEqual(joined_outcomes(rows, terms), {"P1": "P1", "P2": "P1"})
        with self.assertRaisesRegex(ValueError, "one-to-one"):
            joined_outcomes(rows, terms + [terms[0]])
        with self.assertRaisesRegex(ValueError, "one-to-one"):
            joined_outcomes(rows, [("Green", "P1", 18)])


if __name__ == "__main__":
    unittest.main()
