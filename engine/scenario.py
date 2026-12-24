# AURA FLOW — Multi-Timeframe Scenario
# Compatibility helpers aligned with the official Scenario A rules.


def determine_scenario(h4_bias, m15_direction, price_in_h4_zone):
    """Return the Scenario A label, or NO_TRADE_H4_ZONE when blocked."""

    valid = ("BULLISH", "BEARISH")
    if h4_bias not in valid or m15_direction not in valid:
        return "NO_SCENARIO"

    if h4_bias == m15_direction:
        return "M15_ALIGNED"

    if price_in_h4_zone:
        return "NO_TRADE_H4_ZONE"

    return "M15_INDEPENDENT"


def validate_scenario(
    scenario,
    h4_bias,
    m15_direction,
    m15_sweep,
    m1_mss,
    m1_bos,
    m1_mss_closed,
    m1_bos_closed,
    price_in_h4_zone=False
):
    """Validate M1 confirmation and the H4-zone no-trade condition."""

    expected_scenario = determine_scenario(
        h4_bias,
        m15_direction,
        price_in_h4_zone=price_in_h4_zone
    )

    if expected_scenario == "NO_TRADE_H4_ZONE":
        return False

    if scenario not in ("M15_ALIGNED", "M15_INDEPENDENT"):
        return False

    if scenario != expected_scenario:
        return False

    direction = m15_direction

    return bool(
        m1_mss_closed
        and m1_bos_closed
        and m1_mss == direction
        and m1_bos == direction
    )
