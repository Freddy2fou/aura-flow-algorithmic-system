"""AURA FLOW — setup direct : balayage M15 puis confirmation M1.

Ce chemin ne demande volontairement aucun MSS sur M15.
"""
import pandas as pd

from engine.liquidity_sweep import detect_liquidity_sweeps


def detect_m15_direct_sweep(
    m15_data,
    direction,
    h4_reaction_confirmed=False,
    after_time=None,
    swing_lookback=2,
    current_time=None,
):
    if direction not in ("BULLISH", "BEARISH"):
        return {"status": "INVALID_DIRECTION"}
    if not h4_reaction_confirmed:
        return {"status": "WAIT_FOR_H4_REACTION"}
    required = ("time", "high", "low", "close")
    if m15_data is None or m15_data.empty:
        return {"status": "WAIT_FOR_M15_DATA"}
    if not all(column in m15_data.columns for column in required):
        raise ValueError("Colonnes M15 time/high/low/close manquantes.")
    if swing_lookback < 1:
        raise ValueError("swing_lookback doit être positif.")

    data = m15_data.copy().reset_index(drop=True)
    data["time"] = pd.to_datetime(data["time"])
    data["close_time"] = data["time"] + pd.Timedelta(minutes=15)
    if current_time is not None:
        data = data[data["close_time"] <= pd.to_datetime(current_time)].reset_index(drop=True)
    if data.empty:
        return {"status": "WAIT_FOR_CLOSED_CANDLES"}
    reaction_time = pd.to_datetime(after_time) if after_time is not None else None

    sweeps = detect_liquidity_sweeps(data, swing_lookback=swing_lookback)
    expected = "BUY_SIDE" if direction == "BEARISH" else "SELL_SIDE"
    valid = [
        pos for pos, value in enumerate(sweeps["liquidity_sweep"])
        if (
            value == expected
            and (
                reaction_time is None
                or data.iloc[pos]["close_time"] > reaction_time
            )
        )
    ]
    if not valid:
        return {
            "status": "WAIT_FOR_M15_LIQUIDITY_SWEEP",
            "direction": direction,
            "expected_sweep": expected,
        }

    pos = valid[-1]
    row = data.iloc[pos]
    return {
        "status": "M15_DIRECT_SWEEP_CONFIRMED",
        "setup": "DIRECT_M15_SWEEP",
        "direction": direction,
        "liquidity_side": expected,
        "sweep_position": pos,
        "sweep_time": row["time"],
        "sweep_close_time": row["close_time"],
        "swept_level": float(sweeps.iloc[pos]["swept_level"]),
        "sweep_close": float(row["close"]),
    }
