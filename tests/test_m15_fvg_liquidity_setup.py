import unittest

import pandas as pd

from engine.m15_fvg_liquidity_setup import detect_m15_fvg_liquidity_setup


class TestM15FvgLiquiditySetup(unittest.TestCase):

    def test_requires_h4_reaction_first(self):
        result = detect_m15_fvg_liquidity_setup(
            pd.DataFrame(), "BEARISH", h4_reaction_confirmed=False
        )
        self.assertEqual(result["status"], "WAIT_FOR_H4_REACTION")

    def test_waits_for_m15_data(self):
        result = detect_m15_fvg_liquidity_setup(
            pd.DataFrame(), "BEARISH", h4_reaction_confirmed=True
        )
        self.assertEqual(result["status"], "WAIT_FOR_M15_DATA")

    def test_rejects_invalid_direction(self):
        result = detect_m15_fvg_liquidity_setup(
            pd.DataFrame(), "SIDEWAYS", h4_reaction_confirmed=True
        )
        self.assertEqual(result["status"], "INVALID_DIRECTION")


if __name__ == "__main__":
    unittest.main()
