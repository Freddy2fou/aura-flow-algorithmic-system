"""AURA PRICE ACTION — independent H4/M15/M3 continuation strategy.

Only completed candles are supplied. Fibonacci-qualified structural levels
are retained independently at H4 and M15. The H4 reaction to a qualified zone selects the M15 reversal branch; the M15
MSS candle itself does not need to overlap the H4 zone. Without an H4 reaction,
the OUTSIDE branch uses M15 BOS.
M3 entry is executed at the close of the candle that breaks the wedge.
"""
from bisect import bisect_left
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
_M15_TRACKERS = OrderedDict()
_CACHE_LIMIT = 2048
_CACHE_MISS = object()


def reset_aura_price_action_cache():
    _STRUCTURE_CACHE.clear()
    _TOUCH_CACHE.clear()
    _M15_TRACKERS.clear()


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



class _IncrementalStructureTracker:
    """Incremental equivalent of detect_market_structure for an expanding M15 slice."""

    def __init__(self, left=2, right=2):
        self.left = left
        self.right = right
        self.times, self.highs, self.lows, self.closes = [], [], [], []
        self.swing_highs, self.swing_lows = [], []
        self.bos = {"BULLISH": [], "BEARISH": []}
        self.mss = {"BULLISH": [], "BEARISH": []}
        self.last_high = None
        self.last_low = None
        self.trend = None

    def update(self, data):
        start = len(self.closes)
        if len(data) < start:
            raise ValueError("M15 incremental tracker received a shorter history")
        if start and str(data.iloc[start - 1]["time"]) != str(self.times[-1]):
            raise ValueError("M15 incremental tracker history changed")
        for row in data.iloc[start:].itertuples(index=False):
            self.times.append(row.time)
            self.highs.append(float(row.high))
            self.lows.append(float(row.low))
            self.closes.append(float(row.close))
            i = len(self.closes) - 1
            center = i - self.right
            confirmed_high = False
            confirmed_low = False
            if center >= self.left:
                left = center - self.left
                right = center + self.right + 1
                high_window = self.highs[left:right]
                low_window = self.lows[left:right]
                center_high = self.highs[center]
                center_low = self.lows[center]
                confirmed_high = (
                    center_high > max(high_window[:self.left])
                    and center_high > max(high_window[self.left + 1:])
                )
                confirmed_low = (
                    center_low < min(low_window[:self.left])
                    and center_low < min(low_window[self.left + 1:])
                )
                if confirmed_high:
                    self.swing_highs.append(center)
                if confirmed_low:
                    self.swing_lows.append(center)

            if confirmed_high:
                self.last_high = self.highs[center]
            if confirmed_low:
                self.last_low = self.lows[center]

            bullish_break = self.last_high is not None and self.closes[i] > self.last_high
            bearish_break = self.last_low is not None and self.closes[i] < self.last_low
            if bullish_break:
                if self.trend == "BEARISH":
                    self.mss["BULLISH"].append(i)
                    self.trend = "BULLISH"
                elif self.trend is None or self.trend == "BULLISH":
                    self.bos["BULLISH"].append(i)
                    self.trend = "BULLISH"
                self.last_high = None
            elif bearish_break:
                if self.trend == "BULLISH":
                    self.mss["BEARISH"].append(i)
                    self.trend = "BEARISH"
                elif self.trend is None or self.trend == "BEARISH":
                    self.bos["BEARISH"].append(i)
                    self.trend = "BEARISH"
                self.last_low = None

    def setup(self, direction):
        if len(self.closes) < self.left + self.right + 10:
            return None
        matching_mss = self.mss[direction]
        if not matching_mss:
            return None
        mss_pos = matching_mss[-1]
        opposite_bos = "BEARISH" if direction == "BULLISH" else "BULLISH"
        bos_events = self.bos[opposite_bos]
        bos_index = bisect_left(bos_events, mss_pos) - 1
        if bos_index < 0:
            return None
        bos_pos = bos_events[bos_index]

        if direction == "BEARISH":
            before_bos = bisect_left(self.swing_highs, bos_pos) - 1
            between = bisect_left(self.swing_highs, mss_pos) - 1
            anchor = bisect_left(self.swing_lows, bos_pos) - 1
            if min(before_bos, anchor) < 0 or between < 0:
                return None
            first_pos, second_pos = self.swing_highs[before_bos], self.swing_highs[between]
            if second_pos <= bos_pos:
                return None
            anchor_pos = self.swing_lows[anchor]
            broken_level = self.highs[first_pos]
            anchor_price = self.lows[anchor_pos]
            fib = (anchor_price + broken_level) / 2.0
            # M15 resistance is the level broken by the last bullish BOS
            # preceding the bearish MSS; do not add the later pre-MSS swing.
            candidates = [("PRE_BOS_SWING_HIGH", first_pos, broken_level)]
            fib_side = "PREMIUM"
            qualified = [x for x in candidates if x[2] >= fib]
        else:
            before_bos = bisect_left(self.swing_lows, bos_pos) - 1
            between = bisect_left(self.swing_lows, mss_pos) - 1
            anchor = bisect_left(self.swing_highs, bos_pos) - 1
            if min(before_bos, anchor) < 0 or between < 0:
                return None
            first_pos, second_pos = self.swing_lows[before_bos], self.swing_lows[between]
            if second_pos <= bos_pos:
                return None
            anchor_pos = self.swing_highs[anchor]
            broken_level = self.lows[first_pos]
            anchor_price = self.highs[anchor_pos]
            fib = (broken_level + anchor_price) / 2.0
            # M15 support is the level broken by the last bearish BOS
            # preceding the bullish MSS; do not add the later pre-MSS swing.
            candidates = [("PRE_BOS_SWING_LOW", first_pos, broken_level)]
            fib_side = "DISCOUNT"
            qualified = [x for x in candidates if x[2] <= fib]

        zones = [
            {"source": source, "level": level, "bottom": level, "top": level,
             "swing_position": pos, "fib_side": fib_side, "fib_equilibrium": float(fib)}
            for source, pos, level in qualified
        ]
        if not zones:
            return None
        return {
            "setup_type": "BOS_THEN_MSS_REVERSAL", "direction": direction,
            "bos_position": bos_pos, "bos_time": self.times[bos_pos],
            "mss_position": mss_pos, "mss_time": self.times[mss_pos],
            "premium_discount_boundary": float(fib), "fib_equilibrium": float(fib),
            "zones": zones,
        }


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
        origin_candle = frame.iloc[origin_pos]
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
                "source": "BOS_ORIGIN_SWING_CANDLE",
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
        origin_candle = frame.iloc[origin_pos]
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
                "source": "BOS_ORIGIN_SWING_CANDLE",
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



