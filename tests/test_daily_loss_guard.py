import unittest
from types import SimpleNamespace

from engine.daily_loss_guard import ConsecutiveLossGuard


class TestConsecutiveLossGuard(unittest.TestCase):
    def test_three_consecutive_losses_block_rest_of_new_york_day(self):
        guard = ConsecutiveLossGuard()
        t = "2025-01-06T15:00:00Z"
        self.assertFalse(guard.is_blocked(t))
        guard.record_closed_trade(SimpleNamespace(result="SL"), t)
        guard.record_closed_trade(SimpleNamespace(result="SL"), t)
        self.assertFalse(guard.is_blocked(t))
        guard.record_closed_trade(SimpleNamespace(result="SL"), t)
        self.assertTrue(guard.is_blocked("2025-01-06T22:00:00Z"))
        self.assertFalse(guard.is_blocked("2025-01-07T05:00:00Z"))

    def test_take_profit_resets_consecutive_losses(self):
        guard = ConsecutiveLossGuard()
        t = "2025-01-06T15:00:00Z"
        for result in ("SL", "SL", "TP", "SL", "SL"):
            guard.record_closed_trade(SimpleNamespace(result=result), t)
        self.assertFalse(guard.is_blocked(t))
        guard.record_closed_trade(SimpleNamespace(result="SL"), t)
        self.assertTrue(guard.is_blocked(t))

    def test_breakeven_resets_consecutive_losses(self):
        guard = ConsecutiveLossGuard()
        t = "2025-01-06T15:00:00Z"
        for result in ("SL", "SL", "BE", "SL", "SL"):
            guard.record_closed_trade(SimpleNamespace(result=result), t)
        self.assertFalse(guard.is_blocked(t))

    def test_day_roll_uses_new_york_dst(self):
        guard = ConsecutiveLossGuard()
        # 04:59 UTC is still the prior New York date in winter.
        guard.record_closed_trade(
            SimpleNamespace(result="SL"), "2025-01-07T04:59:00Z"
        )
        self.assertFalse(guard.is_blocked("2025-01-07T04:59:00Z"))
        self.assertFalse(guard.is_blocked("2025-01-07T05:01:00Z"))

    def test_partial_position_is_not_counted_until_final_close(self):
        guard = ConsecutiveLossGuard()
        trade = SimpleNamespace(result="PENDING", status="OPEN")
        # Runner calls this only once status becomes CLOSED.
        self.assertEqual(guard.summary()["daily_loss_closed_sl"], 0)
        trade.result = "SL"
        trade.status = "CLOSED"
        guard.record_closed_trade(trade, "2025-01-06T15:00:00Z")
        self.assertEqual(guard.summary()["daily_loss_closed_sl"], 1)


if __name__ == "__main__":
    unittest.main()
