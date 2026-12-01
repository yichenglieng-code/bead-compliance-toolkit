import unittest

from wi_notice_replay import available, load_json, report


class NoticeReplayTests(unittest.TestCase):
    def test_meeting_and_digital_availability_differ(self):
        sources = load_json("sources.json")
        self.assertTrue(available(sources, "county_meeting", "2026-09-17", True))
        self.assertFalse(available(sources, "county_meeting", "2026-09-17", False))
        self.assertFalse(available(sources, "county_archive", "2026-10-11", False))
        self.assertTrue(available(sources, "county_archive", "2026-10-12", False))

    def test_outcomes_cannot_be_replayed_as_notices(self):
        with self.assertRaisesRegex(ValueError, "cannot supply an alert"):
            available(load_json("sources.json"), "616397", "2026-10-28", False)

    def test_controls_and_later_scope_correction(self):
        data = report()
        self.assertEqual(data["country"]["calendar_days_before_rescission"], 118)
        scores = [
            s
            for s in data["hilbert"]["fixed_wireless_scores"]
            if s["cutoff"] == "2026-10-12" and s["outcome_source"] == "617220"
        ]
        self.assertEqual(len(scores), 2)
        state, county = scores
        self.assertEqual((state["flagged_and_named"], state["named_but_unflagged"]), (5, 1))
        self.assertEqual((county["flagged_and_named"], county["flagged_but_not_named"]), (6, 3))
