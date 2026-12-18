# AURA FLOW — Strategy Connector V2
#
# Fenêtres de calcul bornées pour un backtest annuel exploitable :
# H4 = 250 bougies, M15 = 500 bougies, M1 = 500 bougies.
# Les signaux restent calculés uniquement sur les bougies clôturées.

import os

from engine.h4_bias import detect_h4_bias
from engine.h4_zones import detect_h4_zones
from engine.m15_analyzer import analyze_m15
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
    """
    Connecte H4/M15/M1 sans recalculer les contextes lents à chaque minute.
    Les fenêtres sont bornées et aucun timeframe incomplet n'est utilisé.
    """

    if history.empty:
        return None

    h4_data = timeframes.get("H4")
    m15_data = timeframes.get("M15")
    m1_data = timeframes.get(
        "M1_STRUCTURED",
        timeframes.get("M1")
    )

    if h4_data is None or m15_data is None or m1_data is None:
        return None

    if h4_data.empty or m15_data.empty or m1_data.empty:
        return None

    # Une confirmation d'entrée n'est possible que sur la bougie M1
    # qui vient de clôturer un BOS. Éviter toute analyse H4/M15 inutile
    # sur les centaines de milliers de minutes sans événement.
    if (
        "bos" not in m1_data.columns
        or m1_data.iloc[-1]["bos"] not in ("BULLISH", "BEARISH")
    ):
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

    # 1. Le biais et les zones H4 ne changent qu'à la clôture d'une H4.
    h4_key = _frame_key(h4_recent)
    if _H4_CACHE.get("key") != h4_key:
        _H4_CACHE["key"] = h4_key
        _H4_CACHE["bias"] = detect_h4_bias(h4_recent)["bias"]
        _H4_CACHE["zones"] = detect_h4_zones(h4_recent)

    h4_bias = _H4_CACHE["bias"]
    matching_zones = [
        zone for zone in _H4_CACHE["zones"]
        if zone["bottom"] <= current_price <= zone["top"]
    ]
    price_in_h4_zone = bool(matching_zones)

    if h4_bias not in ("BULLISH", "BEARISH"):
        return None

    # 2. L'analyse M15 est recalculée uniquement à la clôture d'une M15.
    m15_key = _frame_key(m15_recent)
    if _M15_CACHE.get("key") != m15_key:
        _M15_CACHE["key"] = m15_key
        _M15_CACHE["result"] = analyze_m15(m15_recent)

    m15_context = _M15_CACHE["result"]
    if m15_context["status"] != "M15_CONFIRMED":
        return None

    # Experimental A/B switch: reject only counter-H4 M15 signals outside H4 zones.
    # Disabled by default; baseline behavior remains unchanged.
    require_h4_alignment = os.getenv("AURA_FLOW_REQUIRE_H4_ALIGNMENT", "0") == "1"
    if (
        require_h4_alignment
        and not price_in_h4_zone
        and m15_context["direction"] != h4_bias
    ):
        return None

    # 3. Confirmation MSS/BOS et risque sur une fenêtre M1 récente.
    result = generate_signal(
        h4_bias=h4_bias,
        m15_direction=m15_context["direction"],
        price_in_h4_zone=price_in_h4_zone,
        m15_sweep=m15_context["sweep"],
        m1_mss=None,
        m1_bos=None,
        entry=current_price,
        m1_data=m1_recent,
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
        # Diagnostic context only: these fields do not alter signal decisions.
        "diagnostics": {
            "h4_bias": h4_bias,
            "m15_direction": m15_context["direction"],
            "scenario": result["scenario"],
            "price_in_h4_zone": price_in_h4_zone,
            "m15_sweep": m15_context["sweep"]
        }
    }
