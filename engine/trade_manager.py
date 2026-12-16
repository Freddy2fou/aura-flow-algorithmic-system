
# AURA FLOW — Trade Manager V2

from dataclasses import dataclass


@dataclass
class SimulatedTrade:

    direction: str
    entry: float
    stop_loss: float
    structural_target: float

    status: str = "OPEN"
    exit_price: float = 0.0
    result: str = "PENDING"

    initial_risk: float = 0.0
    remaining_volume: float = 1.0

    break_even_activated: bool = False
    partial_closed: bool = False

    reached_3r: bool = False
    reached_structural_target: bool = False

    realized_r: float = 0.0


class TradeManager:

    def __init__(self):
        self.trades = []

    def open_trade(
        self,
        direction,
        entry,
        stop_loss,
        structural_target
    ):

        if direction not in ["BUY", "SELL"]:
            raise ValueError("Invalid direction")

        risk = abs(entry - stop_loss)

        if risk <= 0:
            raise ValueError("Invalid stop loss")

        if direction == "BUY":
            if not stop_loss < entry < structural_target:
                raise ValueError("Invalid BUY levels")

        if direction == "SELL":
            if not structural_target < entry < stop_loss:
                raise ValueError("Invalid SELL levels")

        reward = abs(structural_target - entry)

        if reward < 2 * risk:
            raise ValueError("Structural target below 2R")

        trade = SimulatedTrade(
            direction=direction,
            entry=entry,
            stop_loss=stop_loss,
            structural_target=structural_target,
            initial_risk=risk
        )

        self.trades.append(trade)

        return trade

    def update_trade(self, trade, candle):

        if trade.status != "OPEN":
            return trade

        high = candle["high"]
        low = candle["low"]

        if trade.direction == "BUY":

            stop_hit = low <= trade.stop_loss
            one_r = trade.entry + trade.initial_risk
            two_r = trade.entry + 2 * trade.initial_risk
            three_r = trade.entry + 3 * trade.initial_risk

            target_hit = high >= trade.structural_target

        else:

            stop_hit = high >= trade.stop_loss
            one_r = trade.entry - trade.initial_risk
            two_r = trade.entry - 2 * trade.initial_risk
            three_r = trade.entry - 3 * trade.initial_risk

            target_hit = low <= trade.structural_target

        # Priorité conservatrice : le SL est vérifié d'abord
        if stop_hit:

            trade.realized_r -= (
                trade.remaining_volume
                * (
                    abs(trade.entry - trade.stop_loss)
                    / trade.initial_risk
                )
            )

            trade.remaining_volume = 0
            trade.status = "CLOSED"
            trade.exit_price = trade.stop_loss
            trade.result = "SL"

            return trade

        # +1R : Break Even
        if not trade.break_even_activated:

            reached_one_r = (
                high >= one_r
                if trade.direction == "BUY"
                else low <= one_r
            )

            if reached_one_r:
                trade.stop_loss = trade.entry
                trade.break_even_activated = True

        # +2R : fermeture de 50 %
        if not trade.partial_closed:

            reached_two_r = (
                high >= two_r
                if trade.direction == "BUY"
                else low <= two_r
            )

            if reached_two_r:
                trade.realized_r += 0.5 * 2
                trade.remaining_volume = 0.5
                trade.partial_closed = True

        # +3R atteint
        if (
            high >= three_r
            if trade.direction == "BUY"
            else low <= three_r
        ):
            trade.reached_3r = True

        # Cible structurelle atteinte
        if target_hit:
            trade.reached_structural_target = True

        # Fermeture finale uniquement si les deux objectifs sont atteints
        if (
            trade.reached_3r
            and trade.reached_structural_target
        ):

            trade.realized_r += (
                trade.remaining_volume * 3
            )

            trade.remaining_volume = 0
            trade.status = "CLOSED"
            trade.exit_price = (
                three_r
                if (
                    trade.direction == "BUY"
                    else trade.direction == "SELL"
                )
                else trade.entry
            )
            trade.result = "TP"

        return trade

    def get_summary(self):

        total = len(self.trades)

        wins = sum(t.realized_r > 0 for t in self.trades)
        losses = sum(t.realized_r < 0 for t in self.trades)

        open_trades = sum(
            t.status == "OPEN"
            for t in self.trades
        )

        return {
            "total_trades": total,
            "wins": wins,
            "losses": losses,
            "open_trades": open_trades,
            "total_r": sum(t.realized_r for t in self.trades)
        }
