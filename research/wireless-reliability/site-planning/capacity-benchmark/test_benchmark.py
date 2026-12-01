import unittest

import numpy as np
from benchmark import design, episodes, paths, score


class AdmissionTests(unittest.TestCase):
    def test_no_archive_paths_in_more_than_one_split(self):
        names = [
            {p for session in sessions for p in paths(session)} for sessions in design().values()
        ]
        self.assertEqual([len(group) for group in names], [504, 504, 144])
        self.assertEqual(len(set.union(*names)), sum(map(len, names)))

    def test_target_boundary_and_conditional_risk_denominator(self):
        result = score([5, 6, 2, 1], [5, 2, 9, 0], 5)
        self.assertEqual(result["false_safe_risk"], 0.5)
        self.assertEqual(result["successful"], 1)
        self.assertEqual(result["coverage"], 0.5)
        self.assertIsNone(score([0], [0], 1)["false_safe_risk"])

    def test_window_pairs_are_complete_adjacent_and_future_free(self):
        users = [{t: (float(t * 10 + i), 0, 0, 0, 0) for t in (1, 2, 4, 5)} for i in range(6)]
        del users[0][5]
        first = list(episodes(users))
        self.assertEqual(len(first), 1)
        x, previous, label = first[0]
        self.assertEqual(previous, sum(10 + i for i in range(6)))
        self.assertEqual(label, sum(20 + i for i in range(6)))
        users[4][2] = (2000, 0, 0, 0, 0)
        updated = list(episodes(users))[0]
        np.testing.assert_array_equal(x, updated[0])
        self.assertNotEqual(label, updated[2])


if __name__ == "__main__":
    unittest.main()
