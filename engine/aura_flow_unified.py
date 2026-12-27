"""AURA FLOW — unique aligned H4/M15 execution engine.

Two contexts only:
1) price inside a qualified H4 zone: M15 MSS, or BOS after an MSS;
2) price outside H4 zone: latest M15 BOS in H4 direction.

Both use the same Fibonacci-qualified FVG / origin-liquidity zones and require
M1 MSS followed by a distinct M1 BOS in the H4 direction.
All inputs must be closed candles at the decision timestamp.
"""
import pandas as pd

from engine.aura_flow_structure import (
    detect_directional_fvgs,
    detect_latest_bos_mss,
    detect_origin_sweep_reentry,
)
from engine.market_structure import detect_market_structure
from engine.swings import detect_swings
from engine.structure_sequence import validate_mss_bos_sequence
from engine.m15_direct_sweep import detect_m15_direct_sweep


VALID_DIRECTIONS = ("BULLISH", "BEARISH")
_EVENT_CACHE = {}
_POI_CACHE = {}


def reset_aura_flow_cache():
    _EVENT_CACHE.clear()
    _POI_CACHE.clear()


def _cache_store(cache, key, value, max_entries=256):
    if key not in cache and len(cache) >= max_entries:
        cache.pop(next(iter(cache)))
    cache[key] = value


def _frame_key(data):
    if data is None or data.empty:
        return (0,)
    last = data.iloc[-1]
    first_time = data.iloc[0].get("time")
    last_time = last.get("time")
    return (
        len(data),
        str(first_time),
        str(last_time),
        float(last["high"]),
        float(last["low"]),
        float(last["close"]),
    )


def _close_time(data, minutes):
    frame = data.copy().reset_index(drop=True)
    if "time" not in frame.columns:
        raise ValueError("Colonne time manquante.")
    frame["time"] = pd.to_datetime(frame["time"])
    frame["close_time"] = frame["time"] + pd.Timedelta(minutes=minutes)
    return frame


def _latest_event(data, direction=None, event_type=None, swing_lookback=2):
    cache_key = (
        _frame_key(data), direction, event_type, swing_lookback
    )
    if cache_key in _EVENT_CACHE:
        event, structure = _EVENT_CACHE[cache_key]
        return (dict(event) if event is not None else None), structure.copy()

    structure = detect_market_structure(
        data, left=swing_lookback, right=swing_lookback
    )
    events = []
    for pos in range(len(structure)):
        for key in ("mss", "bos"):
            value = structure.iloc[pos][key]
            if value in VALID_DIRECTIONS:
                events.append({
                    "position": pos,
                    "type": key.upper(),
                    "direction": value,
                })
    if not events:
        _cache_store(_EVENT_CACHE, cache_key, (None, structure.copy()))
        return None, structure

    # A later opposite structural event invalidates the previous alignment.
    latest_overall = events[-1]
    if direction is not None and latest_overall["direction"] != direction:
        _cache_store(_EVENT_CACHE, cache_key, (None, structure.copy()))
        return None, structure

    candidates = events
    if event_type is not None:
        candidates = [event for event in events if event["type"] == event_type]
    if direction is not None:
        candidates = [
            event for event in candidates
            if event["direction"] == direction
        ]
    if not candidates:
        _cache_store(_EVENT_CACHE, cache_key, (None, structure.copy()))
        return None, structure
    selected = candidates[-1]
    if any(
        event["position"] > selected["position"]
        and event["direction"] != selected["direction"]
        for event in events
    ):
        _cache_store(_EVENT_CACHE, cache_key, (None, structure.copy()))
        return None, structure
    _cache_store(_EVENT_CACHE, cache_key, (dict(selected), structure.copy()))
    return selected, structure


def _fvg_retests(data, zones, minutes, after_position=None):
    frame = _close_time(data, minutes)
    results = []
    for zone in zones:
        start = int(zone.get("candle_position", 0)) + 1
        if after_position is not None:
            start = max(start, int(after_position) + 1)
        touched = None
        for pos in range(start, len(frame)):
            row = frame.iloc[pos]
            if (
                float(row["low"]) <= float(zone["top"])
                and float(row["high"]) >= float(zone["bottom"])
            ):
                touched = {
                    **zone,
                    "touch_position": pos,
                    "touch_time": row["time"],
                    "touch_close_time": row["close_time"],
                    "touch_type": "FVG_RETURN",
                }
        if touched is not None:
            results.append(touched)
    return results