def _compute_last_bos_mss_setup(data, direction, left=2, right=2):
    """Return the two Fibonacci-filtered pre-BOS/pre-MSS reversal levels.

    A bearish setup is bullish BOS -> bearish MSS (two prior swing highs).
    A bullish setup is bearish BOS -> bullish MSS (two prior swing lows).
    """
    if data is None or len(data) < left + right + 10:
        return None
    frame = data.reset_index(drop=True).copy()
    structure = detect_market_structure(frame, left, right)
    mss_events = [
        (pos, value)
        for pos, value in enumerate(structure["mss"].tolist())
        if value in ("BULLISH", "BEARISH")
    ]
    matching = [(pos, value) for pos, value in mss_events if value == direction]
    if not matching:
        return None
    mss_pos = int(matching[-1][0])
    opposite_bos = "BEARISH" if direction == "BULLISH" else "BULLISH"
    bos_events = [
        (pos, value)
        for pos, value in enumerate(structure["bos"].tolist())
        if value == opposite_bos and pos < mss_pos
    ]
    if not bos_events:
        return None
    bos_pos = int(bos_events[-1][0])
    swings = detect_swings(frame, left, right)
    if direction == "BEARISH":
        before_bos = np.flatnonzero(swings["swing_high"].to_numpy()[:bos_pos])
        between = np.flatnonzero(
            swings["swing_high"].to_numpy()[bos_pos + 1:mss_pos]
        ) + bos_pos + 1
        anchor_lows = np.flatnonzero(swings["swing_low"].to_numpy()[:bos_pos])
        if not len(before_bos) or not len(between) or not len(anchor_lows):
            return None
        # The Fibonacci impulse is the BOS leg: last confirmed structural
        # low before the bullish BOS -> the old swing high broken by that BOS.
        # The two resistance candidates (old broken high and new pre-MSS high)
        # are then independently checked against that Premium boundary.
        first_pos, second_pos = int(before_bos[-1]), int(between[-1])
        anchor_pos = int(anchor_lows[-1])
        broken_bos_level = float(frame.iloc[first_pos]["high"])
        fib_anchor_price = float(frame.iloc[anchor_pos]["low"])
        fib_equilibrium = (fib_anchor_price + broken_bos_level) / 2.0
        candidates = [
            ("PRE_BOS_SWING_HIGH", first_pos, broken_bos_level),
            ("PRE_MSS_SWING_HIGH", second_pos, float(frame.iloc[second_pos]["high"])),
        ]
        fib_side = "PREMIUM"
        qualified = [item for item in candidates if item[2] >= fib_equilibrium]
    else:
        before_bos = np.flatnonzero(swings["swing_low"].to_numpy()[:bos_pos])
        between = np.flatnonzero(
            swings["swing_low"].to_numpy()[bos_pos + 1:mss_pos]
        ) + bos_pos + 1
        anchor_highs = np.flatnonzero(swings["swing_high"].to_numpy()[:bos_pos])
        if not len(before_bos) or not len(between) or not len(anchor_highs):
            return None
        # Mirror image: last confirmed structural high before the bearish BOS
        # -> the old swing low broken by that BOS. Both support candidates are
        # independently checked against the resulting Discount boundary.
        first_pos, second_pos = int(before_bos[-1]), int(between[-1])
        anchor_pos = int(anchor_highs[-1])
        broken_bos_level = float(frame.iloc[first_pos]["low"])
        fib_anchor_price = float(frame.iloc[anchor_pos]["high"])
        fib_equilibrium = (broken_bos_level + fib_anchor_price) / 2.0
        candidates = [
            ("PRE_BOS_SWING_LOW", first_pos, broken_bos_level),
            ("PRE_MSS_SWING_LOW", second_pos, float(frame.iloc[second_pos]["low"])),
        ]
        fib_side = "DISCOUNT"
        qualified = [item for item in candidates if item[2] <= fib_equilibrium]

    zones = [
        {
            "source": source,
            "level": level,
            "bottom": level,
            "top": level,
            "swing_position": pos,
            "fib_side": fib_side,
            "fib_equilibrium": float(fib_equilibrium),
        }
        for source, pos, level in qualified
    ]
    if not zones:
        return None
    return {
        "setup_type": "BOS_THEN_MSS_REVERSAL",
        "direction": direction,
        "bos_position": bos_pos,
        "bos_time": frame.iloc[bos_pos]["time"],
        "mss_position": mss_pos,
        "mss_time": frame.iloc[mss_pos]["time"],
        "premium_discount_boundary": float(fib_equilibrium),
        "fib_equilibrium": float(fib_equilibrium),
        "zones": zones,
    }


