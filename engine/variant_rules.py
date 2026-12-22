"""Règles de sélection des six variantes AURA FLOW.

Ce module ne confirme pas une entrée : il filtre uniquement le contexte H4/M15.
La confirmation M15/POI/M1 reste obligatoire dans le routeur de setups.
"""

VARIANTS = ("A", "B", "C", "D1", "D2", "D3")


def validate_variant(variant):
    value = str(variant).upper()
    if value not in VARIANTS:
        raise ValueError(
            "Variante AURA FLOW invalide. Valeurs acceptées : "
            + ", ".join(VARIANTS)
        )
    return value


def evaluate_variant_context(variant, h4_bias, m15_direction, price_in_h4_zone):
    """Applique les contraintes de contexte propres à chaque variante."""
    variant = validate_variant(variant)
    valid = ("BULLISH", "BEARISH")
    if h4_bias not in valid or m15_direction not in valid:
        return {"allowed": False, "reason": "INVALID_DIRECTION"}

    aligned = h4_bias == m15_direction

    if variant == "A":
        allowed = aligned or not price_in_h4_zone
        reason = "SCENARIO_A_ALLOWED" if allowed else "OPPOSED_INSIDE_H4_ZONE"
    elif variant == "B":
        allowed = aligned
        reason = "ALIGNED_REQUIRED" if not allowed else "ALIGNED_CONTEXT"
    elif variant == "C":
        allowed = aligned and not price_in_h4_zone
        reason = (
            "ALIGNED_OUTSIDE_CONTEXT" if allowed
            else "REQUIRES_ALIGNED_OUTSIDE_H4_ZONE"
        )
    else:
        allowed = aligned and price_in_h4_zone
        reason = (
            "ALIGNED_INSIDE_CONTEXT" if allowed
            else "REQUIRES_ALIGNED_INSIDE_H4_ZONE"
        )

    return {
        "allowed": allowed,
        "variant": variant,
        "aligned": aligned,
        "price_in_h4_zone": bool(price_in_h4_zone),
        "direction": m15_direction if (aligned or variant == "A") else None,
        "reason": reason,
    }
