"""AURA FLOW — structure, Fibonacci and liquidity primitives.

Implements the user's H4/M15 structural model without choosing an entry path:
latest BOS/MSS -> origin swing -> post-break extreme -> directional Fibonacci.
Only closed candles may be supplied by callers.
"""
import numpy as np
import pandas as pd

from engine.market_structure import detect_market_structure
from engine.swings import detect_swings


VALID_DIRECTIONS = ("BULLISH", "BEARISH")


def _validate_ohlc(data, timeframe):
    required = ("high", "low", "close")
    if data is None or data.empty:
        return False
    missing = [column for column in required if column not in data.columns]
    if missing:
        raise ValueError(f"Colonnes {timeframe} manquantes: {missing}")
    return True


def detect_latest_bos_mss(data, swing_lookback=2):
    """Return the most recent confirmed BOS or MSS and its broken swing.

    When callers provide a precomputed structure frame, reuse its causal
    BOS/MSS and swing columns. Recomputing the same 25k+ candle history at
    every M1 decision was the dominant backtest bottleneck.
    """
    if not _validate_ohlc(data, "OHLC"):
        return {"status": "WAIT_FOR_STRUCTURE"}
    if swing_lookback < 1:
        raise ValueError("swing_lookback doit être positif.")

    frame = data.reset_index(drop=True).copy()
    has_events = all(column in frame.columns for column in ("bos", "mss"))
    if has_events:
        structure = frame
    else:
        structure = detect_market_structure(
            frame, left=swing_lookback, right=swing_lookback
        )

    has_swings = all(
        column in structure.columns for column in ("swing_high", "swing_low")
    )
    swings = (
        structure if has_swings else
        detect_swings(frame, left=swing_lookback, right=swing_lookback)
    )

    # Vectorized event lookup preserves the old ordering: at the same candle,
    # MSS follows BOS and is therefore considered the latest event.
    events = []
    for event_name in ("bos", "mss"):
        positions = np.flatnonzero(
            structure[event_name].isin(VALID_DIRECTIONS).to_numpy()
        )
        if len(positions):
            pos = int(positions[-1])
            events.append((pos, event_name.upper(), structure.iloc[pos][event_name]))
    if not events:
        return {"status": "WAIT_FOR_STRUCTURE"}
    event_pos, event_type, direction = max(
        events, key=lambda event: (event[0], event[1] == "MSS")
    )

    if direction == "BULLISH":
        broken_column, origin_column = "swing_high", "swing_low"
        broken_price_column, origin_price_column = "high", "low"
    else:
        broken_column, origin_column = "swing_low", "swing_high"
        broken_price_column, origin_price_column = "low", "high"

    broken_positions = np.flatnonzero(
        swings[broken_column].to_numpy(dtype=bool)[:event_pos]
    )
    origin_positions = np.flatnonzero(
        swings[origin_column].to_numpy(dtype=bool)[:event_pos]
    )
    if not len(broken_positions) or not len(origin_positions):
        return {
            "status": "WAIT_FOR_STRUCTURE_ANCHORS",
            "event_position": event_pos,
            "event_type": event_type,
            "direction": direction,
        }

    broken_pos = int(broken_positions[-1])
    origin_pos = int(origin_positions[-1])

    post_break = frame.iloc[event_pos:]
    if direction == "BULLISH":
        extreme_pos = event_pos + int(post_break["high"].to_numpy().argmax())
    else:
        extreme_pos = event_pos + int(post_break["low"].to_numpy().argmin())

    origin_price = float(frame.iloc[origin_pos][origin_price_column])
    broken_price = float(frame.iloc[broken_pos][broken_price_column])
    extreme_price = float(
        frame.iloc[extreme_pos]["high" if direction == "BULLISH" else "low"]
    )
    low = origin_price if direction == "BULLISH" else extreme_price
    high = extreme_price if direction == "BULLISH" else origin_price
    if high <= low:
        return {"status": "INVALID_FIBONACCI_RANGE"}

    equilibrium = (low + high) / 2.0
    return {
        "status": "STRUCTURE_CONFIRMED",
        "direction": direction,
        "event_type": event_type,
        "event_position": event_pos,
        "event_time": frame.iloc[event_pos].get("time"),
        "broken_position": broken_pos,
        "broken_level": broken_price,
        "origin_position": origin_pos,
        "origin_level": origin_price,
        "extreme_position": extreme_pos,
        "extreme_level": extreme_price,
        "fibonacci": {
            "low": low,
            "high": high,
            "equilibrium": equilibrium,
            "premium": (equilibrium, high),
            "discount": (low, equilibrium),
        },
    }


def detect_directional_fvgs(data, direction, fibonacci):
    """Return only FVGs on the directional side of Fibonacci equilibrium.

    A bullish FVG is retained when its midpoint is in Discount; a bearish FVG
    is retained when its midpoint is in Premium.
    """
    if direction not in VALID_DIRECTIONS:
        raise ValueError("Direction invalide.")
    if not _validate_ohlc(data, "OHLC"):
        return []
    if not isinstance(fibonacci, dict) or not all(
        key in fibonacci for key in ("low", "high", "equilibrium")
    ):
        raise ValueError("Ancres Fibonacci manquantes.")

    equilibrium = float(fibonacci["equilibrium"])
    zones = []
    frame = data.reset_index(drop=True)
    for pos in range(2, len(frame)):
        first = frame.iloc[pos - 2]
        third = frame.iloc[pos]
        if direction == "BULLISH" and float(third["low"]) > float(first["high"]):
            bottom, top = float(first["high"]), float(third["low"])
        elif direction == "BEARISH" and float(third["high"]) < float(first["low"]):
            bottom, top = float(third["high"]), float(first["low"])
        else:
            continue

        midpoint = (bottom + top) / 2.0
        correct_side = (
            midpoint <= equilibrium
            if direction == "BULLISH"
            else midpoint >= equilibrium
        )
        if correct_side:
            zones.append({
                "type": "FVG",
                "direction": direction,
                "bottom": bottom,
                "top": top,
                "midpoint": midpoint,
                "fibonacci_side": (
                    "DISCOUNT" if direction == "BULLISH" else "PREMIUM"
                ),
                "candle_position": pos,
            })
    return zones


def detect_origin_sweep_reentry(data, direction, origin_level):
    """Find the latest closed-candle sweep of the BOS/MSS origin and re-entry."""
    if direction not in VALID_DIRECTIONS:
        raise ValueError("Direction invalide.")
    if not _validate_ohlc(data, "OHLC"):
        return None
    level = float(origin_level)
    frame = data.reset_index(drop=True)
    if direction == "BULLISH":
        positions = np.flatnonzero(
            (frame["low"].to_numpy(dtype=float) < level)
            & (frame["close"].to_numpy(dtype=float) > level)
        )
    else:
        positions = np.flatnonzero(
            (frame["high"].to_numpy(dtype=float) > level)
            & (frame["close"].to_numpy(dtype=float) < level)
        )
    if not len(positions):
        return None
    pos = int(positions[-1])
    row = frame.iloc[pos]
    return {
        "type": "ORIGIN_LIQUIDITY_REENTRY",
        "direction": direction,
        "origin_level": level,
        "zone_bottom": min(level, float(row["low"])),
        "zone_top": max(level, float(row["high"])),
        "bottom": min(level, float(row["low"])),
        "top": max(level, float(row["high"])),
        "candle_position": pos,
        "close": float(row["close"]),
    }
