
# AURA FLOW — Signal Engine Tests V2

import unittest
from unittest.mock import patch
import pandas as pd

from engine.signal_engine import generate_signal


class TestSignalEngine(unittest.TestCase):

    def valid_signal(self, **overrides):
        params = {
            "h4_bias": "BULLISH",
            "m15_direction": "BULLISH",
            "price_in_h4_zone": False,
            "m15_sweep": None,
            "m1_mss": "BULLISH",
            "m1_bos": "BULLISH",
            "m1_sequence_valid": True,
            "entry": 100,
            "stop_loss": 90,
            "structural_target": 130
        }
        params.update(overrides)
        return generate_signal(**params)

    def test_valid_buy_signal(self):
        result = self.valid_signal()
        self.assertEqual(result["signal"], "BUY")

    def test_valid_sell_signal(self):
        result = self.valid_signal(
            h4_bias="BEARISH",
            m15_direction="BEARISH",
            m1_mss="BEARISH",
            m1_bos="BEARISH",
            entry=100,
            stop_loss=110,
            structural_target=70
        )
        self.assertEqual(result["signal"], "SELL")

    def test_invalid_m1_sequence(self):
        result = self.valid_signal(m1_sequence_valid=False)
        self.assertEqual(result["status"], "WAIT_FOR_M1_SEQUENCE")

    def test_wrong_m1_direction(self):
        result = self.valid_signal(
            m1_mss="BEARISH",
            m1_bos="BEARISH"
        )
        self.assertIsNone(result["signal"])

    def test_confirmed_route_direction_is_not_overridden_by_h4_bias(self):
        result = self.valid_signal(
            h4_bias="BULLISH",
            m15_direction="BEARISH",
            price_in_h4_zone=True,
            m1_mss="BEARISH",
            m1_bos="BEARISH",
            entry=100,
            stop_loss=110,
            structural_target=70,
            confirmed_direction="BEARISH",
            setup_type="DIRECT_M15_SWEEP",
        )
        self.assertEqual(result["status"], "NO_TRADE_H4_ZONE")
        self.assertIsNone(result["signal"])

    def test_insufficient_risk_reward(self):
        result = self.valid_signal(structural_target=115)
        self.assertEqual(result["status"], "TRADE_REJECTED")

    def test_m1_data_overrides_external_boolean(self):
        data = pd.DataFrame({
            "mss": [None, "BULLISH", None, None],
            "bos": [None, None, None, "BULLISH"],
            "high": [101, 102, 103, 104],
            "low": [99, 100, 101, 102],
            "close": [100, 101, 102, 103]
        })
        result = self.valid_signal(
            m1_sequence_valid=False,
            m1_data=data
        )
        self.assertEqual(result["status"], "ENTRY_CONFIRMED")

    def test_invalid_m1_data_blocks_signal(self):
        data = pd.DataFrame({
            "mss": [None, None, "BULLISH"],
            "bos": ["BULLISH", None, None]
        })
        result = self.valid_signal(
            m1_sequence_valid=True,
            m1_data=data
        )
        self.assertEqual(result["status"], "WAIT_FOR_M1_SEQUENCE")


    def test_post_sweep_sequence_window_can_confirm_entry(self):
        full_history = pd.DataFrame({
            "mss": [None, None, None, None],
            "bos": [None, None, None, None],
            "high": [101, 102, 103, 104],
            "low": [99, 100, 101, 102],
            "close": [100, 101, 102, 103]
        })
        post_sweep = pd.DataFrame({
            "mss": [None, "BULLISH", None],
            "bos": [None, None, "BULLISH"]
        })
        result = self.valid_signal(
            m1_data=full_history,
            m1_sequence_data=post_sweep
        )
        self.assertEqual(result["status"], "ENTRY_CONFIRMED")

    def test_old_m1_sequence_before_sweep_cannot_confirm_entry(self):
        full_history = pd.DataFrame({
            "mss": [None, "BULLISH", None, None],
            "bos": [None, None, "BULLISH", None],
            "high": [101, 102, 103, 104],
            "low": [99, 100, 101, 102],
            "close": [100, 101, 102, 103]
        })
        post_sweep = pd.DataFrame({
            "mss": [None, None],
            "bos": [None, None]
        })
        result = self.valid_signal(
            m1_data=full_history,
            m1_sequence_data=post_sweep
        )
        self.assertEqual(result["status"], "WAIT_FOR_M1_SEQUENCE")


    @patch("engine.signal_engine.identify_structural_target")
    def test_h4_zone_uses_h4_structural_target(self, target):
        target.return_value = {
            "status": "STRUCTURAL_TARGET_CONFIRMED",
            "target": 130
        }
        result = self.valid_signal(
            price_in_h4_zone=True,
            structural_target=None,
            h4_data=pd.DataFrame({"high": [120], "low": [90], "close": [110]}),
            m15_data=pd.DataFrame({"high": [115], "low": [95], "close": [110]})
        )
        self.assertEqual(result["status"], "ENTRY_CONFIRMED")
        self.assertEqual(result["target_timeframe"], "H4")
        self.assertEqual(target.call_args.args[0]["high"].iloc[0], 120)

    @patch("engine.signal_engine.identify_structural_target")
    def test_outside_h4_zone_uses_m15_structural_target(self, target):
        target.return_value = {
            "status": "STRUCTURAL_TARGET_CONFIRMED",
            "target": 130
        }
        result = self.valid_signal(
            price_in_h4_zone=False,
            structural_target=None,
            h4_data=pd.DataFrame({"high": [120], "low": [90], "close": [110]}),
            m15_data=pd.DataFrame({"high": [115], "low": [95], "close": [110]})
        )
        self.assertEqual(result["status"], "ENTRY_CONFIRMED")
        self.assertEqual(result["target_timeframe"], "M15")
        self.assertEqual(target.call_args.args[0]["high"].iloc[0], 115)


if __name__ == "__main__":
    unittest.main()
