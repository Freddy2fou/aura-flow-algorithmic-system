import unittest

# Regression coverage for the integrated six-scenario strategy model.

from engine.variant_rules import (
    SCENARIOS,
    VARIANTS,
    eligible_scenarios,
    filter_eligible_scenarios,
    evaluate_variant_context,
    validate_variant,
)


class TestOfficialStrategyScenarioRules(unittest.TestCase):
    def test_six_scenarios_belong_to_one_strategy(self):
        self.assertEqual(SCENARIOS, ("A", "B", "C", "D1", "D2", "D3"))
        self.assertEqual(VARIANTS, SCENARIOS)

    def test_aligned_outside_zone_activates_both_b_and_c(self):
        self.assertEqual(
            eligible_scenarios("BULLISH", "BULLISH", False),
            ("B", "C"),
        )
        self.assertEqual(
            eligible_scenarios("BEARISH", "BEARISH", False),
            ("B", "C"),
        )

    def test_aligned_inside_zone_activates_b_and_all_d_paths(self):
        self.assertEqual(
            eligible_scenarios("BULLISH", "BULLISH", True),
            ("B", "D1", "D2", "D3"),
        )

    def test_opposed_outside_zone_activates_only_a(self):
        self.assertEqual(
            eligible_scenarios("BULLISH", "BEARISH", False),
            ("A",),
        )

    def test_opposed_inside_zone_is_blocked(self):
        self.assertEqual(
            eligible_scenarios("BULLISH", "BEARISH", True),
            (),
        )

    def test_scenario_filter_defaults_to_all_eligible(self):
        eligible = ("B", "D1", "D2", "D3")
        self.assertEqual(filter_eligible_scenarios(eligible), eligible)
        self.assertEqual(filter_eligible_scenarios(eligible, ""), eligible)

    def test_scenario_filter_selects_intersection_in_stable_order(self):
        self.assertEqual(filter_eligible_scenarios(("B", "D1", "D2", "D3"), "D3,B"), ("B", "D3"))

    def test_scenario_filter_rejects_unknown_or_empty_values(self):
        with self.assertRaises(ValueError):
            filter_eligible_scenarios(("B", "D3"), "D3,D4")
        with self.assertRaises(ValueError):
            filter_eligible_scenarios(("B", "D3"), " , ")

    def test_invalid_directions_have_no_eligible_scenario(self):
        self.assertEqual(eligible_scenarios("UNKNOWN", "BULLISH", False), ())
        self.assertEqual(eligible_scenarios("BULLISH", None, False), ())

    def test_context_wrapper_reports_b_and_c_together(self):
        result = evaluate_variant_context("B", "BULLISH", "BULLISH", False)
        self.assertTrue(result["allowed"])
        self.assertEqual(result["eligible_scenarios"], ["B", "C"])
        self.assertTrue(
            evaluate_variant_context("C", "BULLISH", "BULLISH", False)["allowed"]
        )

    def test_context_wrapper_blocks_scenario_c_inside_zone(self):
        self.assertFalse(
            evaluate_variant_context("C", "BEARISH", "BEARISH", True)["allowed"]
        )

    def test_scenario_a_is_only_opposed_outside_zone(self):
        self.assertTrue(
            evaluate_variant_context("A", "BULLISH", "BEARISH", False)["allowed"]
        )
        self.assertFalse(
            evaluate_variant_context("A", "BULLISH", "BULLISH", False)["allowed"]
        )
        self.assertFalse(
            evaluate_variant_context("A", "BULLISH", "BEARISH", True)["allowed"]
        )

    def test_unknown_scenario_is_rejected(self):
        with self.assertRaises(ValueError):
            validate_variant("D4")


if __name__ == "__main__":
    unittest.main()
