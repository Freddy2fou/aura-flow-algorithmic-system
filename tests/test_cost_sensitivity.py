import tempfile
import unittest
from pathlib import Path

import pandas as pd

from analyze_cost_sensitivity import analyze_ledger


class TestCostSensitivity(unittest.TestCase):
    def test_applies_one_spread_in_r_using_initial_stop_distance(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "ledger.csv"
            pd.DataFrame([
                {
                    "entry": 2000.0,
                    "stop_loss_initial": 1999.0,
                    "realized_r": 2.5,
                    "status": "CLOSED",
                },
                {
                    "entry": 2000.0,
                    "stop_loss_initial": 1998.0,
                    "realized_r": -1.0,
                    "status": "CLOSED",
                },
                {
                    "entry": 2000.0,
                    "stop_loss_initial": 1999.0,
                    "realized_r": 0.0,
                    "status": "OPEN",
                },
            ]).to_csv(path, index=False)

            result = analyze_ledger(path, spread_price=0.32)

        self.assertEqual(result["closed_trades"], 2)
        self.assertAlmostEqual(result["gross_total_r"], 1.5)
        self.assertAlmostEqual(result["estimated_spread_cost_r"], 0.48)
        self.assertAlmostEqual(result["estimated_net_r"], 1.02)

    def test_rejects_zero_stop_distance(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "ledger.csv"
            pd.DataFrame([{
                "entry": 2000.0,
                "stop_loss_initial": 2000.0,
                "realized_r": 1.0,
                "status": "CLOSED",
            }]).to_csv(path, index=False)

            with self.assertRaisesRegex(ValueError, "Distance de stop"):
                analyze_ledger(path)


if __name__ == "__main__":
    unittest.main()
