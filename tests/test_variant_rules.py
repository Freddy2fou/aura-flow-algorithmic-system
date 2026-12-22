import unittest

from engine.variant_rules import (
    VARIANTS,
    evaluate_variant_context,
    validate_variant,
)


class TestVariantContextRules(unittest.TestCase):
    def test_all_six_variants_are_registered(self):
        self.assertEqual(VARIANTS, ("A", "B", "C", "D1", "D2", "D3"))

    def test_variant_a_allows_aligned_and_opposed_outside_only(self):
        self.assertTrue(evaluate_variant_context("A", "BULLISH", "BULLISH", True)["allowed"])
        self.assertTrue(evaluate_variant_context("A", "BULLISH", "BEARISH", False)["allowed"])
        self.assertFalse(evaluate_variant_context("A", "BULLISH", "BEARISH", True)["allowed"])

    def test_variant_b_requires_alignment_inside_or_outside(self):
        self.assertTrue(evaluate_variant_context("B", "BULLISH", "BULLISH", True)["allowed"])
        self.assertTrue(evaluate_variant_context("B", "BULLISH", "BULLISH", False)["allowed"])
        self.assertFalse(evaluate_variant_context("B", "BULLISH", "BEARISH", False)["allowed"])

    def test_variant_c_requires_alignment_outside_zone(self):
        self.assertTrue(evaluate_variant_context("C", "BEARISH", "BEARISH", False)["allowed"])
        self.assertFalse(evaluate_variant_context("C", "BEARISH", "BEARISH", True)["allowed"])
        self.assertFalse(evaluate_variant_context("C", "BEARISH", "BULLISH", False)["allowed"])

    def test_d_variants_require_alignment_inside_zone(self):
        for variant in ("D1", "D2", "D3"):
            with self.subTest(variant=variant):
                self.assertTrue(evaluate_variant_context(variant, "BULLISH", "BULLISH", True)["allowed"])
                self.assertFalse(evaluate_variant_context(variant, "BULLISH", "BULLISH", False)["allowed"])
                self.assertFalse(evaluate_variant_context(variant, "BULLISH", "BEARISH", True)["allowed"])

    def test_unknown_variant_is_rejected(self):
        with self.assertRaises(ValueError):
            validate_variant("D4")


if __name__ == "__main__":
    unittest.main()
