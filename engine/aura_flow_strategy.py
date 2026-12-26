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

    if "structure_segment" in m1_data.columns:
        current_segment = m1_data.iloc[-1]["structure_segment"]
        segment_start = m1_data["structure_segment"].searchsorted(
            current_segment, side="left"
        )
        m1_data = m1_data.iloc[segment_start:]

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
        if (
            routed.get("status") != "AURA_FLOW_SETUP_CONFIRMED"
            or routed.get("direction") != h4_bias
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
                "m1_confirmation": "LIQUIDITY_SWEEP_THEN_MSS_THEN_BOS",
            },
        }

    # M15 direction is independent from H4; do not derive it from an H4 reaction.
    m15_result = analyze_m15(m15_recent)
    m15_direction = m15_result.get("direction")
    if m15_result.get("status") != "M15_CONFIRMED":
        return None

    # Apply the official no-trade rule before spending effort on M1 confirmation.
    scenario_gate = select_scenario(
        h4_bias=h4_bias,
        m15_direction=m15_direction,
        price_in_h4_zone=price_in_h4_zone
    )
    if scenario_gate["status"] == "NO_TRADE_H4_ZONE":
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
        m1_sequence_data=m1_recent,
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
            "scenario": result["scenario"],
            "price_in_h4_zone": price_in_h4_zone,
            "m15_sweep": m15_result.get("sweep")
        }
    }
