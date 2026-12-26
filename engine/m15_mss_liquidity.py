"""AURA FLOW — M15 MSS followed by its associated liquidity sweep.

No FVG is required: the rule is MSS in the intended direction, then a
sweep of the corresponding confirmed swing liquidity, with re-entry.
Only closed M15 candles available in the supplied snapshot are evaluated.
"""
import pandas as pd

from engine.market_structure import detect_market_structure
from engine.swings import detect_swings


def detect_m15_mss_liquidity_setup(
    m15_data, direction, h4_reaction_confirmed=False,
    swing_lookback=2, after_time=None, current_time=None,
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
        data = data[data["close_time"] <= pd.to_datetime(current_time)]
    data = data.reset_index(drop=True)
    if data.empty:
        return {"status": "WAIT_FOR_CLOSED_CANDLES"}

    structure = detect_market_structure(
        data, left=swing_lookback, right=swing_lookback
    )
    reaction_close = pd.to_datetime(after_time) if after_time is not None else None
    mss_positions = [
        i for i, value in enumerate(structure["mss"])
        if value in ("BULLISH", "BEARISH")
        and (reaction_close is None or data.iloc[i]["close_time"] > reaction_close)
    ]
    if not mss_positions:
        return {"status": "WAIT_FOR_M15_MSS"}
    mss_pos = mss_positions[-1]
    if structure.iloc[mss_pos]["mss"] != direction:
        return {
            "status": "WAIT_FOR_M15_MSS",
            "last_mss": structure.iloc[mss_pos]["mss"],
        }

    swings = detect_swings(data, left=swing_lookback, right=swing_lookback)
    if direction == "BEARISH":
        pivot_col, price_col, sweep_side = "swing_high", "high", "BUY_SIDE"
    else:
        pivot_col, price_col, sweep_side = "swing_low", "low", "SELL_SIDE"

    for pos in range(mss_pos + 1, len(data)):
        # A pivot is usable only after its right-side confirmation candles close.
        last_confirmed = pos - swing_lookback
        candidates = [
            p for p in range(max(0, last_confirmed + 1))
            if bool(swings.iloc[p][pivot_col])
        ]
        if not candidates:
            continue
        pivot_pos = candidates[-1]
        level = float(data.iloc[pivot_pos][price_col])
        candle = data.iloc[pos]
        swept = (
            float(candle["high"]) > level and float(candle["close"]) < level
            if direction == "BEARISH"
            else float(candle["low"]) < level and float(candle["close"]) > level
        )
        if swept:
            return {
                "status": "M15_MSS_LIQUIDITY_CONFIRMED",
                "setup": "M15_MSS_LIQUIDITY",
                "direction": direction,
                "mss_position": mss_pos,
                "mss_time": data.iloc[mss_pos]["time"],
                "liquidity_position": pivot_pos,
                "liquidity_price": level,
                "liquidity_side": sweep_side,
                "sweep_position": pos,
                "sweep_time": candle["time"],
                "sweep_close_time": candle["close_time"],
                "sweep_close": float(candle["close"]),
            }

    return {
        "status": "WAIT_FOR_M15_LIQUIDITY_SWEEP",
        "setup": "M15_MSS_LIQUIDITY",
        "direction": direction,
        "mss_position": mss_pos,
        "mss_time": data.iloc[mss_pos]["time"],
    }
