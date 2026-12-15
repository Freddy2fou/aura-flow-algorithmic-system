# AURA FLOW — Fair Value Gap Detection
# Version 0.1.0


def detect_fvg(data):
    """
    Détecte les FVG à partir de trois bougies.

    Bullish FVG :
    Le plus bas de la troisième bougie
    est supérieur au plus haut de la première.

    Bearish FVG :
    Le plus haut de la troisième bougie
    est inférieur au plus bas de la première.
    """

    if len(data) < 3:
        return None

    first = data.iloc[-3]
    third = data.iloc[-1]

    if third["low"] > first["high"]:
        return {
            "type": "BULLISH_FVG",
            "bottom": first["high"],
            "top": third["low"]
        }

    if third["high"] < first["low"]:
        return {
            "type": "BEARISH_FVG",
            "bottom": third["high"],
            "top": first["low"]
        }

    return None
