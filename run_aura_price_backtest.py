"""Standalone AURA PRICE ACTION backtest launcher (kept separate from AURA FLOW)."""
import argparse
import os
from pathlib import Path

import numpy as np
import pandas as pd

from engine.aura_price_action import generate_aura_price_action_signal
from engine.backtest_runner import run_backtest, print_backtest_report
from engine.data_loader import load_market_data
from engine.data_validation import validate_market_data
from engine.multi_timeframe import prepare_timeframe


def prepare_m3(data):
    candles = data.copy()
    candles["time"] = pd.to_datetime(candles["time"])
    candles = candles.sort_values("time").set_index("time")
    rule = "3min"
    agg = candles.resample(rule, label="left", closed="left").agg({
        "open": "first", "high": "max", "low": "min", "close": "last"
    })
    counts = candles["close"].resample(rule, label="left", closed="left").count()
    first = candles["close"].resample(rule, label="left", closed="left").apply(
        lambda values: values.index.min() if len(values) else pd.NaT
    )
    last = candles["close"].resample(rule, label="left", closed="left").apply(
        lambda values: values.index.max() if len(values) else pd.NaT
    )
    valid = (counts == 3) & ((last - first) == pd.Timedelta(minutes=2))
    result = agg[valid].dropna().reset_index()
    # A bar is only exposed after three consecutive source minutes are present.
    return result


def main():
    parser = argparse.ArgumentParser(description="Backtest AURA PRICE ACTION on XAUUSD.")
    parser.add_argument("file", help="CSV XAUUSD M1")
    args = parser.parse_args()
    path = Path(args.file)
    if not path.is_file():
        raise SystemExit(f"Fichier introuvable : {path}")
    data = load_market_data(str(path))
    validation = validate_market_data(data)
    if not validation["valid"]:
        raise SystemExit(f"Données invalides : {validation}")
    data = data.sort_values("time").reset_index(drop=True)
    prepared = {
        "H4": prepare_timeframe(data, "H4"),
        "M15": prepare_timeframe(data, "M15"),
        "M3": prepare_m3(data),
    }

    times = pd.to_datetime(data["time"])
    # Evaluate only when a complete M3 candle has just closed.
    signal_indices = np.flatnonzero(
        ((times + pd.Timedelta(minutes=1)).dt.minute % 3 == 0).to_numpy()
    ).tolist()

    pending_breakout = {"signal": None, "reference_entry": None}

    def signal_at(index, history):
        decision_close = pd.to_datetime(history.iloc[-1]["time"]) + pd.Timedelta(minutes=1)
        available = {
            "H4": prepared["H4"].iloc[:prepared["H4"]["time"].searchsorted(
                decision_close - pd.Timedelta(hours=4), side="right")],
            "M15": prepared["M15"].iloc[:prepared["M15"]["time"].searchsorted(
                decision_close - pd.Timedelta(minutes=15), side="right")],
            "M3": prepared["M3"].iloc[:prepared["M3"]["time"].searchsorted(
                decision_close - pd.Timedelta(minutes=3), side="right")],
        }
        m3 = available["M3"]
        if pending_breakout["signal"] is not None:
            signal = pending_breakout["signal"]
            reference_entry = float(pending_breakout["reference_entry"])
            pending_breakout["signal"] = None
            pending_breakout["reference_entry"] = None
            if m3.empty:
                return None
            confirmation = m3.iloc[-1]
            direction = signal["signal"]
            stop = float(signal["stop_loss"])
            if direction == "BUY":
                invalidated = float(confirmation["low"]) <= stop
                original_target = float(signal["structural_target"])
                target_already_reached = float(confirmation["high"]) >= original_target
                entry_price = float(history.iloc[-1]["close"])
                valid_side = entry_price > stop
            else:
                invalidated = float(confirmation["high"]) >= stop
                original_target = float(signal["structural_target"])
                target_already_reached = float(confirmation["low"]) <= original_target
                entry_price = float(history.iloc[-1]["close"])
                valid_side = entry_price < stop
            if invalidated or target_already_reached or not valid_side:
                return None
            confirmed_signal = dict(signal)
            confirmed_signal["entry_price"] = entry_price
            confirmed_signal["entry_time"] = decision_close.isoformat()
            confirmed_signal["entry_timing"] = "NEXT_M3_CLOSE"
            return confirmed_signal

        signal = generate_aura_price_action_signal(available, decision_close)
        if signal is not None and not m3.empty:
            pending_breakout["signal"] = signal
            pending_breakout["reference_entry"] = float(m3.iloc[-1]["close"])
        return None

    ledger = os.getenv("AURA_PRICE_LEDGER_PATH", "aura_price_action_ledger.csv")
    results = run_backtest(
        data,
        signal_at,
        signal_indices=set(signal_indices),
        hfm_account_type=os.getenv("AURA_FLOW_HFM_ACCOUNT_TYPE", "").strip().upper() or None,
        close_before_gap=os.getenv("AURA_PRICE_CLOSE_BEFORE_GAP", "0").lower()
            in ("1", "true", "yes"),
        process_gap_orders=True,
    )
    if results.get("trades"):
        pd.DataFrame(results["trades"]).to_csv(ledger, index=False)
        print(f"Journal enregistré : {ledger}")
    print_backtest_report(results)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
