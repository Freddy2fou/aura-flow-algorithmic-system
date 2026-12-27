"""AURA PRICE ACTION — independent H4/M15/M3 continuation strategy.

Only completed candles are supplied. The two Fibonacci-qualified retest levels
are retained independently at H4 and M15. Both H4/M15-aligned contexts are
implemented: H4-zone retest and continuation while outside H4 zones. Entry timing is handled by the
dedicated backtest launcher: second completed M3 candle after wedge breakout.
"""
from collections import OrderedDict

import numpy as np
import pandas as pd

from engine.market_structure import detect_market_structure
from engine.swings import detect_swings


# Historical H4/M15 frames remain unchanged across several M3 decisions.
# Cache their deterministic structural analysis instead of recalculating it
# at every M3 close. The cache is bounded and reset at each backtest.
_STRUCTURE_CACHE = OrderedDict()
_TOUCH_CACHE = OrderedDict()
_CACHE_LIMIT = 2048
_CACHE_MISS = object()


def reset_aura_price_action_cache():
    _STRUCTURE_CACHE.clear()
    _TOUCH_CACHE.clear()


def _frame_cache_key(data):
    if data is None or data.empty:
        return (0,)
    first = data.iloc[0]
    last = data.iloc[-1]
    columns = ("time", "open", "high", "low", "close")
    def values(row):
        result = []
        for column in columns:
            if column not in row.index:
                continue
            value = row[column]
            result.append(str(value) if column == "time" else float(value))
        return tuple(result)
    return (len(data), values(first), values(last))


def _cache_get(cache, key):
    if key in cache:
        cache.move_to_end(key)
        return cache[key]
    return _CACHE_MISS


def _cache_put(cache, key, value):
    cache[key] = value
    cache.move_to_end(key)
    while len(cache) > _CACHE_LIMIT:
        cache.popitem(last=False)
    return value


