
# AURA FLOW — Trade Manager Tests V3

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
        self.manager.update_trade(self.trade, {
            "high": 101,
            "low": 100.5
        })
        self.assertTrue(self.trade.break_even_activated)
        self.assertEqual(self.trade.stop_loss, 100)

    def test_buy_returns_to_entry_same_candle(self):
        self.manager.update_trade(self.trade, {
            "high": 101,
            "low": 100
        })
        self.assertEqual(self.trade.status, "CLOSED")
        self.assertEqual(self.trade.result, "BE")
        self.assertEqual(self.trade.realized_r, 0)

    def test_sell_returns_to_entry_same_candle(self):
        trade = self.manager.open_trade(
            "SELL", 100, 101, 96
        )
        self.manager.update_trade(trade, {
            "high": 100,
            "low": 99
        })
        self.assertEqual(trade.status, "CLOSED")
        self.assertEqual(trade.result, "BE")
        self.assertEqual(trade.realized_r, 0)

    def test_partial_close_at_2r(self):
        self.manager.update_trade(self.trade, {
            "high": 102,
            "low": 101
        })
        self.assertTrue(self.trade.partial_closed)
        self.assertEqual(self.trade.remaining_volume, 0.5)
        self.assertEqual(self.trade.realized_r, 1.0)

    def test_3r_alone_does_not_close_trade(self):
        self.manager.update_trade(self.trade, {
            "high": 103,
            "low": 102
        })
        self.assertEqual(self.trade.status, "OPEN")

    def test_target_alone_does_not_close_trade(self):
        trade = self.manager.open_trade(
            "BUY", 100, 99, 102.5
        )
        self.manager.update_trade(trade, {
            "high": 102.5,
            "low": 101
        })
        self.assertTrue(trade.reached_structural_target)
        self.assertFalse(trade.reached_3r)
        self.assertEqual(trade.status, "OPEN")

    def test_close_when_both_targets_reached(self):
        self.manager.update_trade(self.trade, {
            "high": 103,
            "low": 102
        })
        self.assertEqual(self.trade.status, "OPEN")

        self.manager.update_trade(self.trade, {
            "high": 104,
            "low": 103.5
        })
        self.assertEqual(self.trade.status, "CLOSED")
        self.assertEqual(self.trade.realized_r, 3.0)

    def test_sell_trade_management(self):
        trade = self.manager.open_trade(
            "SELL", 100, 101, 96
        )
        self.manager.update_trade(trade, {
            "high": 99,
            "low": 97
        })
        self.assertTrue(trade.break_even_activated)
        self.assertTrue(trade.partial_closed)
        self.assertTrue(trade.reached_3r)
        self.assertEqual(trade.status, "OPEN")

        self.manager.update_trade(trade, {
            "high": 98,
            "low": 96
        })
        self.assertEqual(trade.status, "CLOSED")
        self.assertEqual(trade.realized_r, 3.0)

    def test_stop_loss_priority(self):
        self.manager.update_trade(self.trade, {
            "high": 104,
            "low": 98
        })
        self.assertEqual(self.trade.status, "CLOSED")
        self.assertEqual(self.trade.result, "SL")
        self.assertEqual(self.trade.realized_r, -1.0)

    def test_invalid_risk_is_rejected(self):
        with self.assertRaises(ValueError):
            self.manager.open_trade(
                "BUY", 100, 100, 104
            )

    def test_target_below_2r_is_rejected(self):
        with self.assertRaises(ValueError):
            self.manager.open_trade(
                "BUY", 100, 99, 101.5
            )


if __name__ == "__main__":
    unittest.main()
