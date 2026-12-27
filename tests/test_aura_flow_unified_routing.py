import unittest
from unittest.mock import patch

import pandas as pd

from engine.aura_flow_unified import (
    _latest_event,
    _latest_inside_m15_event,
    evaluate_aura_flow_context,
)


def _bars(time):
    return pd.DataFrame({
        "time": [pd.Timestamp(time)],
        "high": [101.0],
        "low": [99.0],
        "close": [100.0],
    })


def _m1(confirmed=True):
    return pd.DataFrame({
        "time": pd.to_datetime(["2025-01-01 04:16:00", "2025-01-01 04:17:00"]),
        "high": [101.0, 102.0],
        "low": [99.0, 100.0],
        "close": [100.5, 101.5],
        "mss": ["BULLISH", None] if confirmed else [None, None],
        "bos": [None, "BULLISH"] if confirmed else [None, None],
    })


def _inside_frames():
    m15 = pd.DataFrame({
        "time": pd.to_datetime(["2025-01-01 04:00:00", "2025-01-01 04:15:00"]),
        "high": [102.0, 102.0],
        "low": [98.0, 98.0],
        "close": [100.0, 100.0],
    })
    h4_zone = {
        "bottom": 99.0, "top": 101.0,
        "touch_close_time": pd.Timestamp("2025-01-01 04:00:00"),
    }
    m15_zone = {
        "bottom": 99.0, "top": 101.0,
        "touch_close_time": pd.Timestamp("2025-01-01 04:15:00"),
    }
    return m15, h4_zone, m15_zone


