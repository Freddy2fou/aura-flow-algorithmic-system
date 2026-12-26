import unittest
import pandas as pd

from engine.research.h4_zone_lifecycle import evaluate_h4_zone_lifecycle


class TestExperimentalH4ZoneLifecycle(unittest.TestCase):
    def setUp(self):
        self.bull_fvg = {
            "type": "H4_FVG", "direction": "BULLISH",
            "bottom": 100.0, "top": 105.0, "candle_index": 0,
        }

    def test_untouched_fvg_stays_active(self):
        data = pd.DataFrame({
            "high": [110, 112, 113], "low": [106, 107, 108],
            "close": [108, 109, 110],
        })
        result = evaluate_h4_zone_lifecycle(self.bull_fvg, data)
        self.assertEqual(result["status"], "ACTIVE")

    def test_partial_wick_touch_does_not_fully_mitigate(self):
        data = pd.DataFrame({
            "high": [110, 106, 107], "low": [106, 103, 102],
            "close": [108, 105.5, 104],
        })
        result = evaluate_h4_zone_lifecycle(self.bull_fvg, data)
        self.assertEqual(result["status"], "PARTIALLY_MITIGATED")
        self.assertEqual(result["first_touch_index"], 1)

    def test_far_edge_wick_fully_mitigates(self):
        data = pd.DataFrame({
            "high": [110, 106], "low": [106, 99],
            "close": [108, 101],
        })
        result = evaluate_h4_zone_lifecycle(self.bull_fvg, data)
        self.assertEqual(result["status"], "MITIGATED")
        self.assertEqual(result["mitigation_index"], 1)

    def test_close_beyond_far_edge_invalidates(self):
        data = pd.DataFrame({
            "high": [110, 106], "low": [106, 99],
            "close": [108, 99.5],
        })
        result = evaluate_h4_zone_lifecycle(self.bull_fvg, data)
        self.assertEqual(result["status"], "INVALIDATED")
        self.assertEqual(result["invalidation_index"], 1)

    def test_unclosed_future_rows_can_be_excluded_by_as_of_index(self):
        data = pd.DataFrame({
            "high": [110, 106], "low": [106, 99],
            "close": [108, 99.5],
        })
        result = evaluate_h4_zone_lifecycle(
            self.bull_fvg, data, as_of_index=0
        )
        self.assertEqual(result["status"], "ACTIVE")

    def test_sweep_is_invalidated_only_by_close_beyond_wick_extreme(self):
        zone = {
            "type": "H4_HIGH_SWEEP", "direction": "BEARISH",
            "bottom": 110.0, "top": 115.0, "candle_index": 0,
        }
        data = pd.DataFrame({
            "high": [115, 116, 117], "low": [109, 111, 112],
            "close": [111, 114, 116],
        })
        result = evaluate_h4_zone_lifecycle(zone, data)
        self.assertEqual(result["status"], "INVALIDATED")
        self.assertEqual(result["first_touch_index"], 1)
        self.assertEqual(result["invalidation_index"], 2)

    def test_zone_creation_candle_is_not_used_as_its_own_retest(self):
        data = pd.DataFrame({
            "high": [115], "low": [109], "close": [111],
        })
        zone = {
            "type": "H4_HIGH_SWEEP", "direction": "BEARISH",
            "bottom": 110.0, "top": 115.0, "candle_index": 0,
        }
        result = evaluate_h4_zone_lifecycle(zone, data)
        self.assertEqual(result["status"], "ACTIVE")
        self.assertIsNone(result["first_touch_index"])


if __name__ == "__main__":
    unittest.main()
