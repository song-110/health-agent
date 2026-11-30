import unittest

from features.gradients import linear_slope


class TestGradients(unittest.TestCase):
    def test_linear_slope(self):
        self.assertAlmostEqual(linear_slope([1.0, 2.0, 3.0, 4.0, 5.0]), 1.0)

    def test_linear_slope_with_missing(self):
        self.assertAlmostEqual(linear_slope([1.0, None, 3.0, 4.0, 5.0]), 1.0)

    def test_insufficient_points(self):
        self.assertIsNone(linear_slope([1.0]))


if __name__ == "__main__":
    unittest.main()
