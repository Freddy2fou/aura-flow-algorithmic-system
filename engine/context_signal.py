
# AURA FLOW — Context Signal Bridge
# Version 1.0.0

from engine.h4_context import analyze_h4_context
from engine.signal_engine import generate_signal


def generate_context_signal(
    h4_data,
    current_price,
    m15_direction,
    m15_sweep,
    m1_mss,
    m1_bos,
    entry=None,
    stop_loss=None,
    structural_target=None,
    m1_data=None,
    m1_sequence_valid=None
):
    """
    Analyse automatiquement le contexte H4,
    puis transmet les informations au moteur de signaux.
    """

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

    return result
