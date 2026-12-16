
# AURA FLOW — Trade Manager V3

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
    realized_r: float = 0.0

    break_even_activated: bool = False
    partial_closed: bool = False
    reached_3r: bool = False
    reached_structural_target: bool = False


class TradeManager:

    def __init__(self):
        self.trades = []

    def open_trade(
        self, direction, entry, stop_loss, structural_target
    ):
        if direction not in ("BUY", "SELL"):
            raise ValueError("Invalid direction")

        risk = abs(entry - stop_loss)

        if risk <= 0:
            raise ValueError("Invalid stop loss")

        if direction == "BUY":
            if not stop_loss < entry < structural_target:
                raise ValueError("Invalid BUY levels")
        else:
            if not structural_target < entry < stop_loss:
                raise ValueError("Invalid SELL levels")

        if abs(structural_target - entry) < 2 * risk:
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

        buy = trade.direction == "BUY"

        # Priorité conservatrice : SL avant les objectifs
        stop_hit = (
            low <= trade.stop_loss
            if buy else high >= trade.stop_loss
        )

        if stop_hit:
            exit_r = (
                (trade.stop_loss - trade.entry)
                / trade.initial_risk
                if buy else
                (trade.entry - trade.stop_loss)
                / trade.initial_risk
            )

            trade.realized_r += (
                trade.remaining_volume * exit_r
            )
            trade.remaining_volume = 0
            trade.exit_price = trade.stop_loss
            trade.status = "CLOSED"
            trade.result = (
                "TP" if trade.realized_r > 0
                else "SL" if trade.realized_r < 0
                else "BE"
            )
            return trade

        # Niveaux calculés sur le risque initial
        one_r = trade.entry + (
            trade.initial_risk if buy else -trade.initial_risk
        )
        two_r = trade.entry + (
            2 * trade.initial_risk if buy else -2 * trade.initial_risk
        )
        three_r = trade.entry + (
            3 * trade.initial_risk if buy else -3 * trade.initial_risk
        )

        # +1R : Break Even
        reached_one = (
            high >= one_r if buy else low <= one_r
        )

        if reached_one and not trade.break_even_activated:
            trade.stop_loss = trade.entry
            trade.break_even_activated = True

        # +2R : fermeture de 50 % du volume initial
        reached_two = (
            high >= two_r if buy else low <= two_r
        )

        if reached_two and not trade.partial_closed:
            trade.realized_r += 1.0
            trade.remaining_volume = 0.5
            trade.partial_closed = True

        # +3R : mémorisation
        if (
            high >= three_r if buy else low <= three_r
        ):
            trade.reached_3r = True

        # Cible structurelle : mémorisation
        target_hit = (
            high >= trade.structural_target
            if buy else low <= trade.structural_target
        )

        if target_hit:
            trade.reached_structural_target = True

        # Fermeture du solde quand les deux objectifs sont atteints
        if (
            trade.reached_3r
            and trade.reached_structural_target
        ):
            final_price = (
                max(three_r, trade.structural_target)
                if buy else
                min(three_r, trade.structural_target)
            )

            final_r = (
                (final_price - trade.entry) / trade.initial_risk
                if buy else
                (trade.entry - final_price) / trade.initial_risk
            )

            trade.realized_r += (
                trade.remaining_volume * final_r
            )

            trade.remaining_volume = 0
            trade.exit_price = final_price
            trade.status = "CLOSED"
            trade.result = "TP"

        return trade

    def get_summary(self):

        closed = [
            t for t in self.trades
            if t.status == "CLOSED"
        ]

        return {
            "total_trades": len(self.trades),
            "wins": sum(t.realized_r > 0 for t in closed),
            "losses": sum(t.realized_r < 0 for t in closed),
            "open_trades": sum(
                t.status == "OPEN" for t in self.trades
            ),
            "total_r": sum(t.realized_r for t in self.trades)
        }
