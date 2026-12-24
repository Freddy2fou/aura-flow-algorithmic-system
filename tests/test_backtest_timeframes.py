
# AURA FLOW — Backtest Timeframe Tests V4

import unittest
import pandas as pd
from unittest.mock import patch

from engine.backtest_runner import run_backtest_with_timeframes
from engine.multi_timeframe import prepare_all_timeframes


def make_data(periods):
    return pd.DataFrame({
        "time": pd.date_range(
            "2026-01-01 22:00",
            periods=periods,
            freq="min"
        ),
        "open": [100.0] * periods,
        "high": [102.0] * periods,
        "low": [99.0] * periods,
        "close": [101.0] * periods
    })


class TestBacktestTimeframes(unittest.TestCase):

    def test_signal_receives_all_three_timeframes(self):
        data = make_data(20)
        received = []

        def signal_function(index, history, timeframes):
            received.append(timeframes)
            return None

        run_backtest_with_timeframes(data, signal_function)

        self.assertTrue(received)
        last = received[-1]

        self.assertIn("H4", last)
        self.assertIn("M15", last)
        self.assertIn("M1", last)

    def test_m15_is_unavailable_before_close(self):
        data = make_data(15)
        observations = {}

        def signal_function(index, history, timeframes):
            observations[index] = len(timeframes["M15"])
            return None

        run_backtest_with_timeframes(data, signal_function)

        self.assertEqual(observations[13], 0)
        self.assertEqual(observations[14], 1)

    def test_h4_is_unavailable_before_close(self):
        data = make_data(241)
        observations = {}

        def signal_function(index, history, timeframes):
            observations[index] = len(timeframes["H4"])
            return None

        run_backtest_with_timeframes(data, signal_function)

        self.assertEqual(observations[238], 0)
        self.assertEqual(observations[239], 1)

    def test_m1_history_never_contains_future_data(self):
        data = make_data(20)
        observations = []

        def signal_function(index, history, timeframes):
            observations.append((
                index,
                len(timeframes["M1"])
            ))
            return None

        run_backtest_with_timeframes(data, signal_function)

        for index, m1_length in observations:
            self.assertEqual(m1_length, index + 1)

    def test_default_runner_calls_real_strategy_connector(self):
        data = make_data(241)
        observations = []

        def connector_spy(index, history, timeframes):
            observations.append({
                "index": index,
                "h4": len(timeframes["H4"]),
                "m15": len(timeframes["M15"]),
                "m1": len(timeframes["M1"])
            })
            return None

        prepared = prepare_all_timeframes(data)
        prepared["M1_STRUCTURED"].loc[240, "bos"] = "BULLISH"

        with patch(
            "engine.backtest_runner.prepare_all_timeframes",
            return_value=prepared
        ):
            with patch(
                "engine.aura_flow_strategy.generate_official_aura_flow_signal",
                side_effect=connector_spy
            ) as connector:

                results = run_backtest_with_timeframes(data)

        self.assertTrue(connector.called)
        self.assertTrue(observations)

        last = observations[-1]

        self.assertEqual(last["index"], 240)
        self.assertEqual(last["h4"], 1)
        self.assertEqual(last["m15"], 16)
        self.assertEqual(last["m1"], 241)

        self.assertEqual(results["total_trades"], 0)


if __name__ == "__main__":
    unittest.main()
