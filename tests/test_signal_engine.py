
# AURA FLOW — Signal Engine Tests V2

import unittest
import pandas as pd

from engine.signal_engine import generate_signal


class TestSignalEngine(unittest.TestCase):

    def valid_m1_data(self, direction):
        # Swing confirmed on candle 4, sweep on 5, MSS on 6, BOS on 8.
        if direction == "BULLISH":
            return pd.DataFrame({
                "high": [12, 11, 10, 11, 12, 11, 12, 13, 14],
                "low": [10, 9, 8, 9, 10, 7, 9, 10, 11],
                "close": [11, 10, 9, 10, 11, 9, 11, 12, 13],
                "mss": [None, None, None, None, None, None, "BULLISH", None, None],
                "bos": [None, None, None, None, None, None, None, None, "BULLISH"],
            })
        return pd.DataFrame({
            "high": [10, 11, 12, 11, 10, 13, 11, 10, 9],
            "low": [8, 9, 10, 9, 8, 9, 8, 7, 6],
            "close": [9, 10, 11, 10, 9, 11, 9, 8, 7],
            "mss": [None, None, None, None, None, None, "BEARISH", None, None],
            "bos": [None, None, None, None, None, None, None, None, "BEARISH"],
        })

    def valid_signal(self, **overrides):
        params = {
            "h4_bias": "BULLISH",
            "m15_direction": "BULLISH",
            "price_in_h4_zone": False,
            "m15_sweep": None,
            "m1_mss": "BULLISH",
            "m1_bos": "BULLISH",
            "m1_sequence_valid": True,
            "m1_data": self.valid_m1_data("BULLISH"),
            "entry": 100,
            "stop_loss": 90,
            "structural_target": 130
        }
        params.update(overrides)
        if "m1_data" not in overrides:
            params["m1_data"] = self.valid_m1_data(params["m15_direction"])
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
        result = self.valid_signal(m1_sequence_valid=False, m1_data=pd.DataFrame({
            "high": [10, 9, 10], "low": [7, 5, 6], "close": [8, 6, 8],
            "mss": [None, "BULLISH", None], "bos": [None, None, "BULLISH"]
        }))
        self.assertEqual(result["status"], "WAIT_FOR_M1_SEQUENCE")

    def test_wrong_m1_direction(self):
        result = self.valid_signal(
            m1_mss="BEARISH",
            m1_bos="BEARISH",
            m1_data=self.valid_m1_data("BEARISH")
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
        self.assertEqual(result["status"], "WAIT_FOR_M1_SEQUENCE")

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
        self.assertEqual(result["status"], "WAIT_FOR_M1_SEQUENCE")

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


if __name__ == "__main__":
    unittest.main()
