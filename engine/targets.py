# AURA FLOW — Liquidity Targets
# Version 0.1.0


def identify_liquidity_target(direction, high_before_retracement, low_before_retracement):
    """
    Identifie la cible de liquidité après un BOS.

    Après un BOS haussier : le High formé avant le retracement.
    Après un BOS baissier : le Low formé avant le retracement.
    """

    if direction == "BULLISH":
        return {
            "direction": direction,
            "target_type": "HIGH",
            "target": high_before_retracement
        }

    if direction == "BEARISH":
        return {
            "direction": direction,
            "target_type": "LOW",
            "target": low_before_retracement
        }

    raise ValueError("Direction must be BULLISH or BEARISH")