def _last_bos_mss_setup(data, direction, left=2, right=2):
    key = ("bos_mss", _frame_cache_key(data), direction, left, right)
    cached = _cache_get(_STRUCTURE_CACHE, key)
    if cached is not _CACHE_MISS:
        return cached
    return _cache_put(
        _STRUCTURE_CACHE, key,
        _compute_last_bos_mss_setup(data, direction, left, right),
    )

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
    """Prepare H4 zones and the M15 start point after the latest H4 structure."""
    frame = h4_data
    reference_price = (
        float(current_price)
        if current_price is not None
        else float(frame.iloc[-1]["close"])
    )
    current_price_zones = [
        zone for zone in h4_setup["zones"]
        if float(zone["bottom"]) <= reference_price <= float(zone["top"])
    ]
    h4_touch = _first_zone_touch(frame, h4_setup, 240, latest=True)
    h4_structure_close = (
        pd.to_datetime(h4_setup.get("mss_time") or h4_setup["bos_time"])
        + pd.Timedelta(hours=4)
    )
    return {
        "path": "H4_CONTEXT_PENDING_M15_CLASSIFICATION",
        "m15_start_time": h4_structure_close,
        "h4_touch": h4_touch,
        "h4_active_zones": current_price_zones,
    }


def _first_zone_touch(data, setup, timeframe_minutes, latest=False):
    if setup is None or not setup["zones"]:
        return None
    zone_key = tuple(sorted((
        str(zone.get("source")), float(zone["bottom"]), float(zone["top"])
    ) for zone in setup["zones"]))
    cache_key = (
        "touch", _frame_cache_key(data), int(setup["bos_position"]),
        str(setup.get("bos_time")), int(setup.get("mss_position", -1)),
        int(timeframe_minutes), bool(latest), zone_key,
    )
    cached = _cache_get(_TOUCH_CACHE, cache_key)
    if cached is not _CACHE_MISS:
        return cached
    # Use contiguous NumPy arrays and vectorized overlap masks instead of
    # allocating a pandas Series for every historical candle.
    start = int(setup.get("mss_position", setup["bos_position"])) + 1
    lows = data["low"].to_numpy(dtype=float, copy=False)
    highs = data["high"].to_numpy(dtype=float, copy=False)
    if start >= len(data):
        return _cache_put(_TOUCH_CACHE, cache_key, None)
    touched_mask = np.zeros(len(data) - start, dtype=bool)
    zone_masks = []
    for zone in setup["zones"]:
        mask = (
            (lows[start:] <= float(zone["top"]))
            & (highs[start:] >= float(zone["bottom"]))
        )
        zone_masks.append(mask)
        touched_mask |= mask
    hits = np.flatnonzero(touched_mask)
    if not len(hits):
        return _cache_put(_TOUCH_CACHE, cache_key, None)
    pos = start + (int(hits[-1]) if latest else int(hits[0]))
    touched = [
        zone for zone, mask in zip(setup["zones"], zone_masks)
        if bool(mask[pos - start])
    ]
    timestamp = pd.Timestamp(data["time"].iloc[pos])
    result = {
        "position": pos,
        "time": timestamp,
        "close_time": timestamp + pd.Timedelta(minutes=timeframe_minutes),
        "zones": touched,
    }
    return _cache_put(_TOUCH_CACHE, cache_key, result)


