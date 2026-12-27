import unittest
from unittest.mock import patch

import pandas as pd

from engine.aura_flow_unified import (
    _latest_event,
    evaluate_aura_flow_context,
)


def _bars(time):
    return pd.DataFrame({
        "time": [pd.Timestamp(time)],
        "high": [101.0],
        "low": [99.0],
        "close": [100.0],
    })


def _m1():
    return pd.DataFrame({
        "time": [
            pd.Timestamp("2025-01-01 04:16:00"),
            pd.Timestamp("2025-01-01 04:17:00"),
        ],
        "high": [101.0, 102.0],
        "low": [99.0, 100.0],
        "close": [100.5, 101.5],
        "mss": ["BULLISH", None],
        "bos": [None, "BULLISH"],
    })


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

    def test_inside_h4_requires_sweep_then_m15_mss_then_m1_confirmation(self):
        h4_zone = {
            "bottom": 99.0, "top": 101.0,
            "touch_close_time": pd.Timestamp("2025-01-01 04:00:00"),
        }
        m15_zone = {
            "bottom": 99.0, "top": 101.0,
            "touch_close_time": pd.Timestamp("2025-01-01 04:15:00"),
        }
        sweep = {
            "status": "M15_DIRECT_SWEEP_CONFIRMED",
            "setup": "DIRECT_M15_SWEEP",
            "direction": "BULLISH",
            "sweep_position": 0,
            "sweep_close_time": pd.Timestamp("2025-01-01 04:15:00"),
            "swept_level": 99.0,
            "sweep_close": 100.0,
        }
        m15_structure = pd.DataFrame({
            "mss": [None, "BULLISH"],
            "bos": [None, None],
        })
        with patch(
            "engine.aura_flow_unified._latest_event",
            return_value=({"position": 0, "type": "BOS", "direction": "BULLISH"}, pd.DataFrame()),
        ), patch(
            "engine.aura_flow_unified._build_pois",
            side_effect=[[h4_zone], [m15_zone]],
        ), patch(
            "engine.aura_flow_unified.detect_m15_direct_sweep",
            return_value=sweep,
        ), patch(
            "engine.aura_flow_unified.detect_market_structure",
            return_value=m15_structure,
        ):
            result = evaluate_aura_flow_context(
                _bars("2025-01-01 00:00:00"),
                pd.DataFrame({
                    "time": pd.to_datetime(["2025-01-01 04:00:00", "2025-01-01 04:15:00"]),
                    "high": [102.0, 102.0], "low": [98.0, 98.0], "close": [100.0, 100.0],
                }),
                _m1(),
                current_price=100.0,
                current_time=pd.Timestamp("2025-01-01 05:00:00"),
            )

        self.assertEqual(result["status"], "AURA_FLOW_ENTRY_READY")
        self.assertTrue(result["price_in_h4_zone"])
        self.assertEqual(result["scenario"], "H4_M15_ALIGNED_INSIDE_ZONE")
        self.assertEqual(result["m15_structure"]["type"], "MSS")
        self.assertEqual(result["m15_sweep"]["status"], "M15_DIRECT_SWEEP_CONFIRMED")
    def test_inside_h4_rejects_opposed_m15_after_sweep(self):
        h4_zone = {
            "bottom": 99.0, "top": 101.0,
            "touch_close_time": pd.Timestamp("2025-01-01 04:00:00"),
        }
        sweep = {
            "status": "M15_DIRECT_SWEEP_CONFIRMED",
            "sweep_position": 0,
            "sweep_close_time": pd.Timestamp("2025-01-01 04:15:00"),
            "swept_level": 99.0,
        }
        structure = pd.DataFrame({
            "mss": [None, "BEARISH"],
            "bos": [None, None],
        })
        with patch(
            "engine.aura_flow_unified._latest_event",
            return_value=({"position": 0, "type": "BOS", "direction": "BULLISH"}, pd.DataFrame()),
        ), patch(
            "engine.aura_flow_unified._build_pois", return_value=[h4_zone]
        ), patch(
            "engine.aura_flow_unified.detect_m15_direct_sweep", return_value=sweep
        ), patch(
            "engine.aura_flow_unified.detect_market_structure", return_value=structure
        ):
            result = evaluate_aura_flow_context(
                _bars("2025-01-01 00:00:00"),
                pd.DataFrame({
                    "time": pd.to_datetime(["2025-01-01 04:00:00", "2025-01-01 04:15:00"]),
                    "high": [102.0, 102.0], "low": [98.0, 98.0], "close": [100.0, 100.0],
                }),
                _m1(),
                current_price=100.0,
                current_time=pd.Timestamp("2025-01-01 05:00:00"),
            )
        self.assertEqual(result["status"], "WAIT_FOR_M15_MSS_AFTER_SWEEP")
    def test_outside_h4_uses_aligned_m15_bos_and_same_m1_confirmation(self):
        m15_zone = {
            "bottom": 99.0, "top": 101.0,
            "touch_close_time": pd.Timestamp("2025-01-01 04:15:00"),
        }
        events = [
            ({"position": 0, "type": "BOS", "direction": "BULLISH"}, pd.DataFrame()),
            ({"position": 0, "type": "BOS", "direction": "BULLISH"}, pd.DataFrame()),
        ]
        with patch("engine.aura_flow_unified._latest_event", side_effect=events), \
             patch("engine.aura_flow_unified._build_pois",
                   side_effect=[[], [m15_zone]]):
            result = evaluate_aura_flow_context(
                _bars("2025-01-01 00:00:00"),
                _bars("2025-01-01 04:00:00"),
                _m1(),
                current_price=100.0,
                current_time=pd.Timestamp("2025-01-01 05:00:00"),
            )
        self.assertEqual(result["status"], "AURA_FLOW_ENTRY_READY")
        self.assertFalse(result["price_in_h4_zone"])
        self.assertEqual(result["scenario"], "H4_M15_ALIGNED_OUTSIDE_ZONE")

    def test_outside_h4_rejects_opposed_m15(self):
        events = [
            ({"position": 0, "type": "BOS", "direction": "BULLISH"}, pd.DataFrame()),
            (None, pd.DataFrame()),
        ]
        with patch("engine.aura_flow_unified._latest_event", side_effect=events), \
             patch("engine.aura_flow_unified._build_pois", return_value=[]):
            result = evaluate_aura_flow_context(
                _bars("2025-01-01 00:00:00"),
                _bars("2025-01-01 04:00:00"),
                _m1(),
                current_price=105.0,
                current_time=pd.Timestamp("2025-01-01 05:00:00"),
            )
        self.assertEqual(result["status"], "WAIT_FOR_ALIGNED_M15_BOS")

    def test_inside_context_ignores_m15_sweep_before_h4_zone_retest(self):
        m15 = pd.DataFrame({
            "time": pd.to_datetime(["2025-01-01 03:30:00", "2025-01-01 04:00:00"]),
            "high": [101.0, 101.0],
            "low": [99.0, 99.0],
            "close": [100.0, 100.0],
        })
        h4_zone = {
            "bottom": 99.0, "top": 101.0,
            "touch_close_time": pd.Timestamp("2025-01-01 04:00:00"),
        }
        seen = []

        def sweep_detector(data, *args, **kwargs):
            seen.append(data.copy())
            return {"status": "WAIT_FOR_M15_LIQUIDITY_SWEEP"}

        with patch(
            "engine.aura_flow_unified._latest_event",
            return_value=({"position": 0, "type": "BOS", "direction": "BULLISH"}, pd.DataFrame()),
        ), patch(
            "engine.aura_flow_unified._build_pois", return_value=[h4_zone]
        ), patch(
            "engine.aura_flow_unified.detect_m15_direct_sweep",
            side_effect=sweep_detector,
        ):
            result = evaluate_aura_flow_context(
                _bars("2025-01-01 00:00:00"), m15, _m1(),
                current_price=100.0,
                current_time=pd.Timestamp("2025-01-01 05:00:00"),
            )

        self.assertEqual(result["status"], "WAIT_FOR_M15_LIQUIDITY_SWEEP")
        self.assertEqual(
            seen[0]["time"].tolist(), [pd.Timestamp("2025-01-01 04:00:00")]
        )
    def test_outside_context_ignores_m15_bos_before_latest_h4_event(self):
        m15 = pd.DataFrame({
            "time": pd.to_datetime(["2025-01-01 03:30:00", "2025-01-01 04:00:00"]),
            "high": [101.0, 101.0],
            "low": [99.0, 99.0],
            "close": [100.0, 100.0],
        })
        seen = []

        def latest(data, **kwargs):
            seen.append(data.copy())
            position = 0 if len(seen) == 1 else 1
            return ({"position": position, "type": "BOS", "direction": "BULLISH"},
                    pd.DataFrame())

        with patch("engine.aura_flow_unified._latest_event", side_effect=latest), \
             patch("engine.aura_flow_unified._build_pois", return_value=[]):
            result = evaluate_aura_flow_context(
                _bars("2025-01-01 00:00:00"), m15, _m1(),
                current_price=105.0,
                current_time=pd.Timestamp("2025-01-01 05:00:00"),
            )

        self.assertEqual(result["status"], "WAIT_FOR_M15_ZONE_RETURN")
        self.assertEqual(
            seen[1]["time"].tolist(),
            [pd.Timestamp("2025-01-01 03:30:00"), pd.Timestamp("2025-01-01 04:00:00")],
        )

    def test_fvg_formed_on_structure_break_candle_is_kept(self):
        from engine.aura_flow_unified import _build_pois

        data = pd.DataFrame({
            "time": pd.date_range("2025-01-01 00:00:00", periods=5, freq="15min"),
            "high": [100.0, 101.0, 105.0, 110.0, 108.0],
            "low": [98.0, 97.0, 103.0, 102.0, 104.0],
            "close": [99.0, 100.0, 104.0, 108.0, 106.0],
        })
        event = {"position": 2, "type": "BOS", "direction": "BULLISH"}
        structure = {
            "status": "STRUCTURE_CONFIRMED",
            "direction": "BULLISH",
            "origin_level": 98.0,
            "fibonacci": {"low": 98.0, "high": 110.0, "equilibrium": 104.0},
        }
        fvg = {
            "type": "FVG", "direction": "BULLISH",
            "bottom": 101.0, "top": 103.0,
            "candle_position": 2,
        }
        with patch(
            "engine.aura_flow_unified.detect_latest_bos_mss",
            return_value=structure,
        ), patch(
            "engine.aura_flow_unified.detect_directional_fvgs",
            return_value=[fvg],
        ) as fvg_detector, patch(
            "engine.aura_flow_unified.detect_origin_sweep_reentry",
            return_value=None,
        ):
            zones = _build_pois(data, "BULLISH", event, 15, swing_lookback=1)
        self.assertEqual(len(zones), 1)
        self.assertEqual(zones[0]["source"], "FVG")
        self.assertEqual(zones[0]["candle_position"], 2)
        self.assertEqual(fvg_detector.call_args.args[2]["low"], 97.0)
        self.assertEqual(fvg_detector.call_args.args[2]["high"], 110.0)
        self.assertEqual(fvg_detector.call_args.args[2]["equilibrium"], 103.5)


    def test_inside_h4_sweep_without_m15_mss_is_rejected(self):
        h4_zone = {
            "bottom": 99.0, "top": 101.0,
            "touch_close_time": pd.Timestamp("2025-01-01 04:00:00"),
        }
        sweep = {
            "status": "M15_DIRECT_SWEEP_CONFIRMED",
            "setup": "DIRECT_M15_SWEEP",
            "direction": "BULLISH",
            "sweep_position": 0,
            "sweep_close_time": pd.Timestamp("2025-01-01 04:15:00"),
            "swept_level": 99.0,
            "sweep_close": 100.0,
        }
        no_mss = pd.DataFrame({
            "mss": [None, None],
            "bos": [None, None],
        })
        with patch(
            "engine.aura_flow_unified._latest_event",
            return_value=({"position": 0, "type": "BOS", "direction": "BULLISH"}, pd.DataFrame()),
        ), patch(
            "engine.aura_flow_unified._build_pois", return_value=[h4_zone]
        ), patch(
            "engine.aura_flow_unified.detect_m15_direct_sweep", return_value=sweep
        ), patch(
            "engine.aura_flow_unified.detect_market_structure", return_value=no_mss
        ):
            result = evaluate_aura_flow_context(
                _bars("2025-01-01 00:00:00"),
                pd.DataFrame({
                    "time": pd.to_datetime(["2025-01-01 04:00:00", "2025-01-01 04:15:00"]),
                    "high": [102.0, 102.0], "low": [98.0, 98.0], "close": [100.0, 100.0],
                }),
                _m1(),
                current_price=100.0,
                current_time=pd.Timestamp("2025-01-01 05:00:00"),
            )
        self.assertEqual(result["status"], "WAIT_FOR_M15_MSS_AFTER_SWEEP")
    def test_inside_h4_mss_before_sweep_does_not_qualify(self):
        h4_zone = {
            "bottom": 99.0, "top": 101.0,
            "touch_close_time": pd.Timestamp("2025-01-01 04:00:00"),
        }
        sweep = {
            "status": "M15_DIRECT_SWEEP_CONFIRMED",
            "sweep_position": 0,
            "sweep_close_time": pd.Timestamp("2025-01-01 04:15:00"),
            "swept_level": 99.0,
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
            "engine.aura_flow_unified.detect_m15_direct_sweep", return_value=sweep
        ), patch(
            "engine.aura_flow_unified.detect_market_structure", return_value=structure
        ):
            result = evaluate_aura_flow_context(
                _bars("2025-01-01 00:00:00"),
                pd.DataFrame({
                    "time": pd.to_datetime(["2025-01-01 04:00:00", "2025-01-01 04:15:00"]),
                    "high": [102.0, 102.0], "low": [98.0, 98.0], "close": [100.0, 100.0],
                }),
                _m1(),
                current_price=100.0,
                current_time=pd.Timestamp("2025-01-01 05:00:00"),
            )
        self.assertEqual(result["status"], "WAIT_FOR_M15_MSS_AFTER_SWEEP")


if __name__ == "__main__":
    unittest.main()