def _compute_last_bos_setup(data, direction, left=2, right=2):
    if data is None or len(data) < left + right + 8:
        return None
    frame = data.reset_index(drop=True).copy()
    structure = detect_market_structure(frame, left, right)
    events = [
        (pos, value)
        for pos, value in enumerate(structure["bos"].tolist())
        if value in ("BULLISH", "BEARISH")
    ]
    if not events or events[-1][1] != direction:
        return None
    bos_pos = int(events[-1][0])
    swings = detect_swings(frame, left, right)

    if direction == "BULLISH":
        broken_positions = np.flatnonzero(
            swings["swing_high"].to_numpy()[:bos_pos]
        )
        origin_positions = np.flatnonzero(
            swings["swing_low"].to_numpy()[:bos_pos]
        )
        if not len(broken_positions) or not len(origin_positions):
            return None
        broken_pos = int(broken_positions[-1])
        origin_pos = int(origin_positions[-1])
        broken_level = float(frame.iloc[broken_pos]["high"])
        post_bos_extremes = (
            np.flatnonzero(swings["swing_high"].to_numpy()[bos_pos + 1:])
            + bos_pos + 1
        )
        if not len(post_bos_extremes):
            return None
        impulse_extreme_pos = int(post_bos_extremes[-1])
        impulse_extreme = float(frame.iloc[impulse_extreme_pos]["high"])
        fib_equilibrium = (
            float(frame.iloc[origin_pos]["low"]) + impulse_extreme
        ) / 2.0
        fib_side = "DISCOUNT"
        opposite = frame.iloc[origin_pos:bos_pos]
        origin_candidates = opposite.index[
            opposite["close"].astype(float) < opposite["open"].astype(float)
        ].tolist()
        if not origin_candidates:
            return None
        origin_candle_pos = int(origin_candidates[-1])
        origin_candle = frame.iloc[origin_candle_pos]
        origin_level = float(origin_candle["low"])
        origin_bottom = float(origin_candle["low"])
        origin_top = float(origin_candle["high"])
        candidates = [
            {
                "source": "BROKEN_RESISTANCE",
                "level": broken_level,
                "bottom": broken_level,
                "top": broken_level,
                "valid": broken_level <= fib_equilibrium,
            },
            {
                "source": "BOS_ORIGIN_CANDLE",
                "level": origin_level,
                "bottom": origin_bottom,
                "top": origin_top,
                "origin_candle_time": origin_candle["time"],
                "valid": (origin_bottom + origin_top) / 2.0 <= fib_equilibrium,
            },
        ]
    else:
        broken_positions = np.flatnonzero(
            swings["swing_low"].to_numpy()[:bos_pos]
        )
        origin_positions = np.flatnonzero(
            swings["swing_high"].to_numpy()[:bos_pos]
        )
        if not len(broken_positions) or not len(origin_positions):
            return None
        broken_pos = int(broken_positions[-1])
        origin_pos = int(origin_positions[-1])
        broken_level = float(frame.iloc[broken_pos]["low"])
        post_bos_extremes = (
            np.flatnonzero(swings["swing_low"].to_numpy()[bos_pos + 1:])
            + bos_pos + 1
        )
        if not len(post_bos_extremes):
            return None
        impulse_extreme_pos = int(post_bos_extremes[-1])
        impulse_extreme = float(frame.iloc[impulse_extreme_pos]["low"])
        fib_equilibrium = (
            float(frame.iloc[origin_pos]["high"]) + impulse_extreme
        ) / 2.0
        fib_side = "PREMIUM"
        opposite = frame.iloc[origin_pos:bos_pos]
        origin_candidates = opposite.index[
            opposite["close"].astype(float) > opposite["open"].astype(float)
        ].tolist()
        if not origin_candidates:
            return None
        origin_candle_pos = int(origin_candidates[-1])
        origin_candle = frame.iloc[origin_candle_pos]
        origin_level = float(origin_candle["high"])
        origin_bottom = float(origin_candle["low"])
        origin_top = float(origin_candle["high"])
        candidates = [
            {
                "source": "BROKEN_SUPPORT",
                "level": broken_level,
                "bottom": broken_level,
                "top": broken_level,
                "valid": broken_level >= fib_equilibrium,
            },
            {
                "source": "BOS_ORIGIN_CANDLE",
                "level": origin_level,
                "bottom": origin_bottom,
                "top": origin_top,
                "origin_candle_time": origin_candle["time"],
                "valid": (origin_bottom + origin_top) / 2.0 >= fib_equilibrium,
            },
        ]

    qualified_zones = [
        {
            **zone,
            "bottom": float(zone["bottom"]),
            "top": float(zone["top"]),
            "fib_side": fib_side,
            "fib_equilibrium": float(fib_equilibrium),
        }
        for zone in candidates
        if zone["valid"]
    ]
    if not qualified_zones:
        return None

    result = {
        "direction": direction,
        "bos_position": bos_pos,
        "bos_time": frame.iloc[bos_pos]["time"],
        "broken_level": broken_level,
        "origin_level": origin_level,
        "impulse_extreme_position": impulse_extreme_pos,
        "impulse_extreme": impulse_extreme,
        "fib_equilibrium": float(fib_equilibrium),
        "zones": qualified_zones,
    }
    return result


def _last_bos_setup(data, direction, left=2, right=2):
    key = ("structure", _frame_cache_key(data), direction, left, right)
    cached = _cache_get(_STRUCTURE_CACHE, key)
    if cached is not _CACHE_MISS:
        return cached
    return _cache_put(
        _STRUCTURE_CACHE, key,
        _compute_last_bos_setup(data, direction, left, right),
    )


def _select_h4_context(h4_data, h4_setup, current_price=None):
    """Classify current H4 location, including a retest followed by a full exit.

    Origin-candle zones span the full high-low range. The context is INSIDE
    only while the latest completed H4 close remains within a qualified zone.
    """
    frame = h4_data.reset_index(drop=True).copy()
    frame["time"] = pd.to_datetime(frame["time"])
    h4_touch = _first_zone_touch(frame, h4_setup, 240)
    reference_price = (
        float(current_price)
        if current_price is not None
        else float(frame.iloc[-1]["close"])
    )
    active_zones = [
        zone for zone in h4_setup["zones"]
        if float(zone["bottom"]) <= reference_price <= float(zone["top"])
    ]
    h4_bos_close = (
        pd.to_datetime(h4_setup["bos_time"]) + pd.Timedelta(hours=4)
    )

    if h4_touch is not None and active_zones:
        return {
            "path": "H4_M15_ALIGNED_INSIDE_H4_ZONE",
            "m15_start_time": h4_touch["close_time"],
            "h4_touch": h4_touch,
            "h4_active_zones": active_zones,
        }

    return {
        "path": "H4_M15_ALIGNED_OUTSIDE_H4_ZONE",
        "m15_start_time": h4_bos_close,
        "h4_touch": h4_touch,
        "h4_active_zones": [],
    }


