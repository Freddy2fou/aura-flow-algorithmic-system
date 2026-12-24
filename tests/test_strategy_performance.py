import tempfile
import unittest
from pathlib import Path

import pandas as pd

from analyze_strategy_performance import analyse_ledger, load_ledger


class TestStrategyPerformance(unittest.TestCase):
    def setUp(self):
        self.rows = [
            {
                "entry_time": "2025-01-06T10:00:00",
                "direction": "BUY", "h4_bias": "BULLISH",
                "m15_direction": "BULLISH", "scenario": "M15_ALIGNED",
                "price_in_h4_zone": False, "m15_sweep": "SELL_SIDE",
                "status": "CLOSED", "realized_r": 2.0,
                "risk_amount": 10.0, "execution_costs": 0.2,
                "exit_reason": "TP"
            },
            {
                "entry_time": "2025-02-06T14:00:00",
                "direction": "SELL", "h4_bias": "BULLISH",
                "m15_direction": "BEARISH", "scenario": "M15_INDEPENDENT",
                "price_in_h4_zone": False, "m15_sweep": "BUY_SIDE",
                "status": "CLOSED", "realized_r": -1.0,
                "risk_amount": 10.0, "execution_costs": 0.1,
                "exit_reason": "SL"
            },
            {
                "entry_time": "2025-02-06T15:00:00",
                "direction": "BUY", "h4_bias": "BULLISH",
                "m15_direction": "BULLISH", "scenario": "M15_ALIGNED",
                "price_in_h4_zone": True, "m15_sweep": "SELL_SIDE",
                "status": "OPEN", "realized_r": 0.0,
                "risk_amount": 10.0, "execution_costs": 0.0,
                "exit_reason": ""
            }
        ]
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name) / "ledger.csv"
        pd.DataFrame(self.rows).to_csv(self.path, index=False)

    def tearDown(self):
        self.temp.cleanup()

    def test_only_closed_trades_are_analysed_and_costs_reduce_net_r(self):
        data = load_ledger(self.path)
        self.assertEqual(len(data), 2)
        self.assertAlmostEqual(data.iloc[0]["net_r"], 1.98)
        self.assertAlmostEqual(data.iloc[1]["net_r"], -1.01)

    def test_context_breakdown_reports_h4_alignment_and_scenario(self):
        result = analyse_ledger(self.path, "BASELINE")
        all_row = result[result["dimension"] == "ALL"].iloc[0]
        self.assertEqual(all_row["trades"], 2)
        self.assertAlmostEqual(all_row["net_total_r"], 0.97)
        alignment = result[result["dimension"] == "h4_alignment"]
        self.assertEqual(set(alignment["value"]), {"ALIGNED", "COUNTER_H4"})
        scenario = result[result["dimension"] == "scenario"]
        self.assertEqual(set(scenario["value"]), {"M15_ALIGNED", "M15_INDEPENDENT"})

    def test_missing_h4_or_m15_direction_is_unknown_not_counter_h4(self):
        frame = pd.DataFrame(self.rows[:1])
        frame.loc[0, "h4_bias"] = None
        frame.to_csv(self.path, index=False)
        data = load_ledger(self.path)
        self.assertEqual(data.iloc[0]["h4_alignment"], "UNKNOWN")

    def test_invalid_risk_is_rejected(self):
        frame = pd.DataFrame(self.rows)
        frame.loc[0, "risk_amount"] = 0
        frame.to_csv(self.path, index=False)
        with self.assertRaisesRegex(ValueError, "Risque doit être positif"):
            load_ledger(self.path)


if __name__ == "__main__":
    unittest.main()
