import unittest
from unittest.mock import patch

import pandas as pd

from engine.aura_flow_strategy import (
    generate_aura_flow_signal,
    reset_strategy_cache,
)


class TestStrategyScenarioIntegration(unittest.TestCase):
    """Official rules plus isolated optional research filters."""
    def setUp(self):
        reset_strategy_cache()
        self.history = pd.DataFrame({"close": [2000.0]})
        self.h4 = pd.DataFrame({
            "time": pd.date_range("2025-01-01", periods=3, freq="4h"),
            "high": [2010.0, 2012.0, 2015.0],
            "low": [1990.0, 1992.0, 1995.0],
            "close": [2005.0, 2008.0, 2010.0],
        })
        self.m15 = pd.DataFrame({
            "time": pd.date_range("2025-01-01", periods=3, freq="15min"),
            "high": [2002.0, 2004.0, 2003.0],
            "low": [1998.0, 1999.0, 1997.0],
            "close": [2000.0, 2001.0, 1999.0],
        })
        self.m1 = pd.DataFrame({
            "time": pd.date_range("2025-01-01", periods=4, freq="min"),
            "high": [2001.0, 2002.0, 2003.0, 2004.0],
            "low": [1999.0, 2000.0, 2001.0, 2002.0],
            "close": [2000.0, 2001.0, 2002.0, 2003.0],
        })
        self.frames = {"H4": self.h4, "M15": self.m15, "M1": self.m1}

    @patch("engine.aura_flow_strategy.generate_signal")
    @patch("engine.aura_flow_strategy.analyze_m15")
    @patch("engine.aura_flow_strategy.detect_h4_zones")
    @patch("engine.aura_flow_strategy.detect_h4_bias")
    def test_opposed_inside_h4_zone_blocks_before_m1_signal_engine(
        self, bias, zones, m15, generate
    ):
        bias.return_value = {"bias": "BULLISH"}
        zones.return_value = [{"bottom": 1990.0, "top": 2010.0}]
        m15.return_value = {
            "direction": "BEARISH",
            "sweep": "BUY_SIDE",
            "status": "M15_CONFIRMED",
        }

        result = generate_aura_flow_signal(0, self.history, self.frames)

        self.assertIsNone(result)
        generate.assert_not_called()

    @patch("engine.aura_flow_strategy.route_aura_flow_setups")
    @patch("engine.aura_flow_strategy.generate_signal")
    @patch("engine.aura_flow_strategy.analyze_m15")
    @patch("engine.aura_flow_strategy.detect_h4_zones")
    @patch("engine.aura_flow_strategy.detect_h4_bias")
    def test_opposed_outside_zone_passes_real_m15_direction(
        self, bias, zones, m15, generate, route
    ):
        bias.return_value = {"bias": "BULLISH"}
        zones.return_value = []
        m15.return_value = {
            "direction": "BEARISH",
            "sweep": "BUY_SIDE",
            "status": "M15_CONFIRMED",
            "mss_index": 1,
        }
        generate.return_value = {
            "signal": "SELL",
            "status": "ENTRY_CONFIRMED",
            "stop_loss": 2005.0,
            "structural_target": 1985.0,
            "scenario": "M15_INDEPENDENT",
            "target_timeframe": "M15",
        }

        route.return_value = {
            "status": "AURA_FLOW_SETUP_CONFIRMED",
            "setup": "A_M15_POI_M1",
            "direction": m15.return_value.get("direction", "BULLISH"),
            "m1_sequence_data": self.m1,
        }
        result = generate_aura_flow_signal(0, self.history, self.frames)

        self.assertEqual(result["direction"], "SELL")
        self.assertEqual(result["diagnostics"]["m15_direction"], "BEARISH")
        kwargs = generate.call_args.kwargs
        self.assertEqual(kwargs["m15_direction"], "BEARISH")
        self.assertEqual(kwargs["confirmed_direction"], "BEARISH")
        self.assertEqual(kwargs["m1_mss"], None)
        self.assertEqual(kwargs["m1_bos"], None)


    @patch.dict("os.environ", {"AURA_FLOW_REQUIRE_H4_ALIGNMENT": "1"})
    @patch("engine.aura_flow_strategy.generate_signal")
    @patch("engine.aura_flow_strategy.analyze_m15")
    @patch("engine.aura_flow_strategy.detect_h4_zones")
    @patch("engine.aura_flow_strategy.detect_h4_bias")
    def test_optional_h4_alignment_filter_blocks_countertrend(
        self, bias, zones, m15, generate
    ):
        bias.return_value = {"bias": "BULLISH"}
        zones.return_value = []
        m15.return_value = {
            "direction": "BEARISH",
            "sweep": "BUY_SIDE",
            "status": "M15_CONFIRMED",
        }

        result = generate_aura_flow_signal(0, self.history, self.frames)

        self.assertIsNone(result)
        generate.assert_not_called()

    @patch.dict("os.environ", {
        "AURA_FLOW_REQUIRE_H4_ALIGNMENT": "1",
        "AURA_FLOW_REQUIRE_OUTSIDE_H4_ZONE": "1"
    })
    @patch("engine.aura_flow_strategy.generate_signal")
    @patch("engine.aura_flow_strategy.analyze_m15")
    @patch("engine.aura_flow_strategy.detect_h4_zones")
    @patch("engine.aura_flow_strategy.detect_h4_bias")
    def test_aligned_outside_zone_filter_blocks_price_inside_zone(
        self, bias, zones, m15, generate
    ):
        bias.return_value = {"bias": "BULLISH"}
        zones.return_value = [{"bottom": 1990.0, "top": 2010.0}]
        m15.return_value = {
            "direction": "BULLISH",
            "sweep": "SELL_SIDE",
            "status": "M15_CONFIRMED",
        }

        result = generate_aura_flow_signal(0, self.history, self.frames)

        self.assertIsNone(result)
        generate.assert_not_called()

    @patch.dict("os.environ", {
        "AURA_FLOW_REQUIRE_H4_ALIGNMENT": "1",
        "AURA_FLOW_REQUIRE_OUTSIDE_H4_ZONE": "1"
    })
    @patch("engine.aura_flow_strategy.route_aura_flow_setups")
    @patch("engine.aura_flow_strategy.generate_signal")
    @patch("engine.aura_flow_strategy.analyze_m15")
    @patch("engine.aura_flow_strategy.detect_h4_zones")
    @patch("engine.aura_flow_strategy.detect_h4_bias")
    def test_aligned_outside_zone_filter_allows_price_outside_zone(
        self, bias, zones, m15, generate, route
    ):
        bias.return_value = {"bias": "BULLISH"}
        zones.return_value = [{"bottom": 1980.0, "top": 1990.0}]
        m15.return_value = {
            "direction": "BULLISH",
            "sweep": "SELL_SIDE",
            "status": "M15_CONFIRMED",
        }
        generate.return_value = {
            "signal": "BUY",
            "status": "ENTRY_CONFIRMED",
            "stop_loss": 1995.0,
            "structural_target": 2020.0,
            "scenario": "M15_ALIGNED",
            "target_timeframe": "H4",
        }

        route.return_value = {
            "status": "AURA_FLOW_SETUP_CONFIRMED",
            "setup": "A_M15_POI_M1",
            "direction": m15.return_value.get("direction", "BULLISH"),
            "m1_sequence_data": self.m1,
        }
        result = generate_aura_flow_signal(
            0, self.history, self.frames, variant="B"
        )

        self.assertEqual(result["direction"], "BUY")
        self.assertTrue(result["diagnostics"]["outside_h4_zone_filter"])
        self.assertTrue(result["diagnostics"]["h4_alignment_filter"])
        generate.assert_called_once()

    @patch.dict("os.environ", {
        "AURA_FLOW_REQUIRE_H4_ALIGNMENT": "1",
        "AURA_FLOW_REQUIRE_INSIDE_H4_ZONE": "1"
    })
    @patch("engine.aura_flow_strategy.route_aura_flow_setups")
    @patch("engine.aura_flow_strategy.generate_signal")
    @patch("engine.aura_flow_strategy.analyze_m15")
    @patch("engine.aura_flow_strategy.detect_h4_zones")
    @patch("engine.aura_flow_strategy.detect_h4_bias")
    def test_aligned_inside_zone_filter_allows_price_inside_zone(
        self, bias, zones, m15, generate, route
    ):
        bias.return_value = {"bias": "BULLISH"}
        zones.return_value = [{"bottom": 1990.0, "top": 2010.0}]
        m15.return_value = {
            "direction": "BULLISH",
            "sweep": "SELL_SIDE",
            "status": "M15_CONFIRMED",
        }
        generate.return_value = {
            "signal": "BUY",
            "status": "ENTRY_CONFIRMED",
            "stop_loss": 1995.0,
            "structural_target": 2020.0,
            "scenario": "M15_ALIGNED",
            "target_timeframe": "H4",
        }

        route.return_value = {
            "status": "AURA_FLOW_SETUP_CONFIRMED",
            "setup": "A_M15_POI_M1",
            "direction": m15.return_value.get("direction", "BULLISH"),
            "m1_sequence_data": self.m1,
        }
        result = generate_aura_flow_signal(
            0, self.history, self.frames, variant="B"
        )

        self.assertEqual(result["direction"], "BUY")
        self.assertTrue(result["diagnostics"]["h4_alignment_filter"])
        generate.assert_called_once()

    @patch.dict("os.environ", {
        "AURA_FLOW_REQUIRE_H4_ALIGNMENT": "1",
        "AURA_FLOW_REQUIRE_INSIDE_H4_ZONE": "1"
    })
    @patch("engine.aura_flow_strategy.generate_signal")
    @patch("engine.aura_flow_strategy.analyze_m15")
    @patch("engine.aura_flow_strategy.detect_h4_zones")
    @patch("engine.aura_flow_strategy.detect_h4_bias")
    def test_aligned_inside_zone_filter_blocks_price_outside_zone(
        self, bias, zones, m15, generate
    ):
        bias.return_value = {"bias": "BULLISH"}
        zones.return_value = [{"bottom": 1980.0, "top": 1990.0}]
        m15.return_value = {
            "direction": "BULLISH",
            "sweep": "SELL_SIDE",
            "status": "M15_CONFIRMED",
        }

        result = generate_aura_flow_signal(0, self.history, self.frames)

        self.assertIsNone(result)
        generate.assert_not_called()


    @patch("engine.aura_flow_strategy.route_aura_flow_setups")
    @patch("engine.aura_flow_strategy.generate_signal")
    @patch("engine.aura_flow_strategy.analyze_m15")
    @patch("engine.aura_flow_strategy.detect_h4_zones")
    @patch("engine.aura_flow_strategy.detect_h4_bias")
    def test_aligned_variant_rejects_opposed_h4_reaction_direction(
        self, bias, zones, m15, generate, route
    ):
        bias.return_value = {"bias": "BULLISH"}
        zones.return_value = []
        m15.return_value = {
            "direction": "BULLISH",
            "sweep": "SELL_SIDE",
            "status": "M15_CONFIRMED",
        }
        route.return_value = {
            "status": "AURA_FLOW_SETUP_CONFIRMED",
            "direction": "BEARISH",
            "setup": "D1_M15_POI_M1",
            "m1_sequence_data": self.m1,
        }

        result = generate_aura_flow_signal(
            0, self.history, self.frames, variant="D1"
        )

        self.assertIsNone(result)
        generate.assert_not_called()

if __name__ == "__main__":
    unittest.main()
