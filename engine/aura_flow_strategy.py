
# AURA FLOW — Strategy Connector V1

from engine.h4_context import analyze_h4_context
from engine.m15_analyzer import analyze_m15
from engine.signal_engine import generate_signal


def generate_aura_flow_signal(index, history, timeframes):
    """
    Connecte les analyses H4, M15 et M1
    au moteur principal AURA FLOW.

    Les données reçues doivent être disponibles
    au moment de la décision, sans bougies futures.
    """

    if history.empty:
        return None

    h4_data = timeframes.get("H4")
    m15_data = timeframes.get("M15")
    m1_data = timeframes.get("M1")

    if h4_data is None or m15_data is None or m1_data is None:
        return None

    if h4_data.empty or m15_data.empty or m1_data.empty:
        return None

    current_price = float(history.iloc[-1]["close"])

    # 1. Analyse du contexte H4
    h4_context = analyze_h4_context(
        h4_data,
        current_price
    )

    h4_bias = h4_context["bias"]

    if not h4_context["can_analyze"]:
        return None

    # 2. Analyse de la direction M15
    m15_context = analyze_m15(m15_data)

    if m15_context["status"] != "M15_CONFIRMED":
        return None

    m15_direction = m15_context["direction"]
    m15_sweep = m15_context["sweep"]

    # 3. Génération du signal complet
    result = generate_signal(
        h4_bias=h4_bias,
        m15_direction=m15_direction,
        price_in_h4_zone=h4_context["price_in_zone"],
        m15_sweep=m15_sweep,
        m1_mss=None,
        m1_bos=None,
        entry=current_price,
        m1_data=m1_data,
        h4_data=h4_data,
        m15_data=m15_data
    )

    if result["status"] != "ENTRY_CONFIRMED":
        return None

    # 4. Préparer l'ordre pour la bougie suivante
    return {
        "signal": result["signal"],
        "direction": result["signal"],
        "stop_loss": result["stop_loss"],
        "structural_target": result["structural_target"],
        "scenario": result["scenario"],
        "target_timeframe": result["target_timeframe"]
    }
