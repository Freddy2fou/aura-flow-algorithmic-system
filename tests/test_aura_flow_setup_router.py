import unittest
from unittest.mock import patch

import pandas as pd

from engine.aura_flow_setup_router import route_aura_flow_setups


class TestAuraFlowSetupRouter(unittest.TestCase):
    def setUp(self):
        self.reaction = {
            "status": "H4_REACTION_CONFIRMED",
            "direction": "BEARISH",
            "h4_reaction_close_time": pd.Timestamp("2025-01-01 10:00"),
        }
        self.m1 = pd.DataFrame({
            "time": pd.to_datetime([
                "2025-01-01 10:00", "2025-01-01 10:01",
                "2025-01-01 10:02", "2025-01-01 10:03",
            ]),
            "mss": [None, "BEARISH", None, None],
            "bos": [None, None, None, "BEARISH"],
        })

    @patch("engine.aura_flow_setup_router.validate_m1_sweep_mss_bos_sequence", return_value=True)
    @patch("engine.aura_flow_setup_router.detect_h4_m15_reaction")
    @patch("engine.aura_flow_setup_router.detect_m15_fvg_liquidity_setup")
    @patch("engine.aura_flow_setup_router.detect_m15_direct_sweep")
    def test_direct_path_needs_no_m15_mss(self, direct, fvg, reaction, m1_valid):
        reaction.return_value = self.reaction
        fvg.return_value = {"status": "WAIT_FOR_M15_MSS"}
        direct.return_value = {
            "status": "M15_DIRECT_SWEEP_CONFIRMED",
            "sweep_close_time": pd.Timestamp("2025-01-01 10:01"),
        }
        result = route_aura_flow_setups(
            pd.DataFrame(), pd.DataFrame(), self.m1,
            current_time=pd.Timestamp("2025-01-01 10:04"),
        )
        self.assertEqual(result["status"], "AURA_FLOW_SETUP_CONFIRMED")
        self.assertEqual(result["setup"], "DIRECT_M15_SWEEP")
        direct.assert_called_once()

    @patch("engine.aura_flow_setup_router.detect_h4_m15_reaction")
    @patch("engine.aura_flow_setup_router.detect_m15_fvg_liquidity_setup")
    @patch("engine.aura_flow_setup_router.detect_m15_direct_sweep")
    def test_m1_candle_closing_at_sweep_close_is_excluded(
        self, direct, fvg, reaction
    ):
        reaction.return_value = self.reaction
        fvg.return_value = {"status": "WAIT_FOR_M15_MSS"}
        direct.return_value = {
            "status": "M15_DIRECT_SWEEP_CONFIRMED",
            "sweep_close_time": pd.Timestamp("2025-01-01 10:03"),
        }
        result = route_aura_flow_setups(
            pd.DataFrame(), pd.DataFrame(), self.m1.iloc[:3],
            current_time=pd.Timestamp("2025-01-01 10:03"),
        )
        self.assertNotEqual(result["status"], "AURA_FLOW_SETUP_CONFIRMED")

    @patch("engine.aura_flow_setup_router.validate_m1_sweep_mss_bos_sequence", return_value=True)
    @patch("engine.aura_flow_setup_router.detect_h4_m15_reaction")
    @patch("engine.aura_flow_setup_router.detect_m15_fvg_liquidity_setup")
    @patch("engine.aura_flow_setup_router.detect_m15_direct_sweep")
    def test_fvg_path_starts_m1_after_second_m15_sweep(
        self, direct, fvg, reaction, m1_valid
    ):
        reaction.return_value = self.reaction
        fvg.return_value = {
            "status": "M15_SETUP_CONFIRMED",
            "sweep_close_time": pd.Timestamp("2025-01-01 10:02"),
        }
        m1 = pd.DataFrame({
            "time": pd.to_datetime([
                "2025-01-01 10:01", "2025-01-01 10:02",
                "2025-01-01 10:03", "2025-01-01 10:04",
            ]),
            "mss": [None, "BEARISH", None, None],
            "bos": [None, None, None, "BEARISH"],
        })
        result = route_aura_flow_setups(
            pd.DataFrame(), pd.DataFrame(), m1,
            current_time=pd.Timestamp("2025-01-01 10:05"),
        )
        self.assertEqual(result["status"], "AURA_FLOW_SETUP_CONFIRMED")
        self.assertEqual(result["setup"], "M15_FVG_LIQUIDITY")
        self.assertEqual(result["m1_sequence_data"]["time"].iloc[0],
                         pd.Timestamp("2025-01-01 10:02"))
        direct.assert_not_called()


if __name__ == "__main__":
    unittest.main()
