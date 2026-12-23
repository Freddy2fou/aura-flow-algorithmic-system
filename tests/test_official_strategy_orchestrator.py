import unittest
from unittest.mock import patch

import pandas as pd

from engine.aura_flow_strategy import (
    generate_official_aura_flow_signal,
    reset_strategy_cache,
)


class TestOfficialStrategyOrchestrator(unittest.TestCase):
    def setUp(self):
        reset_strategy_cache()
        self.history = pd.DataFrame({"close": [2000.0]})
        self.frames = {
            "H4": pd.DataFrame({
                "time": pd.date_range("2025-01-01", periods=2, freq="4h"),
                "close": [1998.0, 2000.0],
            }),
            "M15": pd.DataFrame({
                "time": pd.date_range("2025-01-01", periods=2, freq="15min"),
                "close": [1998.0, 2000.0],
            }),
            "M1": pd.DataFrame({
                "time": pd.date_range("2025-01-01", periods=2, freq="min"),
                "close": [1999.0, 2000.0],
            }),
        }

    @patch("engine.aura_flow_strategy.generate_aura_flow_signal")
    @patch("engine.aura_flow_strategy.analyze_m15")
    @patch("engine.aura_flow_strategy.detect_h4_zones")
    @patch("engine.aura_flow_strategy.detect_h4_bias")
    def test_b_and_c_are_both_evaluated_but_create_one_global_signal(
        self, bias, zones, m15, isolated
    ):
        bias.return_value = {"bias": "BULLISH"}
        zones.return_value = []
        m15.return_value = {
            "status": "M15_CONFIRMED", "direction": "BULLISH"
        }
        isolated.return_value = {
            "direction": "BUY", "signal": "BUY",
            "stop_loss": 1990.0, "structural_target": 2020.0,
            "diagnostics": {"source": "isolated"},
        }

        result = generate_official_aura_flow_signal(
            1, self.history, self.frames
        )

        self.assertEqual(isolated.call_count, 2)
        self.assertEqual(
            [call.kwargs["variant"] for call in isolated.call_args_list],
            ["B", "C"],
        )
        self.assertEqual(result["direction"], "BUY")
        self.assertEqual(result["scenario_attribution"], ["B", "C"])
        self.assertTrue(result["diagnostics"]["deduplicated_global_entry"])
        self.assertEqual(result["diagnostics"]["strategy"], "A")

    @patch("engine.aura_flow_strategy.generate_aura_flow_signal")
    @patch("engine.aura_flow_strategy.analyze_m15")
    @patch("engine.aura_flow_strategy.detect_h4_zones")
    @patch("engine.aura_flow_strategy.detect_h4_bias")
    def test_opposed_inside_zone_runs_no_scenario(
        self, bias, zones, m15, isolated
    ):
        bias.return_value = {"bias": "BULLISH"}
        zones.return_value = [{"bottom": 1990.0, "top": 2010.0}]
        m15.return_value = {
            "status": "M15_CONFIRMED", "direction": "BEARISH"
        }

        result = generate_official_aura_flow_signal(
            1, self.history, self.frames
        )

        self.assertIsNone(result)
        isolated.assert_not_called()


if __name__ == "__main__":
    unittest.main()