def _first_zone_touch(data, setup, timeframe_minutes):
    if setup is None or not setup["zones"]:
        return None
    zone_key = tuple(sorted((
        str(zone.get("source")), float(zone["bottom"]), float(zone["top"])
    ) for zone in setup["zones"]))
    cache_key = (
        "touch", _frame_cache_key(data), int(setup["bos_position"]),
        str(setup.get("bos_time")), int(timeframe_minutes), zone_key,
    )
    cached = _cache_get(_TOUCH_CACHE, cache_key)
    if cached is not _CACHE_MISS:
        return cached
    frame = data.reset_index(drop=True).copy()
    frame["time"] = pd.to_datetime(frame["time"])
    start = int(setup["bos_position"]) + 1
    for pos in range(start, len(frame)):
        row = frame.iloc[pos]
        touched = [
            zone for zone in setup["zones"]
            if float(row["low"]) <= float(zone["top"])
            and float(row["high"]) >= float(zone["bottom"])
        ]
        if touched:
            result = {
                "position": pos,
                "time": row["time"],
                "close_time": row["time"] + pd.Timedelta(minutes=timeframe_minutes),
                "zones": touched,
            }
            return _cache_put(_TOUCH_CACHE, cache_key, result)
    return _cache_put(_TOUCH_CACHE, cache_key, None)


def _line_value(x, y, at_x):
    slope, intercept = np.polyfit(
        np.asarray(x, dtype=float), np.asarray(y, dtype=float), 1
    )
    return float(slope * at_x + intercept), float(slope)


def detect_m3_wedge_breakout(data, direction, pivot_count=4):
    if direction not in ("BULLISH", "BEARISH") or len(data) < 7:
        return None
    frame = data.tail(60).reset_index(drop=True).copy()
    swings = detect_swings(frame, left=2, right=2)
    highs = np.flatnonzero(swings["swing_high"].to_numpy())
    lows = np.flatnonzero(swings["swing_low"].to_numpy())

    # A valid wedge needs at least two confirmed highs and two confirmed lows.
    # When more pivots are available, retain the existing four-pivot fit;
    # with only two or three, use every available pivot instead of rejecting it.
    fit_pivots = max(2, int(pivot_count))
    if len(highs) < 2 or len(lows) < 2:
        return None

    hi_idx, lo_idx = highs[-fit_pivots:], lows[-fit_pivots:]
    xh, yh = hi_idx, frame.iloc[hi_idx]["high"].to_numpy(dtype=float)
    xl, yl = lo_idx, frame.iloc[lo_idx]["low"].to_numpy(dtype=float)
    upper_now, upper_slope = _line_value(xh, yh, len(frame) - 1)
    lower_now, lower_slope = _line_value(xl, yl, len(frame) - 1)
    upper_previous, _ = _line_value(xh, yh, len(frame) - 2)
    lower_previous, _ = _line_value(xl, yl, len(frame) - 2)

    if upper_now <= lower_now or upper_slope >= lower_slope:
        return None
    upper_intercept = np.polyfit(xh, yh, 1)[1]
    lower_intercept = np.polyfit(xl, yl, 1)[1]
    apex = (upper_intercept - lower_intercept) / (lower_slope - upper_slope)
    if not np.isfinite(apex) or apex <= len(frame) - 1:
        return None
    if apex - (len(frame) - 1) > 60:
        return None

    candle = frame.iloc[-1]
    previous_close = float(frame.iloc[-2]["close"])
    if direction == "BULLISH":
        wedge_type = (
            "DESCENDING"
            if upper_slope < 0 and lower_slope < 0
            else None
        )
        breakout = (
            float(candle["close"]) > upper_now
            and previous_close <= upper_previous
        )
    else:
        wedge_type = (
            "ASCENDING"
            if upper_slope > 0 and lower_slope > 0
            else None
        )
        breakout = (
            float(candle["close"]) < lower_now
            and previous_close >= lower_previous
        )
    if wedge_type is None or not breakout:
        return None

    last_swing_low = float(frame.iloc[int(lo_idx[-1])]["low"])
    last_swing_high = float(frame.iloc[int(hi_idx[-1])]["high"])
    stop = (
        last_swing_low - 0.01
        if direction == "BULLISH"
        else last_swing_high + 0.01
    )
    return {
        "direction": direction,
        "wedge_type": wedge_type,
        "upper_line": upper_now,
        "lower_line": lower_now,
        "last_swing_low": last_swing_low,
        "last_swing_high": last_swing_high,
        "stop_loss": float(stop),
        "breakout_time": candle["time"],
    }


