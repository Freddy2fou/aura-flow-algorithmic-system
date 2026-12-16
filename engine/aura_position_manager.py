# AURA FLOW — Position Manager

from dataclasses import dataclass


@dataclass
class Position:
    direction: str
    entry: float
    stop_loss: float
    structural_target: float
    initial_volume: float

    remaining_volume: float = 1.0
    break_even_activated: bool = False
    partial_closed: bool = False
    reached_3r: bool = False
    reached_structural_target: bool = False
    closed: bool = False


def validate_structural_target(position):

    risk = abs(position.entry - position.stop_loss)

    if risk <= 0:
        return False

    if position.direction == "BUY":
        reward = position.structural_target - position.entry
    else:
        reward = position.entry - position.structural_target

    return reward >= 2 * risk


def update_position(position, current_price):

    if position.closed:
        return ["POSITION_ALREADY_CLOSED"]

    actions = []

    risk = abs(position.entry - position.stop_loss)

    if risk <= 0:
        raise ValueError("Stop-loss invalide.")

    if position.direction == "BUY":
        r_multiple = (current_price - position.entry) / risk
    elif position.direction == "SELL":
        r_multiple = (position.entry - current_price) / risk
    else:
        raise ValueError("Direction invalide.")

    # +1R : Break Even
    if r_multiple >= 1 and not position.break_even_activated:
        position.stop_loss = position.entry
        position.break_even_activated = True
        actions.append("MOVE_SL_TO_BE")

    # +2R : fermeture de 50 %
    if r_multiple >= 2 and not position.partial_closed:
        position.remaining_volume = position.initial_volume * 0.5
        position.partial_closed = True
        actions.append("CLOSE_50_PERCENT")

    # Vérification de la cible structurelle
    if position.direction == "BUY":
        if current_price >= position.structural_target:
            position.reached_structural_target = True
    else:
        if current_price <= position.structural_target:
            position.reached_structural_target = True

    # +3R atteint
    if r_multiple >= 3:
        position.reached_3r = True

    # Sortie finale : les deux conditions obligatoires
    if (
        position.reached_3r
        and position.reached_structural_target
    ):
        position.remaining_volume = 0
        position.closed = True
        actions.append("CLOSE_REMAINING_POSITION")

    return actions
