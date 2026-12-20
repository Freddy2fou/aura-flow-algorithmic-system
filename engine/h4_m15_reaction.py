"""AURA FLOW — confirmation de la réaction H4.

La réaction H4 est validée par un sweep H4 clôturé. Les deux chemins
M15 (sweep direct ou MSS/FVG/liquidité) sont évalués séparément ensuite.
"""
import pandas as pd

from engine.h4_zones import detect_h4_zones


def detect_h4_m15_reaction(h4_data, m15_data=None, current_time=None,
                           swing_lookback=2):
    required = ("time", "high", "low", "close")
    if h4_data is None or h4_data.empty:
        return {"status": "WAIT_FOR_TIMEFRAME_DATA"}
    if not all(column in h4_data.columns for column in required):
        raise ValueError("Colonnes H4 time/high/low/close manquantes.")

    h4 = h4_data.copy().reset_index(drop=True)
    h4["time"] = pd.to_datetime(h4["time"])
    h4["close_time"] = h4["time"] + pd.Timedelta(hours=4)
    now = pd.to_datetime(current_time) if current_time is not None else h4["close_time"].iloc[-1]
    h4 = h4[h4["close_time"] <= now]
    if h4.empty:
        return {"status": "WAIT_FOR_CLOSED_CANDLES"}

    zones = detect_h4_zones(h4, swing_lookback=swing_lookback)
    sweeps = [
        zone for zone in zones
        if zone.get("type") in ("H4_HIGH_SWEEP", "H4_LOW_SWEEP")
    ]
    if not sweeps:
        return {"status": "WAIT_FOR_H4_LIQUIDITY_SWEEP"}

    sweeps = [
        zone for zone in sweeps
        if isinstance(zone.get("candle_index"), int)
        and 0 <= zone["candle_index"] < len(h4)
    ]
    if not sweeps:
        return {"status": "WAIT_FOR_H4_LIQUIDITY_SWEEP"}

    latest = max(sweeps, key=lambda item: item["candle_index"])
    pos = latest["candle_index"]
    direction = "BEARISH" if latest["type"] == "H4_HIGH_SWEEP" else "BULLISH"
    row = h4.iloc[pos]
    return {
        "status": "H4_REACTION_CONFIRMED",
        "direction": direction,
        "h4_sweep": latest["type"],
        "h4_sweep_time": row["time"],
        "h4_reaction_close_time": row["close_time"],
    }
