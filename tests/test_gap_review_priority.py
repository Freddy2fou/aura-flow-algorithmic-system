import unittest

from analyze_historical_gaps import gap_review_priority


class TestGapReviewPriority(unittest.TestCase):

    def test_high_priority_for_full_day_or_longer(self):
        self.assertEqual(gap_review_priority(1440), "HIGH")
        self.assertEqual(gap_review_priority(4382), "HIGH")

    def test_medium_priority_for_one_hour_to_one_day(self):
        self.assertEqual(gap_review_priority(60), "MEDIUM")
        self.assertEqual(gap_review_priority(1439), "MEDIUM")

    def test_low_priority_for_short_gaps(self):
        self.assertEqual(gap_review_priority(59), "LOW")
        self.assertEqual(gap_review_priority(1), "LOW")


if __name__ == "__main__":
    unittest.main()
