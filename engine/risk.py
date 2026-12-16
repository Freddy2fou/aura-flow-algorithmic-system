# AURA FLOW — Risk Management
# Version 0.1.0


def calculate_position_size(
    account_balance,
    risk_percent,
    entry_price,
    stop_loss,
    value_per_point=1.0
):
    """
    Calcule la taille théorique d'une position
    selon le risque et la distance du Stop Loss.
    """

    if account_balance <= 0:
        raise ValueError("Account balance must be positive")

    if not 0 < risk_percent <= 100:
        raise ValueError("Risk percent must be between 0 and 100")

    if value_per_point <= 0:
        raise ValueError("Value per point must be positive")

    stop_distance = abs(entry_price - stop_loss)

    if stop_distance == 0:
        raise ValueError("Stop Loss cannot equal entry price")

    risk_amount = account_balance * (risk_percent / 100)

    position_size = risk_amount / (
        stop_distance * value_per_point
    )

    return {
        "risk_amount": round(risk_amount, 2),
        "stop_distance": stop_distance,
        "position_size": round(position_size, 4)
    }


def validate_trade_risk(direction, entry, stop_loss):
    """Vérifie la cohérence du Stop Loss."""

    if direction == "BUY" and stop_loss >= entry:
        return False

    if direction == "SELL" and stop_loss <= entry:
        return False

    if direction not in ["BUY", "SELL"]:
        return False

    return True
