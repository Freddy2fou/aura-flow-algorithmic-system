# AURA FLOW — Strategy Connector V3
#
# Scenario A rules:
# - H4/M15 aligned: follow their common direction.
# - Opposed outside an H4 zone: follow M15.
# - Opposed inside an H4 zone: no trade.
#
# M15 direction is provisionally detected by sweep + subsequent MSS.
# All timeframe inputs must contain closed candles only.

import pandas as pd

from engine.h4_bias import detect_h4_bias
from engine.h4_zones import detect_h4_zones
from engine.m15_analyzer import analyze_m15
from engine.scenario_selector import select_scenario
from engine.signal_engine import generate_signal
from engine.liquidity_sweep import detect_liquidity_sweeps
from engine.structure_sequence import validate_mss_bos_sequence


H4_LOOKBACK = 250
M15_LOOKBACK = 500
M1_LOOKBACK = 500

_H4_CACHE = {}
_M15_CACHE = {}


def reset_strategy_cache():
    _H4_CACHE.clear()
    _M15_CACHE.clear()


def _frame_key(data):
    if data.empty:
        return (0, None, None, None)
    return (
        len(data),
        data.iloc[0]["time"],
        data.iloc[-1]["time"],
        float(data.iloc[-1]["close"])
    )


def _m1_confirmation_after_m15_sweep(
    m1_data, direction, m15_sweep_close_time, current_time, swing_lookback=2
):
    """Exige sweep M1 directionnel, puis MSS et BOS M1 distincts."""
    if m1_data is None or m1_data.empty or "time" not in m1_data.columns:
        return None
    data = m1_data.copy().reset_index(drop=True)
    data["time"] = pd.to_datetime(data["time"])
    data["close_time"] = data["time"] + pd.Timedelta(minutes=1)
    mask = data["close_time"] > pd.to_datetime(m15_sweep_close_time)
    mask &= data["close_time"] <= pd.to_datetime(current_time)
    sweeps = detect_liquidity_sweeps(data, swing_lookback=swing_lookback)
    expected = "BUY_SIDE" if direction == "BEARISH" else "SELL_SIDE"
    positions = [
        pos for pos, side in enumerate(sweeps["liquidity_sweep"])
        if side == expected and bool(mask.iloc[pos])
    ]
    for pos in reversed(positions):
        sweep_close_time = data.iloc[pos]["close_time"]
        sequence = data.loc[data["close_time"] > sweep_close_time].copy()
        if sequence.empty or not validate_mss_bos_sequence(sequence, direction):
            continue
        return {
            "sweep": {
                "sweep_time": data.iloc[pos]["time"],
                "sweep_close_time": sweep_close_time,
                "liquidity_side": expected,
                "swept_level": float(sweeps.iloc[pos]["swept_level"]),
                "sweep_position": pos,
            },
            "sequence": sequence,
        }
    return None


