import unittest
from unittest.mock import patch

import pandas as pd

from engine.aura_price_action import (
    _first_zone_touch, _last_bos_setup, _last_bos_mss_setup, _select_h4_context,
    reset_aura_price_action_cache, detect_m3_wedge_breakout,
)
from engine.backtest_runner import run_backtest
from run_aura_price_backtest import advance_pending_breakout


class TestAuraPriceActionRules(unittest.TestCase):
    def test_bullish_bos_keeps_both_fibonacci_qualified_support_levels(self):
        frame = pd.DataFrame({
            "time": pd.date_range("2025-01-01", periods=12, freq="4h"),
            "open": [100.0, 100.0, 100.0, 100.0, 100.0, 100.0,
                     100.0, 101.0, 100.0, 100.0, 100.0, 100.0],
            "high": [105.0, 106.0, 107.0, 108.0, 109.0, 110.0,
                     111.0, 112.0, 130.0, 128.0, 127.0, 126.0],
            "low": [98.0, 97.0, 96.0, 95.0, 94.0, 93.0,
                    90.0, 94.0, 100.0, 105.0, 108.0, 110.0],
            "close": [100.0, 100.0, 100.0, 100.0, 100.0, 100.0,
                      100.0, 99.0, 100.0, 100.0, 100.0, 100.0],
        })
        structure = pd.DataFrame({
            "bos": [None] * 8 + ["BULLISH"] + [None] * 3
        })
        swings = pd.DataFrame({
            "swing_high": [False, False, False, True] + [False] * 6 + [True, False],
            "swing_low": [False] * 6 + [True] + [False] * 5,
        })
        with patch(
            "engine.aura_price_action.detect_market_structure",
            return_value=structure,
        ), patch(
            "engine.aura_price_action.detect_swings",
            return_value=swings,
        ):
            setup = _last_bos_setup(frame, "BULLISH")

        self.assertIsNotNone(setup)
        self.assertEqual(
            {zone["source"] for zone in setup["zones"]},
            {"BROKEN_RESISTANCE", "BOS_ORIGIN_SWING_CANDLE"},
        )
        origin_zone = next(
            zone for zone in setup["zones"]
            if zone["source"] == "BOS_ORIGIN_SWING_CANDLE"
        )
        self.assertEqual((origin_zone["bottom"], origin_zone["top"]), (90.0, 111.0))
        self.assertEqual(setup["fib_equilibrium"], 108.5)
        self.assertEqual(setup["impulse_extreme_position"], 10)


    def test_bearish_mss_setup_keeps_pre_bos_and_pre_mss_highs(self):
        frame = pd.DataFrame({
            "time": pd.date_range("2025-01-01", periods=16, freq="4h"),
            "open": [100.0] * 16,
            "high": [104.0, 105.0, 106.0, 110.0, 105.0, 104.0,
                     108.0, 112.0, 115.0, 120.0, 116.0, 113.0,
                     111.0, 108.0, 106.0, 104.0],
            "low": [99.0, 98.0, 97.0, 96.0, 90.0, 94.0,
                    100.0, 103.0, 105.0, 107.0, 106.0, 104.0,
                    102.0, 100.0, 98.0, 96.0],
            "close": [100.0] * 16,
        })
        bos = [None] * 16
        mss = [None] * 16
        bos[6] = "BULLISH"
        mss[13] = "BEARISH"
        structure = pd.DataFrame({"bos": bos, "mss": mss})
        swings = pd.DataFrame({
            "swing_high": [False, False, False, True, False, False,
                           False, False, False, True, False, False,
                           False, False, False, False],
            "swing_low": [False, False, False, False, True] + [False] * 11,
        })
        with patch(
            "engine.aura_price_action.detect_market_structure",
            return_value=structure,
        ), patch(
            "engine.aura_price_action.detect_swings",
            return_value=swings,
        ):
            setup = _last_bos_mss_setup(frame, "BEARISH")

        self.assertIsNotNone(setup)
        self.assertEqual(setup["setup_type"], "BOS_THEN_MSS_REVERSAL")
        self.assertEqual(setup["bos_position"], 6)
        self.assertEqual(setup["mss_position"], 13)
        # Fibonacci is anchored to the BOS impulse (last structural low
        # before BOS -> old high broken by BOS), not the later pre-MSS high.
        self.assertEqual(setup["premium_discount_boundary"], 100.0)
        self.assertTrue(all(zone["fib_side"] == "PREMIUM" for zone in setup["zones"]))
        self.assertEqual(
            {zone["source"] for zone in setup["zones"]},
            {"PRE_BOS_SWING_HIGH", "PRE_MSS_SWING_HIGH"},
        )
        self.assertEqual(
            {zone["level"] for zone in setup["zones"]},
            {110.0, 120.0},
        )

    def test_bullish_mss_setup_uses_bos_impulse_for_discount_boundary(self):
        frame = pd.DataFrame({
            "time": pd.date_range("2025-01-01", periods=16, freq="4h"),
            "open": [100.0] * 16,
            "high": [110.0, 108.0, 106.0, 105.0, 104.0, 103.0,
                     102.0, 100.0, 98.0, 96.0, 94.0, 92.0,
                     90.0, 92.0, 94.0, 96.0],
            "low": [96.0, 95.0, 94.0, 93.0, 90.0, 94.0,
                    88.0, 86.0, 84.0, 82.0, 80.0, 78.0,
                    76.0, 78.0, 80.0, 82.0],
            "close": [100.0] * 16,
        })
        bos = [None] * 16
        mss = [None] * 16
        bos[6] = "BEARISH"
        mss[13] = "BULLISH"
        structure = pd.DataFrame({"bos": bos, "mss": mss})
        swings = pd.DataFrame({
            "swing_low": [False, False, False, True, False, False,
                          False, False, False, True, False, False,
                          False, False, False, False],
            "swing_high": [False, False, False, False, True] + [False] * 11,
        })
        with patch(
            "engine.aura_price_action.detect_market_structure",
            return_value=structure,
        ), patch(
            "engine.aura_price_action.detect_swings",
            return_value=swings,
        ):
            setup = _last_bos_mss_setup(frame, "BULLISH")

        self.assertIsNotNone(setup)
        # BOS leg: old broken low 93 -> last structural high 104;
        # both pre-BOS and pre-MSS support candidates are in Discount.
        self.assertEqual(setup["premium_discount_boundary"], 98.5)
        self.assertEqual(
            {zone["source"] for zone in setup["zones"]},
            {"PRE_BOS_SWING_LOW", "PRE_MSS_SWING_LOW"},
        )
        self.assertTrue(all(zone["fib_side"] == "DISCOUNT" for zone in setup["zones"]))

    def test_mss_zone_retest_must_happen_after_mss(self):
        data = pd.DataFrame({
            "time": pd.date_range("2025-01-01", periods=5, freq="15min"),
            "high": [111.0, 112.0, 113.0, 114.0, 115.0],
            "low": [109.0, 110.0, 111.0, 112.0, 113.0],
            "close": [110.0, 111.0, 112.0, 113.0, 114.0],
        })
        setup = {
            "bos_position": 0,
            "mss_position": 2,
            "zones": [{
                "source": "PRE_MSS_SWING_HIGH",
                "level": 110.0, "bottom": 110.0, "top": 110.0,
            }],
        }
        self.assertIsNone(_first_zone_touch(data, setup, 15))

    def test_later_opposite_bos_invalidates_old_h4_direction(self):
        frame = pd.DataFrame({
            "time": pd.date_range("2025-01-01", periods=12, freq="4h"),
            "high": [110.0] * 12,
            "low": [90.0] * 12,
            "close": [100.0] * 12,
        })
        structure = pd.DataFrame({
            "bos": [None] * 6 + ["BULLISH"] + [None] * 2
                   + ["BEARISH"] + [None] * 2
        })
        swings = pd.DataFrame({
            "swing_high": [False, False, True] + [False] * 9,
            "swing_low": [False, False, False, True] + [False] * 8,
        })
        with patch(
            "engine.aura_price_action.detect_market_structure",
            return_value=structure,
        ), patch(
            "engine.aura_price_action.detect_swings",
            return_value=swings,
        ):
            self.assertIsNone(_last_bos_setup(frame, "BULLISH"))


    def test_h4_zone_path_activates_after_either_qualified_h4_level_is_retested(self):
        h4 = pd.DataFrame({
            "time": pd.date_range("2025-01-01", periods=3, freq="4h"),
            "high": [110.0, 106.0, 106.0],
            "low": [100.0, 104.0, 104.0],
            "close": [108.0, 105.0, 105.0],
        })
        setup = {
            "direction": "BULLISH",
            "bos_position": 0,
            "bos_time": pd.Timestamp("2025-01-01 00:00"),
            "zones": [
                {"source": "BROKEN_RESISTANCE", "level": 105.0,
                 "bottom": 105.0, "top": 105.0},
                {"source": "BOS_ORIGIN_SWING_CANDLE", "level": 101.0,
                 "bottom": 100.0, "top": 102.0},
            ],
        }
        context = _select_h4_context(h4, setup)
        self.assertEqual(context["path"], "H4_M15_ALIGNED_INSIDE_H4_ZONE")
        self.assertEqual(
            context["m15_start_time"], pd.Timestamp("2025-01-01 08:00")
        )
        self.assertEqual(
            [zone["source"] for zone in context["h4_touch"]["zones"]],
            ["BROKEN_RESISTANCE"],
        )

    def test_h4_context_uses_current_price_not_stale_h4_close(self):
        h4 = pd.DataFrame({
            "time": pd.date_range("2025-01-01", periods=3, freq="4h"),
            "high": [110.0, 101.0, 106.0],
            "low": [100.0, 99.0, 104.0],
            "close": [108.0, 100.0, 105.0],
        })
        setup = {
            "direction": "BULLISH",
            "bos_position": 0,
            "bos_time": pd.Timestamp("2025-01-01 00:00"),
            "zones": [
                {"source": "BROKEN_RESISTANCE", "level": 105.0,
                 "bottom": 105.0, "top": 105.0},
                {"source": "BOS_ORIGIN_SWING_CANDLE", "level": 100.0,
                 "bottom": 99.0, "top": 101.0},
            ],
        }

        inside = _select_h4_context(h4, setup, current_price=100.0)
        outside = _select_h4_context(h4, setup, current_price=103.0)

        self.assertEqual(inside["path"], "H4_M15_ALIGNED_INSIDE_H4_ZONE")
        self.assertEqual(outside["path"], "H4_ZONE_RETEST_THEN_M15_SETUP")

    def test_h4_zone_retest_starts_m15_analysis_even_if_price_has_left_zone(self):
        h4 = pd.DataFrame({
            "time": pd.date_range("2025-01-01", periods=3, freq="4h"),
            "high": [110.0, 106.0, 103.0],
            "low": [100.0, 104.0, 97.0],
            "close": [108.0, 105.0, 99.0],
        })
        setup = {
            "direction": "BULLISH",
            "bos_position": 0,
            "bos_time": pd.Timestamp("2025-01-01 00:00"),
            "zones": [
                {"source": "BROKEN_RESISTANCE", "level": 105.0,
                 "bottom": 105.0, "top": 105.0},
                {"source": "BOS_ORIGIN_SWING_CANDLE", "level": 95.0,
                 "bottom": 94.0, "top": 96.0},
            ],
        }
        context = _select_h4_context(h4, setup)
        self.assertEqual(context["path"], "H4_ZONE_RETEST_THEN_M15_SETUP")
        self.assertIsNotNone(context["h4_touch"])
        self.assertEqual(
            context["m15_start_time"], pd.Timestamp("2025-01-01 08:00")
        )

    def test_zone_touch_can_be_either_of_the_two_saved_levels(self):
        data = pd.DataFrame({
            "time": pd.date_range("2025-01-01", periods=5, freq="15min"),
            "high": [110.0, 108.0, 104.0, 101.0, 106.0],
            "low": [105.0, 104.0, 103.0, 99.0, 102.0],
            "close": [108.0, 106.0, 105.0, 100.0, 104.0],
        })
        setup = {
            "bos_position": 1,
            "zones": [
                {"source": "BROKEN_RESISTANCE", "level": 105.0,
                 "bottom": 105.0, "top": 105.0},
                {"source": "BOS_ORIGIN_SWING_CANDLE", "level": 100.0,
                 "bottom": 99.0, "top": 101.0},
            ],
        }
        touch = _first_zone_touch(data, setup, 15)
        self.assertEqual(touch["position"], 3)
        self.assertEqual(
            [zone["source"] for zone in touch["zones"]],
            ["BOS_ORIGIN_SWING_CANDLE"],
        )
        self.assertEqual(
            touch["close_time"],
            pd.Timestamp("2025-01-01 01:00:00"),
        )

    def test_latest_zone_touch_is_selected_for_m15_retests(self):
        data = pd.DataFrame({
            "time": pd.date_range("2025-01-01", periods=6, freq="15min"),
            "high": [110.0, 108.0, 104.0, 101.0, 106.0, 107.0],
            "low": [105.0, 104.0, 103.0, 99.0, 102.0, 104.0],
            "close": [108.0, 106.0, 105.0, 100.0, 104.0, 105.0],
        })
        setup = {
            "bos_position": 1,
            "zones": [
                {"source": "BROKEN_RESISTANCE", "level": 105.0,
                 "bottom": 105.0, "top": 105.0},
                {"source": "BOS_ORIGIN_SWING_CANDLE", "level": 100.0,
                 "bottom": 99.0, "top": 101.0},
            ],
        }
        latest_touch = _first_zone_touch(data, setup, 15, latest=True)
        self.assertEqual(latest_touch["position"], 5)
        self.assertEqual(latest_touch["close_time"], pd.Timestamp("2025-01-01 01:30:00"))

    def test_entry_uses_first_valid_confirmation_and_waits_if_first_fails(self):
        pending = {
            "signal": {
                "signal": "BUY", "direction": "BUY", "stop_loss": 99.0,
                "structural_target": 107.0, "_breakout_reference": 102.0,
                "_breakout_line": 102.0, "_breakout_line_slope": -0.1,
                "diagnostics": {"strategy": "AURA_PRICE_ACTION"},
            },
            "elapsed_m3_closes": 0,
        }
        first = pd.DataFrame([{"time": pd.Timestamp("2025-01-01 00:03"),
                               "high": 102.2, "low": 100.0, "close": 101.8}])
        second = pd.DataFrame([{"time": pd.Timestamp("2025-01-01 00:06"),
                                "high": 103.0, "low": 101.0, "close": 102.5}])
        result_one = advance_pending_breakout(
            pending, first, pd.DataFrame([{"close": 101.8}]),
            pd.Timestamp("2025-01-01 00:06")
        )
        self.assertIsNone(result_one)
        self.assertEqual(pending["elapsed_m3_closes"], 1)
        result_two = advance_pending_breakout(
            pending, second, pd.DataFrame([{"close": 102.5}]),
            pd.Timestamp("2025-01-01 00:09")
        )
        self.assertEqual(result_two["entry_price"], 102.5)
        self.assertEqual(result_two["entry_timing"], "FIRST_VALID_M3_CLOSE_AFTER_BREAKOUT")
        self.assertEqual(result_two["diagnostics"]["m3_completed_candles_after_breakout"], 2)

    def test_entry_uses_first_post_breakout_candle_when_valid(self):
        pending = {
            "signal": {
                "signal": "BUY", "direction": "BUY", "stop_loss": 99.0,
                "structural_target": 107.0, "_breakout_reference": 102.0,
                "_breakout_line": 102.0, "_breakout_line_slope": -0.1,
            },
            "elapsed_m3_closes": 0,
        }
        candle = pd.DataFrame([{"time": pd.Timestamp("2025-01-01 00:03"),
                                "high": 103.0, "low": 101.0, "close": 102.5}])
        result = advance_pending_breakout(
            pending, candle, pd.DataFrame([{"close": 102.5}]),
            pd.Timestamp("2025-01-01 00:06")
        )
        self.assertEqual(result["entry_price"], 102.5)
        self.assertEqual(result["diagnostics"]["m3_completed_candles_after_breakout"], 1)

    def test_pending_entry_is_cancelled_if_stop_is_hit_before_entry(self):
        pending = {
            "signal": {
                "direction": "BUY", "signal": "BUY",
                "stop_loss": 99.0, "structural_target": 107.0,
                "_breakout_reference": 101.0,
            },
            "elapsed_m3_closes": 0,
        }
        invalidating = pd.DataFrame([{
            "high": 102.0, "low": 98.9, "close": 100.0,
        }])
        result = advance_pending_breakout(
            pending,
            invalidating,
            pd.DataFrame([{"close": 100.0}]),
            pd.Timestamp("2025-01-01 00:06"),
        )
        self.assertIsNone(result)
        self.assertIsNone(pending["signal"])
        self.assertEqual(pending["elapsed_m3_closes"], 0)

    def test_runner_uses_explicit_second_m3_close_price_and_time(self):
        data = pd.DataFrame([
            {"time": "2025-01-01 00:02", "open": 100.0, "high": 100.1, "low": 99.9, "close": 100.0},
            {"time": "2025-01-01 00:03", "open": 101.0, "high": 101.2, "low": 100.8, "close": 101.0},
            {"time": "2025-01-01 00:04", "open": 101.0, "high": 104.0, "low": 100.9, "close": 103.0},
        ])

        def signal_function(index, history):
            if index == 0:
                return {
                    "signal": "BUY",
                    "entry_price": 100.5,
                    "entry_time": "2025-01-01T00:03:00",
                    "entry_timing": "SECOND_M3_CLOSE_AFTER_BREAKOUT",
                    "stop_loss": 99.5,
                    "structural_target": 103.5,
                }
            return None

        results = run_backtest(data, signal_function)
        trade = results["trades"][0]
        self.assertAlmostEqual(trade["entry"], 100.5)
        self.assertEqual(trade["entry_time"], "2025-01-01T00:03:00")
        self.assertEqual(
            trade["entry_timing"], "SECOND_M3_CLOSE_AFTER_BREAKOUT"
        )


    def test_historical_structure_is_computed_once_for_repeated_m3_decisions(self):
        reset_aura_price_action_cache()
        frame = pd.DataFrame({
            "time": pd.date_range("2025-01-01", periods=12, freq="4h"),
            "open": [100.0, 100.0, 100.0, 100.0, 100.0, 100.0,
                     100.0, 101.0, 100.0, 100.0, 100.0, 100.0],
            "high": [105.0, 106.0, 107.0, 108.0, 109.0, 110.0,
                     111.0, 112.0, 130.0, 128.0, 127.0, 126.0],
            "low": [98.0, 97.0, 96.0, 95.0, 94.0, 93.0,
                    90.0, 94.0, 100.0, 105.0, 108.0, 110.0],
            "close": [100.0, 100.0, 100.0, 100.0, 100.0, 100.0,
                      100.0, 99.0, 100.0, 100.0, 100.0, 100.0],
        })
        structure = pd.DataFrame({
            "bos": [None] * 8 + ["BULLISH"] + [None] * 3
        })
        swings = pd.DataFrame({
            "swing_high": [False, False, False, True] + [False] * 6 + [True, False],
            "swing_low": [False] * 6 + [True] + [False] * 5,
        })
        with patch(
            "engine.aura_price_action.detect_market_structure",
            return_value=structure,
        ) as structure_detector, patch(
            "engine.aura_price_action.detect_swings",
            return_value=swings,
        ) as swing_detector:
            first = _last_bos_setup(frame, "BULLISH")
            second = _last_bos_setup(frame.copy(), "BULLISH")

        self.assertIsNotNone(first)
        self.assertEqual(first, second)
        self.assertEqual(structure_detector.call_count, 1)
        self.assertEqual(swing_detector.call_count, 1)
        reset_aura_price_action_cache()


    def test_m3_bullish_wedge_accepts_two_confirmed_highs_and_two_lows(self):
        frame = pd.DataFrame({
            "time": pd.date_range("2025-01-01", periods=30, freq="3min"),
            "open": [90.0] * 30,
            "high": [95.0] * 30,
            "low": [80.0] * 30,
            "close": [90.0] * 30,
        })
        frame.loc[10, "high"] = 110.0
        frame.loc[20, "high"] = 100.0
        frame.loc[10, "low"] = 90.0
        frame.loc[20, "low"] = 85.0
        frame.loc[28, "close"] = 90.0
        frame.loc[29, ["open", "close"]] = [91.0, 92.0]
        frame.loc[29, "high"] = 93.0
        frame.loc[29, "low"] = 90.0

        swing_data = pd.DataFrame({
            "swing_high": [False] * 30,
            "swing_low": [False] * 30,
        })
        swing_data.loc[[10, 20], "swing_high"] = True
        swing_data.loc[[10, 20], "swing_low"] = True

        with patch(
            "engine.aura_price_action.detect_swings",
            return_value=swing_data,
        ):
            wedge = detect_m3_wedge_breakout(frame, "BULLISH")

        self.assertIsNotNone(wedge)
        self.assertEqual(wedge["wedge_type"], "DESCENDING")
        self.assertAlmostEqual(wedge["upper_line"], 91.0)
        self.assertAlmostEqual(wedge["lower_line"], 80.5)

    def test_m3_wedge_rejects_fewer_than_two_highs_or_two_lows(self):
        frame = pd.DataFrame({
            "time": pd.date_range("2025-01-01", periods=30, freq="3min"),
            "open": [90.0] * 30, "high": [95.0] * 30,
            "low": [80.0] * 30, "close": [90.0] * 30,
        })
        swing_data = pd.DataFrame({
            "swing_high": [False] * 30,
            "swing_low": [False] * 30,
        })
        swing_data.loc[10, "swing_high"] = True
        swing_data.loc[[10, 20], "swing_low"] = True
        with patch(
            "engine.aura_price_action.detect_swings",
            return_value=swing_data,
        ):
            self.assertIsNone(detect_m3_wedge_breakout(frame, "BULLISH"))


if __name__ == "__main__":
    unittest.main()