def _line_value(x, y, at_x):
    slope, intercept = np.polyfit(
        np.asarray(x, dtype=float), np.asarray(y, dtype=float), 1
    )
    return float(slope * at_x + intercept), float(slope)


def detect_m3_wedge_breakout(data, direction, pivot_count=4):
    if direction not in ("BULLISH", "BEARISH") or len(data) < 5:
        return None
    # The wedge detector evaluates a bounded local M3 formation window.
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
        "breakout_line": float(upper_now if direction == "BULLISH" else lower_now),
        "breakout_line_slope": float(upper_slope if direction == "BULLISH" else lower_slope),
    }


def _select_m15_setup_branch(h4_reaction, m15_reversal_setup, m15_continuation_setup):
    """Choose the M15 path from H4 reaction, not candle overlap with H4 zone."""
    if h4_reaction is not None and m15_reversal_setup is not None:
        return (
            m15_reversal_setup,
            "H4_M15_ALIGNED_INSIDE_H4_ZONE",
            h4_reaction,
        )
    if m15_continuation_setup is None:
        return None, None, None
    return (
        m15_continuation_setup,
        "H4_M15_ALIGNED_OUTSIDE_H4_ZONE",
        None,
    )


def _latest_h4_setup(data, left=2, right=2):
    """Use only the chronologically latest H4 BOS or MSS as directional bias.

    An older MSS must never remain active after a newer opposite BOS/MSS.
    """
    if data is None or len(data) < left + right + 10:
        return None
    key = ("latest_h4_event", _frame_cache_key(data), left, right)
    cached = _cache_get(_STRUCTURE_CACHE, key)
    if cached is not _CACHE_MISS:
        return cached

    structure = detect_market_structure(data.reset_index(drop=True), left, right)
    events = []
    for position, row in structure.iterrows():
        for event_name in ("bos", "mss"):
            direction = row.get(event_name)
            if direction in ("BULLISH", "BEARISH"):
                events.append((int(position), event_name, direction))
    if not events:
        return _cache_put(_STRUCTURE_CACHE, key, None)

    position, event_name, direction = events[-1]
    setup = (
        _last_bos_mss_setup(data, direction, left, right)
        if event_name == "mss"
        else _last_bos_setup(data, direction, left, right)
    )
    if setup is None:
        return _cache_put(_STRUCTURE_CACHE, key, None)

    expected_time = pd.Timestamp(data.iloc[position]["time"])
    actual_time = pd.Timestamp(
        setup["mss_time"] if event_name == "mss" else setup["bos_time"]
    )
    if actual_time != expected_time:
        return _cache_put(_STRUCTURE_CACHE, key, None)
    return _cache_put(_STRUCTURE_CACHE, key, setup)


