
# AURA FLOW — Trade Manager Tests V5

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
        manager = TradeManager()
        trade = manager.open_trade("SELL", 100, 101, 96)
        manager.update_trade(trade, {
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

    def test_simultaneous_position_limit_is_enforced(self):
        manager = TradeManager(max_simultaneous_trades=1)
        manager.open_trade("BUY", 100, 99, 104)
        with self.assertRaisesRegex(ValueError, "Maximum simultaneous"):
            manager.open_trade("SELL", 100, 101, 96)

    def test_closed_position_releases_simultaneous_slot(self):
        manager = TradeManager(max_simultaneous_trades=1)
        first = manager.open_trade("BUY", 100, 99, 104)
        manager.close_trade(first, 100, "BE")
        second = manager.open_trade("SELL", 100, 101, 96)
        self.assertEqual(second.status, "OPEN")

    def test_foreign_trade_cannot_change_manager_balance(self):
        owner = TradeManager()
        other = TradeManager()
        foreign = owner.open_trade("BUY", 100, 99, 104)
        with self.assertRaisesRegex(ValueError, "does not belong"):
            other.close_trade(foreign, 103, "TP")
        with self.assertRaisesRegex(ValueError, "does not belong"):
            other.update_trade(foreign, {"high": 101, "low": 100.5})
        self.assertEqual(other.balance, 1000.0)
        self.assertEqual(owner.balance, 1000.0)
        self.assertEqual(foreign.status, "OPEN")

    def test_risk_amount_compounds_from_actual_balance(self):
        manager = TradeManager(initial_balance=1000, risk_percent=1)
        first = manager.open_trade("BUY", 100, 99, 104)
        manager.close_trade(first, 102, "TP")

        second = manager.open_trade("BUY", 100, 99, 104)
        self.assertEqual(second.balance_before, 1020.0)
        self.assertAlmostEqual(second.risk_amount, 10.2)

        rows = manager.get_summary()["trades"]
        self.assertEqual(rows[0]["balance_before"], 1000.0)
        self.assertEqual(rows[1]["balance_before"], 1020.0)

    def test_gap_stop_uses_available_open_price_and_actual_cash_loss(self):
        manager = TradeManager(initial_balance=1000, risk_percent=1)
        trade = manager.open_trade("BUY", 100, 99, 104)

        manager.update_trade(trade, {
            "open": 95,
            "high": 96,
            "low": 94,
            "time": "2025-01-02T10:05:00"
        })

        self.assertEqual(trade.status, "CLOSED")
        self.assertEqual(trade.exit_price, 95.0)
        self.assertEqual(trade.exit_reason, "GAP_STOP")
        self.assertEqual(trade.realized_r, -5.0)
        self.assertEqual(trade.realized_cash, -50.0)
        self.assertEqual(manager.balance, 950.0)

    def test_invalid_diagnostics_are_rejected_before_trade_creation(self):
        manager = TradeManager()
        with self.assertRaisesRegex(ValueError, "Diagnostics"):
            manager.open_trade("BUY", 100, 99, 104, diagnostics="bad")
        self.assertEqual(manager.trades, [])
        self.assertEqual(manager.balance, 1000.0)

    def test_partial_exit_is_audited_in_trade_ledger(self):
        manager = TradeManager(initial_balance=1000, risk_percent=1)
        trade = manager.open_trade(
            "BUY", 100, 99, 104, entry_time="2025-01-02T10:00:00"
        )

        manager.update_trade(trade, {
            "high": 102,
            "low": 101,
            "time": "2025-01-02T10:02:00"
        })

        row = manager.get_summary()["trades"][0]
        self.assertEqual(row["risk_amount"], 10.0)
        self.assertEqual(row["realized_cash"], 10.0)
        self.assertEqual(row["remaining_volume"], 0.5)
        self.assertEqual(row["partial_exit_price"], 102.0)
        self.assertEqual(row["partial_exit_time"], "2025-01-02T10:02:00")
        self.assertEqual(row["balance_after"], 1010.0)

        manager.close_trade(trade, 103, "TP")
        row = manager.get_summary()["trades"][0]
        self.assertEqual(row["realized_cash"], 25.0)
        self.assertEqual(row["remaining_volume"], 0)
        self.assertEqual(row["balance_after"], 1025.0)

    def test_partial_profit_is_credited_while_trade_remains_open(self):
        manager = TradeManager(initial_balance=1000, risk_percent=1)
        trade = manager.open_trade("BUY", 100, 99, 104)

        manager.update_trade(trade, {"high": 102, "low": 101})

        self.assertEqual(trade.status, "OPEN")
        self.assertEqual(trade.realized_r, 1.0)
        self.assertEqual(trade.realized_cash, 10.0)
        self.assertEqual(manager.balance, 1010.0)
        self.assertEqual(manager.get_summary()["final_balance"], 1010.0)

    def test_final_close_credits_only_remaining_volume(self):
        manager = TradeManager(initial_balance=1000, risk_percent=1)
        trade = manager.open_trade("BUY", 100, 99, 104)

        manager.update_trade(trade, {"high": 102, "low": 101})
        self.assertEqual(manager.balance, 1010.0)

        manager.close_trade(trade, 103, "TP")

        self.assertEqual(trade.realized_r, 2.5)
        self.assertEqual(trade.realized_cash, 25.0)
        self.assertEqual(manager.balance, 1025.0)

    def test_partial_profit_then_break_even_is_net_win(self):
        manager = TradeManager(initial_balance=1000, risk_percent=1)
        trade = manager.open_trade("BUY", 100, 99, 104)

        manager.update_trade(trade, {"high": 102, "low": 101})
        manager.close_trade(trade, 100, "BE")

        self.assertEqual(trade.realized_r, 1.0)
        self.assertEqual(trade.result, "TP")
        summary = manager.get_summary()
        self.assertEqual(summary["wins"], 1)
        self.assertEqual(summary["breakeven"], 0)
        self.assertEqual(summary["final_balance"], 1010.0)

    def test_partial_profit_then_stop_is_classified_by_net_result(self):
        manager = TradeManager(initial_balance=1000, risk_percent=1)
        trade = manager.open_trade("BUY", 100, 99, 104)

        manager.update_trade(trade, {"high": 102, "low": 101})
        manager.close_trade(trade, 99, "SL")

        self.assertEqual(trade.realized_r, 0.5)
        self.assertEqual(trade.result, "TP")
        summary = manager.get_summary()
        self.assertEqual(summary["wins"], 1)
        self.assertEqual(summary["losses"], 0)
        self.assertEqual(summary["final_balance"], 1005.0)

    def test_favorable_gap_then_retrace_hits_new_break_even_stop(self):
        manager = TradeManager()
        trade = manager.open_trade("BUY", 100, 99, 104)

        manager.update_trade(trade, {
            "open": 102.5,
            "high": 103.0,
            "low": 99.5,
            "close": 100.5,
            "time": "2025-01-02T10:05:00"
        })

        self.assertTrue(trade.partial_closed)
        self.assertEqual(trade.partial_exit_price, 102.5)
        self.assertEqual(trade.status, "CLOSED")
        self.assertEqual(trade.exit_price, 100.0)
        self.assertEqual(trade.exit_reason, "BE")
        self.assertEqual(trade.realized_r, 1.25)

    def test_favorable_gap_above_1r_then_retrace_closes_at_break_even(self):
        manager = TradeManager()
        trade = manager.open_trade("BUY", 100, 99, 104)

        manager.update_trade(trade, {
            "open": 101.5,
            "high": 102.0,
            "low": 99.5,
            "close": 100.0,
            "time": "2025-01-02T10:05:00"
        })

        self.assertTrue(trade.break_even_activated)
        self.assertFalse(trade.partial_closed)
        self.assertEqual(trade.status, "CLOSED")
        self.assertEqual(trade.exit_price, 100.0)
        self.assertEqual(trade.exit_reason, "BE")
        self.assertEqual(trade.realized_r, 0.0)

    def test_swing_at_2r_remaining_half_closes_at_3r(self):
        manager = TradeManager()
        trade = manager.open_trade("BUY", 100, 99, 102)

        manager.update_trade(trade, {
            "high": 102,
            "low": 101
        })

        self.assertTrue(trade.partial_closed)
        self.assertTrue(trade.reached_structural_target)
        self.assertFalse(trade.reached_3r)
        self.assertEqual(trade.status, "OPEN")
        self.assertEqual(trade.remaining_volume, 0.5)

        manager.update_trade(trade, {
            "high": 103,
            "low": 102.5
        })

        self.assertEqual(trade.status, "CLOSED")
        self.assertEqual(trade.exit_price, 103)
        self.assertEqual(trade.realized_r, 2.5)

    def test_3r_alone_does_not_close_trade(self):
        self.manager.update_trade(self.trade, {
            "high": 103,
            "low": 102
        })
        self.assertEqual(self.trade.status, "OPEN")

    def test_target_alone_does_not_close_trade(self):
        manager = TradeManager()
        trade = manager.open_trade("BUY", 100, 99, 102.5)
        manager.update_trade(trade, {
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
        manager = TradeManager()
        trade = manager.open_trade("SELL", 100, 101, 96)

        manager.update_trade(trade, {
            "high": 99,
            "low": 97
        })
        self.assertTrue(trade.break_even_activated)
        self.assertTrue(trade.partial_closed)
        self.assertTrue(trade.reached_3r)
        self.assertEqual(trade.status, "OPEN")

        manager.update_trade(trade, {
            "high": 98,
            "low": 96
        })
        self.assertEqual(trade.status, "CLOSED")
        self.assertEqual(trade.realized_r, 3.0)

    def test_sell_initial_stop_is_recorded_as_stop_loss(self):
        manager = TradeManager()
        trade = manager.open_trade("SELL", 100, 101, 96)

        manager.update_trade(trade, {
            "high": 101,
            "low": 99
        })

        self.assertEqual(trade.result, "SL")
        self.assertEqual(trade.exit_reason, "SL")
        self.assertEqual(trade.realized_r, -1.0)

    def test_sell_profit_protecting_stop_is_recorded_as_take_profit(self):
        manager = TradeManager()
        trade = manager.open_trade("SELL", 100, 101, 96)
        trade.stop_loss = 99

        manager.update_trade(trade, {
            "high": 99,
            "low": 98
        })

        self.assertEqual(trade.result, "TP")
        self.assertEqual(trade.exit_reason, "TP")
        self.assertEqual(trade.realized_r, 1.0)

    def test_buy_stop_gap_fills_at_candle_open_not_stop(self):
        manager = TradeManager(initial_balance=1000, risk_percent=1)
        trade = manager.open_trade("BUY", 100, 99, 104)

        manager.update_trade(trade, {
            "open": 97,
            "high": 98,
            "low": 96,
            "time": "2025-01-02T10:01:00"
        })

        self.assertEqual(trade.status, "CLOSED")
        self.assertEqual(trade.exit_price, 97)
        self.assertEqual(trade.exit_reason, "GAP_STOP")
        self.assertEqual(trade.realized_r, -3.0)
        self.assertEqual(manager.balance, 970.0)

    def test_sell_stop_gap_fills_at_candle_open_not_stop(self):
        manager = TradeManager(initial_balance=1000, risk_percent=1)
        trade = manager.open_trade("SELL", 100, 101, 96)

        manager.update_trade(trade, {
            "open": 103,
            "high": 104,
            "low": 102,
            "time": "2025-01-02T10:01:00"
        })

        self.assertEqual(trade.status, "CLOSED")
        self.assertEqual(trade.exit_price, 103)
        self.assertEqual(trade.exit_reason, "GAP_STOP")
        self.assertEqual(trade.realized_r, -3.0)
        self.assertEqual(manager.balance, 970.0)

    def test_break_even_stop_gap_can_realize_a_loss(self):
        manager = TradeManager(initial_balance=1000, risk_percent=1)
        trade = manager.open_trade("BUY", 100, 99, 104)
        trade.stop_loss = 100
        trade.break_even_activated = True

        manager.update_trade(trade, {
            "open": 99.5,
            "high": 100.5,
            "low": 99,
        })

        self.assertEqual(trade.status, "CLOSED")
        self.assertEqual(trade.exit_price, 99.5)
        self.assertEqual(trade.exit_reason, "GAP_STOP")
        self.assertEqual(trade.realized_r, -0.5)
        self.assertEqual(manager.balance, 995.0)

    def test_invalid_candle_open_is_rejected_without_mutation(self):
        manager = TradeManager()
        trade = manager.open_trade("BUY", 100, 99, 104)

        with self.assertRaisesRegex(ValueError, "Invalid candle open"):
            manager.update_trade(trade, {
                "open": 105,
                "high": 104,
                "low": 99.5
            })

        self.assertEqual(trade.status, "OPEN")
        self.assertEqual(manager.balance, 1000.0)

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
            self.manager.open_trade("BUY", 100, 100, 104)

    def test_target_below_2r_is_rejected(self):
        with self.assertRaises(ValueError):
            self.manager.open_trade("BUY", 100, 99, 101.5)

    def test_empty_summary(self):
        summary = TradeManager().get_summary()

        self.assertEqual(summary["total_trades"], 0)
        self.assertEqual(summary["closed_trades"], 0)
        self.assertEqual(summary["wins"], 0)
        self.assertEqual(summary["losses"], 0)
        self.assertEqual(summary["breakeven"], 0)
        self.assertEqual(summary["win_rate"], 0)
        self.assertEqual(summary["total_r"], 0)
        self.assertEqual(summary["average_r"], 0)

    def test_performance_statistics(self):
        manager = TradeManager()

        tp = manager.open_trade("BUY", 100, 99, 104)
        manager.close_trade(tp, 103, "TP")

        sl = manager.open_trade("BUY", 100, 99, 104)
        manager.close_trade(sl, 99, "SL")

        be = manager.open_trade("BUY", 100, 99, 104)
        manager.close_trade(be, 100, "BE")

        manager.open_trade("BUY", 100, 99, 104)

        summary = manager.get_summary()

        self.assertEqual(summary["total_trades"], 4)
        self.assertEqual(summary["closed_trades"], 3)
        self.assertEqual(summary["wins"], 1)
        self.assertEqual(summary["losses"], 1)
        self.assertEqual(summary["breakeven"], 1)
        self.assertEqual(summary["open_trades"], 1)
        self.assertEqual(summary["win_rate"], 33.33)
        self.assertEqual(summary["total_r"], 2.0)
        self.assertEqual(summary["average_r"], 0.67)


    def test_cash_summary_reports_initial_final_and_return(self):
        manager = TradeManager(initial_balance=1000, risk_percent=1)
        trade = manager.open_trade("BUY", 100, 99, 104)
        manager.close_trade(trade, 103, "TP")

        summary = manager.get_summary()

        self.assertEqual(summary["initial_balance"], 1000.0)
        self.assertEqual(summary["final_balance"], 1030.0)
        self.assertEqual(summary["net_profit"], 30.0)
        self.assertEqual(summary["return_percent"], 3.0)
        self.assertEqual(summary["risk_percent"], 1.0)

    def test_position_limit_blocks_extra_open_trade(self):
        manager = TradeManager(
            initial_balance=1000, risk_percent=1,
            max_simultaneous_trades=1
        )
        first = manager.open_trade("BUY", 100, 99, 104)

        with self.assertRaisesRegex(ValueError, "Maximum simultaneous"):
            manager.open_trade("SELL", 100, 101, 96)

        self.assertEqual(len(manager.trades), 1)
        self.assertEqual(first.status, "OPEN")

        manager.close_trade(first, 100, "BE")
        second = manager.open_trade("SELL", 100, 101, 96)
        self.assertEqual(second.status, "OPEN")
        self.assertEqual(len(manager.trades), 2)

    def test_position_limit_allows_configured_number_only(self):
        manager = TradeManager(
            initial_balance=1000, risk_percent=1,
            max_simultaneous_trades=2
        )
        manager.open_trade("BUY", 100, 99, 104)
        manager.open_trade("SELL", 100, 101, 96)

        with self.assertRaisesRegex(ValueError, "Maximum simultaneous"):
            manager.open_trade("BUY", 100, 99, 104)

        self.assertEqual(manager.get_summary()["open_trades"], 2)

    def test_foreign_trade_cannot_change_manager_balance(self):
        first_manager = TradeManager()
        second_manager = TradeManager()
        foreign_trade = first_manager.open_trade("BUY", 100, 99, 104)

        with self.assertRaisesRegex(ValueError, "does not belong"):
            second_manager.close_trade(foreign_trade, 103, "TP")
        with self.assertRaisesRegex(ValueError, "does not belong"):
            second_manager.update_trade(foreign_trade, {
                "high": 101, "low": 100
            })

        self.assertEqual(first_manager.balance, 1000.0)
        self.assertEqual(second_manager.balance, 1000.0)
        self.assertEqual(foreign_trade.status, "OPEN")

    def test_closing_same_trade_twice_does_not_double_count_cash(self):
        manager = TradeManager(initial_balance=1000, risk_percent=1)
        trade = manager.open_trade("BUY", 100, 99, 104)

        manager.close_trade(trade, 103, "TP")
        first_balance = manager.balance
        manager.close_trade(trade, 99, "SL")

        self.assertEqual(manager.balance, first_balance)
        self.assertEqual(trade.realized_r, 3.0)


    def test_entry_and_exit_timestamps_are_recorded_with_duration(self):
        manager = TradeManager()
        trade = manager.open_trade(
            "BUY", 100, 99, 104, entry_time="2025-01-02T10:00:00"
        )
        manager.close_trade(
            trade, 103, "TP", exit_time="2025-01-02T10:17:00"
        )
        row = manager.get_summary()["trades"][-1]
        self.assertEqual(row["entry_time"], "2025-01-02T10:00:00")
        self.assertEqual(row["exit_time"], "2025-01-02T10:17:00")
        self.assertEqual(row["duration_minutes"], 17.0)

    def test_update_trade_records_candle_exit_timestamp(self):
        manager = TradeManager()
        trade = manager.open_trade(
            "BUY", 100, 99, 104, entry_time="2025-01-02T10:00:00"
        )
        manager.update_trade(trade, {
            "high": 100.5,
            "low": 98.5,
            "time": "2025-01-02T10:03:00"
        })
        self.assertEqual(trade.exit_time, "2025-01-02T10:03:00")



    def test_cash_ledger_reconciles_after_mixed_trade_outcomes(self):
        manager = TradeManager(initial_balance=1000, risk_percent=1)

        winner = manager.open_trade("BUY", 100, 99, 104)
        manager.close_trade(winner, 103, "TP")

        partial = manager.open_trade("BUY", 100, 99, 104)
        manager.update_trade(partial, {"high": 102, "low": 101})
        manager.close_trade(partial, 100, "BE")

        gap = manager.open_trade("SELL", 100, 101, 96)
        manager.update_trade(gap, {
            "open": 103, "high": 104, "low": 102
        })

        summary = manager.get_summary()
        expected_cash = sum(t.realized_cash for t in manager.trades)

        self.assertAlmostEqual(
            manager.balance, manager.initial_balance + expected_cash
        )
        self.assertEqual(summary["ledger_realized_cash"], round(expected_cash, 2))
        self.assertEqual(summary["cash_reconciliation_difference"], 0.0)
        self.assertTrue(summary["cash_reconciliation_ok"])
        self.assertAlmostEqual(
            summary["net_profit"], summary["ledger_realized_cash"]
        )

    def test_gap_stop_is_included_in_gap_exit_count(self):
        manager = TradeManager(initial_balance=1000, risk_percent=1)
        trade = manager.open_trade("BUY", 100, 99, 104)
        manager.update_trade(trade, {
            "open": 97, "high": 98, "low": 96
        })
        self.assertEqual(manager.get_summary()["gap_exits"], 1)

    def test_gap_exit_keeps_gap_reason_and_counts_separately(self):
        manager = TradeManager(initial_balance=1000, risk_percent=1)
        trade = manager.open_trade("BUY", 100, 99, 104)

        manager.close_trade(
            trade, 102, "GAP_EXIT",
            exit_reason="GAP_EXIT",
            exit_time="2025-04-20T00:00:00"
        )

        summary = manager.get_summary()
        row = summary["trades"][0]

        self.assertEqual(row["exit_reason"], "GAP_EXIT")
        self.assertEqual(row["result"], "TP")
        self.assertEqual(row["realized_r"], 2.0)
        self.assertEqual(summary["gap_exits"], 1)
        self.assertEqual(summary["wins"], 1)
        self.assertEqual(summary["open_trades"], 0)


    def test_buy_ambiguous_candle_prefers_break_even_before_partial(self):
        # OHLC cannot reveal whether +2R or the return to entry happened first.
        # The engine applies its conservative policy: close at BE, no partial credit.
        manager = TradeManager()
        trade = manager.open_trade("BUY", 100, 99, 104)

        manager.update_trade(trade, {"high": 102, "low": 100})

        self.assertEqual(trade.status, "CLOSED")
        self.assertEqual(trade.result, "BE")
        self.assertEqual(trade.realized_r, 0.0)
        self.assertFalse(trade.partial_closed)
        self.assertEqual(trade.remaining_volume, 0.0)

    def test_sell_ambiguous_candle_prefers_break_even_before_partial(self):
        # Mirror of the BUY case for SELL positions.
        manager = TradeManager()
        trade = manager.open_trade("SELL", 100, 101, 96)

        manager.update_trade(trade, {"high": 100, "low": 98})

        self.assertEqual(trade.status, "CLOSED")
        self.assertEqual(trade.result, "BE")
        self.assertEqual(trade.realized_r, 0.0)
        self.assertFalse(trade.partial_closed)
        self.assertEqual(trade.remaining_volume, 0.0)



    def test_sell_initial_stop_has_priority_when_candle_crosses_both_sides(self):
        manager = TradeManager()
        trade = manager.open_trade("SELL", 100, 101, 96)

        manager.update_trade(trade, {"high": 102, "low": 95})

        self.assertEqual(trade.status, "CLOSED")
        self.assertEqual(trade.result, "SL")
        self.assertEqual(trade.exit_reason, "SL")
        self.assertEqual(trade.realized_r, -1.0)


    def test_non_finite_trade_prices_are_rejected(self):
        for value in (float("nan"), float("inf"), float("-inf")):
            with self.subTest(value=value):
                with self.assertRaisesRegex(ValueError, "finite numbers"):
                    self.manager.open_trade("BUY", value, 99, 104)

    def test_non_finite_initial_balance_and_risk_are_rejected(self):
        for value in (float("nan"), float("inf"), float("-inf")):
            with self.subTest(balance=value):
                with self.assertRaises(ValueError):
                    TradeManager(initial_balance=value)
            with self.subTest(risk=value):
                with self.assertRaises(ValueError):
                    TradeManager(risk_percent=value)


    def test_buy_same_candle_dual_target_uses_conservative_nearer_level(self):
        manager = TradeManager()
        trade = manager.open_trade("BUY", 100, 99, 102.5)

        manager.update_trade(trade, {"high": 103, "low": 101})

        self.assertEqual(trade.status, "CLOSED")
        self.assertEqual(trade.exit_price, 102.5)
        self.assertEqual(trade.realized_r, 2.25)

    def test_sell_same_candle_dual_target_uses_conservative_nearer_level(self):
        manager = TradeManager()
        trade = manager.open_trade("SELL", 100, 101, 97.5)

        manager.update_trade(trade, {"high": 99, "low": 97})

        self.assertEqual(trade.status, "CLOSED")
        self.assertEqual(trade.exit_price, 97.5)
        self.assertEqual(trade.realized_r, 2.25)



    def test_non_finite_exit_price_is_rejected_without_mutating_trade(self):
        for value in (float("nan"), float("inf"), float("-inf")):
            manager = TradeManager()
            trade = manager.open_trade("BUY", 100, 99, 104)
            with self.subTest(value=value):
                with self.assertRaisesRegex(ValueError, "Exit price"):
                    manager.close_trade(trade, value, "TP")
                self.assertEqual(trade.status, "OPEN")
                self.assertEqual(manager.balance, 1000.0)

    def test_invalid_candle_range_is_rejected_without_mutating_trade(self):
        invalid_candles = [
            {"high": 100, "low": 101},
            {"high": float("inf"), "low": 99},
            {"high": float("nan"), "low": 99},
            {"low": 99},
        ]
        for candle in invalid_candles:
            manager = TradeManager()
            trade = manager.open_trade("BUY", 100, 99, 104)
            with self.subTest(candle=candle):
                with self.assertRaises(ValueError):
                    manager.update_trade(trade, candle)
                self.assertEqual(trade.status, "OPEN")
                self.assertEqual(trade.realized_r, 0.0)
                self.assertEqual(manager.balance, 1000.0)



    def test_invalid_or_incompatible_timestamps_do_not_break_summary(self):
        manager = TradeManager()
        malformed = manager.open_trade(
            "BUY", 100, 99, 104, entry_time="not-a-date"
        )
        manager.close_trade(
            malformed, 103, "TP", exit_time="also-not-a-date"
        )

        mixed_timezone = manager.open_trade(
            "BUY", 100, 99, 104, entry_time="2025-01-02T10:00:00"
        )
        manager.close_trade(
            mixed_timezone, 103, "TP",
            exit_time="2025-01-02T10:17:00+00:00"
        )

        rows = manager.get_summary()["trades"]
        self.assertIsNone(rows[0]["duration_minutes"])
        self.assertIsNone(rows[1]["duration_minutes"])


    def test_cannot_open_new_trade_after_balance_is_depleted(self):
        manager = TradeManager(initial_balance=1000, risk_percent=100)
        trade = manager.open_trade("BUY", 100, 99, 104)
        manager.close_trade(trade, 99, "SL")

        self.assertEqual(manager.balance, 0.0)
        with self.assertRaisesRegex(ValueError, "Insufficient balance"):
            manager.open_trade("BUY", 100, 99, 104)

    def test_cannot_open_new_trade_with_negative_balance(self):
        manager = TradeManager(initial_balance=1000, risk_percent=100)
        trade = manager.open_trade("BUY", 100, 99, 104)
        manager.close_trade(trade, 98, "GAP_EXIT")

        self.assertLess(manager.balance, 0)
        with self.assertRaisesRegex(ValueError, "Insufficient balance"):
            manager.open_trade("BUY", 100, 99, 104)


    def test_custom_execution_thresholds_and_partial_size_are_applied(self):
        manager = TradeManager(
            initial_balance=1000,
            risk_percent=1,
            minimum_structural_rr=2,
            break_even_at_r=1.5,
            partial_close_at_r=2.5,
            partial_close_percent=25,
            final_target_r=4
        )
        trade = manager.open_trade("BUY", 100, 99, 104)

        manager.update_trade(trade, {"high": 101.5, "low": 101})
        self.assertTrue(trade.break_even_activated)
        self.assertEqual(trade.stop_loss, 100)

        manager.update_trade(trade, {"high": 102.5, "low": 101.5})
        self.assertTrue(trade.partial_closed)
        self.assertAlmostEqual(trade.remaining_volume, 0.75)
        self.assertAlmostEqual(trade.realized_r, 0.625)
        self.assertAlmostEqual(trade.realized_cash, 6.25)

        manager.update_trade(trade, {"high": 104, "low": 103})
        self.assertEqual(trade.status, "CLOSED")
        self.assertAlmostEqual(trade.realized_r, 3.625)
        self.assertAlmostEqual(manager.balance, 1036.25)



    def test_partial_exit_uses_better_open_price_on_buy_gap(self):
        manager = TradeManager(initial_balance=1000, risk_percent=1)
        trade = manager.open_trade("BUY", 100, 99, 104)
        manager.update_trade(trade, {
            "open": 102.5, "high": 103, "low": 102, "time": "2025-01-01T10:00:00"
        })
        self.assertTrue(trade.partial_closed)
        self.assertEqual(trade.partial_exit_price, 102.5)
        self.assertAlmostEqual(trade.realized_r, 1.25)
        self.assertAlmostEqual(trade.realized_cash, 12.5)

    def test_partial_exit_uses_better_open_price_on_sell_gap(self):
        manager = TradeManager(initial_balance=1000, risk_percent=1)
        trade = manager.open_trade("SELL", 100, 101, 96)
        manager.update_trade(trade, {
            "open": 97.5, "high": 98, "low": 97, "time": "2025-01-01T10:00:00"
        })
        self.assertTrue(trade.partial_closed)
        self.assertEqual(trade.partial_exit_price, 97.5)
        self.assertAlmostEqual(trade.realized_r, 1.25)
        self.assertAlmostEqual(trade.realized_cash, 12.5)


    def test_buy_gap_through_both_targets_fills_both_at_open(self):
        manager = TradeManager(initial_balance=1000, risk_percent=1)
        trade = manager.open_trade("BUY", 100, 99, 103)
        manager.update_trade(trade, {
            "open": 104, "high": 105, "low": 103.5,
            "time": "2025-01-01T10:00:00"
        })
        self.assertEqual(trade.status, "CLOSED")
        self.assertEqual(trade.partial_exit_price, 104)
        self.assertEqual(trade.exit_price, 104)
        self.assertAlmostEqual(trade.realized_r, 4.0)

    def test_sell_gap_through_both_targets_fills_both_at_open(self):
        manager = TradeManager(initial_balance=1000, risk_percent=1)
        trade = manager.open_trade("SELL", 100, 101, 97)
        manager.update_trade(trade, {
            "open": 96, "high": 96.5, "low": 95,
            "time": "2025-01-01T10:00:00"
        })
        self.assertEqual(trade.status, "CLOSED")
        self.assertEqual(trade.partial_exit_price, 96)
        self.assertEqual(trade.exit_price, 96)
        self.assertAlmostEqual(trade.realized_r, 4.0)

    def test_explicit_broker_risk_amount_controls_cash_accounting(self):
        manager = TradeManager(initial_balance=1000, risk_percent=1)
        trade = manager.open_trade(
            "BUY", 100, 99, 104, risk_amount_override=4.5
        )

        self.assertEqual(trade.risk_amount, 4.5)
        manager.close_trade(trade, 102, "TP")

        self.assertEqual(trade.realized_r, 2.0)
        self.assertEqual(trade.realized_cash, 9.0)
        self.assertEqual(manager.balance, 1009.0)
        self.assertTrue(manager.get_summary()["cash_reconciliation_ok"])

    def test_invalid_broker_risk_amount_is_rejected(self):
        for value in (0, -1, float("nan"), float("inf"), "invalid", 1001):
            with self.subTest(value=value):
                manager = TradeManager(initial_balance=1000)
                with self.assertRaisesRegex(ValueError, "monetary risk"):
                    manager.open_trade(
                        "BUY", 100, 99, 104, risk_amount_override=value
                    )
                self.assertEqual(manager.trades, [])
                self.assertEqual(manager.balance, 1000.0)


    def test_commission_is_charged_at_entry_and_full_exit(self):
        manager = TradeManager(
            initial_balance=1000, risk_percent=1,
            commission_per_lot_per_side=2.0
        )
        trade = manager.open_trade("BUY", 100, 99, 104, lots=0.1)
        self.assertAlmostEqual(manager.balance, 999.8)
        manager.close_trade(trade, 103, "TP")
        self.assertAlmostEqual(trade.execution_costs, 0.4)
        self.assertAlmostEqual(manager.balance, 1029.6)
        summary = manager.get_summary()
        self.assertTrue(summary["cash_reconciliation_ok"])
        self.assertAlmostEqual(summary["total_execution_costs"], 0.4)
        self.assertAlmostEqual(summary["net_profit"], 29.6)

    def test_commission_is_charged_proportionally_on_partial_and_final_exits(self):
        manager = TradeManager(
            initial_balance=1000, risk_percent=1,
            commission_per_lot_per_side=2.0
        )
        trade = manager.open_trade("BUY", 100, 99, 104, lots=0.1)
        manager.update_trade(trade, {"high": 102, "low": 101})
        self.assertAlmostEqual(trade.execution_costs, 0.3)
        manager.close_trade(trade, 103, "TP")
        self.assertAlmostEqual(trade.execution_costs, 0.4)
        self.assertAlmostEqual(manager.balance, 1024.6)
        self.assertTrue(manager.get_summary()["cash_reconciliation_ok"])

    def test_commission_requires_volume(self):
        manager = TradeManager(commission_per_lot_per_side=1.0)
        with self.assertRaisesRegex(ValueError, "Lots are required"):
            manager.open_trade("BUY", 100, 99, 104)
        self.assertEqual(manager.trades, [])
        self.assertEqual(manager.balance, 1000.0)


if __name__ == "__main__":
    unittest.main()
