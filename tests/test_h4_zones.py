
import unittest
import pandas as pd

from engine.h4_zones import detect_h4_zones


class TestH4Zones(unittest.TestCase):

    def test_bullish_fvg(self):
        data = pd.DataFrame({
            "high": [10, 11, 12],
            "low": [9, 10, 11],
            "close": [9.5, 10.5, 11.5]
        })
        zones = detect_h4_zones(data)
        fvg = [z for z in zones if z["type"] == "H4_FVG"]

        self.assertEqual(len(fvg), 1)
        self.assertEqual(fvg[0]["bottom"], 10)
        self.assertEqual(fvg[0]["top"], 11)

    def test_bearish_fvg(self):
        data = pd.DataFrame({
            "high": [11, 10, 9],
            "low": [10, 9, 8],
            "close": [10.5, 9.5, 8.5]
        })
        zones = detect_h4_zones(data)
        fvg = [z for z in zones if z["type"] == "H4_FVG"]

        self.assertEqual(len(fvg), 1)
        self.assertEqual(fvg[0]["bottom"], 9)
        self.assertEqual(fvg[0]["top"], 10)

    def test_high_sweep(self):
        data = pd.DataFrame({
            "high": [10, 12, 11, 13],
            "low": [9, 9, 9, 9],
            "close": [9.5, 11, 10, 11]
        })
        zones = detect_h4_zones(data, swing_lookback=1)
        sweeps = [z for z in zones if z["type"] == "H4_HIGH_SWEEP"]

        self.assertEqual(len(sweeps), 1)
        self.assertEqual(sweeps[0]["bottom"], 12)
        self.assertEqual(sweeps[0]["top"], 13)

    def test_low_sweep(self):
        data = pd.DataFrame({
            "high": [11, 11, 11, 11],
            "low": [9, 8, 9, 7],
            "close": [10, 9, 10, 9]
        })
        zones = detect_h4_zones(data, swing_lookback=1)
        sweeps = [z for z in zones if z["type"] == "H4_LOW_SWEEP"]

        self.assertEqual(len(sweeps), 1)
        self.assertEqual(sweeps[0]["bottom"], 7)
        self.assertEqual(sweeps[0]["top"], 8)

    def test_missing_columns(self):
        data = pd.DataFrame({
            "high": [10, 11, 12],
            "low": [9, 10, 11]
        })
        with self.assertRaises(ValueError):
            detect_h4_zones(data)

    def test_invalid_high_low(self):
        data = pd.DataFrame({
            "high": [10, 8, 12],
            "low": [9, 9, 11],
            "close": [9.5, 9, 11.5]
        })
        with self.assertRaises(ValueError):
            detect_h4_zones(data)


if __name__ == "__main__":
    unittest.main()
