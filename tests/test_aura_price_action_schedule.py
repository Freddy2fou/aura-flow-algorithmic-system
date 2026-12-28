import unittest

import pandas as pd

from engine.price_action_schedule import is_price_action_entry_time


class TestAuraPriceActionSchedule(unittest.TestCase):
    def test_only_selected_weekdays_and_hours_are_allowed(self):
        allowed = [
            "2024-01-01 22:00",  # Monday
            "2024-01-02 00:00",  # Tuesday
            "2024-01-02 05:59",
            "2024-01-03 00:00",  # Wednesday
            "2024-01-03 22:59",
            "2024-01-04 22:00",  # Thursday
        ]
        rejected = [
            "2024-01-01 21:59",
            "2024-01-02 06:00",
            "2024-01-02 22:00",
            "2024-01-03 06:00",
            "2024-01-04 00:00",
            "2024-01-05 22:00",  # Friday
            "2024-01-06 00:00",  # Saturday
            "2024-01-07 22:00",  # Sunday
        ]
        for timestamp in allowed:
            with self.subTest(timestamp=timestamp):
                self.assertTrue(is_price_action_entry_time(pd.Timestamp(timestamp)))
        for timestamp in rejected:
            with self.subTest(timestamp=timestamp):
                self.assertFalse(is_price_action_entry_time(pd.Timestamp(timestamp)))

    def test_timezone_aware_values_are_rejected(self):
        with self.assertRaises(ValueError):
            is_price_action_entry_time(pd.Timestamp("2024-01-01 22:00", tz="UTC"))


if __name__ == "__main__":
    unittest.main()
