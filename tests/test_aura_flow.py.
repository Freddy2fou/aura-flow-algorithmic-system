
# AURA FLOW — Automated Tests V3

import unittest
import pandas as pd

from engine.scenario_selector import select_scenario
from engine.trade_filter import TradeSetup, validate_trade
from engine.market_structure import detect_market_structure
from engine.data_validation import validate_market_data


class TestAuraFlow(unittest.TestCase):

    def test_h4_m15_alignment(self):
        result = select_scenario(
            h4_bias="BULLISH",
            m15_direction="BULLISH",
            price_in_h4_zone=False,
            m1_mss="BULLISH",
            m1_bos="BULLISH"
        )
        self.assertEqual(result["status"], "ENTRY_CONFIRMED")

    def test_wait_for_mss(self):
        result = select_scenario(
            h4_bias="BULLISH",
            m15_direction="BULLISH",
            price_in_h4_zone=False,
            m1_mss=None,
            m1_bos=None
        )
        self.assertEqual(result["status"], "WAIT_FOR_M1_MSS")

    def test_wait_for_bos(self):
        result = select_scenario(
            h4_bias="BULLISH",
            m15_direction="BULLISH",
            price_in_h4_zone=False,
            m1_mss="BULLISH",
            m1_bos=None
        )
        self.assertEqual(result["status"], "WAIT_FOR_M1_BOS")

    def test_wrong_bos_direction(self):
        result = select_scenario(
            h4_bias="BULLISH",
            m15_direction="BULLISH",
            price_in_h4_zone=False,
            m1_mss="BULLISH",
            m1_bos="BEARISH"
        )
        self.assertEqual(result["status"], "WAIT_FOR_M1_BOS")

    def test_h4_reversal_requires_sweep(self):
        result = select_scenario(
            h4_bias="BULLISH",
            m15_direction="BEARISH",
            price_in_h4_zone=True,
            m15_sweep=None
        )
        self.assertEqual(result["status"], "WAIT_FOR_M15_SWEEP")

    def test_bullish_h4_reversal_accepts_sell_side(self):
        result = select_scenario(
            h4_bias="BULLISH",
            m15_direction="BEARISH",
            price_in_h4_zone=True,
            m15_sweep="SELL_SIDE",
            m1_mss="BULLISH",
            m1_bos="BULLISH"
        )
        self.assertEqual(result["status"], "ENTRY_CONFIRMED")
        self.assertEqual(result["direction"], "BULLISH")

    def test_bullish_h4_reversal_rejects_buy_side(self):
        result = select_scenario(
            h4_bias="BULLISH",
            m15_direction="BEARISH",
            price_in_h4_zone=True,
            m15_sweep="BUY_SIDE",
            m1_mss="BULLISH",
            m1_bos="BULLISH"
        )
        self.assertEqual(result["status"], "WAIT_FOR_M15_SWEEP")

    def test_bearish_h4_reversal_accepts_buy_side(self):
        result = select_scenario(
            h4_bias="BEARISH",
            m15_direction="BULLISH",
            price_in_h4_zone=True,
            m15_sweep="BUY_SIDE",
            m1_mss="BEARISH",
            m1_bos="BEARISH"
        )
        self.assertEqual(result["status"], "ENTRY_CONFIRMED")
        self.assertEqual(result["direction"], "BEARISH")

    def test_bearish_h4_reversal_rejects_sell_side(self):
        result = select_scenario(
            h4_bias="BEARISH",
            m15_direction="BULLISH",
            price_in_h4_zone=True,
            m15_sweep="SELL_SIDE",
            m1_mss="BEARISH",
            m1_bos="BEARISH"
        )
        self.assertEqual(result["status"], "WAIT_FOR_M15_SWEEP")

    def test_trade_below_2r_is_rejected(self):
        setup = TradeSetup(
            direction="BUY",
            entry=100,
            stop_loss=99,
            structural_target=101.5
        )
        result = validate_trade(setup)
        self.assertFalse(result["valid"])

    def test_trade_with_3r_is_accepted(self):
        setup = TradeSetup(
            direction="BUY",
            entry=100,
            stop_loss=99,
            structural_target=103
        )
        result = validate_trade(setup)
        self.assertTrue(result["valid"])

    def test_market_structure_columns(self):
        data = pd.DataFrame({
            "high": [10, 12, 11, 13, 12, 14, 13],
            "low": [8, 9, 8.5, 10, 9.5, 11, 10],
            "close": [9, 11, 10, 12, 11, 13, 12]
        })
        result = detect_market_structure(data)

        self.assertIn("bos", result.columns)
        self.assertIn("mss", result.columns)
        self.assertIn("structure", result.columns)

    def test_valid_market_data(self):
        data = pd.DataFrame({
            "time": pd.date_range(
                "2026-01-01",
                periods=3,
                freq="min"
            ),
            "open": [100, 101, 102],
            "high": [102, 103, 104],
            "low": [99, 100, 101],
            "close": [101, 102, 103]
        })
        result = validate_market_data(data)
        self.assertTrue(result["valid"])


if __name__ == "__main__":
    unittest.main()
