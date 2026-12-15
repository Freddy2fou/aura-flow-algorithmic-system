# AURA FLOW — Fibonacci Analysis
# Version 0.1.0


def calculate_fibonacci(low, high):
    """
    Calcule les niveaux Fibonacci d'une structure.
    Les points d'ancrage seront définis selon AURA FLOW.
    """

    if high <= low:
        raise ValueError("High must be greater than low")

    distance = high - low

    return {
        "0.0": low,
        "0.236": low + distance * 0.236,
        "0.382": low + distance * 0.382,
        "0.5": low + distance * 0.5,
        "0.618": low + distance * 0.618,
        "0.705": low + distance * 0.705,
        "0.786": low + distance * 0.786,
        "1.0": high
    }


def identify_premium_discount(price, low, high):
    """Identifie si le prix est en Premium ou Discount."""

    equilibrium = (low + high) / 2

    if price < equilibrium:
        zone = "DISCOUNT"
    elif price > equilibrium:
        zone = "PREMIUM"
    else:
        zone = "EQUILIBRIUM"

    return {
        "equilibrium": equilibrium,
        "zone": zone
    }
