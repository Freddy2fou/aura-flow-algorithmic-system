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
    breakout = (
        float(candle["close"]) > upper_now
        if direction == "BULLISH"
        else float(candle["close"]) < lower_now
    )
    if not breakout:
        return None
    if upper_slope > 0 and lower_slope > 0:
        wedge_type = "ASCENDING"
    elif upper_slope < 0 and lower_slope < 0:
        wedge_type = "DESCENDING"
    else:
        return None
    stop = lower_now if direction == "BULLISH" else upper_now
    return {
        "direction": direction,
        "wedge_type": wedge_type,
        "upper_line": upper_now,
        "lower_line": lower_now,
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
        h4_swings = detect_swings(h4.reset_index(drop=True), left=2, right=2)
        candidate_positions = np.flatnonzero(h4_swings["swing_high"].to_numpy())
        candidates = [float(h4.iloc[p]["high"]) for p in candidate_positions
                      if float(h4.iloc[p]["high"]) > entry]
        structural_target = min(candidates) if candidates else float(h4["high"].max())
        side = "BUY"
    else:
        if not stop > entry:
            return None
        h4_swings = detect_swings(h4.reset_index(drop=True), left=2, right=2)
        candidate_positions = np.flatnonzero(h4_swings["swing_low"].to_numpy())
        candidates = [float(h4.iloc[p]["low"]) for p in candidate_positions
                      if float(h4.iloc[p]["low"]) < entry]
        structural_target = max(candidates) if candidates else float(h4["low"].min())
        side = "SELL"
    risk = abs(entry - stop)
    reward = abs(structural_target - entry)
    if risk <= 0 or reward < 2.0 * risk:
        return None
    return {
        "signal": side,
        "direction": side,
        "stop_loss": stop,
        "structural_target": structural_target,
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
            "m3_breakout_time": wedge["breakout_time"],
        },
    }
