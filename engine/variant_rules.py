"""Règles de contexte de la stratégie officielle AURA FLOW.

A est l'identifiant de la stratégie complète. A, B, C, D1, D2 et D3
sont des chemins/scénarios internes, pas six stratégies concurrentes.
"""
SCENARIOS = ("A", "B", "C", "D1", "D2", "D3")

# Compatibilité transitoire avec le CLI et les anciens tests/connecteurs.
VARIANTS = SCENARIOS


def validate_variant(variant):
    """Valide un ancien identifiant de scénario; A désigne désormais la stratégie."""
    value = str(variant).upper()
    if value not in SCENARIOS:
        raise ValueError(
            "Scénario AURA FLOW invalide. Valeurs acceptées : "
            + ", ".join(SCENARIOS)
        )
    return value


def eligible_scenarios(h4_bias, m15_direction, price_in_h4_zone):
    """Retourne tous les scénarios contextuellement éligibles, sans les exécuter.

    B et C sont volontairement tous deux éligibles hors zone lorsque H4/M15
    sont alignés. Le moteur devra ensuite dédupliquer toute entrée commune.
    """
    valid = ("BULLISH", "BEARISH")
    if h4_bias not in valid or m15_direction not in valid:
        return ()

    aligned = h4_bias == m15_direction
    inside = bool(price_in_h4_zone)

    if aligned and not inside:
        return ("B", "C")
    if aligned and inside:
        return ("B", "D1", "D2", "D3")
    if not aligned and not inside:
        return ("A",)
    return ()


def evaluate_variant_context(variant, h4_bias, m15_direction, price_in_h4_zone):
    """Compatibilité: indique si un scénario donné est éligible au contexte."""
    variant = validate_variant(variant)
    scenarios = eligible_scenarios(
        h4_bias, m15_direction, price_in_h4_zone
    )
    # Transitional compatibility: the old A-only runner also accepts aligned context.
    valid = ("BULLISH", "BEARISH")
    aligned = h4_bias in valid and m15_direction in valid and h4_bias == m15_direction
    allowed = (
        (aligned or not bool(price_in_h4_zone))
        if variant == "A"
        else variant in scenarios
    )
    return {
        "allowed": allowed,
        "variant": variant,
        "scenario": variant,
        "eligible_scenarios": list(scenarios),
        "aligned": aligned,
        "price_in_h4_zone": bool(price_in_h4_zone),
        "direction": (
            m15_direction if allowed else None
        ),
        "reason": (
            "SCENARIO_ELIGIBLE" if allowed
            else "SCENARIO_NOT_ELIGIBLE_IN_CONTEXT"
        ),
    }
