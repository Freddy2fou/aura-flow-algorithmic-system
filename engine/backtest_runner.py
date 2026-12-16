# AURA FLOW — Backtest Runner
# Version 0.1.0

from engine.trade_manager import TradeManager


def run_backtest(data, signal_function):
    """
    Lance un backtest historique sur les bougies disponibles.

    signal_function reçoit :
    - index : position de la bougie
    - data : historique disponible jusqu'à cette bougie

    Elle doit retourner un signal ou None.
    """

    manager = TradeManager()

    for index in range(len(data)):

        candle = data.iloc[index]

        # Mise à jour des trades ouverts
        for trade in manager.trades[:]:
            manager.update_trade(trade, candle)

        # Aucun nouveau trade si une position est ouverte
        if any(t.status == "OPEN" for t in manager.trades):
            continue

        # Analyse du marché
        history = data.iloc[:index + 1]

        signal = signal_function(index, history)

        if signal is None:
            continue

        required = [
            "direction",
            "entry",
            "stop_loss",
            "take_profit"
        ]

        if not all(key in signal for key in required):
            raise ValueError("Incomplete trading signal")

        # Ouverture de la simulation
        manager.open_trade(
            direction=signal["direction"],
            entry=signal["entry"],
            stop_loss=signal["stop_loss"],
            take_profit=signal["take_profit"]
        )

    return manager.get_summary()


def print_backtest_report(results):
    """Affiche le résumé du backtest."""

    print("\n===== AURA FLOW BACKTEST =====")
    print("Total trades :", results["total_trades"])
    print("Trades gagnants :", results["wins"])
    print("Trades perdants :", results["losses"])
    print("Trades ouverts :", results["open_trades"])
    print("==============================")
