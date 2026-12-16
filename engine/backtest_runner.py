
# AURA FLOW — Backtest Runner
# Version 4.0.0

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

        # 2. Mise à jour des positions avec la bougie actuelle
        for trade in manager.trades[:]:
            if trade.status == "OPEN":
                manager.update_trade(trade, candle)

        # 3. Une position encore ouverte interdit un nouveau signal
        if any(t.status == "OPEN" for t in manager.trades):
            continue

        # 4. Analyse à la clôture de la bougie
        history = data.iloc[:index + 1].copy()
        signal_data = signal_function(index, history)

        if signal_data is not None:
            pending_signal = signal_data

    return manager.get_summary()


def print_backtest_report(results):

    print("\n===== AURA FLOW BACKTEST =====")
    print("Total trades :", results["total_trades"])
    print("Trades gagnants :", results["wins"])
    print("Trades perdants :", results["losses"])
    print("Trades ouverts :", results["open_trades"])
    print("Résultat total :", results["total_r"], "R")
    print("==============================")