class TestAuraFlowUnifiedRouting(unittest.TestCase):
    def test_latest_event_rejects_opposite_structure(self):
        structure = pd.DataFrame({
            "mss": [None, "BEARISH"],
            "bos": ["BULLISH", None],
        })
        with patch(
            "engine.aura_flow_unified.detect_market_structure",
            return_value=structure,
        ):
            event, _ = _latest_event(
                _bars("2025-01-01 00:00:00"), direction="BULLISH"
            )
        self.assertIsNone(event)

    def test_inside_h4_accepts_aligned_m15_mss_then_m1_confirmation(self):
        m15, h4_zone, m15_zone = _inside_frames()
        structure = pd.DataFrame({
            "mss": ["BULLISH", None],
            "bos": [None, None],
        })
        with patch(
            "engine.aura_flow_unified._latest_event",
            return_value=({"position": 0, "type": "BOS", "direction": "BULLISH"}, pd.DataFrame()),
        ), patch(
            "engine.aura_flow_unified._build_pois",
            side_effect=[[h4_zone], [m15_zone]],
        ), patch(
            "engine.aura_flow_unified.detect_market_structure",
            return_value=structure,
        ):
            result = evaluate_aura_flow_context(
                _bars("2025-01-01 00:00:00"), m15, _m1(),
                current_price=100.0,
                current_time=pd.Timestamp("2025-01-01 05:00:00"),
            )
        self.assertEqual(result["status"], "AURA_FLOW_ENTRY_READY")
        self.assertTrue(result["price_in_h4_zone"])
        self.assertEqual(result["m15_structure"]["type"], "MSS")
        self.assertEqual(result["scenario"], "H4_M15_ALIGNED_INSIDE_ZONE")

    def test_inside_h4_accepts_distinct_bos_after_aligned_mss(self):
        m15, h4_zone, m15_zone = _inside_frames()
        structure = pd.DataFrame({
            "mss": ["BULLISH", None],
            "bos": [None, "BULLISH"],
        })
        with patch(
            "engine.aura_flow_unified._latest_event",
            return_value=({"position": 0, "type": "BOS", "direction": "BULLISH"}, pd.DataFrame()),
        ), patch(
            "engine.aura_flow_unified._build_pois",
            side_effect=[[h4_zone], [m15_zone]],
        ), patch(
            "engine.aura_flow_unified.detect_market_structure",
            return_value=structure,
        ):
            result = evaluate_aura_flow_context(
                _bars("2025-01-01 00:00:00"), m15, _m1(),
                current_price=100.0,
                current_time=pd.Timestamp("2025-01-01 05:00:00"),
            )
        self.assertEqual(result["status"], "AURA_FLOW_ENTRY_READY")
        self.assertEqual(result["m15_structure"]["type"], "BOS")

    def test_inside_h4_rejects_bos_without_prior_mss(self):
        m15, h4_zone, _ = _inside_frames()
        structure = pd.DataFrame({
            "mss": [None, None],
            "bos": [None, "BULLISH"],
        })
        with patch(
            "engine.aura_flow_unified._latest_event",
            return_value=({"position": 0, "type": "BOS", "direction": "BULLISH"}, pd.DataFrame()),
        ), patch(
            "engine.aura_flow_unified._build_pois", return_value=[h4_zone]
        ), patch(
            "engine.aura_flow_unified.detect_market_structure",
            return_value=structure,
        ):
            result = evaluate_aura_flow_context(
                _bars("2025-01-01 00:00:00"), m15, _m1(),
                current_price=100.0,
                current_time=pd.Timestamp("2025-01-01 05:00:00"),
            )
        self.assertEqual(result["status"], "WAIT_FOR_M15_MSS_OR_BOS_AFTER_H4_ZONE")

    def test_inside_h4_rejects_opposite_latest_m15_structure(self):
        m15, h4_zone, _ = _inside_frames()
        structure = pd.DataFrame({
            "mss": ["BULLISH", None],
            "bos": [None, "BEARISH"],
        })
        with patch(
            "engine.aura_flow_unified._latest_event",
            return_value=({"position": 0, "type": "BOS", "direction": "BULLISH"}, pd.DataFrame()),
        ), patch(
            "engine.aura_flow_unified._build_pois", return_value=[h4_zone]
        ), patch(
            "engine.aura_flow_unified.detect_market_structure",
            return_value=structure,
        ):
            result = evaluate_aura_flow_context(
                _bars("2025-01-01 00:00:00"), m15, _m1(),
                current_price=100.0,
                current_time=pd.Timestamp("2025-01-01 05:00:00"),
            )
        self.assertEqual(result["status"], "WAIT_FOR_M15_MSS_OR_BOS_AFTER_H4_ZONE")

    def test_inside_h4_does_not_accept_m15_event_before_h4_zone_reaction(self):
        m15 = pd.DataFrame({
            "time": pd.to_datetime(["2025-01-01 03:30:00", "2025-01-01 04:00:00"]),
            "high": [101.0, 101.0],
            "low": [99.0, 99.0],
            "close": [100.0, 100.0],
        })
        h4_zone = {
            "bottom": 99.0, "top": 101.0,
            "touch_close_time": pd.Timestamp("2025-01-01 04:15:00"),
        }
        structure = pd.DataFrame({
            "mss": ["BULLISH", None],
            "bos": [None, None],
        })
        with patch(
            "engine.aura_flow_unified._latest_event",
            return_value=({"position": 0, "type": "BOS", "direction": "BULLISH"}, pd.DataFrame()),
        ), patch(
            "engine.aura_flow_unified._build_pois", return_value=[h4_zone]
        ), patch(
            "engine.aura_flow_unified.detect_market_structure",
            return_value=structure,
        ):
            result = evaluate_aura_flow_context(
                _bars("2025-01-01 00:00:00"), m15, _m1(),
                current_price=100.0,
                current_time=pd.Timestamp("2025-01-01 05:00:00"),
            )
        self.assertEqual(result["status"], "WAIT_FOR_M15_STRUCTURE_AFTER_H4_ZONE")

    def test_m15_bos_requires_prior_distinct_mss(self):
        frame = pd.DataFrame({
            "time": pd.to_datetime(["2025-01-01 04:00:00", "2025-01-01 04:15:00"]),
            "close_time": pd.to_datetime(["2025-01-01 04:15:00", "2025-01-01 04:30:00"]),
            "high": [101.0, 102.0], "low": [99.0, 100.0], "close": [100.0, 101.0],
        })
        structure = pd.DataFrame({
            "mss": ["BULLISH", None],
            "bos": [None, "BULLISH"],
        })
        with patch(
            "engine.aura_flow_unified.detect_market_structure",
            return_value=structure,
        ):
            event = _latest_inside_m15_event(
                frame, "BULLISH", pd.Timestamp("2025-01-01 04:00:00")
            )
        self.assertEqual(event["type"], "BOS")
        self.assertEqual(event["position"], 1)

    def test_outside_h4_uses_aligned_m15_bos_and_m1_confirmation(self):
        m15_zone = {
            "bottom": 99.0, "top": 101.0,
            "touch_close_time": pd.Timestamp("2025-01-01 04:15:00"),
        }
        events = [
            ({"position": 0, "type": "BOS", "direction": "BULLISH"}, pd.DataFrame()),
            ({"position": 0, "type": "BOS", "direction": "BULLISH"}, pd.DataFrame()),
        ]
        with patch("engine.aura_flow_unified._latest_event", side_effect=events), \
             patch("engine.aura_flow_unified._build_pois", side_effect=[[], [m15_zone]]):
            result = evaluate_aura_flow_context(
                _bars("2025-01-01 00:00:00"), _bars("2025-01-01 04:00:00"), _m1(),
                current_price=100.0,
                current_time=pd.Timestamp("2025-01-01 05:00:00"),
            )
        self.assertEqual(result["status"], "AURA_FLOW_ENTRY_READY")
        self.assertFalse(result["price_in_h4_zone"])
        self.assertEqual(result["scenario"], "H4_M15_ALIGNED_OUTSIDE_ZONE")

    def test_outside_h4_selects_latest_aligned_bos_even_if_a_later_mss_is_aligned(self):
        m15_zone = {
            "bottom": 99.0, "top": 101.0,
            "touch_close_time": pd.Timestamp("2025-01-01 04:15:00"),
        }
        events = [
            ({"position": 0, "type": "MSS", "direction": "BULLISH"}, pd.DataFrame()),
            ({"position": 0, "type": "BOS", "direction": "BULLISH"}, pd.DataFrame()),
        ]
        with patch("engine.aura_flow_unified._latest_event", side_effect=events) as latest, \
             patch("engine.aura_flow_unified._build_pois", side_effect=[[], [m15_zone]]):
            result = evaluate_aura_flow_context(
                _bars("2025-01-01 00:00:00"), _bars("2025-01-01 04:00:00"), _m1(),
                current_price=100.0,
                current_time=pd.Timestamp("2025-01-01 05:00:00"),
            )
        self.assertEqual(result["status"], "AURA_FLOW_ENTRY_READY")
        self.assertEqual(latest.call_args_list[1].kwargs["event_type"], "BOS")

    def test_outside_h4_rejects_opposed_m15(self):
        events = [
            ({"position": 0, "type": "BOS", "direction": "BULLISH"}, pd.DataFrame()),
            (None, pd.DataFrame()),
        ]
        with patch("engine.aura_flow_unified._latest_event", side_effect=events), \
             patch("engine.aura_flow_unified._build_pois", return_value=[]):
            result = evaluate_aura_flow_context(
                _bars("2025-01-01 00:00:00"), _bars("2025-01-01 04:00:00"), _m1(),
                current_price=105.0,
                current_time=pd.Timestamp("2025-01-01 05:00:00"),
            )
        self.assertEqual(result["status"], "WAIT_FOR_ALIGNED_M15_BOS")

    def test_inside_h4_requires_m1_mss_then_distinct_bos(self):
        m15, h4_zone, m15_zone = _inside_frames()
        structure = pd.DataFrame({
            "mss": ["BULLISH", None],
            "bos": [None, None],
        })
        with patch(
            "engine.aura_flow_unified._latest_event",
            return_value=({"position": 0, "type": "BOS", "direction": "BULLISH"}, pd.DataFrame()),
        ), patch(
            "engine.aura_flow_unified._build_pois",
            side_effect=[[h4_zone], [m15_zone]],
        ), patch(
            "engine.aura_flow_unified.detect_market_structure",
            return_value=structure,
        ):
            result = evaluate_aura_flow_context(
                _bars("2025-01-01 00:00:00"), m15, _m1(confirmed=False),
                current_price=100.0,
                current_time=pd.Timestamp("2025-01-01 05:00:00"),
            )
        self.assertEqual(result["status"], "WAIT_FOR_M1_MSS_THEN_BOS")


if __name__ == "__main__":
    unittest.main()
