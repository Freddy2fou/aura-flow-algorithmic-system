# AURA FLOW — Signal Engine

from engine.scenario_selector import select_scenario
from engine.trade_filter import TradeSetup, validate_trade


def generate_signal(
    h4_bias,
    m15_direction,
    price_in_h4_zone,
    m15_sweep,
    m1_confirmation,
    entry,
    stop_loss,
    structural_target
):

    # 1. Traduction de la confirmation M1
    confirmation_map = {
        "BUY": "BULLISH",
        "SELL": "BEARISH"
    }

    confirmation = confirmation_map.get(
        m1_confirmation
    )

    # 2. Sélection du scénario
    scenario = select_scenario(
        h4_bias=h4_bias,
        m15_direction=m15_direction,
        price_in_h4_zone=price_in_h4_zone,
        m15_sweep=m15_sweep,
        m1_confirmation=confirmation
    )

    if scenario["status"] != "ENTRY_CONFIRMED":
        return {
            "signal": None,
            "status": scenario["status"],
            "reason": scenario["reason"]
        }

    # 3. Détermination du sens du trade
    direction = (
        "BUY"
        if scenario["direction"] == "BULLISH"
        else "SELL"
    )

    # 4. Validation du trade
    setup = TradeSetup(
        direction=direction,
        entry=entry,
        stop_loss=stop_loss,
        structural_target=structural_target
    )

    validation = validate_trade(setup)

    if not validation["valid"]:
        return {
            "signal": None,
            "status": "TRADE_REJECTED",
            "reason": validation["errors"]
        }

    # 5. Signal validé
    return {
        "signal": direction,
        "status": "ENTRY_CONFIRMED",
        "scenario": scenario["scenario"],
        "entry": entry,
        "stop_loss": stop_loss,
        "structural_target": structural_target,
        "risk_reward": validation["risk_reward"]
    }
