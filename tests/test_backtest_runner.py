
# AURA FLOW — Backtest Runner Tests V10

import unittest
import pandas as pd
from io import StringIO
from contextlib import redirect_stdout
from unittest.mock import patch

from engine.backtest_runner import (
    run_backtest,
    run_backtest_with_timeframes,
    print_backtest_report,
    add_usd_equivalents
)


class TestBacktestRunner(unittest.TestCase):

    def test_runner_honors_explicit_confirmed_candle_close_entry(self):
        data = pd.DataFrame([
            {"time": "2025-01-06 10:00", "open": 100.0, "high": 100.2, "low": 99.8, "close": 100.0},
            {"time": "2025-01-06 10:03", "open": 101.0, "high": 101.2, "low": 100.8, "close": 101.1},
            {"time": "2025-01-06 10:04", "open": 101.1, "high": 101.4, "low": 100.9, "close": 101.2},
        ])

        def signal_function(index, history):
            if index == 0:
                return {
                    "signal": "BUY",
                    "entry_price": 100.5,
                    "entry_time": "2025-01-06T10:03:00",
                    "entry_timing": "NEXT_M3_CLOSE",
                    "stop_loss": 99.0,
                    "structural_target": 104.0,
                    "target_r": 3.0
                }
            return None

        results = run_backtest(data, signal_function)
        trade = results["trades"][0]

        self.assertEqual(trade["entry"], 100.5)
        self.assertEqual(trade["entry_time"], "2025-01-06T10:03:00")
        self.assertEqual(trade["entry_timing"], "NEXT_M3_CLOSE")
        self.assertEqual(trade["structural_target"], 105.0)

    def test_runner_enters_at_next_candle_open(self):
        data = pd.DataFrame([
            {"open": 99.5, "high": 100, "low": 99.2, "close": 99.8},
            {"open": 100, "high": 100.8, "low": 99.5, "close": 100.5},
            {"open": 100.8, "high": 104, "low": 100.1, "close": 103.5}
        ])

        def signal_function(index, history):
            if index == 0:
                return {
                    "signal": "BUY",
                    "stop_loss": 99,
                    "structural_target": 104
                }
            return None

        results = run_backtest(data, signal_function)

        self.assertEqual(results["total_trades"], 1)
        self.assertEqual(results["wins"], 1)
        self.assertEqual(results["losses"], 0)
        self.assertEqual(results["total_r"], 2.5)

    def test_open_trade_is_closed_at_first_open_after_data_gap(self):
        data = pd.DataFrame([
            {"time": "2025-01-06 10:00", "open": 100, "high": 100.5, "low": 99.5, "close": 100},
            {"time": "2025-01-06 10:01", "open": 100, "high": 100.5, "low": 99.5, "close": 100},
            {"time": "2025-01-06 10:05", "open": 101, "high": 102, "low": 100.5, "close": 101.5},
            {"time": "2025-01-06 10:06", "open": 101.5, "high": 102, "low": 101, "close": 101.8}
        ])

        def signal_function(index, history):
            if index == 0:
                return {
                    "signal": "BUY",
                    "stop_loss": 99,
                    "structural_target": 104
                }
            return None

        results = run_backtest(data, signal_function)

        self.assertEqual(results["total_trades"], 1)
        self.assertEqual(results["closed_trades"], 1)
        self.assertEqual(results["gap_exits"], 1)
        self.assertEqual(results["open_trades"], 0)
        self.assertEqual(results["total_r"], 1.0)

    def test_pre_gap_mode_closes_at_last_observed_close(self):
        data = pd.DataFrame([
            {"time": "2025-01-06 10:00", "open": 100, "high": 100.5, "low": 99.5, "close": 100},
            {"time": "2025-01-06 10:01", "open": 100, "high": 100.8, "low": 99.8, "close": 100.5},
            {"time": "2025-01-06 10:05", "open": 101, "high": 102, "low": 100.5, "close": 101.5}
        ])

        def signal_function(index, history):
            if index == 0:
                return {
                    "signal": "BUY",
                    "stop_loss": 99,
                    "structural_target": 104
                }
            return None

        results = run_backtest(
            data, signal_function, close_before_gap=True
        )

        trade = results["trades"][0]
        self.assertEqual(results["closed_trades"], 1)
        self.assertEqual(results["pre_gap_exits"], 1)
        self.assertEqual(results["gap_exits"], 0)
        self.assertEqual(trade["exit_reason"], "PRE_GAP_EXIT")
        self.assertEqual(trade["exit_price"], 100.5)
        self.assertEqual(trade["exit_time"], "2025-01-06T10:01:00")
        self.assertEqual(results["total_r"], 0.5)

    def test_pending_signal_is_cancelled_across_data_gap(self):
        data = pd.DataFrame([
            {"time": "2025-01-06 10:00", "open": 100, "high": 100.5, "low": 99.5, "close": 100},
            {"time": "2025-01-06 10:05", "open": 100, "high": 101, "low": 99.5, "close": 100.5}
        ])

        def signal_function(index, history):
            if index == 0:
                return {
                    "signal": "BUY",
                    "stop_loss": 99,
                    "structural_target": 104
                }
            return None

        results = run_backtest(data, signal_function)

        self.assertEqual(results["total_trades"], 0)
        self.assertEqual(results["gap_exits"], 0)

    def test_signal_indices_limit_strategy_evaluations(self):
        data = pd.DataFrame([
            {"open": 100, "high": 101, "low": 99, "close": 100},
            {"open": 100, "high": 101, "low": 99, "close": 100},
            {"open": 100, "high": 101, "low": 99, "close": 100}
        ])
        calls = []

        results = run_backtest(
            data,
            lambda index, history: calls.append(index),
            signal_indices={1}
        )

        self.assertEqual(calls, [1])
        self.assertEqual(results["total_trades"], 0)

    def test_runner_preserves_signal_diagnostics_in_trade_ledger(self):
        data = pd.DataFrame([
            {"open": 100, "high": 100.5, "low": 99.5, "close": 100},
            {"open": 100, "high": 100.5, "low": 99.5, "close": 100}
        ])

        def signal_function(index, history):
            if index == 0:
                return {
                    "signal": "SELL",
                    "stop_loss": 101,
                    "structural_target": 98,
                    "diagnostics": {
                        "h4_bias": "BULLISH",
                        "m15_direction": "BEARISH",
                        "scenario": "M15_INDEPENDENT",
                        "price_in_h4_zone": False,
                        "m15_sweep": "BUY_SIDE"
                    }
                }
            return None

        results = run_backtest(data, signal_function)
        trade = results["trades"][0]
        self.assertEqual(trade["h4_bias"], "BULLISH")
        self.assertEqual(trade["m15_direction"], "BEARISH")
        self.assertEqual(trade["scenario"], "M15_INDEPENDENT")
        self.assertFalse(trade["price_in_h4_zone"])
        self.assertEqual(trade["m15_sweep"], "BUY_SIDE")

    def test_runner_ignores_no_signal(self):
        data = pd.DataFrame([
            {"open": 100, "high": 100, "low": 99, "close": 99.5},
            {"open": 99.5, "high": 101, "low": 99.2, "close": 100}
        ])

        results = run_backtest(data, lambda index, history: None)

        self.assertEqual(results["total_trades"], 0)
        self.assertEqual(results["wins"], 0)

    def test_malformed_signal_is_rejected_without_crashing(self):
        data = pd.DataFrame([
            {"open": 100, "high": 100.5, "low": 99.5, "close": 100},
            {"open": 100, "high": 101, "low": 99.5, "close": 100.5}
        ])

        def signal_function(index, history):
            if index == 0:
                return "BUY"
            return None

        results = run_backtest(data, signal_function)

        self.assertEqual(results["total_trades"], 0)
        self.assertEqual(results["rejected_signals"], 1)

    def test_signal_with_malformed_diagnostics_is_rejected(self):
        data = pd.DataFrame([
            {"open": 100, "high": 100.5, "low": 99.5, "close": 100},
            {"open": 100, "high": 101, "low": 99.5, "close": 100.5}
        ])

        def signal_function(index, history):
            if index == 0:
                return {
                    "signal": "BUY",
                    "stop_loss": 99,
                    "structural_target": 104,
                    "diagnostics": "not-a-dictionary"
                }
            return None

        results = run_backtest(data, signal_function)

        self.assertEqual(results["total_trades"], 0)
        self.assertEqual(results["rejected_signals"], 1)

    def test_signal_on_last_candle_is_not_executed(self):
        data = pd.DataFrame([
            {"open": 100, "high": 101, "low": 99, "close": 100.5}
        ])

        def signal_function(index, history):
            return {
                "signal": "BUY",
                "stop_loss": 99,
                "structural_target": 104
            }

        results = run_backtest(data, signal_function)

        self.assertEqual(results["total_trades"], 0)

    def test_invalid_signal_is_rejected(self):
        data = pd.DataFrame([
            {"open": 100, "high": 100.5, "low": 99.5, "close": 100},
            {"open": 100, "high": 101, "low": 99.5, "close": 100.5}
        ])

        def signal_function(index, history):
            if index == 0:
                return {
                    "signal": "BUY",
                    "stop_loss": 100,
                    "structural_target": 104
                }
            return None

        results = run_backtest(data, signal_function)

        self.assertEqual(results["total_trades"], 0)

    def test_gap_at_next_open_rejects_trade_below_2r(self):
        data = pd.DataFrame([
            {"open": 100, "high": 101, "low": 99.5, "close": 100.5},
            {"open": 102, "high": 103, "low": 101.5, "close": 102.5}
        ])

        def signal_function(index, history):
            if index == 0:
                return {
                    "signal": "BUY",
                    "stop_loss": 99,
                    "structural_target": 104
                }
            return None

        results = run_backtest(data, signal_function)

        self.assertEqual(results["total_trades"], 0)
        self.assertEqual(results["closed_trades"], 0)

    def test_runner_does_not_open_second_trade_while_first_is_open(self):
        data = pd.DataFrame([
            {"open": 100, "high": 100.5, "low": 99.5, "close": 100},
            {"open": 100, "high": 100.8, "low": 99.5, "close": 100.5}
        ])

        calls = []

        def signal_function(index, history):
            calls.append(index)

            if index == 0:
                return {
                    "signal": "BUY",
                    "stop_loss": 99,
                    "structural_target": 104
                }

            if index == 1:
                return {
                    "signal": "SELL",
                    "stop_loss": 101,
                    "structural_target": 96
                }

            return None

        results = run_backtest(data, signal_function)

        self.assertEqual(results["total_trades"], 1)
        self.assertEqual(results["open_trades"], 1)
        self.assertEqual(calls, [0])

    def test_signal_function_never_receives_future_candles(self):
        data = pd.DataFrame([
            {"open": 10, "high": 11, "low": 9, "close": 10},
            {"open": 11, "high": 12, "low": 10, "close": 11},
            {"open": 12, "high": 13, "low": 11, "close": 12}
        ])

        observations = []

        def signal_function(index, history):
            observations.append({
                "index": index,
                "length": len(history),
                "last_close": history.iloc[-1]["close"]
            })
            return None

        run_backtest(data, signal_function)

        self.assertEqual(len(observations), 3)
        self.assertEqual(
            [item["index"] for item in observations],
            [0, 1, 2]
        )
        self.assertEqual(
            [item["length"] for item in observations],
            [1, 2, 3]
        )
        self.assertEqual(
            [item["last_close"] for item in observations],
            [10, 11, 12]
        )

    def test_report_displays_all_performance_metrics(self):
        results = {
            "total_trades": 10,
            "closed_trades": 8,
            "wins": 5,
            "losses": 2,
            "breakeven": 1,
            "open_trades": 2,
            "win_rate": 62.5,
            "total_r": 7.5,
            "average_r": 0.9375,
            "initial_balance": 1000.0,
            "final_balance": 1075.0,
            "net_profit": 75.0,
            "return_percent": 7.5
        }

        output = StringIO()

        with redirect_stdout(output):
            print_backtest_report(results)

        report = output.getvalue()

        expected_values = [
            "10", "8", "5", "2", "1",
            "7.5", "0.9375", "62.5", "1000.0",
            "1075.0", "75.0"
        ]

        for value in expected_values:
            self.assertIn(value, report)

        self.assertIn("AURA FLOW BACKTEST", report)
        self.assertIn("Trades clôturés", report)
        self.assertIn("Taux de réussite", report)
        self.assertIn("Résultat total", report)
        self.assertIn("Solde final", report)
        self.assertIn("Résultat brut théorique", report)
        self.assertIn("Rendement brut théorique", report)
        self.assertIn("Spread et slippage : non intégrés", report)
        self.assertIn("Ce n'est pas un relevé ni une performance broker garantie.", report)


    def test_runner_rejects_duplicate_timestamps(self):
        data = pd.DataFrame([
            {"time": "2025-01-06 10:00", "open": 100, "high": 101, "low": 99, "close": 100},
            {"time": "2025-01-06 10:00", "open": 100, "high": 101, "low": 99, "close": 100}
        ])
        with self.assertRaisesRegex(ValueError, "Horodatage en double"):
            run_backtest(data, lambda index, history: None)

    def test_runner_rejects_non_chronological_timestamps(self):
        data = pd.DataFrame([
            {"time": "2025-01-06 10:01", "open": 100, "high": 101, "low": 99, "close": 100},
            {"time": "2025-01-06 10:00", "open": 100, "high": 101, "low": 99, "close": 100}
        ])
        with self.assertRaisesRegex(ValueError, "strictement chronologiques"):
            run_backtest(data, lambda index, history: None)

    def test_runner_rejects_invalid_timestamp(self):
        data = pd.DataFrame([
            {"time": "not-a-date", "open": 100, "high": 101, "low": 99, "close": 100}
        ])
        with self.assertRaisesRegex(ValueError, "Horodatage invalide"):
            run_backtest(data, lambda index, history: None)

    def test_runner_rejects_nonpositive_prices(self):
        data = pd.DataFrame([
            {"open": 100, "high": 101, "low": 0, "close": 100}
        ])
        with self.assertRaisesRegex(ValueError, "nul ou négatif"):
            run_backtest(data, lambda index, history: None)

    def test_multi_timeframe_runner_validates_data_before_preparation(self):
        data = pd.DataFrame([
            {"time": "2025-01-06 10:00", "open": 100, "high": 101, "low": 0, "close": 100}
        ])
        with patch("engine.backtest_runner.prepare_all_timeframes") as prepare:
            with self.assertRaisesRegex(ValueError, "nul ou négatif"):
                run_backtest_with_timeframes(data, signal_function=lambda *args: None)
            prepare.assert_not_called()


    def test_runner_integrates_hfm_premium_sizing_and_ledger(self):
        data = pd.DataFrame([
            {"open": 3000, "high": 3001, "low": 2999, "close": 3000},
            {"open": 3000.1, "high": 3009.0, "low": 3000.1, "close": 3008.0},
            {"open": 3010.0, "high": 3035.0, "low": 3010.0, "close": 3031.1},
        ])

        def signal_function(index, history):
            if index == 0:
                return {
                    "signal": "BUY",
                    "stop_loss": 2990.1,
                    "structural_target": 3030.1
                }
            return None

        with patch("engine.backtest_runner.INITIAL_BALANCE", 1000.0):
            results = run_backtest(
                data, signal_function, hfm_account_type="PREMIUM"
            )

        trade = results["trades"][0]
        self.assertEqual(results["account_currency"], "USD")
        self.assertEqual(trade["account_currency"], "USD")
        self.assertEqual(trade["lots"], 0.01)
        self.assertEqual(trade["risk_amount"], 10.0)
        self.assertEqual(trade["realized_r"], 2.5)
        self.assertEqual(trade["realized_cash"], 25.0)
        self.assertEqual(results["net_profit"], 25.0)
        self.assertTrue(results["cash_reconciliation_ok"])

    def test_runner_integrates_hfm_cent_currency_without_usd_conversion(self):
        data = pd.DataFrame([
            {"open": 3000, "high": 3001, "low": 2999, "close": 3000},
            {"open": 3000.1, "high": 3009.0, "low": 3000.1, "close": 3008.0},
            {"open": 3010.0, "high": 3035.0, "low": 3010.0, "close": 3031.1},
        ])

        def signal_function(index, history):
            if index == 0:
                return {
                    "signal": "BUY",
                    "stop_loss": 2990.1,
                    "structural_target": 3030.1
                }
            return None

        with patch("engine.backtest_runner.INITIAL_BALANCE", 10000.0):
            results = run_backtest(
                data, signal_function, hfm_account_type="CENT"
            )

        trade = results["trades"][0]
        self.assertEqual(results["account_currency"], "USC")
        self.assertEqual(trade["account_currency"], "USC")
        self.assertEqual(trade["lots"], 0.1)
        self.assertEqual(trade["risk_amount"], 100.0)
        self.assertEqual(trade["realized_r"], 2.5)
        self.assertEqual(trade["realized_cash"], 250.0)
        self.assertEqual(results["net_profit"], 250.0)
        self.assertTrue(results["cash_reconciliation_ok"])


    def test_cent_summary_adds_usd_equivalents_without_changing_usc(self):
        summary = {
            "account_currency": "USC",
            "initial_balance": 100000.0,
            "final_balance": 92428.70,
            "net_profit": -7571.30
        }
        result = add_usd_equivalents(summary)
        self.assertEqual(result["initial_balance"], 100000.0)
        self.assertEqual(result["final_balance"], 92428.70)
        self.assertEqual(result["initial_balance_usd"], 1000.0)
        self.assertEqual(result["final_balance_usd"], 924.29)
        self.assertEqual(result["net_profit_usd"], -75.71)

    def test_usd_summary_is_not_scaled(self):
        summary = {
            "account_currency": "USD",
            "initial_balance": 1000.0,
            "final_balance": 924.29,
            "net_profit": -75.71
        }
        result = add_usd_equivalents(summary)
        self.assertEqual(result["final_balance_usd"], 924.29)

    def test_unknown_currency_is_not_converted(self):
        summary = {"account_currency": "XOF", "final_balance": 600000.0}
        result = add_usd_equivalents(summary)
        self.assertNotIn("final_balance_usd", result)


    def test_gap_open_targets_execute_before_later_intrabar_retrace(self):
        data = pd.DataFrame([
            {"time": "2025-01-06 10:00", "open": 100, "high": 100.2, "low": 99.8, "close": 100},
            {"time": "2025-01-06 10:01", "open": 100, "high": 100.5, "low": 99.8, "close": 100.2},
            {"time": "2025-01-06 10:05", "open": 104, "high": 104.5, "low": 99.5, "close": 100},
        ])

        def signal_function(index, history):
            if index == 0:
                return {
                    "signal": "BUY",
                    "stop_loss": 99,
                    "structural_target": 103,
                    "target_r": 3.0
                }
            return None

        results = run_backtest(data, signal_function, process_gap_orders=True)
        trade = results["trades"][0]
        self.assertEqual(trade["partial_exit_price"], 104)
        self.assertEqual(trade["exit_price"], 104)
        self.assertEqual(trade["exit_reason"], "TP")
        self.assertEqual(trade["realized_r"], 4.0)

    def test_gap_open_processes_partial_and_target_orders_before_forced_exit(self):
        data = pd.DataFrame([
            {"time": "2025-01-06 10:00", "open": 100, "high": 100.2, "low": 99.8, "close": 100},
            {"time": "2025-01-06 10:01", "open": 100, "high": 100.5, "low": 99.8, "close": 100.2},
            # Interruption de données : ouverture au-delà de 2R et 3R.
            {"time": "2025-01-06 10:05", "open": 104, "high": 104.5, "low": 103.5, "close": 104.2},
            {"time": "2025-01-06 10:06", "open": 104.2, "high": 104.4, "low": 104.0, "close": 104.1}
        ])

        def signal_function(index, history):
            if index == 0:
                return {
                    "signal": "BUY",
                    "stop_loss": 99,
                    "structural_target": 103,
                    "target_r": 3.0
                }
            return None

        results = run_backtest(data, signal_function, process_gap_orders=True)
        trade = results["trades"][0]

        self.assertEqual(results["total_trades"], 1)
        self.assertEqual(results["closed_trades"], 1)
        self.assertEqual(trade["partial_exit_price"], 104)
        self.assertEqual(trade["exit_price"], 104)
        self.assertEqual(trade["exit_reason"], "TP")
        self.assertEqual(trade["realized_r"], 4.0)


if __name__ == "__main__":
    unittest.main()
