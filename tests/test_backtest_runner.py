
# AURA FLOW — Backtest Runner Tests

import unittest
import pandas as pd

from engine.backtest_runner import run_backtest


class TestBacktestRunner(unittest.TestCase):

    def test_runner_accepts_signal_key(self):

        data = pd.DataFrame([
            {"high": 100, "low": 99.5},
            {"high": 104, "low": 101}
        ])

        def signal_function(index, history):
            if index == 0:
                return {
                    "signal": "BUY",
                    "entry": 100,
                    "stop_loss": 99,
                    "structural_target": 104
                }
            return None

        results = run_backtest(data, signal_function)

        self.assertEqual(results["total_trades"], 1)
        self.assertEqual(results["wins"], 1)
        self.assertEqual(results["total_r"], 3.0)

    def test_runner_ignores_no_signal(self):

        data = pd.DataFrame([
            {"high": 100, "low": 99},
            {"high": 101, "low": 100}
        ])

        def signal_function(index, history):
            return None

        results = run_backtest(data, signal_function)

        self.assertEqual(results["total_trades"], 0)
        self.assertEqual(results["wins"], 0)


if __name__ == "__main__":
    unittest.main()
