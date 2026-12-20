import unittest

from engine.execution_costs import ExecutionCostConfig, calculate_execution


class TestExecutionCosts(unittest.TestCase):
    def test_bid_source_buy_pays_full_spread_and_sell_does_not(self):
        cfg = ExecutionCostConfig("BID", "SCENARIO")
        buy = calculate_execution(cfg, "BUY", 100, 1, spread=0.4)
        sell = calculate_execution(cfg, "SELL", 100, 1, spread=0.4)
        self.assertAlmostEqual(buy["executed_price"], 100.4)
        self.assertAlmostEqual(sell["executed_price"], 100)

    def test_ask_source_sell_pays_full_spread_and_buy_does_not(self):
        cfg = ExecutionCostConfig("ASK", "SCENARIO")
        buy = calculate_execution(cfg, "BUY", 100, 1, spread=0.4)
        sell = calculate_execution(cfg, "SELL", 100, 1, spread=0.4)
        self.assertAlmostEqual(buy["executed_price"], 100)
        self.assertAlmostEqual(sell["executed_price"], 99.6)

    def test_mid_source_applies_half_spread_on_both_sides(self):
        cfg = ExecutionCostConfig("MID", "SCENARIO")
        buy = calculate_execution(cfg, "BUY", 100, 1, spread=0.4)
        sell = calculate_execution(cfg, "SELL", 100, 1, spread=0.4)
        self.assertAlmostEqual(buy["executed_price"], 100.2)
        self.assertAlmostEqual(sell["executed_price"], 99.8)

    def test_points_are_converted_only_with_explicit_point_size(self):
        cfg = ExecutionCostConfig("BID", "HISTORICAL", "POINTS", point_size=0.01)
        result = calculate_execution(cfg, "BUY", 2000, 1, spread=18)
        self.assertAlmostEqual(result["spread_price"], 0.18)
        self.assertAlmostEqual(result["executed_price"], 2000.18)

    def test_commission_is_calculated_per_fill_volume(self):
        cfg = ExecutionCostConfig("BID", commission_per_lot_per_side=3.5)
        result = calculate_execution(cfg, "SELL", 2000, 0.25)
        self.assertAlmostEqual(result["commission"], 0.875)

    def test_slippage_worsens_buy_and_sell_orders(self):
        cfg = ExecutionCostConfig("MID", slippage_price=0.05)
        buy = calculate_execution(cfg, "BUY", 100, 1)
        sell = calculate_execution(cfg, "SELL", 100, 1)
        self.assertAlmostEqual(buy["executed_price"], 100.05)
        self.assertAlmostEqual(sell["executed_price"], 99.95)

    def test_zero_cost_configuration_keeps_reference_price(self):
        cfg = ExecutionCostConfig("BID")
        result = calculate_execution(cfg, "BUY", 100, 1)
        self.assertEqual(result["executed_price"], 100)
        self.assertEqual(result["commission"], 0)

    def test_unknown_quote_basis_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "quote_basis"):
            ExecutionCostConfig("UNKNOWN")

    def test_unknown_spread_source_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "spread_source"):
            ExecutionCostConfig("BID", "ESTIMATED")

    def test_spread_required_when_source_is_not_none(self):
        cfg = ExecutionCostConfig("BID", "HISTORICAL")
        with self.assertRaisesRegex(ValueError, "spread is required"):
            calculate_execution(cfg, "BUY", 100, 1)

    def test_spread_rejected_when_source_is_none(self):
        cfg = ExecutionCostConfig("BID")
        with self.assertRaisesRegex(ValueError, "spread supplied"):
            calculate_execution(cfg, "BUY", 100, 1, spread=0.2)

    def test_points_require_positive_point_size(self):
        with self.assertRaisesRegex(ValueError, "point_size"):
            ExecutionCostConfig("BID", "HISTORICAL", "POINTS")

    def test_negative_spread_is_rejected(self):
        cfg = ExecutionCostConfig("BID", "SCENARIO")
        with self.assertRaisesRegex(ValueError, "spread is required"):
            calculate_execution(cfg, "BUY", 100, 1, spread=-0.1)

    def test_invalid_order_side_is_rejected(self):
        cfg = ExecutionCostConfig("BID")
        with self.assertRaisesRegex(ValueError, "order_side"):
            calculate_execution(cfg, "HOLD", 100, 1)

    def test_invalid_price_or_lots_is_rejected(self):
        cfg = ExecutionCostConfig("BID")
        with self.assertRaises(ValueError):
            calculate_execution(cfg, "BUY", 0, 1)
        with self.assertRaises(ValueError):
            calculate_execution(cfg, "BUY", 100, 0)

    def test_slippage_cannot_make_execution_price_non_positive(self):
        cfg = ExecutionCostConfig("BID", slippage_price=101)
        with self.assertRaisesRegex(ValueError, "invalid price"):
            calculate_execution(cfg, "SELL", 100, 1)

    def test_invalid_negative_commission_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "commission_per_lot_per_side"):
            ExecutionCostConfig("BID", commission_per_lot_per_side=-1)


if __name__ == "__main__":
    unittest.main()
