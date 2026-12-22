
import unittest
from unittest.mock import patch

import pandas as pd

from engine.signal_engine import generate_signal


class TestSignalEngineSequence(unittest.TestCase):

    def setUp(self):
        self.data = pd.DataFrame({
            "high": [100, 102, 101, 103, 102],
            "low": [98, 99, 97, 100, 99],
            "close": [99, 101, 100, 102, 101]
        })

    @patch("engine.signal_engine.validate_trade")
    @patch("engine.signal_engine.select_scenario")
    @patch("engine.signal_engine.validate_m1_sweep_mss_bos_sequence")
    @patch("engine.signal_engine.detect_market_structure")
    def test_confirmed_sequence_reaches_scenario_selector(
        self, mock_detect, mock_sequence,
        mock_scenario, mock_trade
    ):
        mock_detect.return_value = pd.DataFrame({
            "mss": [None, "BULLISH", None],
            "bos": [None, None, "BULLISH"]
        })

        mock_sequence.return_value = True

        mock_scenario.return_value = {
            "status": "ENTRY_CONFIRMED",
            "direction": "BULLISH",
            "scenario": "M15_ALIGNED",
            "reason": "MSS puis BOS confirmés."
        }

        mock_trade.return_value = {
            "valid": True,
            "risk_reward": 3.0
        }

        result = generate_signal(
            h4_bias="BULLISH",
            m15_direction="BULLISH",
            price_in_h4_zone=False,
            m15_sweep=None,
            m1_mss=None,
            m1_bos=None,
            entry=100,
            stop_loss=95,
            structural_target=115,
            m1_data=self.data
        )

        self.assertEqual(result["signal"], "BUY")
        self.assertEqual(result["status"], "ENTRY_CONFIRMED")

        args = mock_scenario.call_args.kwargs
        self.assertEqual(args["m1_mss"], "BULLISH")
        self.assertEqual(args["m1_bos"], "BULLISH")

    @patch("engine.signal_engine.select_scenario")
    @patch("engine.signal_engine.validate_m1_sweep_mss_bos_sequence")
    @patch("engine.signal_engine.detect_market_structure")
    def test_unconfirmed_sequence_blocks_scenario(
        self, mock_detect, mock_sequence, mock_scenario
    ):
        mock_detect.return_value = pd.DataFrame({
            "mss": ["BULLISH", None],
            "bos": [None, None]
        })

        mock_sequence.return_value = False

        result = generate_signal(
            h4_bias="BULLISH",
            m15_direction="BULLISH",
            price_in_h4_zone=False,
            m15_sweep=None,
            m1_mss=None,
            m1_bos=None,
            entry=100,
            stop_loss=95,
            structural_target=115,
            m1_data=self.data
        )

        self.assertIsNone(result["signal"])
        self.assertEqual(
            result["status"],
            "WAIT_FOR_M1_SEQUENCE"
        )
        mock_scenario.assert_not_called()

    @patch("engine.signal_engine.select_scenario")
    def test_stale_m1_bos_does_not_trigger_entry(self, mock_scenario):
        m1_data = pd.DataFrame({
            "mss": [None, "BULLISH", None, None],
            "bos": [None, None, "BULLISH", None]
        })

        result = generate_signal(
            h4_bias="BULLISH",
            m15_direction="BULLISH",
            price_in_h4_zone=False,
            m15_sweep=None,
            m1_mss=None,
            m1_bos=None,
            entry=100,
            stop_loss=95,
            structural_target=115,
            m1_data=m1_data
        )

        self.assertIsNone(result["signal"])
        self.assertEqual(result["status"], "WAIT_FOR_M1_SEQUENCE")
        mock_scenario.assert_not_called()

    @patch("engine.signal_engine.select_scenario")
    def test_opposite_bos_blocks_real_signal(self, mock_scenario):
        m1_data = pd.DataFrame({
            "mss": ["BULLISH", None, None],
            "bos": [None, "BEARISH", "BULLISH"]
        })

        result = generate_signal(
            h4_bias="BULLISH",
            m15_direction="BULLISH",
            price_in_h4_zone=False,
            m15_sweep=None,
            m1_mss=None,
            m1_bos=None,
            entry=100,
            stop_loss=95,
            structural_target=115,
            m1_data=m1_data
        )

        self.assertIsNone(result["signal"])
        self.assertEqual(
            result["status"],
            "WAIT_FOR_M1_SEQUENCE"
        )
        mock_scenario.assert_not_called()


if __name__ == "__main__":
    unittest.main()
