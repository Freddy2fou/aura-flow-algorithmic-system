import unittest
from unittest.mock import patch

import pandas as pd

from engine.aura_flow_setup_router import (
    _closed_m1_sequence,
    route_aura_flow_setups,
)


class TestAuraFlowSetupRouter(unittest.TestCase):
    @patch("engine.aura_flow_setup_router._m1_confirms", return_value=True)
    @patch("engine.aura_flow_setup_router._closed_m1_sequence")
    @patch("engine.aura_flow_setup_router._m1_sweep_in_poi")
    @patch("engine.aura_flow_setup_router.detect_m15_entry_poi")
    @patch("engine.aura_flow_setup_router.detect_market_structure")
    @patch("engine.aura_flow_setup_router.detect_h4_m15_reaction")
    def test_d1_uses_mss_then_separate_entry_poi_without_m15_bos(
        self, reaction, structure, poi, sweep, sequence, confirms
    ):
        reaction.return_value = self.reaction
        m15 = pd.DataFrame({
            "time": pd.to_datetime(["2025-01-01 10:00", "2025-01-01 10:15"]),
            "high": [10.0, 11.0], "low": [9.0, 10.0], "close": [9.5, 10.5],
        })
        structure.return_value = pd.DataFrame({
            "mss": [None, "BEARISH"], "bos": [None, None],
        })
        poi.return_value = {
            "status": "M15_ENTRY_POI_RETESTED",
            "poi_zone": {"bottom": 10.0, "top": 10.5},
            "poi_retest_close_time": pd.Timestamp("2025-01-01 10:45"),
        }
        sweep.return_value = {
            "sweep_time": pd.Timestamp("2025-01-01 10:45"),
            "sweep_close_time": pd.Timestamp("2025-01-01 10:46"),
            "liquidity_side": "BUY_SIDE",
        }
        sequence.return_value = self.m1
        result = route_aura_flow_setups(
            pd.DataFrame(), m15, self.m1,
            current_time=pd.Timestamp("2025-01-01 10:50"), variant="D1",
        )
        self.assertEqual(result["status"], "AURA_FLOW_SETUP_CONFIRMED")
        self.assertEqual(result["setup"], "D1_M15_POI_M1")
        poi.assert_called_once()
        self.assertEqual(
            poi.call_args.kwargs["after_time"],
            pd.Timestamp("2025-01-01 10:30"),
        )

    @patch("engine.aura_flow_setup_router._m1_confirms", return_value=True)
    @patch("engine.aura_flow_setup_router._closed_m1_sequence")
    @patch("engine.aura_flow_setup_router._m1_sweep_in_poi")
    @patch("engine.aura_flow_setup_router.detect_m15_entry_poi")
    @patch("engine.aura_flow_setup_router.detect_m15_mss_retracement_bos")
    @patch("engine.aura_flow_setup_router.detect_h4_m15_reaction")
    def test_d2_searches_new_poi_only_after_m15_bos(
        self, reaction, continuation, poi, sweep, sequence, confirms
    ):
        reaction.return_value = self.reaction
        bos_close = pd.Timestamp("2025-01-01 11:00")
        continuation.return_value = {
            "status": "M15_MSS_RETRACEMENT_BOS_CONFIRMED",
            "bos_close_time": bos_close,
            "mss_time": pd.Timestamp("2025-01-01 10:15"),
            "retracement_time": pd.Timestamp("2025-01-01 10:30"),
        }
        poi.return_value = {
            "status": "M15_ENTRY_POI_RETESTED",
            "poi_zone": {"bottom": 10.0, "top": 10.5},
            "poi_retest_close_time": pd.Timestamp("2025-01-01 11:45"),
        }
        sweep.return_value = {
            "sweep_time": pd.Timestamp("2025-01-01 11:45"),
            "sweep_close_time": pd.Timestamp("2025-01-01 11:46"),
            "liquidity_side": "BUY_SIDE",
        }
        sequence.return_value = self.m1
        m15 = pd.DataFrame({
            "time": pd.to_datetime(["2025-01-01 10:00", "2025-01-01 10:15"]),
            "high": [10.0, 11.0], "low": [9.0, 10.0], "close": [9.5, 10.5],
        })
        result = route_aura_flow_setups(
            pd.DataFrame(), m15, self.m1,
            current_time=pd.Timestamp("2025-01-01 12:00"), variant="D2",
        )
        self.assertEqual(result["status"], "AURA_FLOW_SETUP_CONFIRMED")
        self.assertEqual(result["setup"], "D2_M15_POI_M1")
        self.assertEqual(poi.call_args.kwargs["after_time"], bos_close)

    @patch("engine.aura_flow_setup_router._m1_confirms", return_value=True)
    @patch("engine.aura_flow_setup_router._closed_m1_sequence")
    @patch("engine.aura_flow_setup_router._m1_sweep_in_poi")
    @patch("engine.aura_flow_setup_router.detect_m15_entry_poi")
    @patch("engine.aura_flow_setup_router.detect_h4_m15_reaction")
    def test_scenario_a_opposed_outside_does_not_require_h4_reaction(
        self, reaction, poi, sweep, sequence, confirms
    ):
        reaction.return_value = {"status": "WAIT_FOR_H4_ZONE_REACTION"}
        poi.return_value = {
            "status": "M15_ENTRY_POI_RETESTED",
            "poi_zone": {"bottom": 10.0, "top": 10.5},
            "poi_retest_close_time": pd.Timestamp("2025-01-01 10:45"),
        }
        sweep.return_value = {
            "sweep_time": pd.Timestamp("2025-01-01 10:45"),
            "sweep_close_time": pd.Timestamp("2025-01-01 10:46"),
            "liquidity_side": "SELL_SIDE",
        }
        sequence.return_value = self.m1
        result = route_aura_flow_setups(
            pd.DataFrame(), pd.DataFrame(), self.m1,
            current_time=pd.Timestamp("2025-01-01 10:50"),
            variant="A", direction_override="BULLISH",
            m15_event_close_time=pd.Timestamp("2025-01-01 10:30"),
        )
        self.assertEqual(result["status"], "AURA_FLOW_SETUP_CONFIRMED")
        self.assertEqual(
            result["setup"], "A_SCENARIO_OPPOSED_OUTSIDE_M15_POI_M1"
        )
        poi.assert_called_once()
        self.assertEqual(
            poi.call_args.kwargs["after_time"],
            pd.Timestamp("2025-01-01 10:30"),
        )

    def test_sequence_keeps_prior_ohlc_but_clears_prior_structure(self):
        data = pd.DataFrame({
            "time": pd.to_datetime([
                "2025-01-01 10:00", "2025-01-01 10:01",
                "2025-01-01 10:02",
            ]),
            "high": [10.0, 11.0, 12.0],
            "low": [9.0, 8.0, 7.0],
            "close": [9.5, 8.5, 7.5],
            "mss": ["BULLISH", None, "BEARISH"],
            "bos": [None, "BULLISH", None],
        })
        sequence = _closed_m1_sequence(
            data, pd.Timestamp("2025-01-01 10:02"),
            include_boundary=True, preserve_sweep_context=True,
        )
        self.assertEqual(len(sequence), 3)
        self.assertEqual(sequence.iloc[0]["high"], 10.0)
        self.assertIsNone(sequence.iloc[0]["mss"])
        self.assertIsNone(sequence.iloc[1]["bos"])
        self.assertEqual(sequence.iloc[2]["mss"], "BEARISH")

    def test_m1_sweep_boundary_can_be_included_for_sequence_validation(self):
        data = pd.DataFrame({
            "time": pd.to_datetime([
                "2025-01-01 10:00",
                "2025-01-01 10:01",
                "2025-01-01 10:02",
            ]),
            "high": [10.0, 11.0, 12.0],
            "low": [9.0, 8.0, 7.0],
            "close": [9.5, 8.5, 7.5],
        })
        boundary = pd.Timestamp("2025-01-01 10:02")
        exclusive = _closed_m1_sequence(data, boundary)
        inclusive = _closed_m1_sequence(
            data, boundary, include_boundary=True
        )
        self.assertEqual(len(exclusive), 1)
        self.assertEqual(len(inclusive), 2)
        self.assertEqual(
            exclusive.iloc[0]["time"],
            boundary,
        )
        self.assertEqual(
            inclusive.iloc[0]["time"],
            boundary - pd.Timedelta(minutes=1),
        )

    def test_b_and_c_run_aligned_continuation_without_h4_reaction(self):
        m15 = pd.DataFrame({
            "time": pd.to_datetime(["2025-01-01 10:00", "2025-01-01 10:15"]),
            "high": [10.0, 11.0], "low": [9.0, 10.0], "close": [9.5, 10.5],
        })
        no_reaction = {"status": "WAIT_FOR_H4_ZONE_REACTION"}
        for scenario in ("B", "C"):
            with self.subTest(scenario=scenario):
                with patch(
                    "engine.aura_flow_setup_router.detect_h4_m15_reaction",
                    return_value=no_reaction,
                ), patch(
                    "engine.aura_flow_setup_router.detect_m15_mss_retracement_bos",
                    return_value={"status": "WAIT_FOR_M15_BOS"},
                ) as continuation:
                    result = route_aura_flow_setups(
                        pd.DataFrame(), m15, self.m1,
                        current_time=pd.Timestamp("2025-01-01 10:50"),
                        variant=scenario, direction_override="BULLISH",
                    )
                self.assertEqual(result["status"], "WAIT_FOR_M15_BOS")
                self.assertIsNone(continuation.call_args.kwargs["after_time"])
                self.assertTrue(
                    continuation.call_args.kwargs["h4_reaction_confirmed"]
                )

    def test_d2_and_d3_still_wait_for_h4_reaction(self):
        no_reaction = {"status": "WAIT_FOR_H4_ZONE_REACTION"}
        for scenario in ("D2", "D3"):
            with self.subTest(scenario=scenario):
                with patch(
                    "engine.aura_flow_setup_router.detect_h4_m15_reaction",
                    return_value=no_reaction,
                ), patch(
                    "engine.aura_flow_setup_router.detect_m15_mss_retracement_bos"
                ) as continuation, patch(
                    "engine.aura_flow_setup_router.detect_m15_direct_sweep"
                ) as direct:
                    result = route_aura_flow_setups(
                        pd.DataFrame(), pd.DataFrame(), self.m1,
                        variant=scenario,
                    )
                self.assertEqual(result["status"], "WAIT_FOR_H4_ZONE_REACTION")
                continuation.assert_not_called()
                direct.assert_not_called()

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
            variant="D3", current_time=pd.Timestamp("2025-01-01 10:04"),
        )
        self.assertEqual(result["status"], "AURA_FLOW_SETUP_CONFIRMED")
        self.assertEqual(result["setup"], "D3_DIRECT_M15_SWEEP_M1")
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
            variant="D3", current_time=pd.Timestamp("2025-01-01 10:03"),
        )
        self.assertNotEqual(result["status"], "AURA_FLOW_SETUP_CONFIRMED")



if __name__ == "__main__":
    unittest.main()
