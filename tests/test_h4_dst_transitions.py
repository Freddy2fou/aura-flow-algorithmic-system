import unittest

import pandas as pd

from engine.multi_timeframe import prepare_timeframe


def make_fixed_est_data(start, periods):
    times = pd.date_range(start, periods=periods, freq="min")
    return pd.DataFrame({
        "time": times,
        "open": 2300.0,
        "high": 2301.0,
        "low": 2299.0,
        "close": 2300.5,
    })


class TestH4DstTransitions(unittest.TestCase):
    def assert_transition_labels(self, data, expected_labels):
        result = prepare_timeframe(data, "H4")
        self.assertEqual(
            list(result["time"]),
            [pd.Timestamp(value) for value in expected_labels],
        )
        self.assertFalse(result[["open", "high", "low", "close"]].isna().any().any())

    def test_spring_dst_transition_2024(self):
        # HistData-style source timestamps remain fixed at UTC-5.
        # The New York wall-clock labels move forward after the DST switch.
        data = make_fixed_est_data("2024-03-10 14:00", 900)
        self.assert_transition_labels(
            data,
            [
                "2024-03-10 14:00",
                "2024-03-10 18:00",
                "2024-03-10 22:00",
            ],
        )

    def test_autumn_dst_transition_2024(self):
        # The fixed UTC-5 source clock and New York clock coincide after
        # the autumn transition; labels remain valid fixed-source timestamps.
        data = make_fixed_est_data("2024-11-03 14:00", 900)
        self.assert_transition_labels(
            data,
            [
                "2024-11-03 17:00",
                "2024-11-03 21:00",
                "2024-11-04 01:00",
            ],
        )

    def test_h4_candle_with_missing_minute_is_rejected_during_dst_window(self):
        data = make_fixed_est_data("2024-03-10 14:00", 900)
        data = data.drop(index=120).reset_index(drop=True)
        result = prepare_timeframe(data, "H4")
        self.assertEqual(len(result), 2)
        self.assertNotIn(pd.Timestamp("2024-03-10 14:00"), result["time"].tolist())


if __name__ == "__main__":
    unittest.main()
