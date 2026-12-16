
# AURA FLOW — Backtest Runner V2

from engine.trade_manager import TradeManager


def run_backtest(data, signal_function):
    """
    Lance un backtest historique.

    signal_function reçoit :
    - index : position de la bougie
    - history : historique disponible jusqu'à cette bougie

    Elle retourne un signal ou None.
    """

    manager = TradeManager()

    for index in range(len(data)):

        candle = data.iloc[index]

        # 1. Mise à jour des positions ouvertes
        for trade in manager.trades[:]:
            manager.update_trade(trade, candle)

        # 2. Une seule position à la fois
        if any(t.status == "OPEN" for t in manager.trades):
            continue

        # 3. Historique disponible à cet instant
        history = data.iloc[:index + 1].copy()

        signal = signal_function(index, history)

        if signal is None:
            continue

        required = [
            "direction",
            "entry",
            "stop_loss",
            "structural_target"
        ]

        if not all(key in signal for key in required):
            raise ValueError(
                "Signal incomplet : données obligatoires manquantes."
            )

        # 4. Ouverture de la position simulée
        manager.open_trade(
            direction=signal["direction"],
            entry=signal["entry"],
            stop_loss=signal["stop_loss"],
            structural_target=signal["structural_target"]
        )

    return manager.get_summary()


def print_backtest_report(results):

    print("\n===== AURA FLOW BACKTEST =====")
    print("Total trades :", results["total_trades"])
    print("Trades gagnants :", results["wins"])
    print("Trades perdants :", results["losses"])
    print("Trades ouverts :", results["open_trades"])
    print("Résultat total :", results["total_r"], "R")
    print("==============================")
