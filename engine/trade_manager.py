# AURA FLOW — Trade Manager
# Version 0.1.0

from dataclasses import dataclass


@dataclass
class SimulatedTrade:
    direction: str
    entry: float
    stop_loss: float
    take_profit: float
    status: str = "OPEN"
    exit_price: float = 0.0
    result: str = "PENDING"


class TradeManager:

    def __init__(self):
        self.trades = []

    def open_trade(self, direction, entry, stop_loss, take_profit):

        if direction not in ["BUY", "SELL"]:
            raise ValueError("Invalid direction")

        if direction == "BUY":
            if not stop_loss < entry < take_profit:
                raise ValueError("Invalid BUY levels")

        if direction == "SELL":
            if not take_profit < entry < stop_loss:
                raise ValueError("Invalid SELL levels")

        trade = SimulatedTrade(
            direction=direction,
            entry=entry,
            stop_loss=stop_loss,
            take_profit=take_profit
        )

        self.trades.append(trade)

        return trade

    def update_trade(self, trade, candle):

        if trade.status != "OPEN":
            return trade

        high = candle["high"]
        low = candle["low"]

        if trade.direction == "BUY":

            if low <= trade.stop_loss:
                trade.status = "CLOSED"
                trade.exit_price = trade.stop_loss
                trade.result = "SL"

            elif high >= trade.take_profit:
                trade.status = "CLOSED"
                trade.exit_price = trade.take_profit
                trade.result = "TP"

        elif trade.direction == "SELL":

            if high >= trade.stop_loss:
                trade.status = "CLOSED"
                trade.exit_price = trade.stop_loss
                trade.result = "SL"

            elif low <= trade.take_profit:
                trade.status = "CLOSED"
                trade.exit_price = trade.take_profit
                trade.result = "TP"

        return trade

    def get_summary(self):

        total = len(self.trades)

        wins = sum(t.result == "TP" for t in self.trades)
        losses = sum(t.result == "SL" for t in self.trades)
        open_trades = sum(t.status == "OPEN" for t in self.trades)

        return {
            "total_trades": total,
            "wins": wins,
            "losses": losses,
            "open_trades": open_trades
        }
