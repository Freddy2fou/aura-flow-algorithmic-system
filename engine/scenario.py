# AURA FLOW — Multi-Timeframe Scenario
# Version 0.1.0


def determine_scenario(
    h4_bias,
    m15_direction,
    price_in_h4_zone
):
    """
    Détermine le scénario H4 / M15.
    """

    if h4_bias not in ["BULLISH", "BEARISH"]:
        return "NO_SCENARIO"

    if m15_direction not in ["BULLISH", "BEARISH"]:
        return "NO_SCENARIO"

    # H4 et M15 dans la même direction
    if h4_bias == m15_direction:
        return "M15_ALIGNED"

    # M15 opposé au H4, hors zone H4 pertinente
    if not price_in_h4_zone:
        return "M15_INDEPENDENT"

    # M15 opposé au H4, dans une zone H4 pertinente
    return "H4_REVERSAL"


def validate_scenario(
    scenario,
    h4_bias,
    m15_direction,
    m15_sweep,
    m1_mss,
    m1_bos,
    m1_mss_closed,
    m1_bos_closed
):
    """
    Valide les conditions d'un scénario AURA FLOW.
    """

    if scenario in ["M15_ALIGNED", "M15_INDEPENDENT"]:

        direction = m15_direction

    elif scenario == "H4_REVERSAL":

        # H4 haussier : sweep d'un Low M15
        # H4 baissier : sweep d'un High M15

        if h4_bias == "BULLISH":
            if m15_sweep != "BULLISH_SWEEP":
                return False

        elif h4_bias == "BEARISH":
            if m15_sweep != "BEARISH_SWEEP":
                return False

        direction = h4_bias

    else:
        return False

    # Confirmation M1 obligatoire
    if not m1_mss_closed or not m1_bos_closed:
        return False

    if m1_mss != direction:
        return False

    if m1_bos != direction:
        return False

    return True
