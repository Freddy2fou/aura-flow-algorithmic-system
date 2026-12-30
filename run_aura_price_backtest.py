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


def advance_pending_breakout(pending, current_m3, history, decision_close):
    """Enter on the first valid post-breakout M3 close; otherwise try the next."""
    signal = pending.get("signal")
    if signal is None or current_m3 is None or current_m3.empty:
        return None
    pending["elapsed_m3_closes"] += 1
    confirmation = current_m3.iloc[-1]
    stop = float(signal["stop_loss"])
    direction = signal["direction"]
    reference = float(signal["_breakout_reference"])
    risk_at_breakout = abs(reference - stop)
    breakout_target = (
        reference + 3.0 * risk_at_breakout
        if direction == "BUY"
        else reference - 3.0 * risk_at_breakout
    )
    if direction == "BUY":
        invalidated = float(confirmation["low"]) <= stop
        target_reached = float(confirmation["high"]) >= breakout_target
    else:
        invalidated = float(confirmation["high"]) >= stop
        target_reached = float(confirmation["low"]) <= breakout_target
    if invalidated or target_reached:
        pending["signal"] = None
        pending["elapsed_m3_closes"] = 0
        return None

    # A confirmation candle must close beyond the broken wedge trendline.
    # If the first completed candle does not confirm, allow the next one.
    line = float(signal["_breakout_line"]) + (
        float(signal["_breakout_line_slope"]) * pending["elapsed_m3_closes"]
    )
    close = float(confirmation["close"])
    confirmed = close > line if direction == "BUY" else close < line
    if not confirmed:
        if pending["elapsed_m3_closes"] >= 2:
            pending["signal"] = None
            pending["elapsed_m3_closes"] = 0
        return None

    entry_price = close
    valid_side = entry_price > stop if direction == "BUY" else entry_price < stop
    if not valid_side:
        pending["signal"] = None
        pending["elapsed_m3_closes"] = 0
        return None

    # Reject a confirmation that has already travelled too far from the
    # breakout reference. This prevents a late chase after the M3 break.
    extension = (
        (entry_price - reference) / risk_at_breakout
        if direction == "BUY"
        else (reference - entry_price) / risk_at_breakout
    )
    if extension > 0.5:
        pending["signal"] = None
        pending["elapsed_m3_closes"] = 0
        return None

    risk = abs(entry_price - stop)
    confirmed_signal = {
        key: value for key, value in signal.items()
        if not key.startswith("_")
    }
    confirmed_signal["entry_price"] = entry_price
    confirmed_signal["entry_time"] = pd.to_datetime(decision_close).isoformat()
    confirmed_signal["entry_timing"] = "FIRST_VALID_M3_CLOSE_AFTER_BREAKOUT"
    confirmed_signal["structural_target"] = (
        entry_price + 3.0 * risk if direction == "BUY"
        else entry_price - 3.0 * risk
    )
    confirmed_signal["diagnostics"] = dict(confirmed_signal.get("diagnostics") or {})
    confirmed_signal["diagnostics"]["m3_entry_confirmation"] = (
        "FIRST_VALID_POST_BREAKOUT_M3_CLOSE"
        if pending["elapsed_m3_closes"] == 1
        else "SECOND_M3_CLOSE_AFTER_FIRST_FAILED_CONFIRMATION"
    )
    confirmed_signal["diagnostics"]["m3_completed_candles_after_breakout"] = (
        pending["elapsed_m3_closes"]
    )
    confirmed_signal["diagnostics"]["entry_extension_from_breakout_r"] = round(extension, 4)
    confirmed_signal["diagnostics"]["max_allowed_entry_extension_r"] = 0.5
    pending["signal"] = None
    pending["elapsed_m3_closes"] = 0
    return confirmed_signal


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
    pending_breakout = {
        "signal": None,
        "elapsed_m3_closes": 0,
        "last_decision_close": None,
    }

    def signal_at(index, history):
        decision_close = pd.to_datetime(history.iloc[-1]["time"]) + pd.Timedelta(minutes=1)
        previous_decision = pending_breakout["last_decision_close"]
        if (
            previous_decision is not None
            and decision_close - previous_decision > pd.Timedelta(minutes=3)
        ):
            pending_breakout["signal"] = None
            pending_breakout["elapsed_m3_closes"] = 0
        pending_breakout["last_decision_close"] = decision_close

        # Detect formations continuously. The selected schedule restricts
        # execution only, not structural analysis or breakout detection.
        # This lets a breakout formed just before an allowed window receive
        # its first/second M3 confirmation inside that window.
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

        if pending_breakout["signal"] is not None:
            confirmed = advance_pending_breakout(
                pending_breakout, current_m3, history, decision_close,
            )
            return confirmed if confirmed is not None and entry_window_open else None

        signal = generate_aura_price_action_signal(available, decision_close, time_arrays=time_arrays)
        if signal is None:
            return None
        signal = dict(signal)
        signal["_breakout_reference"] = float(current_m3.iloc[-1]["close"])
        signal["_breakout_line"] = float(signal.pop("_breakout_line"))
        signal["_breakout_line_slope"] = float(signal.pop("_breakout_line_slope"))
        pending_breakout["signal"] = signal
        pending_breakout["elapsed_m3_closes"] = 0
        return None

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
