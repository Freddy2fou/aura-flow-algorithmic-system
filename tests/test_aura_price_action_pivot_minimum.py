import unittest
from unittest.mock import patch

import pandas as pd

from engine.aura_price_action import detect_m3_wedge_breakout


class TestAuraPriceActionWedgePivotMinimum(unittest.TestCase):
    def test_descending_wedge_accepts_three_confirmed_highs_and_lows(self):
        frame = pd.DataFrame({
            "time": pd.date_range("2025-01-01", periods=30, freq="3min"),
            "open": [90.0] * 30,
            "high": [95.0] * 30,
            "low": [80.0] * 30,
            "close": [90.0] * 30,
        })
        frame.loc[[10, 20, 25], "high"] = [110.0, 100.0, 95.0]
        frame.loc[[10, 20, 25], "low"] = [90.0, 85.0, 82.5]
        frame.loc[28, "close"] = 90.0
        frame.loc[29, ["open", "close", "high", "low"]] = [
            91.0, 92.0, 93.0, 90.0
        ]

        swing_data = pd.DataFrame({
            "swing_high": [False] * 30,
            "swing_low": [False] * 30,
        })
        swing_data.loc[[10, 20, 25], "swing_high"] = True
        swing_data.loc[[10, 20, 25], "swing_low"] = True

        with patch(
            "engine.aura_price_action.detect_swings",
            return_value=swing_data,
        ):
            wedge = detect_m3_wedge_breakout(frame, "BULLISH")

        self.assertIsNotNone(wedge)
        self.assertEqual(wedge["wedge_type"], "DESCENDING")
        self.assertEqual(wedge["direction"], "BULLISH")


if __name__ == "__main__":
    unittest.main()
