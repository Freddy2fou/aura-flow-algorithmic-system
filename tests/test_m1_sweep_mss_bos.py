import unittest
import pandas as pd

from engine.structure_sequence import validate_m1_sweep_mss_bos_sequence


class TestM1SweepMssBosSequence(unittest.TestCase):
    def test_buy_requires_sell_side_sweep_before_mss_and_bos(self):
        data = pd.DataFrame({
            "high": [10, 9, 10, 9, 11, 12, 13],
            "low": [7, 5, 6, 4, 7, 8, 9],
            "close": [8, 6, 8, 6, 10, 11, 12],
            "mss": [None, None, None, None, "BULLISH", None, None],
            "bos": [None, None, None, None, None, None, "BULLISH"],
        })
        self.assertTrue(
            validate_m1_sweep_mss_bos_sequence(data, "BULLISH", swing_lookback=1)
        )

    def test_sell_requires_buy_side_sweep_before_mss_and_bos(self):
        data = pd.DataFrame({
            "high": [13, 15, 14, 16, 13, 12, 11],
            "low": [10, 11, 10, 11, 9, 8, 7],
            "close": [12, 14, 12, 14, 10, 9, 8],
            "mss": [None, None, None, None, "BEARISH", None, None],
            "bos": [None, None, None, None, None, None, "BEARISH"],
        })
        self.assertTrue(
            validate_m1_sweep_mss_bos_sequence(data, "BEARISH", swing_lookback=1)
        )

    def test_pre_poi_sweep_cannot_validate_post_poi_m1_sequence(self):
        data = pd.DataFrame({
            "time": pd.date_range("2025-01-01 10:00", periods=7, freq="min"),
            "high": [10, 9, 10, 9, 11, 12, 13],
            "low": [7, 5, 6, 4, 7, 8, 9],
            "close": [8, 6, 8, 6, 10, 11, 12],
            "mss": [None, None, None, None, "BULLISH", None, None],
            "bos": [None, None, None, None, None, None, "BULLISH"],
        })
        self.assertTrue(
            validate_m1_sweep_mss_bos_sequence(
                data, "BULLISH", swing_lookback=1,
                sweep_after_time=pd.Timestamp("2025-01-01 10:03"),
            )
        )
        self.assertFalse(
            validate_m1_sweep_mss_bos_sequence(
                data, "BULLISH", swing_lookback=1,
                sweep_after_time=pd.Timestamp("2025-01-01 10:04"),
            )
        )

    def test_mss_bos_without_directional_sweep_is_rejected(self):
        data = pd.DataFrame({
            "high": [10, 9, 10, 9, 11, 12, 13],
            "low": [7, 5, 6, 6, 7, 8, 9],
            "close": [8, 6, 8, 7, 10, 11, 12],
            "mss": [None, None, None, None, "BULLISH", None, None],
            "bos": [None, None, None, None, None, None, "BULLISH"],
        })
        self.assertFalse(
            validate_m1_sweep_mss_bos_sequence(data, "BULLISH", swing_lookback=1)
        )

    def test_sweep_after_mss_is_rejected(self):
        data = pd.DataFrame({
            "high": [10, 9, 10, 9, 11, 12, 13],
            "low": [7, 5, 6, 4, 7, 8, 9],
            "close": [8, 6, 8, 6, 10, 11, 12],
            "mss": [None, None, None, "BULLISH", None, None, None],
            "bos": [None, None, None, None, None, None, "BULLISH"],
        })
        self.assertFalse(
            validate_m1_sweep_mss_bos_sequence(data, "BULLISH", swing_lookback=1)
        )


if __name__ == "__main__":
    unittest.main()
