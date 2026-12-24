# AURA FLOW — Strategy Connector V3
#
# Isolated scenario runner:
# - A: H4/M15 opposed, price outside H4 zone; follow M15.
# - B/C/D1/D2/D3: only when independently detected M15 direction aligns with H4.
# The full strategy orchestrator will evaluate all eligible paths together.
#
# M15 direction is provisionally detected by sweep + subsequent MSS.
# All timeframe inputs must contain closed candles only.

import os

import pandas as pd

from engine.h4_bias import detect_h4_bias
from engine.h4_zones import detect_h4_zones
from engine.aura_flow_setup_router import route_aura_flow_setups
from engine.m15_analyzer import analyze_m15
from engine.scenario_selector import select_scenario
from engine.signal_engine import generate_signal
from engine.variant_rules import evaluate_variant_context, validate_variant


H4_LOOKBACK = 250
M15_LOOKBACK = 500
M1_LOOKBACK = 500

_H4_CACHE = {}
_M15_CACHE = {}



def _record_strategy_diagnostic(stage, **fields):
    """Journalise les rejets après routeur sans influencer les décisions."""
    path = os.getenv("AURA_FLOW_STRATEGY_DIAGNOSTICS_PATH")
    if not path:
        return
    try:
        import json
        with open(path, "a", encoding="utf-8") as stream:
            stream.write(json.dumps({"stage": stage, **fields}, default=str) + "\n")
    except Exception as error:
        print(f"AVERTISSEMENT diagnostic stratégie: {error}", flush=True)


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