def generate_aura_flow_signal(index, history, timeframes):
    """Connecte H4/M15/M1 en appliquant directement les règles Scenario A."""

    if history.empty:
        return None

    h4_data = timeframes.get("H4")
    m15_data = timeframes.get("M15")
    m1_data = timeframes.get("M1_STRUCTURED", timeframes.get("M1"))

    if any(data is None or data.empty for data in (h4_data, m15_data, m1_data)):
        return None

    h4_recent = h4_data.tail(H4_LOOKBACK)
    m15_recent = m15_data.tail(M15_LOOKBACK)

    # Keep the full recent M1 context so liquidity levels formed before
    # the current structure segment remain available for sweep detection.
    m1_recent = m1_data.tail(M1_LOOKBACK)
    current_price = float(history.iloc[-1]["close"])

    # H4 bias and zones are refreshed only when the H4 frame changes.
    h4_key = _frame_key(h4_recent)
    if _H4_CACHE.get("key") != h4_key:
        _H4_CACHE["key"] = h4_key
        _H4_CACHE["bias"] = detect_h4_bias(h4_recent)["bias"]
        _H4_CACHE["zones"] = detect_h4_zones(h4_recent)

    h4_bias = _H4_CACHE["bias"]
    if h4_bias not in ("BULLISH", "BEARISH"):
        return None

    matching_zones = [
        zone for zone in _H4_CACHE["zones"]
        if zone["bottom"] <= current_price <= zone["top"]
    ]
    price_in_h4_zone = bool(matching_zones)

    # Context eligibility is evaluated before any entry detector.
    # The exact six-path matrix is A/B/C/D1/D2/D3; never relabel an
    # aligned B/C context as legacy Scenario A.
    from engine.variant_rules import eligible_scenarios
    context_scenarios = eligible_scenarios(
        h4_bias, h4_bias if price_in_h4_zone else None, price_in_h4_zone
    ) if price_in_h4_zone else None

    # In-zone paths are forbidden when the latest confirmed M15 structure
    # points against H4. A direct-sweep path may proceed without an M15 MSS,
    # but an opposite confirmed MSS must never be ignored.
    if price_in_h4_zone:
        m15_context = analyze_m15(m15_recent)
        if (
            m15_context.get("status") == "M15_CONFIRMED"
            and m15_context.get("direction") != h4_bias
        ):
            return None
        if (
            m15_context.get("last_mss") in ("BULLISH", "BEARISH")
            and m15_context.get("last_mss") != h4_bias
        ):
            return None

    # In-zone aligned setups use the dedicated multi-path router. This is
    # deliberately separate from the legacy context-only Scenario A selector.
    if price_in_h4_zone:
        if "time" not in history.columns:
            return None
        from engine.aura_flow_setup_router import route_aura_flow_setups

        current_close_time = (
            pd.to_datetime(history.iloc[-1]["time"]) + pd.Timedelta(minutes=1)
        )
        routed = route_aura_flow_setups(
            h4_recent,
            m15_recent,
            m1_recent,
            current_time=current_close_time,
        )
        reaction_zone = routed.get("reaction", {}).get("h4_zone")
        reaction_matches_current_zone = (
            reaction_zone is not None
            and any(reaction_zone == zone for zone in matching_zones)
        )
        if (
            routed.get("status") != "AURA_FLOW_SETUP_CONFIRMED"
            or routed.get("direction") != h4_bias
            or not reaction_matches_current_zone
        ):
            return None

        routed_signal = generate_signal(
            h4_bias=h4_bias,
            m15_direction=h4_bias,
            price_in_h4_zone=True,
            m15_sweep=routed.get("m15_setup", {}).get("liquidity_side"),
            m1_mss=None,
            m1_bos=None,
            entry=current_price,
            m1_data=m1_recent,
            m1_sequence_data=routed.get("m1_sequence_data"),
            h4_data=h4_recent,
            m15_data=m15_recent,
            confirmed_direction=h4_bias,
            setup_type=routed.get("setup"),
        )
        if routed_signal.get("status") != "ENTRY_CONFIRMED":
            return None

        return {
            "signal": routed_signal["signal"],
            "direction": routed_signal["signal"],
            "stop_loss": routed_signal["stop_loss"],
            "structural_target": routed_signal["structural_target"],
            "scenario": routed_signal["scenario"],
            "target_timeframe": routed_signal["target_timeframe"],
            "diagnostics": {
                "h4_bias": h4_bias,
                "m15_direction": h4_bias,
                "setup": routed.get("setup"),
                "setup_candidates": routed.get("setup_candidates", []),
                "setup_details": routed.get("m15_setup"),
                "h4_reaction": routed.get("reaction"),
                "price_in_h4_zone": True,
                "m1_confirmation": "MSS_THEN_DISTINCT_BOS",
            },
        }

    # M15 direction is independent from H4; do not derive it from an H4 reaction.
    m15_result = analyze_m15(m15_recent)
    m15_direction = m15_result.get("direction")
    if m15_result.get("status") != "M15_CONFIRMED":
        return None

    # Outside the H4 zone, only Scenario A (opposed H4/M15) has an
    # implemented and documented entry detector in this branch. B and C
    # are eligible together when aligned, but their exact entry rules have
    # not yet been connected: block rather than misclassify them as A.
    scenario_gate = select_scenario(
        h4_bias=h4_bias,
        m15_direction=m15_direction,
        price_in_h4_zone=False
    )
    if scenario_gate.get("scenario") != "M15_INDEPENDENT":
        return None

    # Scenario A: M15 sweep + subsequent M15 MSS, then the currently
    # specified M1 confirmation path. Do not use this as a proxy for B/C.
    m15_sweep_index = m15_result.get("sweep_index")
    if m15_sweep_index is None:
        return None
    m15_sweep_row = m15_recent.loc[m15_sweep_index]
    m15_sweep_close_time = (
        pd.to_datetime(m15_sweep_row["time"]) + pd.Timedelta(minutes=15)
    )
    current_close_time = (
        pd.to_datetime(history.iloc[-1]["time"]) + pd.Timedelta(minutes=1)
    )
    m1_confirmation = _m1_confirmation_after_m15_sweep(
        m1_recent,
        m15_direction,
        m15_sweep_close_time,
        current_close_time,
    )
    if m1_confirmation is None:
        return None

    # M1 MSS -> BOS remains mandatory. The signal engine validates the sequence
    # from actual M1 data; no synthetic MSS/BOS flags are supplied here.
    result = generate_signal(
        h4_bias=h4_bias,
        m15_direction=m15_direction,
        price_in_h4_zone=price_in_h4_zone,
        m15_sweep=m15_result.get("sweep"),
        m1_mss=None,
        m1_bos=None,
        entry=current_price,
        m1_data=m1_recent,
        m1_sequence_data=m1_confirmation["sequence"],
        h4_data=h4_recent,
        m15_data=m15_recent
    )

    if result["status"] != "ENTRY_CONFIRMED":
        return None

    return {
        "signal": result["signal"],
        "direction": result["signal"],
        "stop_loss": result["stop_loss"],
        "structural_target": result["structural_target"],
        "scenario": result["scenario"],
        "target_timeframe": result["target_timeframe"],
        "diagnostics": {
            "h4_bias": h4_bias,
            "m15_direction": m15_direction,
            "m15_status": m15_result.get("status"),
            "setup": "SCENARIO_A",
            "scenario": "A",
            "price_in_h4_zone": price_in_h4_zone,
            "m15_sweep": m15_result.get("sweep"),
            "m1_sweep": m1_confirmation["sweep"]
        }
    }
