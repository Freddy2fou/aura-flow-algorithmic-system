import unittest
from unittest.mock import patch

from engine import backtest_config as config


class TestBacktestConfig(unittest.TestCase):

    def test_default_configuration_is_valid(self):
        self.assertTrue(config.validate_config())

    def test_non_finite_values_are_rejected(self):
        for name in (
            "INITIAL_BALANCE", "RISK_PERCENT", "MINIMUM_STRUCTURAL_RR",
            "BREAK_EVEN_AT_R", "PARTIAL_CLOSE_AT_R",
            "PARTIAL_CLOSE_PERCENT", "FINAL_TARGET_R",
            "SPREAD_POINTS", "SLIPPAGE_POINTS", "COMMISSION_PER_LOT",
        ):
            for value in (float("nan"), float("inf"), float("-inf")):
                with self.subTest(name=name, value=value):
                    with patch.object(config, name, value):
                        with self.assertRaises(ValueError):
                            config.validate_config()

    def test_negative_trading_costs_are_rejected(self):
        for name in ("SPREAD_POINTS", "SLIPPAGE_POINTS", "COMMISSION_PER_LOT"):
            with self.subTest(name=name):
                with patch.object(config, name, -0.01):
                    with self.assertRaises(ValueError):
                        config.validate_config()

    def test_execution_levels_must_be_ordered(self):
        cases = (
            ("BREAK_EVEN_AT_R", 0),
            ("PARTIAL_CLOSE_AT_R", 1),
            ("FINAL_TARGET_R", 2),
        )
        for name, value in cases:
            with self.subTest(name=name):
                with patch.object(config, name, value):
                    with self.assertRaises(ValueError):
                        config.validate_config()

    def test_timeframes_must_include_unique_required_periods(self):
        for value in (["H4", "M15"], ["H4", "M15", "M1", "M1"], "H4,M15,M1"):
            with self.subTest(value=value):
                with patch.object(config, "TIMEFRAMES", value):
                    with self.assertRaises(ValueError):
                        config.validate_config()

    def test_runner_rejects_multiple_simultaneous_positions(self):
        with patch.object(config, "MAX_SIMULTANEOUS_TRADES", 2):
            with self.assertRaisesRegex(ValueError, "qu'une seule position"):
                config.validate_config()

    def test_max_simultaneous_trades_must_be_positive_integer(self):
        for value in (0, -1, 1.5, True, "2"):
            with self.subTest(value=value):
                with patch.object(config, "MAX_SIMULTANEOUS_TRADES", value):
                    with self.assertRaises(ValueError):
                        config.validate_config()


if __name__ == "__main__":
    unittest.main()
