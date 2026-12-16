
# AURA FLOW — Backtest Runner
# Version 3.0.0

from engine.trade_manager import TradeManager


def run_backtest(data, signal_function):

    manager = TradeManager()

    for index in range(len(data)):

        candle = data.iloc[index]

        # 1. Mise à jour des positions ouvertes
        for trade in manager.trades[:]:
            manager.update_trade(trade, candle)

        # 2. Une seule position à la fois
        if any(t.status == "OPEN" for t in manager.trades):
            continue

        # 3. Historique disponible
        history = data.iloc[:index + 1].copy()

        signal_data = signal_function(index, history)

        if signal_data is None:
            continue

        # 4. Compatibilité avec le Signal Engine
        direction = signal_data.get(
            "direction",
            signal_data.get("signal")
        )

        if direction not in ("BUY", "SELL"):
            continue

        required = [
            "entry",
            "stop_loss",
            "structural_target"
        ]

        if not all(key in signal_data for key in required):
            raise ValueError(
                "Signal incomplet : données obligatoires manquantes."
            )

        # 5. Ouverture du trade simulé
        manager.open_trade(
            direction=direction,
            entry=signal_data["entry"],
            stop_loss=signal_data["stop_loss"],
            structural_target=signal_data["structural_target"]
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
