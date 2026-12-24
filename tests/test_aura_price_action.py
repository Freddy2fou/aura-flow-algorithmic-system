# Regression coverage for setup-path diagnostics in the PA ledger.
import unittest
import pandas as pd

from engine.aura_price_action import (
    _last_bos_setup,
    detect_m3_wedge_breakout,
    generate_aura_price_action_signal,
)
from engine.backtest_runner import run_backtest


class TestAuraPriceAction(unittest.TestCase):
    def test_requires_sufficient_structure_history(self):
        frame = pd.DataFrame({
            "time": pd.date_range("2025-01-01", periods=8, freq="4h"),
            "open": [1.0] * 8, "high": [2.0] * 8,
            "low": [0.5] * 8, "close": [1.0] * 8,
        })
        self.assertIsNone(_last_bos_setup(frame, "BULLISH"))

    def test_m3_wedge_requires_minimum_history(self):
        frame = pd.DataFrame({
            "time": pd.date_range("2025-01-01", periods=20, freq="3min"),
            "open": [1.0] * 20, "high": [2.0] * 20,
            "low": [0.5] * 20, "close": [1.0] * 20,
        })
        self.assertIsNone(detect_m3_wedge_breakout(frame, "BULLISH"))

    def test_signal_waits_for_all_timeframes(self):
        self.assertIsNone(generate_aura_price_action_signal({
            "H4": pd.DataFrame(), "M15": pd.DataFrame(), "M3": pd.DataFrame()
        }, pd.Timestamp("2025-01-01")))

    def test_wedge_direction_matches_trade_direction(self):
        from engine.aura_price_action import _wedge_matches_direction
        self.assertTrue(_wedge_matches_direction("BULLISH", "DESCENDING"))
        self.assertTrue(_wedge_matches_direction("BEARISH", "ASCENDING"))
        self.assertFalse(_wedge_matches_direction("BULLISH", "ASCENDING"))
        self.assertFalse(_wedge_matches_direction("BEARISH", "DESCENDING"))

    def test_wedge_returns_geometry_without_changing_eligibility(self):
        count = 60
        upper = [113.0 - 0.3 * i for i in range(count)]
        lower = [100.0 - 0.1 * i for i in range(count)]
        middle = [(upper[i] + lower[i]) / 2 for i in range(count)]
        frame = pd.DataFrame({
            "time": pd.date_range("2025-01-01", periods=count, freq="3min"),
            "open": [x - 0.05 for x in middle],
            "high": [x - 0.2 for x in upper],
            "low": [x + 0.2 for x in lower],
            "close": middle,
        })
        for pos in (5, 15, 25, 35):
            frame.loc[pos, "high"] = upper[pos] + 0.5
        for pos in (8, 18, 28, 38):
            frame.loc[pos, "low"] = lower[pos] - 0.5
        frame.loc[58, "close"] = 94.8
        frame.loc[59, "open"] = 95.0
        frame.loc[59, "close"] = 96.0
        frame.loc[59, "high"] = 96.2
        frame.loc[59, "low"] = lower[59] + 0.2

        wedge = detect_m3_wedge_breakout(frame, "BULLISH")

        self.assertIsNotNone(wedge)
        self.assertAlmostEqual(wedge["upper_slope"], -0.3, places=6)
        self.assertAlmostEqual(wedge["lower_slope"], -0.1, places=6)
        self.assertGreater(wedge["apex_distance_bars"], 0)
        self.assertEqual(wedge["pivot_high_count"], 4)
        self.assertEqual(wedge["pivot_low_count"], 4)
        self.assertGreater(wedge["breakout_width_fraction"], 0)

    def test_runner_uses_exact_fixed_three_r_target_from_next_open(self):
        data = pd.DataFrame([
            {"open": 100.0, "high": 100.2, "low": 99.8, "close": 100.0},
            {"open": 100.0, "high": 103.1, "low": 99.9, "close": 103.0},
        ])

        def signal_function(index, history):
            if index == 0:
                return {
                    "signal": "BUY",
                    "stop_loss": 99.0,
                    # Deliberately conflicting value: target_r must take priority.
                    "structural_target": 150.0,
                    "target_r": 3.0,
                    "diagnostics": {
                        "h4_bias": "BULLISH",
                        "m15_direction": "BULLISH",
                        "path": "H4_ZONE_M15_CONFIRMATION",
                        "m3_wedge_type": "DESCENDING",
                        "h4_retest_source": "BROKEN_LEVEL",
                        "h4_retest_level": 100.5,
                        "m15_retest_level": 100.8,
                        "final_target_r": 3.0,
                        "m3_upper_slope": -0.12,
                        "m3_lower_slope": -0.04,
                        "m3_wedge_width_now": 1.25,
                        "m3_wedge_width_start": 3.0,
                        "m3_wedge_width_ratio": 0.4167,
                        "m3_wedge_age_bars": 42,
                        "m3_apex_distance_bars": 18.5,
                        "m3_breakout_distance": 0.08,
                        "m3_breakout_width_fraction": 0.064,
                        "m3_pivot_high_count": 4,
                        "m3_pivot_low_count": 4,
                        "m3_stop_distance_price": 1.0,
                    },
                }
            return None

        results = run_backtest(data, signal_function)
        self.assertEqual(results["total_trades"], 1)
        trade = results["trades"][0]
        self.assertAlmostEqual(trade["entry"], 100.0)
        self.assertAlmostEqual(trade["stop_loss_initial"], 99.0)
        self.assertAlmostEqual(trade["structural_target"], 103.0)
        self.assertEqual(trade["scenario"], "H4_ZONE_M15_CONFIRMATION")
        self.assertEqual(trade["setup_path"], "H4_ZONE_M15_CONFIRMATION")
        self.assertEqual(trade["m3_wedge_type"], "DESCENDING")
        self.assertEqual(trade["h4_retest_source"], "BROKEN_LEVEL")
        self.assertAlmostEqual(trade["h4_retest_level"], 100.5)
        self.assertAlmostEqual(trade["m15_retest_level"], 100.8)
        self.assertAlmostEqual(trade["final_target_r"], 3.0)
        self.assertAlmostEqual(trade["m3_upper_slope"], -0.12)
        self.assertAlmostEqual(trade["m3_lower_slope"], -0.04)
        self.assertAlmostEqual(trade["m3_wedge_width_ratio"], 0.4167)
        self.assertEqual(trade["m3_wedge_age_bars"], 42)
        self.assertEqual(trade["m3_pivot_high_count"], 4)
        self.assertAlmostEqual(trade["m3_stop_distance_price"], 1.0)
        self.assertTrue(results["cash_reconciliation_ok"])


    def test_runner_persists_entry_timing_in_ledger(self):
        data = pd.DataFrame([
            {"open": 100.0, "high": 100.1, "low": 99.9, "close": 100.0},
            {"open": 100.0, "high": 100.1, "low": 99.9, "close": 100.0},
        ])

        def signal_function(index, history):
            if index == 0:
                return {
                    "signal": "BUY", "entry_price": 100.0,
                    "entry_time": "2025-01-01T00:01:00",
                    "entry_timing": "NEXT_M3_CLOSE",
                    "stop_loss": 99.0, "target_r": 3.0,
                    "structural_target": 103.0,
                }
            return None

        results = run_backtest(data, signal_function)
        self.assertEqual(results["trades"][0]["entry_timing"], "NEXT_M3_CLOSE")

    def test_runner_uses_confirmed_m3_close_as_entry(self):
        data = pd.DataFrame([
            {"open": 100.0, "high": 100.1, "low": 99.9, "close": 100.0},
            {"open": 101.0, "high": 101.2, "low": 100.8, "close": 101.0},
            {"open": 101.0, "high": 104.2, "low": 100.9, "close": 104.0},
        ])

        def signal_function(index, history):
            if index == 0:
                return {
                    "signal": "BUY",
                    "entry_price": 100.5,
                    "entry_time": "2025-01-01T00:06:00",
                    "stop_loss": 99.5,
                    "target_r": 3.0,
                    "structural_target": 103.5,
                }
            return None

        results = run_backtest(data, signal_function)
        trade = results["trades"][0]
        self.assertAlmostEqual(trade["entry"], 100.5)
        self.assertEqual(trade["entry_time"], "2025-01-01T00:06:00")
        self.assertAlmostEqual(trade["structural_target"], 103.5)

if __name__ == "__main__":
    unittest.main()
