
# AURA FLOW — Position Manager

from dataclasses import dataclass, field


@dataclass
class Position:
    direction: str
    entry: float
    stop_loss: float
    structural_target: float
    initial_volume: float

    remaining_volume: float = None
    break_even_activated: bool = False
    partial_closed: bool = False
    reached_3r: bool = False
    reached_structural_target: bool = False
    closed: bool = False

    # Risque initial conservé pendant toute la position
    initial_risk: float = field(init=False)

    def __post_init__(self):
        if self.direction not in ("BUY", "SELL"):
            raise ValueError("Direction invalide.")

        self.initial_risk = abs(self.entry - self.stop_loss)

        if self.initial_risk <= 0:
            raise ValueError("Stop-loss invalide.")

        if self.initial_volume <= 0:
            raise ValueError("Volume initial invalide.")

        if self.remaining_volume is None:
            self.remaining_volume = self.initial_volume


def validate_structural_target(position):

    risk = position.initial_risk

    if position.direction == "BUY":
        reward = position.structural_target - position.entry
    else:
        reward = position.entry - position.structural_target

    return reward >= 2 * risk


def update_position(position, current_price):

    if position.closed:
        return ["POSITION_ALREADY_CLOSED"]

    actions = []

    # Le risque reste toujours celui du départ
    risk = position.initial_risk

    if position.direction == "BUY":
        r_multiple = (current_price - position.entry) / risk

        # Stop Loss touché
        if current_price <= position.stop_loss:
            position.remaining_volume = 0
            position.closed = True
            return ["CLOSE_POSITION_STOP_LOSS"]

        # Cible structurelle atteinte
        if current_price >= position.structural_target:
            position.reached_structural_target = True

    else:
        r_multiple = (position.entry - current_price) / risk

        # Stop Loss touché
        if current_price >= position.stop_loss:
            position.remaining_volume = 0
            position.closed = True
            return ["CLOSE_POSITION_STOP_LOSS"]

        # Cible structurelle atteinte
        if current_price <= position.structural_target:
            position.reached_structural_target = True

    # +1R : Break Even
    if r_multiple >= 1 and not position.break_even_activated:
        position.stop_loss = position.entry
        position.break_even_activated = True
        actions.append("MOVE_SL_TO_BE")

    # +2R : fermeture de 50 % du volume initial
    if r_multiple >= 2 and not position.partial_closed:
        position.remaining_volume = position.initial_volume * 0.5
        position.partial_closed = True
        actions.append("CLOSE_50_PERCENT")

    # +3R atteint
    if r_multiple >= 3:
        position.reached_3r = True

    # Sortie finale : fermer le reliquat dès que 3R OU la cible
    # structurelle est atteint(e), selon la première éventualité.
    if (
        position.reached_3r
        or position.reached_structural_target
    ):
        position.remaining_volume = 0
        position.closed = True
        actions.append("CLOSE_REMAINING_POSITION")

    return actions
