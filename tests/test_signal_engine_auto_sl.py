
# AURA FLOW — Automatic M1 Stop Loss Tests

import unittest
from unittest.mock import patch

import pandas as pd

from engine.signal_engine import generate_signal


class TestAutomaticM1StopLoss(unittest.TestCase):

    def setUp(self):
        self.data = pd.DataFrame({
            "high": [100, 102, 101, 103, 102],
            "low": [98, 99, 97, 100, 99],
            "close": [99, 101, 100, 102, 101]
        })

    @patch("engine.signal_engine.validate_m1_sweep_mss_bos_sequence")
    @patch("engine.signal_engine.calculate_m1_stop_loss")
    def test_automatic_buy_stop_loss(self, mock_sl, mock_sequence):
        mock_sequence.return_value = True
        mock_sl.return_value = {
            "status": "STOP_LOSS_CONFIRMED",
            "stop_loss": 95.0
        }

        result = generate_signal(
            h4_bias="BULLISH",
            m15_direction="BULLISH",
            price_in_h4_zone=False,
            m15_sweep=None,
            m1_mss="BULLISH",
            m1_bos="BULLISH",
            entry=100,
            stop_loss=None,
            structural_target=130,
            m1_data=self.data
        )

        self.assertEqual(result["status"], "ENTRY_CONFIRMED")
        self.assertEqual(result["signal"], "BUY")
        self.assertEqual(result["stop_loss"], 95.0)
        mock_sl.assert_called_once_with(self.data, "BUY")

    @patch("engine.signal_engine.validate_m1_sweep_mss_bos_sequence")
    @patch("engine.signal_engine.calculate_m1_stop_loss")
    def test_no_confirmed_swing_blocks_trade(
        self, mock_sl, mock_sequence
    ):
        mock_sequence.return_value = True
        mock_sl.return_value = {
            "status": "WAIT_FOR_CONFIRMED_SWING_LOW",
            "stop_loss": None
        }

        result = generate_signal(
            h4_bias="BULLISH",
            m15_direction="BULLISH",
            price_in_h4_zone=False,
            m15_sweep=None,
            m1_mss="BULLISH",
            m1_bos="BULLISH",
            entry=100,
            stop_loss=None,
            structural_target=130,
            m1_data=self.data
        )

        self.assertEqual(
            result["status"],
            "WAIT_FOR_CONFIRMED_SWING_LOW"
        )
        self.assertIsNone(result["signal"])


if __name__ == "__main__":
    unittest.main()
