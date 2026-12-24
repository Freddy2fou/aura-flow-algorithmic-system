"""AURA PRICE ACTION — research-only H4/M15 retest + M3 wedge breakout.

All signals use completed candles. This module is deliberately separate from
AURA FLOW and exposes a deterministic signal function for the shared backtest
engine. No intrabar/future candle data is read.
"""
import numpy as np
import pandas as pd

from engine.market_structure import detect_market_structure
from engine.swings import detect_swings


_SETUP_CACHE = {}


def _cached_last_bos_setup(data, direction):
    if data is None or data.empty:
        return None
    key = (
        len(data), str(data.iloc[0]["time"]), str(data.iloc[-1]["time"]),
        float(data.iloc[-1]["close"]), direction
    )
    if key not in _SETUP_CACHE:
        _SETUP_CACHE[key] = _last_bos_setup(data, direction)
        while len(_SETUP_CACHE) > 32:
            _SETUP_CACHE.pop(next(iter(_SETUP_CACHE)))
    return _SETUP_CACHE[key]


def _last_bos_setup(data, direction, left=2, right=2):
    """Return latest confirmed directional BOS, broken level and origin pivot."""
    if data is None or len(data) < left + right + 8:
        return None
    structured = detect_market_structure(data.reset_index(drop=True), left, right)
    events = np.flatnonzero(structured["bos"].to_numpy() == direction)
    if not len(events):
        return None
    bos_pos = int(events[-1])
    swings = detect_swings(data.reset_index(drop=True), left, right)
    if direction == "BULLISH":
        pivots = np.flatnonzero(swings["swing_high"].to_numpy()[:bos_pos])
        if not len(pivots):
            return None
        pivot_pos = int(pivots[-1])
        broken_level = float(data.iloc[pivot_pos]["high"])
        origins = np.flatnonzero(swings["swing_low"].to_numpy()[:pivot_pos + 1])
        if not len(origins):
            return None
        origin_pos = int(origins[-1])
        origin_level = float(data.iloc[origin_pos]["low"])
        impulse_high = float(data.iloc[pivot_pos:bos_pos + 1]["high"].max())
        fib_half = (origin_level + impulse_high) / 2.0
        broken_is_valid_pd = broken_level <= fib_half
    else:
        pivots = np.flatnonzero(swings["swing_low"].to_numpy()[:bos_pos])
        if not len(pivots):
            return None
        pivot_pos = int(pivots[-1])
        broken_level = float(data.iloc[pivot_pos]["low"])
        origins = np.flatnonzero(swings["swing_high"].to_numpy()[:pivot_pos + 1])
        if not len(origins):
            return None
        origin_pos = int(origins[-1])
        origin_level = float(data.iloc[origin_pos]["high"])
        impulse_low = float(data.iloc[pivot_pos:bos_pos + 1]["low"].min())
        fib_half = (impulse_low + origin_level) / 2.0
        broken_is_valid_pd = broken_level >= fib_half
    return {
        "direction": direction,
        "bos_position": bos_pos,
        "bos_time": data.iloc[bos_pos]["time"],
        "broken_level": broken_level,
        "origin_level": origin_level,
        "retest_level": broken_level if broken_is_valid_pd else origin_level,
        "retest_source": "BROKEN_LEVEL" if broken_is_valid_pd else "BOS_ORIGIN",
        "fib_equilibrium": fib_half,
    }


def _has_retest(data, setup):
    if setup is None:
        return False
    later = data.iloc[int(setup["bos_position"]) + 1:]
    if later.empty:
        return False
    level = float(setup["retest_level"])
    touched = (later["low"] <= level) & (later["high"] >= level)
    return bool(touched.any())


def _latest_aligned_bos(data, direction):
    setup = _cached_last_bos_setup(data, direction)
    if setup is None or not _has_retest(data, setup):
        return None
    return setup


def _line_value(x, y, at_x):
    slope, intercept = np.polyfit(np.asarray(x, dtype=float), np.asarray(y, dtype=float), 1)
    return float(slope * at_x + intercept), float(slope)


def _wedge_matches_direction(direction, wedge_type):
    return (
        (direction == "BULLISH" and wedge_type == "DESCENDING")
        or (direction == "BEARISH" and wedge_type == "ASCENDING")
    )


