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
                }
            return None

        results = run_backtest(data, signal_function)
        self.assertEqual(results["total_trades"], 1)
        trade = results["trades"][0]
        self.assertAlmostEqual(trade["entry"], 100.0)
        self.assertAlmostEqual(trade["stop_loss_initial"], 99.0)
        self.assertAlmostEqual(trade["structural_target"], 103.0)
        self.assertTrue(results["cash_reconciliation_ok"])


if __name__ == "__main__":
    unittest.main()
