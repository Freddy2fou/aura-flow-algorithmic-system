import unittest

import pandas as pd

from engine.price_action_schedule import is_price_action_entry_time


class TestAuraPriceActionSchedule(unittest.TestCase):
    def test_only_selected_cote_ivoire_windows_are_allowed(self):
        # Inputs are raw HistData UTC-5 timestamps. The strategy windows are
        # expressed in Côte d'Ivoire UTC, so each fixture is shifted by +5h.
        allowed = [
            "2024-01-01 17:00",  # Monday 22:00 CI
            "2024-01-01 19:00",  # Tuesday 00:00 CI
            "2024-01-02 00:59",  # Tuesday 05:59 CI
            "2024-01-02 19:00",  # Wednesday 00:00 CI
            "2024-01-03 00:59",  # Wednesday 05:59 CI
            "2024-01-03 17:59",  # Wednesday 22:59 CI
            "2024-01-04 17:00",  # Thursday 22:00 CI
        ]
        rejected = [
            "2024-01-01 16:59",  # Monday 21:59 CI
            "2024-01-02 01:00",  # Tuesday 06:00 CI
            "2024-01-02 17:00",  # Tuesday 22:00 CI
            "2024-01-03 01:00",  # Wednesday 06:00 CI
            "2024-01-03 19:00",  # Thursday 00:00 CI
            "2024-01-05 17:00",  # Friday 22:00 CI
            "2024-01-05 19:00",  # Saturday 00:00 CI
            "2024-01-07 17:00",  # Sunday 22:00 CI
        ]
        for timestamp in allowed:
            with self.subTest(timestamp=timestamp):
                self.assertTrue(is_price_action_entry_time(pd.Timestamp(timestamp)))
        for timestamp in rejected:
            with self.subTest(timestamp=timestamp):
                self.assertFalse(is_price_action_entry_time(pd.Timestamp(timestamp)))

    def test_timezone_aware_values_are_rejected(self):
        with self.assertRaises(ValueError):
            is_price_action_entry_time(pd.Timestamp("2024-01-01 17:00", tz="UTC"))


if __name__ == "__main__":
    unittest.main()
