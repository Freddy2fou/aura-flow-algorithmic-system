import unittest
from unittest.mock import patch

import pandas as pd

from engine.m15_entry_poi import detect_m15_entry_poi


class TestM15EntryPoi(unittest.TestCase):
    def setUp(self):
        self.data = pd.DataFrame({
            "time": pd.date_range("2025-01-01 10:00", periods=7, freq="15min"),
            "high": [96, 98, 95, 110, 108, 103, 104],
            "low": [94, 90, 93, 105, 97, 96, 98],
            "close": [95, 95, 94, 108, 106, 100, 101],
        })

    @patch("engine.m15_entry_poi.detect_liquidity_sweeps")
    @patch("engine.m15_entry_poi.detect_swings")
    def test_bullish_fvg_discount_poi_requires_later_retest(self, swings, sweeps):
        swings.return_value = pd.DataFrame({
            "swing_high": [False] * 7,
            "swing_low": [False, True, False, False, False, False, False],
        })
        sweeps.return_value = pd.DataFrame({
            "liquidity_sweep": [None] * 7,
            "swept_level": [None] * 7,
        })
        result = detect_m15_entry_poi(
            self.data, "BULLISH",
            after_time=pd.Timestamp("2025-01-01 10:45"),
            swing_lookback=1,
            current_time=pd.Timestamp("2025-01-01 11:45"),
        )
        self.assertEqual(result["status"], "M15_ENTRY_POI_RETESTED")
        self.assertEqual(result["poi_type"], "FVG")
        self.assertEqual(result["pd_side"], "DISCOUNT")
        self.assertLess(result["poi_zone"]["top"], result["equilibrium"])
        self.assertAlmostEqual(result["equilibrium"], 100.0)
        self.assertGreater(result["poi_retest_position"], result["poi_position"])

    @patch("engine.m15_entry_poi.detect_liquidity_sweeps")
    @patch("engine.m15_entry_poi.detect_swings")
    def test_new_unretested_poi_does_not_hide_older_retested_poi(self, swings, sweeps):
        data = pd.DataFrame({
            "time": pd.date_range("2025-01-01 10:00", periods=9, freq="15min"),
            "high": [96, 98, 95, 110, 108, 98, 98, 105, 110],
            "low": [94, 90, 93, 105, 97, 96, 96, 99, 100],
            "close": [95, 95, 94, 108, 106, 97, 97, 103, 105],
        })
        swings.return_value = pd.DataFrame({
            "swing_high": [False] * 9,
            "swing_low": [False, True] + [False] * 7,
        })
        sweeps.return_value = pd.DataFrame({
            "liquidity_sweep": [None] * 9,
            "swept_level": [None] * 9,
        })

        result = detect_m15_entry_poi(
            data, "BULLISH",
            after_time=pd.Timestamp("2025-01-01 10:45"),
            swing_lookback=1,
            current_time=pd.Timestamp("2025-01-01 12:15"),
        )

        self.assertEqual(result["status"], "M15_ENTRY_POI_RETESTED")
        self.assertEqual(result["poi_position"], 4)
        self.assertEqual(result["poi_retest_position"], 5)

    def test_rejects_invalid_direction(self):
        result = detect_m15_entry_poi(self.data, "SIDEWAYS",
                                      after_time=self.data.iloc[2]["time"])
        self.assertEqual(result["status"], "INVALID_DIRECTION")

    def test_waits_for_post_event_candles(self):
        result = detect_m15_entry_poi(
            self.data.iloc[:2], "BULLISH",
            after_time=pd.Timestamp("2025-01-01 10:45"),
            swing_lookback=1,
        )
        self.assertEqual(result["status"], "WAIT_FOR_POST_EVENT_CANDLES")


if __name__ == "__main__":
    unittest.main()