def detect_m3_wedge_breakout(data, direction, pivot_count=4):
    """Find converging swing boundaries and a closed-candle breakout in direction."""
    if direction not in ("BULLISH", "BEARISH") or len(data) < 30:
        return None
    # Restrict regression to a recent formation; never fit a wedge across years.
    frame = data.tail(60).reset_index(drop=True)
    swings = detect_swings(frame, left=2, right=2)
    highs = np.flatnonzero(swings["swing_high"].to_numpy())
    lows = np.flatnonzero(swings["swing_low"].to_numpy())
    if len(highs) < pivot_count or len(lows) < pivot_count:
        return None
    hi_idx, lo_idx = highs[-pivot_count:], lows[-pivot_count:]
    xh, yh = hi_idx, frame.iloc[hi_idx]["high"].to_numpy(dtype=float)
    xl, yl = lo_idx, frame.iloc[lo_idx]["low"].to_numpy(dtype=float)
    upper_now, upper_slope = _line_value(xh, yh, len(frame) - 1)
    lower_now, lower_slope = _line_value(xl, yl, len(frame) - 1)
    upper_previous, _ = _line_value(xh, yh, len(frame) - 2)
    lower_previous, _ = _line_value(xl, yl, len(frame) - 2)
    if upper_now <= lower_now:
        return None
    # Both boundaries must converge toward a common apex.
    if upper_slope >= lower_slope:
        return None
    width_now = upper_now - lower_now
    if width_now <= 0:
        return None
    apex = (np.polyfit(xh, yh, 1)[1] - np.polyfit(xl, yl, 1)[1]) / (lower_slope - upper_slope)
    if not np.isfinite(apex) or apex <= len(frame) - 1:
        return None
    # Reject near-parallel or excessively wide formations.
    if apex - (len(frame) - 1) > 60:
        return None
    candle = frame.iloc[-1]
    previous_close = float(frame.iloc[-2]["close"])
    breakout = (
        float(candle["close"]) > upper_now
        and previous_close <= upper_previous
        if direction == "BULLISH"
        else float(candle["close"]) < lower_now
        and previous_close >= lower_previous
    )
    if not breakout:
        return None
    if upper_slope > 0 and lower_slope > 0:
        wedge_type = "ASCENDING"
    elif upper_slope < 0 and lower_slope < 0:
        wedge_type = "DESCENDING"
    else:
        return None
    if not _wedge_matches_direction(direction, wedge_type):
        return None
    # Stop on the most recent confirmed internal pivot of the wedge:
    # BUY below the latest swing low; SELL above the latest swing high.
    last_swing_low = float(frame.iloc[int(lo_idx[-1])]["low"])
    last_swing_high = float(frame.iloc[int(hi_idx[-1])]["high"])
    # Diagnostic geometry only: these values never alter setup eligibility.
    formation_start = int(min(hi_idx[0], lo_idx[0]))
    upper_start, _ = _line_value(xh, yh, formation_start)
    lower_start, _ = _line_value(xl, yl, formation_start)
    width_start = float(upper_start - lower_start)
    breakout_distance = (
        float(candle["close"]) - upper_now
        if direction == "BULLISH"
        else lower_now - float(candle["close"])
    )
    width_ratio = (
        float(width_now / width_start) if width_start > 0 else None
    )
    # Place the stop one HFM XAUUSD tick (0.01) beyond the pivot.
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
        "upper_slope": float(upper_slope),
        "lower_slope": float(lower_slope),
        "width_now": float(width_now),
        "width_start": width_start,
        "width_ratio": width_ratio,
        "formation_age_bars": int(len(frame) - 1 - formation_start),
        "apex_distance_bars": float(apex - (len(frame) - 1)),
        "breakout_distance": float(breakout_distance),
        "breakout_width_fraction": float(breakout_distance / width_now),
        "pivot_high_count": int(len(hi_idx)),
        "pivot_low_count": int(len(lo_idx)),
        "last_swing_low": last_swing_low,
        "last_swing_high": last_swing_high,
        "stop_loss": float(stop),
        "breakout_time": candle["time"],
    }