def generate_aura_flow_signal(index, history, timeframes, variant="A"):
    """Exécute un scénario isolé pour mesurer sa contribution propre."""
    variant = validate_variant(variant)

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

    # M15 direction is independent from H4; do not derive it from an H4 reaction.
    m15_result = analyze_m15(m15_recent)
    m15_direction = m15_result.get("direction")
    accepted_m15_statuses = {"M15_CONFIRMED", "M15_BOS_CONFIRMED"}
    if (
        m15_result.get("status") not in accepted_m15_statuses
        or m15_direction not in ("BULLISH", "BEARISH")
    ):
        return None

    # Filtre de contexte propre à chacune des six variantes.
    variant_gate = evaluate_variant_context(
        variant, h4_bias, m15_direction, price_in_h4_zone
    )
    if not variant_gate["allowed"]:
        return None

    # La règle officielle de non-trade dans une zone H4 opposée reste absolue.
    scenario_gate = select_scenario(
        h4_bias=h4_bias,
        m15_direction=m15_direction,
        price_in_h4_zone=price_in_h4_zone
    )
    if scenario_gate["status"] == "NO_TRADE_H4_ZONE":
        return None

    # Optional research filter: compare a strict H4-aligned variant without
    # changing the default official Scenario A rules.
    require_h4_alignment = os.getenv(
        "AURA_FLOW_REQUIRE_H4_ALIGNMENT", "0"
    ).strip().lower() in ("1", "true", "yes")
    if require_h4_alignment and h4_bias != m15_direction:
        return None

    require_outside_h4_zone = os.getenv(
        "AURA_FLOW_REQUIRE_OUTSIDE_H4_ZONE", "0"
    ).strip().lower() in ("1", "true", "yes")
    if require_outside_h4_zone and price_in_h4_zone:
        return None

    require_inside_h4_zone = os.getenv(
        "AURA_FLOW_REQUIRE_INSIDE_H4_ZONE", "0"
    ).strip().lower() in ("1", "true", "yes")
    if require_inside_h4_zone and not price_in_h4_zone:
        return None

    if variant == "A" and h4_bias != m15_direction and not price_in_h4_zone:
        event_index = (
            m15_result.get("mss_index")
            if m15_result.get("status") == "M15_CONFIRMED"
            else m15_result.get("bos_index")
        )
        if event_index is None or not 0 <= int(event_index) < len(m15_recent):
            return None
        event_close = (
            pd.to_datetime(m15_recent.iloc[int(event_index)]["time"])
            + pd.Timedelta(minutes=15)
        )
        routed = route_aura_flow_setups(
            h4_recent, m15_recent, m1_recent,
            current_time=pd.to_datetime(m1_recent.iloc[-1]["time"])
                + pd.Timedelta(minutes=1),
            variant="A", direction_override=m15_direction,
            m15_event_close_time=event_close,
        )
        if routed.get("status") != "AURA_FLOW_SETUP_CONFIRMED":
            return None
        _record_strategy_diagnostic(
            "ROUTER_CONFIRMED", variant=variant, h4_bias=h4_bias,
            m15_direction=m15_direction, routed_direction=routed.get("direction"),
            price_in_h4_zone=price_in_h4_zone, setup=routed.get("setup"),
        )
        result = generate_signal(
            h4_bias=h4_bias, m15_direction=m15_direction,
            price_in_h4_zone=price_in_h4_zone,
            m15_sweep=m15_result.get("sweep"),
            m1_mss=None, m1_bos=None, entry=current_price,
            m1_data=m1_recent,
            m1_sequence_data=routed["m1_sequence_data"],
            h4_data=h4_recent, m15_data=m15_recent,
            confirmed_direction=routed["direction"],
            setup_type=routed["setup"],
        )
        _record_strategy_diagnostic(
            "SIGNAL_RESULT", variant=variant, h4_bias=h4_bias,
            m15_direction=m15_direction, routed_direction=routed.get("direction"),
            signal_status=result.get("status"), setup=routed.get("setup"),
        )
        if result["status"] != "ENTRY_CONFIRMED":
            return None
        return {
            "signal": result["signal"], "direction": result["signal"],
            "stop_loss": result["stop_loss"],
            "structural_target": result["structural_target"],
            "scenario": result["scenario"],
            "target_timeframe": result["target_timeframe"],
            "diagnostics": {
                "h4_bias": h4_bias, "m15_direction": m15_direction,
                "m15_status": m15_result.get("status"),
                "variant": variant, "router_status": routed.get("status"),
                "router_setup": routed.get("setup"),
                "price_in_h4_zone": price_in_h4_zone,
            },
        }

    if variant in ("A", "B", "C", "D1", "D2", "D3"):
        routed = route_aura_flow_setups(
            h4_recent, m15_recent, m1_recent,
            current_time=pd.to_datetime(m1_recent.iloc[-1]["time"])
                + pd.Timedelta(minutes=1),
            variant=variant,
            direction_override=(
                m15_direction if variant in ("B", "C") else None
            ),
        )
        if routed.get("status") != "AURA_FLOW_SETUP_CONFIRMED":
            return None
        _record_strategy_diagnostic(
            "ROUTER_CONFIRMED", variant=variant, h4_bias=h4_bias,
            m15_direction=m15_direction, routed_direction=routed.get("direction"),
            price_in_h4_zone=price_in_h4_zone, setup=routed.get("setup"),
        )
        # Les variantes alignées ne peuvent pas utiliser une réaction H4
        # qui pointe dans le sens opposé au biais H4 calculé.
        if routed.get("direction") != m15_direction:
            _record_strategy_diagnostic(
                "REJECT_DIRECTION_MISMATCH", variant=variant,
                h4_bias=h4_bias, m15_direction=m15_direction,
                routed_direction=routed.get("direction"), setup=routed.get("setup"),
            )
            return None
        result = generate_signal(
            h4_bias=h4_bias,
            m15_direction=m15_direction,
            price_in_h4_zone=price_in_h4_zone,
            m15_sweep=routed.get("m15_setup", {}).get("liquidity_side"),
            m1_mss=None,
            m1_bos=None,
            entry=current_price,
            m1_data=m1_recent,
            m1_sequence_data=routed["m1_sequence_data"],
            h4_data=h4_recent,
            m15_data=m15_recent,
            confirmed_direction=routed["direction"],
            setup_type=routed["setup"],
        )
        _record_strategy_diagnostic(
            "SIGNAL_RESULT", variant=variant, h4_bias=h4_bias,
            m15_direction=m15_direction, routed_direction=routed.get("direction"),
            signal_status=result.get("status"), setup=routed.get("setup"),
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
                "setup": variant,
                "variant": variant,
                "router_status": routed.get("status"),
                "router_setup": routed.get("setup"),
                "price_in_h4_zone": price_in_h4_zone,
                "h4_alignment_filter": require_h4_alignment,
                "outside_h4_zone_filter": require_outside_h4_zone,
                "inside_h4_zone_filter": require_inside_h4_zone,
            },
        }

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
            "setup": variant,
            "variant": variant,
            "variant_context": variant_gate,
            "scenario": result["scenario"],
            "price_in_h4_zone": price_in_h4_zone,
            "m15_sweep": m15_result.get("sweep"),
            "h4_alignment_filter": require_h4_alignment,
            "outside_h4_zone_filter": require_outside_h4_zone
        }
    }


