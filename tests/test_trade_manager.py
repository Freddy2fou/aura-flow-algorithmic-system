
# AURA FLOW — Trade Manager Tests

import unittest

from engine.trade_manager import TradeManager


class TestTradeManager(unittest.TestCase):

    def setUp(self):
        self.manager = TradeManager()
        self.trade = self.manager.open_trade(
            direction="BUY",
            entry=100,
            stop_loss=99,
            structural_target=104
        )

    def test_break_even_at_1r(self):
        candle = {
            "high": 101,
            "low": 100.5
        }

        self.manager.update_trade(self.trade, candle)

        self.assertTrue(self.trade.break_even_activated)
        self.assertEqual(self.trade.stop_loss, 100)

    def test_partial_close_at_2r(self):
        candle = {
            "high": 102,
            "low": 101
        }

        self.manager.update_trade(self.trade, candle)

        self.assertTrue(self.trade.partial_closed)
        self.assertEqual(self.trade.remaining_volume, 0.5)
        self.assertEqual(self.trade.realized_r, 1.0)

    def test_3r_alone_does_not_close_trade(self):
        candle = {
            "high": 103,
            "low": 102
        }

        self.manager.update_trade(self.trade, candle)

        self.assertEqual(self.trade.status, "OPEN")

    def test_structural_target_alone_does_not_close_trade(self):
        candle = {
            "high": 104,
            "low": 103
        }

        self.manager.update_trade(self.trade, candle)

        self.assertEqual(self.trade.status, "OPEN")

    def test_stop_loss_closes_trade(self):
        candle = {
            "high": 100,
            "low": 98
        }

        self.manager.update_trade(self.trade, candle)

        self.assertEqual(self.trade.status, "CLOSED")
        self.assertEqual(self.trade.result, "SL")


if __name__ == "__main__":
    unittest.main()
