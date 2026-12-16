
# AURA FLOW — Signal Engine Tests

import unittest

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
        self.assertEqual(result["status"], "ENTRY_CONFIRMED")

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
        result = self.valid_signal(
            m1_sequence_valid=False
        )

        self.assertIsNone(result["signal"])
        self.assertEqual(
            result["status"],
            "WAIT_FOR_M1_SEQUENCE"
        )

    def test_wrong_m1_direction(self):
        result = self.valid_signal(
            m1_mss="BEARISH",
            m1_bos="BEARISH"
        )

        self.assertIsNone(result["signal"])

    def test_insufficient_risk_reward(self):
        result = self.valid_signal(
            structural_target=115
        )

        self.assertIsNone(result["signal"])
        self.assertEqual(
            result["status"],
            "TRADE_REJECTED"
        )


if __name__ == "__main__":
    unittest.main()
