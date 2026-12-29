import unittest
from unittest.mock import patch

import pandas as pd

from engine.market_structure import detect_market_structure

from engine.aura_flow_structure import (
    detect_directional_fvgs,
    detect_latest_bos_mss,
    detect_origin_sweep_reentry,
)


class TestAuraFlowUnifiedStructure(unittest.TestCase):
    def test_latest_bos_returns_origin_and_post_break_extreme(self):
        data = pd.DataFrame({
            "high":  [10, 12, 11, 13, 12, 14, 13, 14],
            "low":   [8, 9, 7, 10, 9, 11, 10, 12],
            "close": [9, 11, 10, 12, 11, 14, 12, 13],
        })
        result = detect_latest_bos_mss(data, swing_lookback=1)
        self.assertEqual(result["status"], "STRUCTURE_CONFIRMED")
        self.assertEqual(result["direction"], "BULLISH")
        self.assertEqual(result["event_type"], "BOS")
        self.assertEqual(result["origin_level"], 9.0)
        self.assertEqual(result["extreme_level"], 14.0)

    def test_precomputed_structure_is_reused_without_rescanning(self):
        data = pd.DataFrame({
            "time": pd.date_range("2025-01-01", periods=8, freq="15min"),
            "high":  [10, 12, 11, 13, 12, 14, 13, 14],
            "low":   [8, 9, 7, 10, 9, 11, 10, 12],
            "close": [9, 11, 10, 12, 11, 14, 12, 13],
        })
        precomputed = detect_market_structure(data, left=1, right=1)
        expected = detect_latest_bos_mss(data, swing_lookback=1)
        with patch(
            "engine.aura_flow_structure.detect_market_structure",
            side_effect=AssertionError("precomputed structure was rescanned"),
        ), patch(
            "engine.aura_flow_structure.detect_swings",
            side_effect=AssertionError("precomputed swings were rescanned"),
        ):
            actual = detect_latest_bos_mss(precomputed, swing_lookback=1)
        for key in (
            "status", "direction", "event_type", "event_position",
            "broken_position", "origin_position", "origin_level",
            "extreme_position", "extreme_level",
        ):
            self.assertEqual(actual.get(key), expected.get(key), key)

    def test_bullish_fvg_must_be_in_discount(self):
        data = pd.DataFrame({
            "high": [100, 102, 106],
            "low": [95, 101, 103],
            "close": [98, 102, 105],
        })
        zones = detect_directional_fvgs(
            data, "BULLISH",
            {"low": 80, "high": 140, "equilibrium": 110},
        )
        self.assertEqual(len(zones), 1)
        self.assertEqual(zones[0]["fibonacci_side"], "DISCOUNT")
        self.assertEqual(zones[0]["bottom"], 100.0)
        self.assertEqual(zones[0]["top"], 103.0)

    def test_bearish_fvg_must_be_in_premium(self):
        data = pd.DataFrame({
            "high": [105, 101, 97],
            "low": [100, 98, 94],
            "close": [102, 99, 95],
        })
        zones = detect_directional_fvgs(
            data, "BEARISH",
            {"low": 60, "high": 120, "equilibrium": 90},
        )
        self.assertEqual(len(zones), 1)
        self.assertEqual(zones[0]["fibonacci_side"], "PREMIUM")
        self.assertEqual(zones[0]["bottom"], 97.0)
        self.assertEqual(zones[0]["top"], 100.0)

    def test_bullish_origin_sweep_requires_reentry(self):
        data = pd.DataFrame({
            "high": [104, 103],
            "low": [99, 101],
            "close": [101, 102],
        })
        result = detect_origin_sweep_reentry(data, "BULLISH", 100)
        self.assertIsNotNone(result)
        self.assertEqual(result["type"], "ORIGIN_LIQUIDITY_REENTRY")
        self.assertEqual(result["zone_bottom"], 99.0)
        self.assertEqual(result["zone_top"], 104.0)
        self.assertEqual(result["bottom"], 99.0)
        self.assertEqual(result["top"], 104.0)

    def test_bearish_origin_sweep_requires_reentry(self):
        data = pd.DataFrame({
            "high": [101, 103],
            "low": [96, 98],
            "close": [99, 99],
        })
        result = detect_origin_sweep_reentry(data, "BEARISH", 100)
        self.assertIsNotNone(result)
        self.assertEqual(result["close"], 99.0)

    def test_no_reentry_means_no_liquidity_zone(self):
        data = pd.DataFrame({
            "high": [101, 102],
            "low": [98, 97],
            "close": [99, 98],
        })
        self.assertIsNone(
            detect_origin_sweep_reentry(data, "BULLISH", 100)
        )


if __name__ == "__main__":
    unittest.main()