def generate_official_aura_flow_signal(index, history, timeframes):
    """Évalue tous les scénarios éligibles et ne retourne qu'une entrée globale.

    Les scénarios sont évalués dans un ordre stable. Si plusieurs chemins
    confirment une entrée au même instant, un seul signal est transmis au
    gestionnaire de trades et les scénarios confirmés sont conservés en
    attribution dans les diagnostics.
    """
    if history.empty:
        return None

    h4_data = timeframes.get("H4")
    m15_data = timeframes.get("M15")
    if h4_data is None or m15_data is None or h4_data.empty or m15_data.empty:
        return None

    h4_recent = h4_data.tail(H4_LOOKBACK)
    m15_recent = m15_data.tail(M15_LOOKBACK)
    h4_key = _frame_key(h4_recent)
    if _H4_CACHE.get("key") != h4_key:
        _H4_CACHE["key"] = h4_key
        _H4_CACHE["bias"] = detect_h4_bias(h4_recent)["bias"]
        _H4_CACHE["zones"] = detect_h4_zones(h4_recent)

    h4_bias = _H4_CACHE["bias"]
    if h4_bias not in ("BULLISH", "BEARISH"):
        return None

    price = float(history.iloc[-1]["close"])
    inside = any(
        zone["bottom"] <= price <= zone["top"]
        for zone in _H4_CACHE["zones"]
    )
    m15_result = analyze_m15(m15_recent)
    direction = m15_result.get("direction")
    if (
        m15_result.get("status") not in {"M15_CONFIRMED", "M15_BOS_CONFIRMED"}
        or direction not in {"BULLISH", "BEARISH"}
    ):
        return None

    from engine.variant_rules import eligible_scenarios, filter_eligible_scenarios
    eligible = eligible_scenarios(h4_bias, direction, inside)
    eligible = filter_eligible_scenarios(eligible, os.getenv("AURA_FLOW_SCENARIO_SET"))
    if not eligible:
        return None
    confirmed = []
    for scenario in eligible:
        candidate = generate_aura_flow_signal(
            index, history, timeframes, variant=scenario
        )
        if candidate is not None:
            confirmed.append((scenario, candidate))

    if not confirmed:
        return None

    # Une seule entrée globale, même si B et C (ou plusieurs chemins D)
    # confirment le même contexte. L'ordre de SCENARIOS est déterministe.
    chosen_scenario, signal = confirmed[0]
    diagnostics = dict(signal.get("diagnostics") or {})
    diagnostics.update({
        "strategy": "A",
        "official_strategy": True,
        "eligible_scenarios": list(eligible),
        "confirmed_scenarios": [scenario for scenario, _ in confirmed],
        "selected_scenario": chosen_scenario,
        "deduplicated_global_entry": len(confirmed) > 1,
    })
    signal["diagnostics"] = diagnostics
    signal["scenario_attribution"] = [scenario for scenario, _ in confirmed]
    return signal
