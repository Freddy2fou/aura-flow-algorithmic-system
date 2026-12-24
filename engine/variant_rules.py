"""Règles de contexte de la stratégie officielle AURA FLOW.

A est l'identifiant de la stratégie complète. A, B, C, D1, D2 et D3
sont des chemins/scénarios internes, pas six stratégies concurrentes.
"""
SCENARIOS = ("A", "B", "C", "D1", "D2", "D3")

# Compatibilité transitoire avec le CLI et les anciens tests/connecteurs.
VARIANTS = SCENARIOS


def filter_eligible_scenarios(eligible, scenario_set=None):
    """Filtre de recherche optionnel; sans filtre, conserve la stratégie complète."""
    if scenario_set is None or not str(scenario_set).strip():
        return tuple(eligible)
    requested = tuple(part.strip().upper() for part in str(scenario_set).split(",") if part.strip())
    unknown = sorted(set(requested).difference(SCENARIOS))
    if unknown:
        raise ValueError("Scénario(s) inconnu(s) dans AURA_FLOW_SCENARIO_SET : " + ", ".join(unknown))
    if not requested:
        raise ValueError("AURA_FLOW_SCENARIO_SET ne peut pas être vide.")
    selected = set(requested)
    return tuple(s for s in eligible if s in selected)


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
    # A is the opposed/outside path only. The complete strategy is the
    # union of all six scenarios and is orchestrated separately.
    valid = ("BULLISH", "BEARISH")
    aligned = (
        h4_bias in valid
        and m15_direction in valid
        and h4_bias == m15_direction
    )
    allowed = variant in scenarios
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
