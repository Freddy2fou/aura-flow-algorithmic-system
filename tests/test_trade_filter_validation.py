import unittest

from engine.trade_filter import TradeSetup, validate_trade


class TestTradeFilterFinitePrices(unittest.TestCase):

    def test_rejects_non_finite_entry_stop_and_target(self):
        invalid_values = (float("nan"), float("inf"), float("-inf"))

        for value in invalid_values:
            for field in ("entry", "stop_loss", "structural_target"):
                with self.subTest(value=value, field=field):
                    prices = {
                        "entry": 100.0,
                        "stop_loss": 99.0,
                        "structural_target": 104.0
                    }
                    prices[field] = value
                    result = validate_trade(TradeSetup(
                        direction="BUY",
                        **prices
                    ))
                    self.assertFalse(result["valid"])
                    self.assertTrue(any(
                        "nombres finis" in error
                        for error in result["errors"]
                    ))

    def test_rejects_overflowing_reward_distance(self):
        result = validate_trade(TradeSetup(
            direction="BUY",
            entry=-1e308,
            stop_loss=-1.5e308,
            structural_target=1e308
        ))
        self.assertFalse(result["valid"])
        self.assertTrue(any(
            "distance non finie" in error
            for error in result["errors"]
        ))

    def test_accepts_valid_finite_setup(self):
        result = validate_trade(TradeSetup(
            direction="BUY",
            entry=100,
            stop_loss=99,
            structural_target=104
        ))
        self.assertTrue(result["valid"])
        self.assertEqual(result["risk_reward"], 4.0)


if __name__ == "__main__":
    unittest.main()
