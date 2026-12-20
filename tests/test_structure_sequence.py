
# AURA FLOW — Structure Sequence Tests
# Version 1.0.0

import unittest
import pandas as pd

from engine.structure_sequence import validate_mss_bos_sequence


class TestStructureSequence(unittest.TestCase):

    def test_valid_bullish_sequence(self):
        data = pd.DataFrame({
            "mss": [None, "BULLISH", None, None],
            "bos": [None, None, None, "BULLISH"]
        })

        self.assertTrue(
            validate_mss_bos_sequence(data, "BULLISH")
        )

    def test_valid_bearish_sequence(self):
        data = pd.DataFrame({
            "mss": [None, "BEARISH", None],
            "bos": [None, None, "BEARISH"]
        })

        self.assertTrue(
            validate_mss_bos_sequence(data, "BEARISH")
        )

    def test_completed_sequence_remains_valid_after_neutral_candles(self):
        data = pd.DataFrame({
            "mss": [None, "BULLISH", None, None, None],
            "bos": [None, None, None, "BULLISH", None]
        })
        self.assertTrue(validate_mss_bos_sequence(data, "BULLISH"))

    def test_new_mss_after_bos_requires_a_new_bos(self):
        data = pd.DataFrame({
            "mss": [None, "BULLISH", None, "BULLISH", None],
            "bos": [None, None, "BULLISH", None, None]
        })
        self.assertFalse(validate_mss_bos_sequence(data, "BULLISH"))

    def test_bos_before_mss_is_rejected(self):
        data = pd.DataFrame({
            "mss": [None, None, "BULLISH"],
            "bos": ["BULLISH", None, None]
        })

        self.assertFalse(
            validate_mss_bos_sequence(data, "BULLISH")
        )

    def test_same_candle_mss_and_bos_is_rejected(self):
        data = pd.DataFrame({
            "mss": ["BULLISH", None],
            "bos": ["BULLISH", None]
        })

        self.assertFalse(
            validate_mss_bos_sequence(data, "BULLISH")
        )

    def test_opposite_mss_cancels_sequence(self):
        data = pd.DataFrame({
            "mss": ["BULLISH", "BEARISH", None],
            "bos": [None, None, "BULLISH"]
        })

        self.assertFalse(
            validate_mss_bos_sequence(data, "BULLISH")
        )

    def test_invalid_direction_is_rejected(self):
        data = pd.DataFrame({
            "mss": [None],
            "bos": [None]
        })

        with self.assertRaises(ValueError):
            validate_mss_bos_sequence(data, "SIDEWAYS")


if __name__ == "__main__":
    unittest.main()
