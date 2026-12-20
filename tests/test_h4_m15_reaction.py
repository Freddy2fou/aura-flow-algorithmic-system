import unittest
from unittest.mock import patch

import pandas as pd

from engine.h4_m15_reaction import detect_h4_m15_reaction


class TestH4Reaction(unittest.TestCase):
    def setUp(self):
        self.h4 = pd.DataFrame({
            "time": pd.date_range("2025-01-01 00:00", periods=3, freq="4h"),
            "high": [10, 12, 11], "low": [8, 9, 8], "close": [9, 10, 9],
        })

    @patch("engine.h4_m15_reaction.detect_h4_zones")
    def test_h4_high_sweep_confirms_without_m15_sweep(self, zones):
        zones.return_value = [{
            "type": "H4_HIGH_SWEEP", "direction": "BEARISH",
            "bottom": 12, "top": 13, "candle_index": 1,
        }]
        result = detect_h4_m15_reaction(self.h4)
        self.assertEqual(result["status"], "H4_REACTION_CONFIRMED")
        self.assertEqual(result["direction"], "BEARISH")
        self.assertEqual(result["h4_reaction_close_time"],
                         pd.Timestamp("2025-01-01 08:00"))

    @patch("engine.h4_m15_reaction.detect_h4_zones")
    def test_waits_when_no_h4_liquidity_sweep(self, zones):
        zones.return_value = [{"type": "H4_FVG", "candle_index": 1}]
        result = detect_h4_m15_reaction(self.h4)
        self.assertEqual(result["status"], "WAIT_FOR_H4_LIQUIDITY_SWEEP")

    @patch("engine.h4_m15_reaction.detect_h4_zones")
    def test_unclosed_h4_candle_is_not_used(self, zones):
        zones.return_value = [{
            "type": "H4_HIGH_SWEEP", "candle_index": 2,
        }]
        result = detect_h4_m15_reaction(
            self.h4, current_time=pd.Timestamp("2025-01-01 11:59")
        )
        self.assertEqual(result["status"], "WAIT_FOR_H4_LIQUIDITY_SWEEP")


if __name__ == "__main__":
    unittest.main()
