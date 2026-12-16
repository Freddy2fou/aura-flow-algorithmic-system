
# AURA FLOW — Backtest Runner
# Version 5.0.0

from engine.trade_manager import TradeManager


def run_backtest(data, signal_function):

    if "open" not in data.columns:
        raise ValueError(
            "Les données doivent contenir une colonne open."
        )

    manager = TradeManager()
    pending_signal = None

    for index in range(len(data)):

        candle = data.iloc[index]

        # 1. Exécution du signal précédent à l'ouverture
        if (
            pending_signal is not None
            and not any(
                t.status == "OPEN" for t in manager.trades
            )
        ):
            direction = pending_signal.get(
                "direction",
                pending_signal.get("signal")
            )

            required = [
                "stop_loss",
                "structural_target"
            ]

            if (
                direction in ("BUY", "SELL")
                and all(k in pending_signal for k in required)
            ):
                try:
                    manager.open_trade(
                        direction=direction,
                        entry=float(candle["open"]),
                        stop_loss=float(pending_signal["stop_loss"]),
                        structural_target=float(
                            pending_signal["structural_target"]
                        )
                    )
                except (ValueError, TypeError):
                    pass

        pending_signal = None

        # 2. Mise à jour des positions
        for trade in manager.trades[:]:
            if trade.status == "OPEN":
                manager.update_trade(trade, candle)

        # 3. Pas de nouveau signal si une position est ouverte
        if any(t.status == "OPEN" for t in manager.trades):
            continue

        # 4. Analyse à la clôture de la bougie
        history = data.iloc[:index + 1].copy()
        signal_data = signal_function(index, history)

        if signal_data is not None:
            pending_signal = signal_data

    return manager.get_summary()


def print_backtest_report(results):

    print("\n================================")
    print("       AURA FLOW BACKTEST")
    print("================================")

    print("Total des trades :", results["total_trades"])
    print("Trades clôturés :", results["closed_trades"])
    print("Trades gagnants :", results["wins"])
    print("Trades perdants :", results["losses"])
    print("Breakeven :", results["breakeven"])
    print("Trades ouverts :", results["open_trades"])

    print("--------------------------------")
    print("Taux de réussite :", results["win_rate"], "%")
    print("Résultat total :", results["total_r"], "R")
    print("Moyenne par trade :", results["average_r"], "R")

    print("================================\n")
