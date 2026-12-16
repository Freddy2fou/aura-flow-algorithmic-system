
# AURA FLOW — H4 Context Analyzer
# Version 1.0.0

from engine.h4_bias import detect_h4_bias
from engine.h4_zones import detect_h4_zones


def analyze_h4_context(data, current_price):
    """
    Analyse le contexte H4 complet.

    Retourne le biais, les zones détectées
    et indique si le prix se trouve dans une zone.
    """

    if current_price is None:
        raise ValueError("Le prix actuel est obligatoire.")

    try:
        current_price = float(current_price)
    except (TypeError, ValueError):
        raise ValueError("Le prix actuel doit être numérique.")

    if not current_price == current_price:
        raise ValueError("Le prix actuel est invalide.")

    bias_result = detect_h4_bias(data)
    zones = detect_h4_zones(data)

    matching_zones = [
        zone for zone in zones
        if zone["bottom"] <= current_price <= zone["top"]
    ]

    return {
        "bias": bias_result["bias"],
        "bias_reason": bias_result["reason"],
        "zones": zones,
        "price_in_zone": len(matching_zones) > 0,
        "matching_zones": matching_zones,
        "can_analyze": bias_result["bias"] in (
            "BULLISH",
            "BEARISH"
        )
    }
