
# AURA FLOW — Multi-Timeframe Tests V5

import unittest
import pandas as pd

from engine.market_structure import detect_market_structure

from engine.multi_timeframe import (
    prepare_timeframe,
    prepare_all_timeframes,
    prepare_timeframes_at
)


def make_data(periods, start="2026-01-01 22:00"):
    return pd.DataFrame({
        "time": pd.date_range(start, periods=periods, freq="min"),
        "open": range(100, 100 + periods),
        "high": range(102, 102 + periods),
        "low": range(99, 99 + periods),
        "close": range(101, 101 + periods)
    })


class TestMultiTimeframe(unittest.TestCase):

    def test_m1_keeps_original_candles(self):
        self.assertEqual(
            len(prepare_timeframe(make_data(240), "M1")), 240
        )

    def test_m15_only_complete_candles(self):
        result = prepare_timeframe(make_data(31), "M15")
        self.assertEqual(len(result), 2)
        self.assertEqual(result.iloc[0]["open"], 100)
        self.assertEqual(result.iloc[0]["high"], 116)
        self.assertEqual(result.iloc[0]["low"], 99)
        self.assertEqual(result.iloc[0]["close"], 115)

    def test_h4_only_complete_candles(self):
        result = prepare_timeframe(make_data(241), "H4")
        self.assertEqual(len(result), 1)
        self.assertEqual(result.iloc[0]["open"], 100)
        self.assertEqual(result.iloc[0]["high"], 341)
        self.assertEqual(result.iloc[0]["low"], 99)
        self.assertEqual(result.iloc[0]["close"], 340)

    def test_prepare_all_timeframes(self):
        result = prepare_all_timeframes(make_data(240))
        self.assertEqual(len(result["M1"]), 240)
        self.assertEqual(len(result["M15"]), 16)
        self.assertEqual(len(result["H4"]), 1)

    def test_no_future_m15_candle_is_used(self):
        result = prepare_timeframes_at(
            make_data(31), "2026-01-01 22:13"
        )
        self.assertEqual(len(result["M15"]), 0)

    def test_completed_m15_candle_becomes_available(self):
        result = prepare_timeframes_at(
            make_data(31), "2026-01-01 22:14"
        )
        self.assertEqual(len(result["M15"]), 1)

    def test_no_future_h4_candle_is_used(self):
        result = prepare_timeframes_at(
            make_data(241), "2026-01-02 01:58"
        )
        self.assertEqual(len(result["H4"]), 0)

    def test_completed_h4_candle_becomes_available(self):
        result = prepare_timeframes_at(
            make_data(241), "2026-01-02 01:59"
        )
        self.assertEqual(len(result["H4"]), 1)

    def test_precomputed_timeframes_match_causal_prefix(self):
        data = make_data(481)
        prepared = prepare_all_timeframes(data)
        expected = prepare_timeframes_at(data.iloc[:241], data.iloc[240]["time"])
        actual = prepare_timeframes_at(
            data.iloc[:241],
            data.iloc[240]["time"],
            prepared_timeframes=prepared
        )

        for timeframe in ("H4", "M15", "M1"):
            # H4/M15 now carry precomputed causal structure columns.
            # Their OHLC/time values must remain identical to the ordinary
            # causal-prefix preparation; structure equivalence is tested
            # separately against detect_market_structure.
            base_columns = list(expected[timeframe].columns)
            pd.testing.assert_frame_equal(
                actual[timeframe][base_columns].reset_index(drop=True),
                expected[timeframe][base_columns].reset_index(drop=True)
            )

    def test_m1_structure_resets_at_data_gap(self):
        data = make_data(30)
        data.loc[15:, "time"] = (
            data.loc[15:, "time"] + pd.Timedelta(minutes=5)
        )
        prepared = prepare_all_timeframes(data)
        actual = prepared["M1_STRUCTURED"].iloc[15:]
        expected = detect_market_structure(data.iloc[15:])
        self.assertEqual(
            prepared["M1_STRUCTURED"].iloc[0]["structure_segment"], 0
        )
        self.assertEqual(
            prepared["M1_STRUCTURED"].iloc[15]["structure_segment"], 1
        )

        pd.testing.assert_series_equal(
            actual["swing_high"].reset_index(drop=True),
            expected["swing_high"].reset_index(drop=True)
        )
        pd.testing.assert_series_equal(
            actual["swing_low"].reset_index(drop=True),
            expected["swing_low"].reset_index(drop=True)
        )
        pd.testing.assert_series_equal(
            actual["mss"].reset_index(drop=True),
            expected["mss"].reset_index(drop=True)
        )
        pd.testing.assert_series_equal(
            actual["bos"].reset_index(drop=True),
            expected["bos"].reset_index(drop=True)
        )

    def test_precomputed_m1_structure_matches_causal_prefix(self):
        data = make_data(481)
        prepared = prepare_all_timeframes(data)
        actual = prepare_timeframes_at(
            data.iloc[:241],
            data.iloc[240]["time"],
            prepared_timeframes=prepared
        )["M1_STRUCTURED"]
        expected = prepare_all_timeframes(
            data.iloc[:241]
        )["M1_STRUCTURED"]

        pd.testing.assert_frame_equal(
            actual.reset_index(drop=True),
            expected.reset_index(drop=True)
        )

    def test_precomputed_timeframes_exclude_future_bars(self):
        data = make_data(481)
        prepared = prepare_all_timeframes(data)
        result = prepare_timeframes_at(
            data.iloc[:14],
            "2026-01-01 22:13",
            prepared_timeframes=prepared
        )
        self.assertEqual(len(result["M15"]), 0)
        self.assertEqual(len(result["M1"]), 14)

    def test_m15_rejects_missing_minute(self):
        data = make_data(31).drop(index=7).reset_index(drop=True)
        result = prepare_timeframe(data, "M15")
        self.assertEqual(len(result), 1)
        self.assertEqual(
            result.iloc[0]["time"],
            pd.Timestamp("2026-01-01 22:15")
        )

    def test_h4_rejects_missing_minute(self):
        data = make_data(241).drop(index=100).reset_index(drop=True)
        result = prepare_timeframe(data, "H4")
        self.assertEqual(len(result), 0)

    def test_h4_keeps_complete_candle_after_gap(self):
        data = make_data(481).drop(index=100).reset_index(drop=True)
        result = prepare_timeframe(data, "H4")
        self.assertEqual(len(result), 1)
        self.assertEqual(
            result.iloc[0]["time"],
            pd.Timestamp("2026-01-02 02:00")
        )

    def test_h4_summer_time_alignment(self):
        data = make_data(241, "2026-07-01 17:00")
        result = prepare_timeframe(data, "H4")
        self.assertEqual(len(result), 1)
        self.assertEqual(
            result.iloc[0]["time"],
            pd.Timestamp("2026-07-01 17:00")
        )

    def test_h4_winter_time_alignment(self):
        data = make_data(241, "2026-01-01 18:00")
        result = prepare_timeframe(data, "H4")
        self.assertEqual(len(result), 1)
        self.assertEqual(
            result.iloc[0]["time"],
            pd.Timestamp("2026-01-01 18:00")
        )


if __name__ == "__main__":
    unittest.main()
