
# AURA FLOW — Signal Engine V2

from engine.scenario_selector import select_scenario
from engine.trade_filter import TradeSetup, validate_trade


def generate_signal(
    h4_bias,
    m15_direction,
    price_in_h4_zone,
    m15_sweep,
    m1_mss,
    m1_bos,
    m1_sequence_valid,
    entry,
    stop_loss,
    structural_target
):

    # 1. Sécurité : la séquence MSS puis BOS doit être validée
    if not m1_sequence_valid:
        return {
            "signal": None,
            "status": "WAIT_FOR_M1_SEQUENCE",
            "reason": "Séquence MSS puis BOS non confirmée."
        }

    # 2. Sélection du scénario
    scenario = select_scenario(
        h4_bias=h4_bias,
        m15_direction=m15_direction,
        price_in_h4_zone=price_in_h4_zone,
        m15_sweep=m15_sweep,
        m1_mss=m1_mss,
        m1_bos=m1_bos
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

    # 4. Validation du risque et de la cible structurelle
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
