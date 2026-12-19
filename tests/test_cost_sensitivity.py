import tempfile
import unittest
from pathlib import Path

import pandas as pd

from analyze_cost_sensitivity import analyze_ledger, analyze_sensitivity


class TestCostSensitivity(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.path = Path(self.temp_dir.name) / "ledger.csv"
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
        ]).to_csv(self.path, index=False)

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_applies_one_spread_in_r_using_initial_stop_distance(self):
        result = analyze_ledger(self.path, spread_price=0.32)
        self.assertEqual(result["closed_trades"], 2)
        self.assertAlmostEqual(result["gross_total_r"], 1.5)
        self.assertAlmostEqual(result["estimated_spread_cost_r"], 0.48)
        self.assertAlmostEqual(result["estimated_net_r"], 1.02)

    def test_generates_multiple_spread_scenarios(self):
        results = analyze_sensitivity([self.path], [0.32, 0.50, 0.75, 1.00])
        self.assertEqual(len(results), 4)
        self.assertEqual(
            [row["spread_price_units_per_trade"] for row in results],
            [0.32, 0.50, 0.75, 1.00],
        )
        self.assertTrue(
            all(results[i]["estimated_net_r"] > results[i + 1]["estimated_net_r"]
                for i in range(3))
        )

    def test_rejects_zero_stop_distance(self):
        pd.DataFrame([{
            "entry": 2000.0,
            "stop_loss_initial": 2000.0,
            "realized_r": 1.0,
            "status": "CLOSED",
        }]).to_csv(self.path, index=False)
        with self.assertRaisesRegex(ValueError, "Distance de stop"):
            analyze_ledger(self.path)

    def test_rejects_invalid_spread(self):
        with self.assertRaisesRegex(ValueError, "spread"):
            analyze_sensitivity([self.path], [-0.1])


if __name__ == "__main__":
    unittest.main()
