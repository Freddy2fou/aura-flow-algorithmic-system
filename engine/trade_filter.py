# AURA FLOW — Trade Filter
# Version 1.1.0

from dataclasses import dataclass
from math import isfinite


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

    try:
        entry = float(setup.entry)
        stop_loss = float(setup.stop_loss)
        structural_target = float(setup.structural_target)
    except (TypeError, ValueError, OverflowError):
        return {
            "valid": False,
            "errors": errors + [
                "Les prix doivent être des nombres finis."
            ]
        }

    if not all(isfinite(value) for value in (
        entry, stop_loss, structural_target
    )):
        return {
            "valid": False,
            "errors": errors + [
                "Les prix doivent être des nombres finis."
            ]
        }

    risk = abs(entry - stop_loss)

    reward = abs(structural_target - entry)

    if not isfinite(risk) or risk <= 0:
        errors.append("Risque invalide : Stop Loss incorrect.")
    if not isfinite(reward):
        errors.append("Cible structurelle invalide : distance non finie.")

    if setup.direction == "BUY":
        if stop_loss >= entry:
            errors.append("Pour un BUY, le SL doit être sous l'entrée.")

        if structural_target <= entry:
            errors.append("La cible BUY doit être au-dessus de l'entrée.")

    elif setup.direction == "SELL":
        if stop_loss <= entry:
            errors.append("Pour un SELL, le SL doit être au-dessus de l'entrée.")

        if structural_target >= entry:
            errors.append("La cible SELL doit être sous l'entrée.")

    if errors:
        return {
            "valid": False,
            "errors": errors
        }

    risk_reward = reward / risk

    if risk_reward < MINIMUM_RR:
        errors.append("Risk/Reward inférieur au minimum de 2R.")

    return {
        "valid": len(errors) == 0,
        "risk_reward": round(risk_reward, 2),
        "errors": errors
    }