def generate_aura_price_action_signal(timeframes, current_time):
    h4 = timeframes.get("H4")
    m15 = timeframes.get("M15")
    m3 = timeframes.get("M3")
    if any(frame is None or frame.empty for frame in (h4, m15, m3)):
        return None

    bullish = _last_bos_setup(h4, "BULLISH")
    bearish = _last_bos_setup(h4, "BEARISH")
    candidates = [item for item in (bullish, bearish) if item is not None]
    if not candidates:
        return None
    h4_setup = max(candidates, key=lambda item: pd.to_datetime(item["bos_time"]))
    direction = h4_setup["direction"]

    # H4 zones are structural, but inside/outside is determined by the
    # latest completed M3 close, not by a potentially stale H4 close.
    h4_context = _select_h4_context(
        h4, h4_setup, current_price=float(m3.iloc[-1]["close"])
    )
    h4_touch = h4_context["h4_touch"]
    m15_after_h4 = m15[
        pd.to_datetime(m15["time"]) >= h4_context["m15_start_time"]
    ].reset_index(drop=True)
    path = h4_context["path"]

    m15_setup = _last_bos_setup(m15_after_h4, direction)
    if m15_setup is None:
        return None
    m15_touch = _first_zone_touch(m15_after_h4, m15_setup, 15)
    if m15_touch is None:
        return None

    m3_after_zone = m3[
        pd.to_datetime(m3["time"]) >= m15_touch["close_time"]
    ].reset_index(drop=True)
    wedge = detect_m3_wedge_breakout(m3_after_zone, direction)
    if wedge is None:
        return None

    entry_reference = float(m3_after_zone.iloc[-1]["close"])
    stop = float(wedge["stop_loss"])
    if direction == "BULLISH":
        if not stop < entry_reference:
            return None
        side = "BUY"
    else:
        if not stop > entry_reference:
            return None
        side = "SELL"

    return {
        "signal": side,
        "direction": side,
        "stop_loss": stop,
        "structural_target": (
            entry_reference + 3.0 * abs(entry_reference - stop)
            if side == "BUY"
            else entry_reference - 3.0 * abs(entry_reference - stop)
        ),
        "target_r": 3.0,
        "scenario": path,
        "target_timeframe": "H4",
        "diagnostics": {
            "strategy": "AURA_PRICE_ACTION",
            "h4_bias": direction,
            "m15_direction": direction,
            "path": path,
            "h4_context": (
                "INSIDE_H4_ZONE" if h4_touch is not None
                else "OUTSIDE_H4_ZONE"
            ),
            "h4_bos_time": str(h4_setup["bos_time"]),
            "h4_fibonacci_equilibrium": h4_setup["fib_equilibrium"],
            "h4_qualified_zones": h4_setup["zones"],
            "h4_touched_zones": (
                h4_touch["zones"] if h4_touch is not None else []
            ),
            "h4_active_zones": h4_context["h4_active_zones"],
            "h4_latest_close": float(h4.iloc[-1]["close"]),
            "m15_bos_time": str(m15_setup["bos_time"]),
            "m15_fibonacci_equilibrium": m15_setup["fib_equilibrium"],
            "m15_qualified_zones": m15_setup["zones"],
            "m15_touched_zones": m15_touch["zones"],
            "m3_wedge_type": wedge["wedge_type"],
            "m3_last_swing_low": wedge["last_swing_low"],
            "m3_last_swing_high": wedge["last_swing_high"],
            "m3_breakout_time": str(wedge["breakout_time"]),
            "final_target_r": 3.0,
        },
    }
