
# AURA FLOW — Context Signal Bridge Tests

import unittest
from unittest.mock import patch

import pandas as pd

from engine.context_signal import generate_context_signal


class TestContextSignal(unittest.TestCase):

    def setUp(self):
        self.h4_data = pd.DataFrame(
            columns=["high", "low", "close"]
        )

        self.m15_data = pd.DataFrame({
            "high": [10, 12, 11],
            "low": [8, 9, 8],
            "close": [9, 11, 10]
        })

        self.valid_context = {
            "bias": "BULLISH",
            "bias_reason": "Structure haussière",
            "price_in_zone": True,
            "can_analyze": True,
            "zones": [],
            "matching_zones": []
        }

    @patch("engine.context_signal.generate_signal")
    @patch("engine.context_signal.analyze_h4_context")
    def test_context_is_forwarded_to_signal_engine(
        self, mock_context, mock_signal
    ):
        mock_context.return_value = self.valid_context
        mock_signal.return_value = {
            "signal": "BUY",
            "status": "ENTRY_CONFIRMED"
        }

        result = generate_context_signal(
            h4_data=self.h4_data,
            current_price=2005,
            m15_direction="BULLISH",
            m15_sweep=None,
            m1_mss="BULLISH",
            m1_bos="BULLISH"
        )

        self.assertEqual(result["signal"], "BUY")
        self.assertIn("h4_context", result)

        args = mock_signal.call_args.kwargs
        self.assertEqual(args["h4_bias"], "BULLISH")
        self.assertTrue(args["price_in_h4_zone"])

    @patch("engine.context_signal.generate_signal")
    @patch("engine.context_signal.analyze_h4_context")
    def test_neutral_h4_blocks_signal(
        self, mock_context, mock_signal
    ):
        mock_context.return_value = {
            **self.valid_context,
            "bias": "NEUTRAL",
            "bias_reason": "Structure non confirmée",
            "can_analyze": False
        }

        result = generate_context_signal(
            h4_data=self.h4_data,
            current_price=2005,
            m15_direction="BULLISH",
            m15_sweep=None,
            m1_mss="BULLISH",
            m1_bos="BULLISH"
        )

        self.assertIsNone(result["signal"])
        self.assertEqual(result["status"], "WAIT_FOR_H4_BIAS")
        mock_signal.assert_not_called()

    @patch("engine.context_signal.generate_signal")
    @patch("engine.context_signal.analyze_h4_context")
    def test_h4_context_is_preserved(
        self, mock_context, mock_signal
    ):
        mock_context.return_value = {
            **self.valid_context,
            "bias": "BEARISH",
            "price_in_zone": False
        }

        mock_signal.return_value = {
            "signal": None,
            "status": "WAIT_FOR_M1_BOS"
        }

        result = generate_context_signal(
            h4_data=self.h4_data,
            current_price=2005,
            m15_direction="BEARISH",
            m15_sweep=None,
            m1_mss="BEARISH",
            m1_bos=None
        )

        self.assertEqual(result["h4_context"], mock_context.return_value)

    @patch("engine.context_signal.generate_signal")
    @patch("engine.context_signal.analyze_m15")
    @patch("engine.context_signal.analyze_h4_context")
    def test_automatic_m15_direction_is_forwarded(
        self, mock_h4, mock_m15, mock_signal
    ):
        mock_h4.return_value = self.valid_context

        mock_m15.return_value = {
            "direction": "BEARISH",
            "sweep": "BUY_SIDE",
            "status": "M15_CONFIRMED"
        }

        mock_signal.return_value = {
            "signal": None,
            "status": "WAIT_FOR_M1_SEQUENCE"
        }

        result = generate_context_signal(
            h4_data=self.h4_data,
            current_price=2005,
            m15_data=self.m15_data
        )

        args = mock_signal.call_args.kwargs

        self.assertEqual(args["m15_direction"], "BEARISH")
        self.assertEqual(args["m15_sweep"], "BUY_SIDE")
        self.assertEqual(
            result["m15_context"]["status"],
            "M15_CONFIRMED"
        )

    @patch("engine.context_signal.generate_signal")
    @patch("engine.context_signal.analyze_m15")
    @patch("engine.context_signal.analyze_h4_context")
    def test_unconfirmed_m15_blocks_signal(
        self, mock_h4, mock_m15, mock_signal
    ):
        mock_h4.return_value = self.valid_context

        mock_m15.return_value = {
            "direction": None,
            "sweep": "SELL_SIDE",
            "status": "WAIT_FOR_M15_MSS"
        }

        result = generate_context_signal(
            h4_data=self.h4_data,
            current_price=2005,
            m15_data=self.m15_data
        )

        self.assertIsNone(result["signal"])
        self.assertEqual(result["status"], "WAIT_FOR_M15_MSS")
        mock_signal.assert_not_called()


if __name__ == "__main__":
    unittest.main()
