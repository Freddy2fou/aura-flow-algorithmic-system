
# AURA FLOW — Context Signal Bridge
# Version 2.0.0

from engine.h4_context import analyze_h4_context
from engine.m15_analyzer import analyze_m15
from engine.signal_engine import generate_signal


def generate_context_signal(
    h4_data,
    current_price,
    m15_direction=None,
    m15_sweep=None,
    m1_mss=None,
    m1_bos=None,
    entry=None,
    stop_loss=None,
    structural_target=None,
    m1_data=None,
    m1_sequence_valid=None,
    m15_data=None
):
    """
    Analyse H4 automatiquement.
    Si les données M15 sont fournies, détermine
    automatiquement la direction après sweep et MSS.
    Puis transmet le contexte au moteur de signaux.
    """

    # 1. Analyse du contexte H4
    context = analyze_h4_context(
        h4_data,
        current_price
    )

    if not context["can_analyze"]:
        return {
            "signal": None,
            "status": "WAIT_FOR_H4_BIAS",
            "reason": context["bias_reason"],
            "h4_context": context
        }

    # 2. Analyse automatique M15 si disponible
    m15_context = None

    if m15_data is not None:
        m15_context = analyze_m15(m15_data)

        if m15_context["status"] != "M15_CONFIRMED":
            return {
                "signal": None,
                "status": m15_context["status"],
                "reason": "Direction M15 non confirmée après sweep et MSS.",
                "h4_context": context,
                "m15_context": m15_context
            }

        m15_direction = m15_context["direction"]
        m15_sweep = m15_context["sweep"]

    # 3. Génération du signal
    result = generate_signal(
        h4_bias=context["bias"],
        m15_direction=m15_direction,
        price_in_h4_zone=context["price_in_zone"],
        m15_sweep=m15_sweep,
        m1_mss=m1_mss,
        m1_bos=m1_bos,
        m1_sequence_valid=m1_sequence_valid,
        entry=entry,
        stop_loss=stop_loss,
        structural_target=structural_target,
        m1_data=m1_data
    )

    result["h4_context"] = context

    if m15_context is not None:
        result["m15_context"] = m15_context

    return result
