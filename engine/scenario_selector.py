# AURA FLOW — Scenario A: H4 / M15 alignment rules

def select_scenario(
    h4_bias,
    m15_direction,
    price_in_h4_zone,
    m15_sweep=None,
    m1_mss=None,
    m1_bos=None
):
    valid = ("BULLISH", "BEARISH")

    if h4_bias not in valid or m15_direction not in valid:
        return {
            "scenario": "NO_SCENARIO",
            "direction": None,
            "status": "WAIT",
            "reason": "Biais H4 ou direction M15 invalide."
        }

    # H4 and M15 aligned: follow their common direction.
    if m15_direction == h4_bias:
        direction = m15_direction
        scenario = "M15_ALIGNED"

    # Opposed directions inside an H4 zone: no trade.
    elif price_in_h4_zone:
        return {
            "scenario": "M15_OPPOSED_H4_ZONE_BLOCKED",
            "direction": None,
            "status": "NO_TRADE_H4_ZONE",
            "reason": "H4 et M15 sont opposés dans une zone H4 : aucun trade."
        }

    # Opposed directions outside an H4 zone: follow M15.
    else:
        direction = m15_direction
        scenario = "M15_INDEPENDENT"

    if m1_mss != direction:
        return {
            "scenario": scenario,
            "direction": direction,
            "status": "WAIT_FOR_M1_MSS",
            "reason": "Attente d'un MSS confirmé sur M1."
        }

    if m1_bos != direction:
        return {
            "scenario": scenario,
            "direction": direction,
            "status": "WAIT_FOR_M1_BOS",
            "reason": "MSS validé. Attente d'un BOS distinct dans le même sens."
        }

    return {
        "scenario": scenario,
        "direction": direction,
        "status": "ENTRY_CONFIRMED",
        "reason": "MSS puis BOS confirmés sur M1."
    }
