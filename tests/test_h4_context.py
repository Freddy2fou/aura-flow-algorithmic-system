
# AURA FLOW — H4 Context Tests

import unittest
from unittest.mock import patch

import pandas as pd

from engine.h4_context import analyze_h4_context


class TestH4Context(unittest.TestCase):

    def setUp(self):
        self.data = pd.DataFrame(
            columns=["high", "low", "close"]
        )

    @patch("engine.h4_context.detect_h4_zones")
    @patch("engine.h4_context.detect_h4_bias")
    def test_bullish_context(self, mock_bias, mock_zones):
        mock_bias.return_value = {
            "bias": "BULLISH",
            "reason": "Structure haussière"
        }
        mock_zones.return_value = [
            {
                "type": "H4_FVG",
                "direction": "BULLISH",
                "bottom": 2000,
                "top": 2010
            }
        ]

        result = analyze_h4_context(self.data, 2005)

        self.assertEqual(result["bias"], "BULLISH")
        self.assertTrue(result["price_in_zone"])
        self.assertTrue(result["can_analyze"])
        self.assertEqual(len(result["matching_zones"]), 1)

    @patch("engine.h4_context.detect_h4_zones")
    @patch("engine.h4_context.detect_h4_bias")
    def test_price_outside_zones(self, mock_bias, mock_zones):
        mock_bias.return_value = {
            "bias": "BEARISH",
            "reason": "Structure baissière"
        }
        mock_zones.return_value = [
            {
                "type": "H4_FVG",
                "direction": "BEARISH",
                "bottom": 2000,
                "top": 2010
            }
        ]

        result = analyze_h4_context(self.data, 2020)

        self.assertFalse(result["price_in_zone"])
        self.assertEqual(result["matching_zones"], [])

    @patch("engine.h4_context.detect_h4_zones")
    @patch("engine.h4_context.detect_h4_bias")
    def test_neutral_bias_cannot_analyze(self, mock_bias, mock_zones):
        mock_bias.return_value = {
            "bias": "NEUTRAL",
            "reason": "Structure non confirmée"
        }
        mock_zones.return_value = []

        result = analyze_h4_context(self.data, 2005)

        self.assertFalse(result["can_analyze"])
        self.assertEqual(result["bias"], "NEUTRAL")

    def test_missing_price(self):
        with self.assertRaises(ValueError):
            analyze_h4_context(self.data, None)

    def test_non_numeric_price(self):
        with self.assertRaises(ValueError):
            analyze_h4_context(self.data, "invalid")

    def test_nan_price(self):
        with self.assertRaises(ValueError):
            analyze_h4_context(self.data, float("nan"))


if __name__ == "__main__":
    unittest.main()
