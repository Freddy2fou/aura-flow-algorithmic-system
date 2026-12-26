"""Experimental H4 zone lifecycle policies for research only.

This module is deliberately NOT wired into the live AURA FLOW signal path.
It keeps wick mitigation and close-based invalidation as separate events.
"""
from math import isfinite


def evaluate_h4_zone_lifecycle(zone, h4_data, as_of_index=None):
    """Evaluate one zone using only candles strictly after its creation candle.

    Candidate policy:
    - FVG: overlap marks partial mitigation; wick through the far edge marks
      full mitigation; a close through that edge marks invalidation.
    - Sweep: a later overlap marks a retest/mitigation; a close beyond the
      sweep wick extreme invalidates the zone.

    The returned state is a research diagnostic, not an official trade rule.
    """
    required = ("high", "low", "close")
    if not isinstance(zone, dict):
        raise ValueError("Zone invalide.")
    if not all(column in h4_data.columns for column in required):
        raise ValueError("Colonnes H4 high/low/close manquantes.")
    if h4_data.empty:
        return {"status": "NO_FUTURE_DATA", "first_touch_index": None,
                "mitigation_index": None, "invalidation_index": None}
    zone_type = zone.get("type")
    direction = zone.get("direction")
    if zone_type not in ("H4_FVG", "H4_HIGH_SWEEP", "H4_LOW_SWEEP"):
        raise ValueError("Type de zone H4 non pris en charge.")
    if direction not in ("BULLISH", "BEARISH"):
        raise ValueError("Direction de zone invalide.")
    try:
        bottom = float(zone["bottom"])
        top = float(zone["top"])
        created = int(zone["candle_index"])
    except (KeyError, TypeError, ValueError, OverflowError):
        raise ValueError("Bornes ou index de zone invalides.")
    if not isfinite(bottom) or not isfinite(top) or bottom >= top:
        raise ValueError("Bornes de zone invalides.")
    if created < 0:
        raise ValueError("Index de création invalide.")

    end = len(h4_data) if as_of_index is None else min(
        len(h4_data), int(as_of_index) + 1
    )
    start = created + 1
    first_touch = None
    mitigation = None
    invalidation = None
    status = "ACTIVE"

    for pos in range(start, end):
        row = h4_data.iloc[pos]
        high, low, close = (
            float(row["high"]), float(row["low"]), float(row["close"])
        )
        if not all(isfinite(value) for value in (high, low, close)):
            raise ValueError("Données H4 non numériques ou non finies.")

        overlaps = low <= top and high >= bottom
        if zone_type == "H4_FVG":
            if overlaps and first_touch is None:
                first_touch = pos
                status = "PARTIALLY_MITIGATED"
            far_edge_crossed = low <= bottom if direction == "BULLISH" else high >= top
            close_beyond = close < bottom if direction == "BULLISH" else close > top
            if close_beyond:
                invalidation = pos
                status = "INVALIDATED"
                break
            if far_edge_crossed:
                mitigation = pos
                status = "MITIGATED"
                break
        else:
            if overlaps and first_touch is None:
                first_touch = pos
                status = "PARTIALLY_MITIGATED"
            close_beyond = close < bottom if direction == "BULLISH" else close > top
            if close_beyond:
                invalidation = pos
                status = "INVALIDATED"
                break

    return {
        "status": status,
        "first_touch_index": first_touch,
        "mitigation_index": mitigation,
        "invalidation_index": invalidation,
        "zone_created_index": created,
        "evaluated_through_index": end - 1,
        "policy": "EXPERIMENTAL_WICK_MITIGATION_CLOSE_INVALIDATION",
    }
