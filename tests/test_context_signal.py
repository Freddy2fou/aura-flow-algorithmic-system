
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

    @patch("engine.context_signal.generate_signal")
    @patch("engine.context_signal.analyze_h4_context")
    def test_context_is_forwarded_to_signal_engine(
        self, mock_context, mock_signal
    ):
        mock_context.return_value = {
            "bias": "BULLISH",
            "bias_reason": "Structure haussière",
            "price_in_zone": True,
            "can_analyze": True,
            "zones": [],
            "matching_zones": []
        }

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

        mock_signal.assert_called_once()

        args = mock_signal.call_args.kwargs

        self.assertEqual(args["h4_bias"], "BULLISH")
        self.assertTrue(args["price_in_h4_zone"])

    @patch("engine.context_signal.generate_signal")
    @patch("engine.context_signal.analyze_h4_context")
    def test_neutral_h4_blocks_signal(
        self, mock_context, mock_signal
    ):
        mock_context.return_value = {
            "bias": "NEUTRAL",
            "bias_reason": "Structure non confirmée",
            "price_in_zone": False,
            "can_analyze": False,
            "zones": [],
            "matching_zones": []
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
        self.assertEqual(
            result["status"],
            "WAIT_FOR_H4_BIAS"
        )

        mock_signal.assert_not_called()

    @patch("engine.context_signal.generate_signal")
    @patch("engine.context_signal.analyze_h4_context")
    def test_h4_context_is_preserved(
        self, mock_context, mock_signal
    ):
        context = {
            "bias": "BEARISH",
            "bias_reason": "Structure baissière",
            "price_in_zone": False,
            "can_analyze": True,
            "zones": [],
            "matching_zones": []
        }

        mock_context.return_value = context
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

        self.assertEqual(result["h4_context"], context)


if __name__ == "__main__":
    unittest.main()
