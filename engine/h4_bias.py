
# AURA FLOW — H4 Bias Detector
# Version 1.0.0

from engine.market_structure import detect_market_structure


def detect_h4_bias(data, left=2, right=2):
    """
    Détermine le biais H4 avec la dernière structure confirmée.

    Retourne BULLISH, BEARISH ou NEUTRAL.
    """

    required = ["high", "low", "close"]

    if not all(column in data.columns for column in required):
        raise ValueError("Colonnes H4 manquantes.")

    if left < 1 or right < 1:
        raise ValueError("Les paramètres doivent être positifs.")

    if data.empty:
        return {
            "bias": "NEUTRAL",
            "reason": "Aucune donnée H4."
        }

    structure = detect_market_structure(
        data,
        left=left,
        right=right
    )

    confirmed = structure["structure"].dropna()

    if confirmed.empty:
        return {
            "bias": "NEUTRAL",
            "reason": "Aucune structure H4 confirmée."
        }

    bias = confirmed.iloc[-1]

    return {
        "bias": bias,
        "reason": "Dernière structure H4 confirmée."
    }
