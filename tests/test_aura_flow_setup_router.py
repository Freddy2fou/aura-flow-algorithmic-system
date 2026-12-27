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
            "open": [10, 10, 10, 10],
            "high": [11, 12, 11, 11],
            "low": [9, 8, 9, 8],
            "close": [10, 9, 10, 9],
            "mss": [None, None, "BEARISH", None],
            "bos": [None, None, None, "BEARISH"],
        })
        self.sweep_frame = pd.DataFrame({
            "liquidity_sweep": [None, "BUY_SIDE", None, None],
            "swept_level": [None, 11.5, None, None],
        })

    @patch("engine.aura_flow_setup_router.detect_h4_m15_reaction")
    @patch("engine.aura_flow_setup_router.detect_m15_mss_retracement_bos")
    @patch("engine.aura_flow_setup_router.detect_m15_mss_liquidity_setup")
    @patch("engine.aura_flow_setup_router.detect_m15_direct_sweep")
    def test_direct_path_needs_m1_mss_then_bos_but_no_m1_sweep(
        self, direct, mss_liquidity, continuation, reaction
    ):
        reaction.return_value = self.reaction
        continuation.return_value = {"status": "WAIT_FOR_M15_MSS"}
        mss_liquidity.return_value = {"status": "WAIT_FOR_M15_MSS"}
        direct.return_value = {
            "status": "M15_DIRECT_SWEEP_CONFIRMED",
            "sweep_close_time": pd.Timestamp("2025-01-01 10:02"),
        }
        result = route_aura_flow_setups(
            pd.DataFrame(), pd.DataFrame(), self.m1,
            current_time=pd.Timestamp("2025-01-01 10:04"),
        )
        self.assertEqual(result["status"], "AURA_FLOW_SETUP_CONFIRMED")
        self.assertEqual(result["setup"], "DIRECT_M15_SWEEP")
        self.assertEqual(
            result["m1_sequence_data"]["time"].iloc[0],
            pd.Timestamp("2025-01-01 10:02"),
        )

    @patch("engine.aura_flow_setup_router.detect_h4_m15_reaction")
    @patch("engine.aura_flow_setup_router.detect_m15_mss_retracement_bos")
    @patch("engine.aura_flow_setup_router.detect_m15_mss_liquidity_setup")
    @patch("engine.aura_flow_setup_router.detect_m15_direct_sweep")
    def test_mss_liquidity_path_does_not_require_fvg_or_m1_sweep(
        self, direct, mss_liquidity, continuation, reaction
    ):
        reaction.return_value = self.reaction
        continuation.return_value = {"status": "WAIT_FOR_M15_MSS"}
        mss_liquidity.return_value = {
            "status": "M15_MSS_LIQUIDITY_CONFIRMED",
            "sweep_close_time": pd.Timestamp("2025-01-01 10:01"),
        }
        direct.return_value = {"status": "WAIT_FOR_M15_LIQUIDITY_SWEEP"}
        result = route_aura_flow_setups(
            pd.DataFrame(), pd.DataFrame(), self.m1,
            current_time=pd.Timestamp("2025-01-01 10:04"),
        )
        self.assertEqual(result["status"], "AURA_FLOW_SETUP_CONFIRMED")
        self.assertEqual(result["setup"], "M15_MSS_LIQUIDITY")

    @patch("engine.aura_flow_setup_router.detect_h4_m15_reaction")
    @patch("engine.aura_flow_setup_router.detect_m15_mss_retracement_bos")
    @patch("engine.aura_flow_setup_router.detect_m15_mss_liquidity_setup")
    @patch("engine.aura_flow_setup_router.detect_m15_direct_sweep")
    def test_unmapped_continuation_is_diagnostic_only(
        self, direct, mss_liquidity, continuation, reaction
    ):
        reaction.return_value = self.reaction
        continuation.return_value = {
            "status": "M15_MSS_RETRACEMENT_BOS_CONFIRMED",
            "direction": "BEARISH",
        }
        mss_liquidity.return_value = {"status": "WAIT_FOR_M15_MSS"}
        direct.return_value = {"status": "WAIT_FOR_M15_LIQUIDITY_SWEEP"}
        result = route_aura_flow_setups(
            pd.DataFrame(), pd.DataFrame(), self.m1,
            current_time=pd.Timestamp("2025-01-01 10:04"),
        )
        self.assertNotEqual(result["status"], "AURA_FLOW_SETUP_CONFIRMED")
        self.assertEqual(
            result["setup_states"]["M15_MSS_BOS_FIB_M1"]["routing"],
            "DIAGNOSTIC_ONLY_UNMAPPED_SCENARIO",
        )

    @patch("engine.aura_flow_setup_router.detect_h4_m15_reaction")
    @patch("engine.aura_flow_setup_router.detect_m15_mss_retracement_bos")
    @patch("engine.aura_flow_setup_router.detect_m15_mss_liquidity_setup")
    @patch("engine.aura_flow_setup_router.detect_m15_direct_sweep")
    def test_m1_sequence_is_mandatory_after_direct_m15_sweep(
        self, direct, mss_liquidity, continuation, reaction
    ):
        reaction.return_value = self.reaction
        continuation.return_value = {"status": "WAIT_FOR_M15_MSS"}
        mss_liquidity.return_value = {"status": "WAIT_FOR_M15_MSS"}
        direct.return_value = {
            "status": "M15_DIRECT_SWEEP_CONFIRMED",
            "sweep_close_time": pd.Timestamp("2025-01-01 10:01"),
        }
        no_m1_structure = self.m1.copy()
        no_m1_structure["mss"] = None
        no_m1_structure["bos"] = None
        result = route_aura_flow_setups(
            pd.DataFrame(), pd.DataFrame(), no_m1_structure,
            current_time=pd.Timestamp("2025-01-01 10:04"),
        )
        self.assertNotEqual(result["status"], "AURA_FLOW_SETUP_CONFIRMED")


if __name__ == "__main__":
    unittest.main()
