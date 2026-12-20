"""AURA FLOW — confirmation de la réaction H4 par le balayage M15."""

import pandas as pd

from engine.h4_zones import detect_h4_zones
from engine.liquidity_sweep import detect_liquidity_sweeps


def detect_h4_m15_reaction(h4_data, m15_data, current_time=None,
                           swing_lookback=2):
    """
    Après un balayage H4 clôturé, attend le balayage/réintégration
    du swing M15 correspondant. La confirmation d'entrée M1 reste
    une étape séparée.

    Les time sont les heures d'ouverture des bougies. Une bougie H4
    n'est utilisable qu'après time + 4h ; une M15 après time + 15 min.
    """
    required = ("time", "high", "low", "close")
    if h4_data is None or m15_data is None:
        return {"status": "WAIT_FOR_TIMEFRAME_DATA"}
    if not all(column in h4_data.columns for column in required):
        raise ValueError("Colonnes H4 time/high/low/close manquantes.")
    if not all(column in m15_data.columns for column in required):
        raise ValueError("Colonnes M15 time/high/low/close manquantes.")
    if h4_data.empty or m15_data.empty:
        return {"status": "WAIT_FOR_TIMEFRAME_DATA"}

    h4 = h4_data.copy().reset_index(drop=True)
    m15 = m15_data.copy().reset_index(drop=True)
    h4["time"] = pd.to_datetime(h4["time"])
    m15["time"] = pd.to_datetime(m15["time"])

    now = pd.to_datetime(current_time) if current_time is not None else (
        m15["time"].iloc[-1] + pd.Timedelta(minutes=15)
    )
    h4["close_time"] = h4["time"] + pd.Timedelta(hours=4)
    m15["close_time"] = m15["time"] + pd.Timedelta(minutes=15)

    h4 = h4[h4["close_time"] <= now]
    m15 = m15[m15["close_time"] <= now]
    if h4.empty or m15.empty:
        return {"status": "WAIT_FOR_CLOSED_CANDLES"}

    h4_zones = detect_h4_zones(h4, swing_lookback=swing_lookback)
    h4_sweeps = [
        zone for zone in h4_zones
        if zone["type"] in ("H4_HIGH_SWEEP", "H4_LOW_SWEEP")
    ]
    if not h4_sweeps:
        return {"status": "WAIT_FOR_H4_LIQUIDITY_SWEEP"}

    latest_h4_sweep = max(h4_sweeps, key=lambda item: item["candle_index"])
    h4_position = latest_h4_sweep["candle_index"]
    h4_close_time = h4.iloc[h4_position]["close_time"]

    expected_m15_sweep = (
        "BUY_SIDE" if latest_h4_sweep["type"] == "H4_HIGH_SWEEP"
        else "SELL_SIDE"
    )
    direction = (
        "BEARISH" if expected_m15_sweep == "BUY_SIDE"
        else "BULLISH"
    )

    # Détecter les swings sur tout l'historique M15 disponible :
    # le dernier high/low M15 peut avoir été formé AVANT le sweep H4.
    # Filtrer ensuite les événements de sweep clôturés après le sweep H4.
    if not (m15["close_time"] > h4_close_time).any():
        return {
            "status": "WAIT_FOR_M15_AFTER_H4_SWEEP",
            "h4_sweep": latest_h4_sweep["type"],
            "direction": direction
        }

    swept = detect_liquidity_sweeps(
        m15,
        swing_lookback=swing_lookback
    )
    valid_positions = [
        pos for pos, value in enumerate(swept["liquidity_sweep"])
        if (
            value == expected_m15_sweep
            and m15.iloc[pos]["close_time"] > h4_close_time
        )
    ]
    if not valid_positions:
        return {
            "status": "WAIT_FOR_M15_REINTEGRATION",
            "h4_sweep": latest_h4_sweep["type"],
            "direction": direction,
            "expected_m15_sweep": expected_m15_sweep,
            "h4_sweep_time": h4.iloc[h4_position]["time"]
        }

    m15_position = valid_positions[-1]
    m15_row = m15.iloc[m15_position]
    return {
        "status": "M15_REACTION_CONFIRMED",
        "direction": direction,
        "h4_sweep": latest_h4_sweep["type"],
        "h4_sweep_time": h4.iloc[h4_position]["time"],
        "m15_sweep": expected_m15_sweep,
        "m15_sweep_time": m15_row["time"],
        "m15_sweep_close_time": m15_row["close_time"],
        "m15_sweep_price": swept.iloc[m15_position]["swept_level"]
    }
