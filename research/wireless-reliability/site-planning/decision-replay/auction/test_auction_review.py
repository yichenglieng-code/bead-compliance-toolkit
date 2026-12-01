import io
import unittest
from datetime import date

from auction_replay import Bid, notice_labels, priorities, queue_score
from review_queue import FIELDS, build_queue


class AuctionReviewTests(unittest.TestCase):
    def test_queue_is_as_of_exact_and_source_linked(self):
        rows = ",".join(FIELDS) + "\n"
        rows += "A,2020-12-07,3,1.00,RDOF annual,doc-a\n"
        rows += "B,2020-12-07,6,2.00,RDOF annual,doc-b\n"
        rows += "C,2020-12-08,1,0.01,RDOF annual,doc-c\n"
        result = build_queue(io.StringIO(rows), date(2020, 12, 7), 1)
        self.assertEqual(result["eligible_bids"], 2)
        self.assertEqual(result["queue"][0]["source_ref"], "doc-a")
        with self.assertRaisesRegex(ValueError, "one dated snapshot"):
            build_queue(io.StringIO(rows + rows.splitlines()[1]), date(2020, 12, 7), 2)
        with self.assertRaisesRegex(ValueError, "within one program"):
            build_queue(
                io.StringIO(rows.replace("2.00,RDOF annual", "2.00,BEAD total")), date.max, 2
            )

    def test_notice_matches_require_original_locations_and_full_term_support(self):
        bids = {"WI-001-0001111": Bid("WI-001-0001111", "x", 2, 125, 1000)}
        header = "Bids in Default\nDate of Report: 07/26/2021\n"
        valid = "Operator WI-001-0001111 Wisconsin 1 7 2 $ 12.50\n"
        changed = "Operator WI-001-0001111 Wisconsin 1 7 3 $ 12.50\n"
        wrong_cost = "Operator WI-001-0001111 Wisconsin 1 7 2 $ 1.25\n"
        package = "Operator P01 Wisconsin 2 8 6 $ 21.00\n"
        data = (header + valid + changed + wrong_cost + package).encode()
        positives, exclusions = notice_labels(data, "07/26/2021", bids)
        self.assertEqual(positives, set(bids))
        self.assertEqual(
            exclusions, {"scope_or_dollar_amount_changed": 2, "non_single_area_name_or_group": 1}
        )

    def test_ties_are_independent_of_labels_and_aggregates_are_nominal(self):
        bids = {k: Bid(k, "f", 2, 500, 1000) for k in ["B", "A"]}
        ranking = priorities(bids)["low_support_per_location"]
        scores = queue_score(ranking, 1, {"B"}, bids)
        self.assertEqual(scores["matches"], 0)
        self.assertEqual(scores["expected_hits_uniform_boundary_ties"], 0.5)
        self.assertEqual(
            queue_score(ranking, 1, {"A"}, bids)[
                "original_annual_assigned_support_in_matches_cents"
            ],
            500,
        )
