import unittest

from engine.scenario import determine_scenario, validate_scenario


class TestScenarioCompatibility(unittest.TestCase):
    def test_opposed_inside_zone_is_blocked(self):
        self.assertEqual(
            determine_scenario("BULLISH", "BEARISH", True),
            "NO_TRADE_H4_ZONE"
        )
        self.assertFalse(validate_scenario(
            "M15_INDEPENDENT",
            "BULLISH",
            "BEARISH",
            None,
            "BEARISH",
            "BEARISH",
            True,
            True,
            price_in_h4_zone=True
        ))

    def test_opposed_outside_zone_follows_m15(self):
        self.assertTrue(validate_scenario(
            "M15_INDEPENDENT",
            "BULLISH",
            "BEARISH",
            None,
            "BEARISH",
            "BEARISH",
            True,
            True,
            price_in_h4_zone=False
        ))

    def test_aligned_direction_is_valid(self):
        self.assertTrue(validate_scenario(
            "M15_ALIGNED",
            "BEARISH",
            "BEARISH",
            None,
            "BEARISH",
            "BEARISH",
            True,
            True
        ))


if __name__ == "__main__":
    unittest.main()