def _build_pois(data, direction, event, minutes, swing_lookback=2):
    if event is None:
        return []
    cache_key = (
        _frame_key(data), direction, event["position"], event["type"],
        minutes, swing_lookback,
    )
    if cache_key in _POI_CACHE:
        return [dict(zone) for zone in _POI_CACHE[cache_key]]
    # FVGs are qualified against the Fibonacci range anchored by the structure.
    structure = detect_latest_bos_mss(
        data.reset_index(drop=True).iloc[:event["position"] + 1],
        swing_lookback=swing_lookback,
    )
    if structure.get("status") != "STRUCTURE_CONFIRMED":
        return []
    # Ensure the anchor event is the same event used by this timeframe path.
    if structure.get("direction") != direction:
        return []

    # Use the latest confirmed structural point before the break as origin,
    # and the latest confirmed point after the break as the retracement anchor.
    # These are the two points described in the official strategy.
    frame = data.reset_index(drop=True)
    swings = detect_swings(
        frame, left=swing_lookback, right=swing_lookback
    )
    if direction == "BULLISH":
        origin_candidates = [
            pos for pos in range(event["position"])
            if bool(swings.iloc[pos]["swing_low"])
        ]
        extreme_candidates = [
            pos for pos in range(event["position"], len(frame))
            if bool(swings.iloc[pos]["swing_high"])
        ]
        origin_column, extreme_column = "low", "high"
    else:
        origin_candidates = [
            pos for pos in range(event["position"])
            if bool(swings.iloc[pos]["swing_high"])
        ]
        extreme_candidates = [
            pos for pos in range(event["position"], len(frame))
            if bool(swings.iloc[pos]["swing_low"])
        ]
        origin_column, extreme_column = "high", "low"

    if not origin_candidates or not extreme_candidates:
        return []
    origin_position = origin_candidates[-1]
    extreme_position = extreme_candidates[-1]
    origin_price = float(frame.iloc[origin_position][origin_column])
    extreme_price = float(frame.iloc[extreme_position][extreme_column])
    if direction == "BULLISH":
        fib_low, fib_high = origin_price, extreme_price
    else:
        fib_low, fib_high = extreme_price, origin_price
    if fib_high <= fib_low:
        return []
    equilibrium = (fib_low + fib_high) / 2.0
    structure["origin_position"] = origin_position
    structure["origin_level"] = origin_price
    structure["extreme_position"] = extreme_position
    structure["extreme_level"] = extreme_price
    structure["fibonacci"] = {
        "low": fib_low,
        "high": fib_high,
        "equilibrium": equilibrium,
        "premium": (equilibrium, fib_high),
        "discount": (fib_low, equilibrium),
    }

    zones = detect_directional_fvgs(
        frame,
        direction,
        structure["fibonacci"],
    )
    zones = [
        zone for zone in zones
        if int(zone["candle_position"]) >= int(event["position"])
    ]
    for zone in zones:
        zone["source"] = "FVG"

    sweep = detect_origin_sweep_reentry(
        data.reset_index(drop=True),
        direction,
        structure["origin_level"],
    )
    if sweep is not None and int(sweep["candle_position"]) > int(event["position"]):
        sweep["source"] = "ORIGIN_LIQUIDITY"
        zones.append(sweep)

    # FVG zones need a subsequent return. An origin-liquidity zone is already
    # created by its sweep and re-entry candle.
    fvg_touches = _fvg_retests(
        data, [zone for zone in zones if zone["source"] == "FVG"], minutes,
        after_position=event["position"],
    )
    liquidity_touches = []
    frame = _close_time(data, minutes)
    for zone in zones:
        if zone["source"] != "ORIGIN_LIQUIDITY":
            continue
        pos = int(zone["candle_position"])
        liquidity_touches.append({
            **zone,
            "touch_position": pos,
            "touch_time": frame.iloc[pos]["time"],
            "touch_close_time": frame.iloc[pos]["close_time"],
            "touch_type": "ORIGIN_SWEEP_REENTRY",
        })
    result = fvg_touches + liquidity_touches
    _cache_store(_POI_CACHE, cache_key, [dict(zone) for zone in result])
    return result


