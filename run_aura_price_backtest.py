"""Standalone AURA PRICE ACTION backtest on the shared XAUUSD M1 history."""
import argparse
import os
from pathlib import Path

import numpy as np
import pandas as pd

from engine.aura_price_action import (
    generate_aura_price_action_signal,
    reset_aura_price_action_cache,
)
from engine.backtest_runner import run_backtest, print_backtest_report
from engine.data_loader import load_market_data
from engine.data_validation import validate_market_data
from engine.multi_timeframe import prepare_timeframe
from engine.price_action_schedule import is_price_action_entry_time


def prepare_m3(data):
    candles = data.copy()
    candles["time"] = pd.to_datetime(candles["time"])
    candles = candles.sort_values("time").set_index("time")
    rule = "3min"
    aggregated = candles.resample(
        rule, label="left", closed="left"
    ).agg({
        "open": "first", "high": "max", "low": "min", "close": "last"
    })
    # Each source row is one validated, unique M1 candle. Three rows in a
    # left-closed 3-minute bucket therefore represent a complete M3 candle.
    # Avoid two Python-level resample.apply(lambda ...) passes per bucket:
    # across 22 years those callbacks dominate preparation time.
    counts = candles["close"].resample(
        rule, label="left", closed="left"
    ).count()
    valid = counts.eq(3)
    return aggregated.loc[valid].dropna().reset_index()


def run_price_action_backtest(
    data, hfm_account_type=None, ledger_path=None,
):
    reset_aura_price_action_cache()
    validation = validate_market_data(data)
    if not validation["valid"]:
        raise ValueError(f"Invalid XAUUSD history: {validation}")
    data = data.sort_values("time").reset_index(drop=True).copy()
    data["time"] = pd.to_datetime(data["time"])

    h4 = prepare_timeframe(data, "H4")
    m15 = prepare_timeframe(data, "M15")
    m3 = prepare_m3(data)
    m3_times = pd.to_datetime(m3["time"])
    h4_times = pd.to_datetime(h4["time"])
    m15_times = pd.to_datetime(m15["time"])
    # Reuse immutable NumPy clocks at every M3 decision instead of converting
    # the complete M15/M3 time columns hundreds of thousands of times.
    time_arrays = {
        "M15": m15_times.to_numpy(dtype="datetime64[ns]", copy=False),
        "M3": m3_times.to_numpy(dtype="datetime64[ns]", copy=False),
    }

    minute_times = pd.to_datetime(data["time"])
    # Vectorized M3-close -> M1-row mapping. The previous Python loop
    # iterated over every M3 candle in the 22-year history.
    third_minutes = m3_times.to_numpy(dtype="datetime64[ns]") + np.timedelta64(2, "m")
    minute_values = minute_times.to_numpy(dtype="datetime64[ns]")
    minute_indices = np.searchsorted(minute_values, third_minutes, side="left")
    valid_indices = minute_indices < len(minute_values)
    valid_indices &= minute_values[np.minimum(minute_indices, len(minute_values) - 1)] == third_minutes
    signal_indices = set(minute_indices[valid_indices].astype(np.int64).tolist())
    def signal_at(index, history):
        decision_close = pd.to_datetime(history.iloc[-1]["time"]) + pd.Timedelta(minutes=1)
        entry_window_open = is_price_action_entry_time(decision_close)

        h4_end = h4_times.searchsorted(
            decision_close - pd.Timedelta(hours=4), side="right"
        )
        m15_end = m15_times.searchsorted(
            decision_close - pd.Timedelta(minutes=15), side="right"
        )
        m3_end = m3_times.searchsorted(
            decision_close - pd.Timedelta(minutes=3), side="right"
        )
        available = {
            "H4": h4.iloc[:h4_end],
            "M15": m15.iloc[:m15_end],
            "M3": m3.iloc[:m3_end],
        }
        current_m3 = available["M3"]
        if current_m3.empty:
            return None

        # The M3 candle that closes beyond the wedge trendline is the
        # confirmation. Do not add an extra one- or two-candle waiting rule.
        signal = generate_aura_price_action_signal(
            available, decision_close, time_arrays=time_arrays
        )
        if signal is None or not entry_window_open:
            return None

        confirmed_signal = dict(signal)
        entry_price = float(current_m3.iloc[-1]["close"])
        confirmed_signal["entry_price"] = entry_price
        confirmed_signal["entry_time"] = decision_close.isoformat()
        confirmed_signal["entry_timing"] = "M3_WEDGE_BREAKOUT_CLOSE"
        diagnostics = dict(confirmed_signal.get("diagnostics") or {})
        diagnostics["m3_entry_confirmation"] = "WEDGE_BREAKOUT_CANDLE_CLOSE"
        diagnostics["m3_completed_candles_after_breakout"] = 0
        diagnostics["entry_extension_from_breakout_r"] = 0.0
        diagnostics["max_allowed_entry_extension_r"] = 0.5
        confirmed_signal["diagnostics"] = diagnostics
        confirmed_signal.pop("_breakout_line", None)
        confirmed_signal.pop("_breakout_line_slope", None)
        return confirmed_signal

    results = run_backtest(
        data,
        signal_at,
        signal_indices=signal_indices,
        hfm_account_type=hfm_account_type,
        process_gap_orders=True,
    )
    if ledger_path and results.get("trades"):
        Path(ledger_path).parent.mkdir(parents=True, exist_ok=True)
        pd.DataFrame(results["trades"]).to_csv(ledger_path, index=False)
        print(f"Journal AURA PRICE ACTION : {ledger_path}")
    print("\n========== AURA PRICE ACTION ==========")
    print_backtest_report(results, strategy_name="AURA PRICE ACTION")
    return results


def main():
    parser = argparse.ArgumentParser(
        description="Backtest AURA PRICE ACTION independently on XAUUSD M1."
    )
    parser.add_argument("file", help="CSV XAUUSD M1")
    args = parser.parse_args()
    source = Path(args.file)
    if not source.is_file():
        raise SystemExit(f"Fichier introuvable : {source}")
    data = load_market_data(str(source))
    run_price_action_backtest(
        data,
        hfm_account_type=os.getenv("AURA_FLOW_HFM_ACCOUNT_TYPE", "").strip().upper() or None,
        ledger_path=os.getenv(
            "AURA_PRICE_LEDGER_PATH",
            "results/aura_price_action_trade_ledger.csv"
        ),
    )


if __name__ == "__main__":
    main()
