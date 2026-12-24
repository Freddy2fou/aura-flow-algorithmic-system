import unittest
import pandas as pd

from engine.aura_price_action import (
    _last_bos_setup,
    detect_m3_wedge_breakout,
    generate_aura_price_action_signal,
)


class TestAuraPriceAction(unittest.TestCase):
    def test_requires_sufficient_structure_history(self):
        frame = pd.DataFrame({
            "time": pd.date_range("2025-01-01", periods=8, freq="4h"),
            "open": [1.0] * 8, "high": [2.0] * 8,
            "low": [0.5] * 8, "close": [1.0] * 8,
        })
        self.assertIsNone(_last_bos_setup(frame, "BULLISH"))

    def test_m3_wedge_requires_minimum_history(self):
        frame = pd.DataFrame({
            "time": pd.date_range("2025-01-01", periods=20, freq="3min"),
            "open": [1.0] * 20, "high": [2.0] * 20,
            "low": [0.5] * 20, "close": [1.0] * 20,
        })
        self.assertIsNone(detect_m3_wedge_breakout(frame, "BULLISH"))

    def test_signal_waits_for_all_timeframes(self):
        self.assertIsNone(generate_aura_price_action_signal({
            "H4": pd.DataFrame(), "M15": pd.DataFrame(), "M3": pd.DataFrame()
        }, pd.Timestamp("2025-01-01")))


if __name__ == "__main__":
    unittest.main()
