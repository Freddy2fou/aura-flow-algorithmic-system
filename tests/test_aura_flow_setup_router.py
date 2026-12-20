import unittest
from unittest.mock import patch

import pandas as pd

from engine.aura_flow_setup_router import route_aura_flow_setups


class TestAuraFlowSetupRouter(unittest.TestCase):

    def setUp(self):
        self.reaction = {
            "status": "M15_REACTION_CONFIRMED",
            "direction": "BEARISH",
            "m15_sweep": "BUY_SIDE",
            "m15_sweep_close_time": pd.Timestamp("2025-01-01 10:15"),
        }
        self.m1 = pd.DataFrame({
            "time": pd.to_datetime([
                "2025-01-01 10:14",
                "2025-01-01 10:15",
                "2025-01-01 10:16",
                "2025-01-01 10:17",
            ]),
            "mss": [None, None, "BEARISH", None],
            "bos": [None, None, None, "BEARISH"],
        })

    @patch("engine.aura_flow_setup_router.detect_h4_m15_reaction")
    @patch("engine.aura_flow_setup_router.detect_m15_fvg_liquidity_setup")
    def test_direct_path_uses_reaction_sweep_without_another_m15_mss(
        self, mock_fvg, mock_reaction
    ):
        mock_reaction.return_value = self.reaction
        mock_fvg.return_value = {"status": "WAIT_FOR_M15_MSS"}
        result = route_aura_flow_setups(
            pd.DataFrame(), pd.DataFrame(), self.m1,
            current_time=pd.Timestamp("2025-01-01 10:18")
        )
        self.assertEqual(result["status"], "AURA_FLOW_SETUP_CONFIRMED")
        self.assertEqual(result["setup"], "DIRECT_M15_SWEEP")
        self.assertEqual(len(result["m1_sequence_data"]), 3)
        mock_fvg.assert_called_once()

    @patch("engine.aura_flow_setup_router.detect_h4_m15_reaction")
    @patch("engine.aura_flow_setup_router.detect_m15_fvg_liquidity_setup")
    def test_m1_candle_closing_at_sweep_close_is_excluded(
        self, mock_fvg, mock_reaction
    ):
        mock_reaction.return_value = self.reaction
        mock_fvg.return_value = {"status": "WAIT_FOR_M15_MSS"}
        m1 = self.m1.iloc[:3].copy()
        result = route_aura_flow_setups(
            pd.DataFrame(), pd.DataFrame(), m1,
            current_time=pd.Timestamp("2025-01-01 10:17")
        )
        self.assertNotEqual(result["status"], "AURA_FLOW_SETUP_CONFIRMED")
        self.assertEqual(result["status"], "WAIT_FOR_M15_MSS")

    @patch("engine.aura_flow_setup_router.detect_h4_m15_reaction")
    @patch("engine.aura_flow_setup_router.detect_m15_fvg_liquidity_setup")
    def test_fvg_path_starts_m1_only_after_second_m15_sweep(
        self, mock_fvg, mock_reaction
    ):
        mock_reaction.return_value = self.reaction
        mock_fvg.return_value = {
            "status": "M15_SETUP_CONFIRMED",
            "sweep_close_time": pd.Timestamp("2025-01-01 10:17"),
        }
        m1 = pd.DataFrame({
            "time": pd.to_datetime([
                "2025-01-01 10:16",
                "2025-01-01 10:17",
                "2025-01-01 10:18",
                "2025-01-01 10:19",
            ]),
            "mss": [None, None, "BEARISH", None],
            "bos": [None, None, None, "BEARISH"],
        })
        result = route_aura_flow_setups(
            pd.DataFrame(), pd.DataFrame(), m1,
            current_time=pd.Timestamp("2025-01-01 10:20")
        )
        self.assertEqual(result["status"], "AURA_FLOW_SETUP_CONFIRMED")
        self.assertEqual(result["setup"], "M15_FVG_LIQUIDITY")
        self.assertEqual(
            result["m1_sequence_data"]["time"].iloc[0],
            pd.Timestamp("2025-01-01 10:17")
        )
        mock_fvg.assert_called_once()


if __name__ == "__main__":
    unittest.main()