def generate_aura_price_action_signal(timeframes, current_time):
    """Evaluate both H4-aligned paths and return a signal only after M3 close breakout."""
    h4 = timeframes.get("H4")
    m15 = timeframes.get("M15")
    m3 = timeframes.get("M3")
    if any(frame is None or frame.empty for frame in (h4, m15, m3)):
        return None
    h4_setup = _cached_last_bos_setup(h4, "BULLISH")
    h4_bear = _cached_last_bos_setup(h4, "BEARISH")
    # Latest BOS in either direction defines the active H4 direction.
    candidates = [x for x in (h4_setup, h4_bear) if x is not None]
    if not candidates:
        return None
    h4_setup = max(candidates, key=lambda item: pd.to_datetime(item["bos_time"]))
    direction = h4_setup["direction"]
    h4_retested = _has_retest(h4, h4_setup)
    if h4_retested:
        later_h4 = h4.iloc[int(h4_setup["bos_position"]) + 1:]
        h4_touch = later_h4[
            (later_h4["low"] <= h4_setup["retest_level"])
            & (later_h4["high"] >= h4_setup["retest_level"])
        ]
        # The H4 candle's touch is only knowable at its close.
        h4_retest_time = pd.to_datetime(h4_touch.iloc[0]["time"]) + pd.Timedelta(hours=4)
        m15_after_h4 = m15[m15["time"] >= h4_retest_time]
        m15_setup = _latest_aligned_bos(m15_after_h4, direction)
    else:
        # Outside the H4 retest area, M15 must build its setup after the H4 BOS.
        h4_bos_close = pd.to_datetime(h4_setup["bos_time"]) + pd.Timedelta(hours=4)
        m15_after_h4_bos = m15[m15["time"] >= h4_bos_close]
        m15_setup = _latest_aligned_bos(m15_after_h4_bos, direction)
    if m15_setup is None:
        return None
    path = (
        "H4_ZONE_M15_CONFIRMATION" if h4_retested
        else "M15_SETUP_OUTSIDE_H4_ZONE"
    )
    price = float(m3.iloc[-1]["close"])
    wedge = detect_m3_wedge_breakout(m3, direction)
    if wedge is None:
        return None
    entry = price
    stop = wedge["stop_loss"]
    if direction == "BULLISH":
        if not stop < entry:
            return None
        side = "BUY"
    else:
        if not stop > entry:
            return None
        side = "SELL"
    risk = abs(entry - stop)
    if risk <= 0:
        return None
    # Fixed final objective: exactly 3R from the next-M1-open entry.
    structural_target = entry + 3.0 * risk if side == "BUY" else entry - 3.0 * risk
    return {
        "signal": side,
        "direction": side,
        "stop_loss": stop,
        "structural_target": structural_target,
        # The shared runner recalculates this from the actual next-M1-open fill.
        "target_r": 3.0,
        "scenario": path,
        "target_timeframe": "H4",
        "diagnostics": {
            "strategy": "AURA_PRICE_ACTION",
            "h4_bias": direction,
            "m15_direction": direction,
            "path": path,
            "h4_bos_level": h4_setup["broken_level"],
            "h4_retest_level": h4_setup["retest_level"],
            "h4_retest_source": h4_setup["retest_source"],
            "m15_retest_level": m15_setup["retest_level"],
            "m3_wedge_type": wedge["wedge_type"],
            "m3_last_swing_low": wedge["last_swing_low"],
            "m3_last_swing_high": wedge["last_swing_high"],
            "m3_upper_slope": wedge["upper_slope"],
            "m3_lower_slope": wedge["lower_slope"],
            "m3_wedge_width_now": wedge["width_now"],
            "m3_wedge_width_start": wedge["width_start"],
            "m3_wedge_width_ratio": wedge["width_ratio"],
            "m3_wedge_age_bars": wedge["formation_age_bars"],
            "m3_apex_distance_bars": wedge["apex_distance_bars"],
            "m3_breakout_distance": wedge["breakout_distance"],
            "m3_breakout_width_fraction": wedge["breakout_width_fraction"],
            "m3_pivot_high_count": wedge["pivot_high_count"],
            "m3_pivot_low_count": wedge["pivot_low_count"],
            "m3_stop_distance_price": risk,
            "m3_stop_reference": (
                "LAST_SWING_LOW" if side == "BUY" else "LAST_SWING_HIGH"
            ),
            "final_target_r": 3.0,
            "m3_breakout_time": wedge["breakout_time"],
        },
    }
