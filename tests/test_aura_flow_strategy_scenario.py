import unittest
from unittest.mock import patch

import pandas as pd

from engine.aura_flow_strategy import (
    generate_aura_flow_signal,
    reset_strategy_cache,
)


class TestStrategyScenarioIntegration(unittest.TestCase):
    def setUp(self):
        reset_strategy_cache()
        self.history = pd.DataFrame({
            "time": [pd.Timestamp("2025-01-01 04:17:00")],
            "close": [2000.0],
        })
        self.h4 = pd.DataFrame({
            "time": [pd.Timestamp("2025-01-01 00:00:00")],
            "high": [2010.0], "low": [1990.0], "close": [2005.0],
        })
        self.m15 = pd.DataFrame({
            "time": [pd.Timestamp("2025-01-01 04:00:00")],
            "high": [2002.0], "low": [1998.0], "close": [2000.0],
        })
        self.m1 = pd.DataFrame({
            "time": [pd.Timestamp("2025-01-01 04:16:00")],
            "high": [2001.0], "low": [1999.0], "close": [2000.0],
            "mss": ["BULLISH"], "bos": [None],
        })
        self.frames = {"H4": self.h4, "M15": self.m15, "M1": self.m1}

    @patch("engine.aura_flow_strategy.generate_signal")
    @patch("engine.aura_flow_strategy.evaluate_aura_flow_context")
    def test_no_unified_entry_context_means_no_trade(self, context, generate):
        context.return_value = {
            "status": "WAIT_FOR_ALIGNED_M15_BOS",
            "direction": "BULLISH",
        }
        result = generate_aura_flow_signal(0, self.history, self.frames)
        self.assertIsNone(result)
        generate.assert_not_called()

    @patch("engine.aura_flow_strategy.generate_signal")
    @patch("engine.aura_flow_strategy.evaluate_aura_flow_context")
    def test_connector_preserves_full_available_timeframe_history(self, context, generate):
        context.return_value = {"status": "WAIT_FOR_M15_ZONE_RETURN"}
        large = {
            "H4": pd.concat([self.h4] * 600, ignore_index=True),
            "M15": pd.concat([self.m15] * 600, ignore_index=True),
            "M1": pd.concat([self.m1] * 600, ignore_index=True),
        }
        generate_aura_flow_signal(0, self.history, large)
        args = context.call_args.args
        self.assertEqual(len(args[0]), 600)
        self.assertEqual(len(args[1]), 600)
        self.assertEqual(len(args[2]), 600)

    @patch("engine.aura_flow_strategy.generate_signal")
    @patch("engine.aura_flow_strategy.evaluate_aura_flow_context")
    def test_inside_zone_uses_one_h4_m15_direction(self, context, generate):
        context.return_value = {
            "status": "AURA_FLOW_ENTRY_READY",
            "direction": "BULLISH",
            "price_in_h4_zone": True,
            "scenario": "H4_M15_ALIGNED_IN_ZONE",
            "h4_structure": {"type": "BOS", "direction": "BULLISH"},
            "h4_zone": {"source": "FVG"},
            "m15_structure": {"type": "MSS", "direction": "BULLISH"},
            "m15_zone": {"source": "FVG"},
            "m1_sequence": self.m1,
        }
        generate.return_value = {
            "signal": "BUY", "status": "ENTRY_CONFIRMED",
            "stop_loss": 1990.0, "structural_target": 2025.0,
            "scenario": "H4_M15_ALIGNED_IN_ZONE", "target_timeframe": "H4",
        }
        result = generate_aura_flow_signal(0, self.history, self.frames)
        self.assertEqual(result["direction"], "BUY")
        kwargs = generate.call_args.kwargs
        self.assertEqual(kwargs["h4_bias"], "BULLISH")
        self.assertEqual(kwargs["m15_direction"], "BULLISH")
        self.assertEqual(kwargs["confirmed_direction"], "BULLISH")
        self.assertTrue(kwargs["price_in_h4_zone"])

    @patch("engine.aura_flow_strategy.generate_signal")
    @patch("engine.aura_flow_strategy.evaluate_aura_flow_context")
    def test_outside_zone_keeps_h4_direction_and_uses_m15_target(self, context, generate):
        context.return_value = {
            "status": "AURA_FLOW_ENTRY_READY",
            "direction": "BEARISH",
            "price_in_h4_zone": False,
            "scenario": "H4_M15_ALIGNED_OUTSIDE_ZONE",
            "h4_structure": {"type": "MSS", "direction": "BEARISH"},
            "h4_zone": None,
            "m15_structure": {"type": "BOS", "direction": "BEARISH"},
            "m15_zone": {"source": "ORIGIN_LIQUIDITY"},
            "m1_sequence": self.m1,
        }
        generate.return_value = {
            "signal": "SELL", "status": "ENTRY_CONFIRMED",
            "stop_loss": 2010.0, "structural_target": 1970.0,
            "scenario": "H4_M15_ALIGNED_OUTSIDE_ZONE", "target_timeframe": "M15",
        }
        result = generate_aura_flow_signal(0, self.history, self.frames)
        self.assertEqual(result["direction"], "SELL")
        self.assertFalse(result["diagnostics"]["price_in_h4_zone"])
        kwargs = generate.call_args.kwargs
        self.assertEqual(kwargs["h4_bias"], "BEARISH")
        self.assertEqual(kwargs["m15_direction"], "BEARISH")
        self.assertEqual(kwargs["confirmed_direction"], "BEARISH")
        self.assertFalse(kwargs["price_in_h4_zone"])


if __name__ == "__main__":
    unittest.main()
