
# AURA FLOW — Backtest Runner Tests V3

import unittest
import pandas as pd

from engine.backtest_runner import run_backtest


class TestBacktestRunner(unittest.TestCase):

    def test_runner_enters_at_next_candle_open(self):
        data = pd.DataFrame([
            {"open": 99.5, "high": 100, "low": 99.2, "close": 99.8},
            {"open": 100, "high": 104, "low": 101.5, "close": 103.5}
        ])

        def signal_function(index, history):
            if index == 0:
                return {
                    "signal": "BUY",
                    "entry": 99.8,
                    "stop_loss": 99,
                    "structural_target": 104
                }
            return None

        results = run_backtest(data, signal_function)

        self.assertEqual(results["total_trades"], 1)
        self.assertEqual(results["wins"], 1)
        self.assertEqual(results["losses"], 0)
        self.assertEqual(results["total_r"], 3.0)

    def test_runner_ignores_no_signal(self):
        data = pd.DataFrame([
            {"open": 100, "high": 100, "low": 99, "close": 99.5},
            {"open": 99.5, "high": 101, "low": 99.2, "close": 100}
        ])

        def signal_function(index, history):
            return None

        results = run_backtest(data, signal_function)

        self.assertEqual(results["total_trades"], 0)
        self.assertEqual(results["wins"], 0)

    def test_signal_on_last_candle_is_not_executed(self):
        data = pd.DataFrame([
            {"open": 100, "high": 101, "low": 99, "close": 100.5}
        ])

        def signal_function(index, history):
            return {
                "signal": "BUY",
                "stop_loss": 99,
                "structural_target": 104
            }

        results = run_backtest(data, signal_function)

        self.assertEqual(results["total_trades"], 0)

    def test_invalid_signal_is_rejected(self):
        data = pd.DataFrame([
            {"open": 100, "high": 100.5, "low": 99.5, "close": 100},
            {"open": 100, "high": 101, "low": 99.5, "close": 100.5}
        ])

        def signal_function(index, history):
            if index == 0:
                return {
                    "signal": "BUY",
                    "stop_loss": 100,
                    "structural_target": 104
                }
            return None

        results = run_backtest(data, signal_function)

        self.assertEqual(results["total_trades"], 0)

    def test_runner_does_not_open_second_trade_while_first_is_open(self):
        data = pd.DataFrame([
            {"open": 100, "high": 100.5, "low": 99.5, "close": 100},
            {"open": 100, "high": 100.8, "low": 99.5, "close": 100.5}
        ])

        calls = []

        def signal_function(index, history):
            calls.append(index)

            if index == 0:
                return {
                    "signal": "BUY",
                    "stop_loss": 99,
                    "structural_target": 104
                }

            if index == 1:
                return {
                    "signal": "SELL",
                    "stop_loss": 101,
                    "structural_target": 96
                }

            return None

        results = run_backtest(data, signal_function)

        self.assertEqual(results["total_trades"], 1)
        self.assertEqual(results["open_trades"], 1)
        self.assertEqual(calls, [0])


if __name__ == "__main__":
    unittest.main()