def _select_touching_poi(data, pois, price):
    if not pois:
        return None
    current = float(price)
    matching = [
        poi for poi in pois
        if float(poi["bottom"]) <= current <= float(poi["top"])
    ]
    return matching[-1] if matching else None


def evaluate_aura_flow_context(
    h4_data,
    m15_data,
    m1_data,
    current_price,
    current_time=None,
    swing_lookback=2,
):
    """Evaluate the sole H4/M15-aligned strategy and return an entry-ready context."""
    for name, data in (("H4", h4_data), ("M15", m15_data), ("M1", m1_data)):
        if data is None or data.empty:
            return {"status": f"WAIT_FOR_{name}_DATA"}
        if not all(col in data.columns for col in ("high", "low", "close", "time")):
            raise ValueError(f"Colonnes {name} time/high/low/close manquantes.")

    h4 = _close_time(h4_data, 240)
    m15 = _close_time(m15_data, 15)
    m1 = _close_time(m1_data, 1)
    if current_time is not None:
        now = pd.to_datetime(current_time)
        h4 = h4[h4["close_time"] <= now].reset_index(drop=True)
        m15 = m15[m15["close_time"] <= now].reset_index(drop=True)
        m1 = m1[m1["close_time"] <= now].reset_index(drop=True)
    if h4.empty or m15.empty or m1.empty:
        return {"status": "WAIT_FOR_CLOSED_CANDLES"}

    h4_event, _ = _latest_event(h4, swing_lookback=swing_lookback)
    if h4_event is None:
        return {"status": "WAIT_FOR_H4_BOS_MSS"}
    direction = h4_event["direction"]
    h4_pois = _build_pois(
        h4, direction, h4_event, 240, swing_lookback
    )
    h4_poi = _select_touching_poi(h4, h4_pois, current_price)
    inside_h4 = h4_poi is not None

    h4_event_close = pd.to_datetime(
        h4.iloc[h4_event["position"]]["close_time"]
    )

    m15_poi_data = m15

    if inside_h4:
        # Inside H4 zone: require the complete M15 sequence in order:
        # liquidity sweep first, then an aligned MSS (or a BOS preceded by
        # an aligned MSS after that sweep). No direct-sweep entry is allowed.
        m15_context = m15[
            m15["close_time"] > pd.to_datetime(h4_poi["touch_close_time"])
        ].reset_index(drop=True)
        if m15_context.empty:
            return {
                "status": "WAIT_FOR_M15_STRUCTURE_AFTER_H4_ZONE",
                "direction": direction,
                "price_in_h4_zone": True,
                "h4_zone": h4_poi,
            }

        m15_sweep = detect_m15_direct_sweep(
            m15_context,
            direction,
            h4_reaction_confirmed=True,
            after_time=h4_poi["touch_close_time"],
            swing_lookback=swing_lookback,
        )
        if m15_sweep.get("status") != "M15_DIRECT_SWEEP_CONFIRMED":
            return {
                "status": "WAIT_FOR_M15_LIQUIDITY_SWEEP",
                "direction": direction,
                "price_in_h4_zone": True,
                "h4_zone": h4_poi,
                "m15_sweep": m15_sweep,
            }

        # Detect structure on the full closed M15 history so the detector
        # retains the trend that existed before the H4-zone reaction.
        m15_structure = detect_market_structure(
            m15, left=swing_lookback, right=swing_lookback
        )
        sweep_close = pd.to_datetime(m15_sweep["sweep_close_time"])
        post_sweep_events = []
        for pos in range(len(m15_structure)):
            if pd.to_datetime(m15.iloc[pos]["close_time"]) <= sweep_close:
                continue
            for key in ("mss", "bos"):
                value = m15_structure.iloc[pos][key]
                if value in VALID_DIRECTIONS:
                    post_sweep_events.append({
                        "position": pos,
                        "type": key.upper(),
                        "direction": value,
                    })

        if not post_sweep_events:
            return {
                "status": "WAIT_FOR_M15_MSS_AFTER_SWEEP",
                "direction": direction,
                "price_in_h4_zone": True,
                "h4_zone": h4_poi,
                "m15_sweep": m15_sweep,
            }

        latest_m15_event = post_sweep_events[-1]
        if latest_m15_event["direction"] != direction:
            return {
                "status": "WAIT_FOR_M15_MSS_AFTER_SWEEP",
                "direction": direction,
                "price_in_h4_zone": True,
                "h4_zone": h4_poi,
                "m15_sweep": m15_sweep,
                "m15_event": latest_m15_event,
            }

        if latest_m15_event["type"] == "BOS":
            prior_aligned_mss = any(
                event["type"] == "MSS"
                and event["direction"] == direction
                and event["position"] < latest_m15_event["position"]
                for event in post_sweep_events
            )
            if not prior_aligned_mss:
                return {
                    "status": "WAIT_FOR_M15_MSS_AFTER_SWEEP",
                    "direction": direction,
                    "price_in_h4_zone": True,
                    "h4_zone": h4_poi,
                    "m15_sweep": m15_sweep,
                    "m15_event": latest_m15_event,
                }
        elif latest_m15_event["type"] != "MSS":
            return {
                "status": "WAIT_FOR_M15_MSS_AFTER_SWEEP",
                "direction": direction,
                "price_in_h4_zone": True,
                "h4_zone": h4_poi,
                "m15_sweep": m15_sweep,
            }

        m15_event = latest_m15_event
    else:
        # Outside H4 zone: only M15 BOS candles closed after the latest H4
        # BOS/MSS may qualify. H4 remains the sole directional authority.
        m15_context = m15[
            m15["close_time"] > h4_event_close
        ].reset_index(drop=True)
        if m15_context.empty:
            return {
                "status": "WAIT_FOR_ALIGNED_M15_BOS",
                "direction": direction,
                "price_in_h4_zone": False,
            }
        # Keep full M15 history for trend classification, but only accept
        # a BOS whose candle closed after the latest H4 BOS/MSS.
        m15_event, _ = _latest_event(
            m15, direction=direction,
            swing_lookback=swing_lookback,
        )
        if (
            m15_event is None
            or m15_event["type"] != "BOS"
            or pd.to_datetime(
                m15.iloc[m15_event["position"]]["close_time"]
            ) <= h4_event_close
        ):
            return {
                "status": "WAIT_FOR_ALIGNED_M15_BOS",
                "direction": direction,
                "price_in_h4_zone": False,
            }

    m15_pois = _build_pois(
        m15_poi_data, direction, m15_event, 15, swing_lookback
    )
    m15_poi = _select_touching_poi(m15, m15_pois, current_price)
    if m15_poi is None:
        return {
            "status": "WAIT_FOR_M15_ZONE_RETURN",
            "direction": direction,
            "price_in_h4_zone": inside_h4,
            "h4_zone": h4_poi,
            "m15_event": m15_event,
            "m15_zones": m15_pois,
        }

    # Both contexts require a distinct M1 MSS then BOS after the M15 POI return.
    m1_structured = m1
    if not all(col in m1_structured.columns for col in ("mss", "bos")):
        m1_structured = detect_market_structure(
            m1_structured, left=swing_lookback, right=swing_lookback
        )
    m1_after = m1_structured[
        m1_structured["close_time"] > pd.to_datetime(m15_poi["touch_close_time"])
    ].copy()
    if m1_after.empty:
        return {
            "status": "WAIT_FOR_M1_MSS_THEN_BOS",
            "direction": direction,
            "price_in_h4_zone": inside_h4,
            "h4_zone": h4_poi,
            "m15_zone": m15_poi,
        }
    if not validate_mss_bos_sequence(m1_after, direction):
        return {
            "status": "WAIT_FOR_M1_MSS_THEN_BOS",
            "direction": direction,
            "price_in_h4_zone": inside_h4,
            "h4_zone": h4_poi,
            "m15_zone": m15_poi,
        }

    return {
        "status": "AURA_FLOW_ENTRY_READY",
        "direction": direction,
        "price_in_h4_zone": inside_h4,
        "h4_structure": h4_event,
        "h4_zone": h4_poi,
        "m15_structure": m15_event,
        "m15_sweep": m15_sweep if inside_h4 else None,
        "m15_zone": m15_poi,
        "m1_sequence": m1_after,
        "scenario": "H4_M15_ALIGNED_INSIDE_ZONE" if inside_h4 else "H4_M15_ALIGNED_OUTSIDE_ZONE",
    }
