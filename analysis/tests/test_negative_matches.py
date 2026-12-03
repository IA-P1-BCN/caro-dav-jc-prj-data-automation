"""Synthetic opposite-amount candidates are not evidence of reversals.

David Lafuente (@davidlafuentem), assisted by OpenCode. No original data needed.
"""

import sys
import unittest
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from negative_matches import opposite_pairs


def rows(ids, differences, people, baskets, costs):
    return pd.DataFrame({"order_id": ids, "difference_cents": differences,
                         "person": people, "basket": baskets, "cost_cents": costs})


class OppositeMatchChecks(unittest.TestCase):
    def setUp(self):
        self.negative = rows(["N1", "N2"], [-1, -100], ["A", "B"], ["X", "Y"], [1000, 2000])
        self.positive = rows(["P1", "P2", "P3"], [1, 1, 99], ["A", "C", "B"],
                             ["Z", "X", "Y"], [1500, 1000, 2000])

    def test_exact_cents_and_candidate_multiplicity(self):
        result = opposite_pairs(self.negative, self.positive)
        self.assertEqual(len(result), 2)
        self.assertEqual(set(result.order_id_negative), {"N1"})
        self.assertEqual(set(result.order_id_positive), {"P1", "P2"})
        self.assertTrue((result.difference_cents_negative + result.difference_cents_positive).eq(0).all())

    def test_same_person_or_basket_alone_not_a_linked_reversal(self):
        result = opposite_pairs(self.negative, self.positive)
        self.assertEqual(int(result.same_person.sum()), 1)
        self.assertEqual(int(result.same_basket.sum()), 1)
        self.assertEqual(int((result.same_person & result.same_basket).sum()), 0)
        self.assertEqual(int(result.same_cost.sum()), 1)

    def test_missing_identity_is_not_same_person(self):
        negative = rows(["N"], [-1], [""], [pd.NA], [1000])
        positive = rows(["P"], [1], [""], [pd.NA], [1000])
        result = opposite_pairs(negative, positive)
        self.assertFalse(result.same_person.iloc[0])
        self.assertFalse(result.same_basket.iloc[0])

    def test_duplicate_keys_and_invalid_signs_block(self):
        with self.assertRaises(ValueError):
            opposite_pairs(pd.concat([self.negative, self.negative.iloc[:1]]), self.positive)
        with self.assertRaises(ValueError):
            opposite_pairs(self.positive, self.negative)


if __name__ == "__main__":
    unittest.main()
