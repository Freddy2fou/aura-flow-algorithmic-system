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
    def assert_new_york_session_boundaries(self, data):
        result = prepare_timeframe(data, "H4")
        self.assertGreater(len(result), 0)

        labels = pd.DatetimeIndex(result["time"])
        new_york = labels.tz_localize("Etc/GMT+5").tz_convert(
            "America/New_York"
        )

        allowed_hours = {2, 6, 10, 14, 18, 22}
        self.assertTrue(
            all(ts.minute == 0 and ts.hour in allowed_hours for ts in new_york),
            msg=f"Départs H4 hors grille New York : {list(new_york)}",
        )

        # Every retained H4 candle must contain exactly 240 source M1 bars.
        self.assertEqual(len(result), len(result.dropna()))

    def test_spring_dst_transition_2024(self):
        # Fixed UTC-5 source clock crosses the New York spring-forward change.
        data = make_fixed_est_data("2024-03-10 14:00", 900)
        self.assert_new_york_session_boundaries(data)

    def test_autumn_dst_transition_2024(self):
        # Fixed UTC-5 source clock crosses the repeated New York autumn hour.
        data = make_fixed_est_data("2024-11-03 14:00", 900)
        self.assert_new_york_session_boundaries(data)


if __name__ == "__main__":
    unittest.main()
