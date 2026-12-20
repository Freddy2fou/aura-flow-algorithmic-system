import unittest

from engine.hfm_xauusd import (
    calculate_xauusd_position_size,
    calculate_xauusd_price_pnl,
    calculate_xauusd_execution_cost,
    get_xauusd_contract,
)


class TestHFMXAUUSD(unittest.TestCase):
    def test_premium_contract_and_position_size(self):
        contract = get_xauusd_contract("premium")
        self.assertEqual(contract.account_currency, "USD")
        result = calculate_xauusd_position_size(
            "PREMIUM", 1000, 1, 3000, 2990
        )
        self.assertEqual(result["lots"], 0.01)
        self.assertEqual(result["risk_budget"], 10.0)
        self.assertEqual(result["estimated_stop_loss"], 10.0)

    def test_cent_contract_uses_usc_balance_and_tick_value(self):
        contract = get_xauusd_contract("CENT")
        self.assertEqual(contract.account_currency, "USC")
        result = calculate_xauusd_position_size(
            "CENT", 10000, 1, 3000, 2990
        )
        self.assertEqual(result["lots"], 0.1)
        self.assertEqual(result["risk_budget"], 100.0)
        self.assertEqual(result["estimated_stop_loss"], 100.0)

    def test_lots_are_rounded_down_to_step(self):
        result = calculate_xauusd_position_size(
            "PREMIUM", 1500, 1, 3000, 2990
        )
        self.assertEqual(result["lots"], 0.01)
        self.assertLessEqual(
            result["estimated_stop_loss"], result["risk_budget"]
        )

    def test_cent_and_premium_pnl_use_different_account_units(self):
        premium = calculate_xauusd_price_pnl("PREMIUM", 1, 1)
        cent = calculate_xauusd_price_pnl("CENT", 1, 1)
        self.assertEqual(premium["gross_pnl"], 100.0)
        self.assertEqual(premium["account_currency"], "USD")
        self.assertEqual(cent["gross_pnl"], 100.0)
        self.assertEqual(cent["account_currency"], "USC")


    def test_execution_cost_converts_price_distance_to_account_currency(self):
        premium = calculate_xauusd_execution_cost("PREMIUM", 0.1, 0.2, 0.5)
        cent = calculate_xauusd_execution_cost("CENT", 0.1, 0.2, 0.5)
        self.assertEqual(premium["account_currency"], "USD")
        self.assertAlmostEqual(premium["price_cost"], 2.0)
        self.assertAlmostEqual(premium["total_cost"], 2.5)
        self.assertEqual(cent["account_currency"], "USC")
        self.assertAlmostEqual(cent["price_cost"], 2.0)
        self.assertAlmostEqual(cent["total_cost"], 2.5)

    def test_execution_cost_rejects_invalid_inputs(self):
        invalid = [
            ("CENT", 0.001, 0.2, 0),
            ("CENT", 0.015, 0.2, 0),
            ("CENT", 0.1, -0.2, 0),
            ("CENT", 0.1, 0.2, -1),
        ]
        for args in invalid:
            with self.subTest(args=args):
                with self.assertRaises(ValueError):
                    calculate_xauusd_execution_cost(*args)

    def test_rejects_risk_budget_below_minimum_lot(self):
        with self.assertRaisesRegex(ValueError, "below the minimum"):
            calculate_xauusd_position_size(
                "CENT", 100, 1, 3000, 2990
            )

    def test_rejects_zero_stop_distance(self):
        with self.assertRaisesRegex(ValueError, "cannot equal"):
            calculate_xauusd_position_size(
                "PREMIUM", 1000, 1, 3000, 3000
            )

    def test_rejects_invalid_account_type(self):
        with self.assertRaisesRegex(ValueError, "PREMIUM or CENT"):
            get_xauusd_contract("ZERO")

    def test_rejects_invalid_lot_increment(self):
        with self.assertRaisesRegex(ValueError, "0.01 lot step"):
            calculate_xauusd_price_pnl("PREMIUM", 0.015, 1)


if __name__ == "__main__":
    unittest.main()