def generate_aura_price_action_signal(timeframes, current_time, time_arrays=None):
    h4 = timeframes.get("H4")
    m15 = timeframes.get("M15")
    m3 = timeframes.get("M3")
    if any(frame is None or frame.empty for frame in (h4, m15, m3)):
        return None

    # Direction comes from the single latest completed H4 structure event.
    # Never fall back to an older MSS after a newer opposite BOS/MSS.
    h4_setup = _latest_h4_setup(h4)
    if h4_setup is None:
        return None
    direction = h4_setup["direction"]

    # H4 zones are structural, but inside/outside is determined by the
    # latest completed M3 close, not by a potentially stale H4 close.
    h4_context = _select_h4_context(
        h4, h4_setup, current_price=float(m3.iloc[-1]["close"])
    )
    h4_touch = h4_context["h4_touch"]
    # Time arrays are sorted; binary search avoids a full-frame boolean
    # scan and allocation at every M3 decision.
    m15_time_values = (
        time_arrays["M15"] if time_arrays is not None
        else pd.to_datetime(m15["time"]).to_numpy(dtype="datetime64[ns]")
    )
    m15_start = int(np.searchsorted(
        m15_time_values,
        np.datetime64(pd.Timestamp(h4_context["m15_start_time"])),
        side="left",
    ))
    m15_after_h4 = m15.iloc[m15_start:]
    if m15_after_h4.empty:
        return None
    path = h4_context["path"]

    # M15 reversal is valid after the H4 has reacted to its qualified zone.
    # The M15 MSS candle does NOT need to overlap the H4 zone: H4 reaction
    # may already have pushed price away before the M15 structure confirms.
    tracker_key = str(pd.Timestamp(m15_after_h4.iloc[0]["time"]))
    tracker = _M15_TRACKERS.get(tracker_key)
    if tracker is None:
        tracker = _IncrementalStructureTracker(left=2, right=2)
        _M15_TRACKERS[tracker_key] = tracker
    _M15_TRACKERS.move_to_end(tracker_key)
    tracker.update(m15_after_h4)
    while len(_M15_TRACKERS) > 128:
        _M15_TRACKERS.popitem(last=False)
    m15_reversal_setup = tracker.setup(direction)
    m15_continuation_setup = _last_bos_setup(m15_after_h4, direction)
    m15_setup, path, _ = _select_m15_setup_branch(
        h4_touch, m15_reversal_setup, m15_continuation_setup
    )
    if m15_setup is None:
        return None
    m15_touch = _first_zone_touch(
        m15_after_h4, m15_setup, 15, latest=True
    )
    if m15_touch is None:
        return None

    m3_time_values = (
        time_arrays["M3"] if time_arrays is not None
        else pd.to_datetime(m3["time"]).to_numpy(dtype="datetime64[ns]")
    )
    m3_start = int(np.searchsorted(
        m3_time_values,
        np.datetime64(pd.Timestamp(m15_touch["close_time"])),
        side="left",
    ))
    m3_after_zone = m3.iloc[m3_start:]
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
        "_breakout_line": float(wedge["breakout_line"]),
        "_breakout_line_slope": float(wedge["breakout_line_slope"]),
        "scenario": path,
        "price_in_h4_zone": bool(h4_context["h4_active_zones"]),
        "target_timeframe": "H4",
        "diagnostics": {
            "strategy": "AURA_PRICE_ACTION",
            "h4_bias": direction,
            "m15_direction": direction,
            "path": path,
            "h4_context": (
                "H4_REACTION_CONFIRMED" if h4_touch is not None
                else "NO_H4_REACTION"
            ),
            "price_in_h4_zone": bool(h4_context["h4_active_zones"]),
            "m15_reversal_after_h4_reaction": bool(
                h4_touch is not None
                and m15_setup.get("setup_type") == "BOS_THEN_MSS_REVERSAL"
            ),
            "h4_bos_time": str(h4_setup["bos_time"]),
            "h4_structure_type": h4_setup.get("setup_type", "BOS_CONTINUATION"),
            "h4_mss_time": str(h4_setup["mss_time"]) if h4_setup.get("mss_time") is not None else None,
            "h4_premium_discount_boundary": h4_setup["fib_equilibrium"],
            "h4_fibonacci_equilibrium": h4_setup["fib_equilibrium"],
            "h4_qualified_zones": h4_setup["zones"],
            "h4_touched_zones": (
                h4_touch["zones"] if h4_touch is not None else []
            ),
            "h4_active_zones": h4_context["h4_active_zones"],
            "h4_reaction_confirmed": h4_touch is not None,
            "m15_sweep": "NOT_REQUIRED",
            "h4_latest_close": float(h4.iloc[-1]["close"]),
            "m15_bos_time": str(m15_setup["bos_time"]),
            "m15_structure_type": m15_setup.get("setup_type", "BOS_CONTINUATION"),
            "m15_mss_time": str(m15_setup["mss_time"]) if m15_setup.get("mss_time") is not None else None,
            "m15_premium_discount_boundary": m15_setup["fib_equilibrium"],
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
