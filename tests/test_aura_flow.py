# AURA FLOW — Automated Tests V4

import unittest
import pandas as pd

from engine.scenario_selector import select_scenario
from engine.trade_filter import TradeSetup, validate_trade
from engine.market_structure import detect_market_structure
from engine.data_validation import validate_market_data


class TestAuraFlow(unittest.TestCase):

    def test_h4_m15_bullish_alignment(self):
        result = select_scenario("BULLISH", "BULLISH", False,
                                 m1_mss="BULLISH", m1_bos="BULLISH")
        self.assertEqual(result["status"], "ENTRY_CONFIRMED")
        self.assertEqual(result["direction"], "BULLISH")
        self.assertEqual(result["scenario"], "M15_ALIGNED")

    def test_h4_m15_bearish_alignment(self):
        result = select_scenario("BEARISH", "BEARISH", False,
                                 m1_mss="BEARISH", m1_bos="BEARISH")
        self.assertEqual(result["status"], "ENTRY_CONFIRMED")
        self.assertEqual(result["direction"], "BEARISH")

    def test_opposed_outside_h4_zone_follows_m15_sell(self):
        result = select_scenario("BULLISH", "BEARISH", False,
                                 m1_mss="BEARISH", m1_bos="BEARISH")
        self.assertEqual(result["status"], "ENTRY_CONFIRMED")
        self.assertEqual(result["direction"], "BEARISH")
        self.assertEqual(result["scenario"], "M15_INDEPENDENT")

    def test_opposed_outside_h4_zone_follows_m15_buy(self):
        result = select_scenario("BEARISH", "BULLISH", False,
                                 m1_mss="BULLISH", m1_bos="BULLISH")
        self.assertEqual(result["status"], "ENTRY_CONFIRMED")
        self.assertEqual(result["direction"], "BULLISH")
        self.assertEqual(result["scenario"], "M15_INDEPENDENT")

    def test_opposed_inside_h4_zone_means_no_trade(self):
        for h4, m15 in (("BULLISH", "BEARISH"), ("BEARISH", "BULLISH")):
            with self.subTest(h4=h4, m15=m15):
                result = select_scenario(h4, m15, True,
                                         m1_mss=m15, m1_bos=m15)
                self.assertEqual(result["status"], "NO_TRADE_H4_ZONE")
                self.assertIsNone(result["direction"])

    def test_wait_for_mss(self):
        result = select_scenario("BULLISH", "BULLISH", False)
        self.assertEqual(result["status"], "WAIT_FOR_M1_MSS")

    def test_wait_for_bos(self):
        result = select_scenario("BULLISH", "BULLISH", False,
                                 m1_mss="BULLISH")
        self.assertEqual(result["status"], "WAIT_FOR_M1_BOS")

    def test_wrong_bos_direction(self):
        result = select_scenario("BULLISH", "BULLISH", False,
                                 m1_mss="BULLISH", m1_bos="BEARISH")
        self.assertEqual(result["status"], "WAIT_FOR_M1_BOS")

    def test_invalid_directions_are_rejected(self):
        result = select_scenario("NEUTRAL", "BULLISH", False)
        self.assertEqual(result["status"], "WAIT")

    def test_trade_below_2r_is_rejected(self):
        setup = TradeSetup(direction="BUY", entry=100, stop_loss=99,
                           structural_target=101.5)
        self.assertFalse(validate_trade(setup)["valid"])

    def test_trade_with_3r_is_accepted(self):
        setup = TradeSetup(direction="BUY", entry=100, stop_loss=99,
                           structural_target=103)
        self.assertTrue(validate_trade(setup)["valid"])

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
            "time": pd.date_range("2026-01-01", periods=3, freq="min"),
            "open": [100, 101, 102],
            "high": [102, 103, 104],
            "low": [99, 100, 101],
            "close": [101, 102, 103]
        })
        self.assertTrue(validate_market_data(data)["valid"])


if __name__ == "__main__":
    unittest.main()
