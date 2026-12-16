
# AURA FLOW — Trade Filter
# Version 1.0.0

from dataclasses import dataclass


MINIMUM_RR = 2.0


@dataclass
class TradeSetup:
    direction: str
    entry: float
    stop_loss: float
    structural_target: float


def validate_trade(setup):

    errors = []

    if setup.direction not in ("BUY", "SELL"):
        errors.append("Direction invalide.")

    risk = abs(setup.entry - setup.stop_loss)

    if risk <= 0:
        errors.append("Risque invalide : Stop Loss incorrect.")

    if setup.direction == "BUY":
        if setup.stop_loss >= setup.entry:
            errors.append("Pour un BUY, le SL doit être sous l'entrée.")

        if setup.structural_target <= setup.entry:
            errors.append("La cible BUY doit être au-dessus de l'entrée.")

    elif setup.direction == "SELL":
        if setup.stop_loss <= setup.entry:
            errors.append("Pour un SELL, le SL doit être au-dessus de l'entrée.")

        if setup.structural_target >= setup.entry:
            errors.append("La cible SELL doit être sous l'entrée.")

    if errors:
        return {
            "valid": False,
            "errors": errors
        }

    reward = abs(setup.structural_target - setup.entry)
    risk_reward = reward / risk

    if risk_reward < MINIMUM_RR:
        errors.append("Risk/Reward inférieur au minimum de 2R.")

    return {
        "valid": len(errors) == 0,
        "risk_reward": round(risk_reward, 2),
        "errors": errors
    }
