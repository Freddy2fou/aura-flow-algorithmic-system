
# AURA FLOW — Scenario Selector V2


def select_scenario(
    h4_bias,
    m15_direction,
    price_in_h4_zone,
    m15_sweep=None,
    m1_mss=None,
    m1_bos=None
):

    valid = ["BULLISH", "BEARISH"]

    # 1. Vérification des directions
    if h4_bias not in valid or m15_direction not in valid:
        return {
            "scenario": "NO_SCENARIO",
            "direction": None,
            "status": "WAIT",
            "reason": "Biais H4 ou direction M15 invalide."
        }

    # 2. Sélection du scénario
    if m15_direction == h4_bias:
        direction = m15_direction
        scenario = "M15_ALIGNED"

    elif not price_in_h4_zone:
        direction = m15_direction
        scenario = "M15_INDEPENDENT"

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

    # 3. Attente du MSS sur M1
    if m1_mss != direction:
        return {
            "scenario": scenario,
            "direction": direction,
            "status": "WAIT_FOR_M1_MSS",
            "reason": "Attente d'un MSS confirmé sur M1."
        }

    # 4. Attente du BOS distinct sur M1
    if m1_bos != direction:
        return {
            "scenario": scenario,
            "direction": direction,
            "status": "WAIT_FOR_M1_BOS",
            "reason": "MSS validé. Attente d'un BOS distinct dans le même sens."
        }

    # 5. Entrée confirmée
    return {
        "scenario": scenario,
        "direction": direction,
        "status": "ENTRY_CONFIRMED",
        "reason": "MSS puis BOS confirmés sur M1."
    }
