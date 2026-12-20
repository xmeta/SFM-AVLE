import unittest
from fractions import Fraction
from math import comb

from reference.daily_planning import plan, zero_error_upper


class DailyPlanning(unittest.TestCase):
    def test_against_direct_binomial_sums(self):
        design = plan(.80, .90, .05, .80)
        self.assertEqual((design.dyads, design.required_successes), (82, 72))
        for p, measured in ((Fraction(4, 5), design.size), (Fraction(9, 10), design.power)):
            tail = sum(comb(82, k)*p**k*(1-p)**(82-k) for k in range(72, 83))
            self.assertEqual(measured, tail)
        with self.assertRaises(ValueError):
            plan(.80, .90, .05, .80, max_dyads=81)

    def test_exact_size_boundary(self):
        self.assertEqual(plan(.5, 1, .125, 1), (3, 3, Fraction(1, 8), 1))
        self.assertEqual(plan(.5, 1, .12499999999999999, 1).dyads, 4)

    def test_zero_error(self):
        self.assertGreater(zero_error_upper(298, .05), .01)
        self.assertLess(zero_error_upper(299, .05), .01)
        self.assertAlmostEqual((1-zero_error_upper(30, .05))**30, .05)
        self.assertGreater(zero_error_upper(100, 1 - Fraction(1, 10**20)), 0)

    def test_invalid_inputs(self):
        for bad in (0, -1, 1025, True, 2.5):
            with self.assertRaises(ValueError):
                zero_error_upper(bad, .05)
        for alpha in (True, 0, 1, float("nan"), float("inf")):
            with self.assertRaises(ValueError):
                plan(.8, .9, alpha, .8)
            with self.assertRaises(ValueError):
                zero_error_upper(30, alpha)
        with self.assertRaises(ValueError):
            plan(.9, .8, .05, .8)
