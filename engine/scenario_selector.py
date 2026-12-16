# AURA FLOW — Scenario Selector


def select_scenario(
    h4_bias,
    m15_direction,
    price_in_h4_zone,
    m15_sweep=None,
    m1_confirmation=None
):
    valid = ["BULLISH", "BEARISH"]

    if h4_bias not in valid or m15_direction not in valid:
        return {
            "scenario": "NO_SCENARIO",
            "direction": None,
            "status": "WAIT",
            "reason": "Biais H4 ou direction M15 invalide."
        }

    # 1. M15 aligné avec H4
    if m15_direction == h4_bias:
        direction = m15_direction
        scenario = "M15_ALIGNED"

    # 2. M15 opposé, hors zone H4
    elif not price_in_h4_zone:
        direction = m15_direction
        scenario = "M15_INDEPENDENT"

    # 3. M15 opposé, dans une zone H4
    else:
        direction = h4_bias
        scenario = "H4_ZONE_REVERSAL"

        expected_sweep = (
            "SELL_SIDE"
            if h4_bias == "BULLISH"
            else "BUY_SIDE"
        )

        if m15_sweep != expected_sweep:
            return {
                "scenario": scenario,
                "direction": direction,
                "status": "WAIT_FOR_M15_SWEEP",
                "reason": "Prise de liquidité M15 attendue."
            }

    # Confirmation M1 obligatoire
    if m1_confirmation != direction:
        return {
            "scenario": scenario,
            "direction": direction,
            "status": "WAIT_FOR_M1_CONFIRMATION",
            "reason": "Attente du MSS puis BOS confirmé sur M1."
        }

    return {
        "scenario": scenario,
        "direction": direction,
        "status": "ENTRY_CONFIRMED",
        "reason": "Scénario validé par la confirmation M1."
    }
