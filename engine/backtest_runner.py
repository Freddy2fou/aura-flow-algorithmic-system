
# AURA FLOW — Backtest Runner V8

from math import isfinite

import pandas as pd

from engine.trade_manager import TradeManager
from engine.multi_timeframe import (
    prepare_timeframes_at,
    prepare_all_timeframes
)
from engine.backtest_config import INITIAL_BALANCE, RISK_PERCENT


def validate_market_data(data):
    required = ["open", "high", "low", "close"]
    missing = [column for column in required if column not in data.columns]

    if missing:
        raise ValueError(f"Colonnes OHLC manquantes : {missing}")

    if data.empty:
        raise ValueError("Le fichier historique est vide.")

    for index, candle in data.iterrows():
        try:
            open_price = float(candle["open"])
            high_price = float(candle["high"])
            low_price = float(candle["low"])
            close_price = float(candle["close"])
        except (TypeError, ValueError):
            raise ValueError(f"Valeur OHLC non numérique à la ligne {index}.")

        prices = [open_price, high_price, low_price, close_price]

        if not all(isfinite(price) for price in prices):
            raise ValueError(f"Valeur OHLC invalide à la ligne {index}.")

        if high_price < max(open_price, close_price):
            raise ValueError(f"High incohérent à la ligne {index}.")

        if low_price > min(open_price, close_price):
            raise ValueError(f"Low incohérent à la ligne {index}.")

        if high_price < low_price:
            raise ValueError(f"Bougie OHLC incohérente à la ligne {index}.")

    return True


def run_backtest(data, signal_function):
    validate_market_data(data)

    manager = TradeManager(
        initial_balance=INITIAL_BALANCE,
        risk_percent=RISK_PERCENT
    )
    pending_signal = None

    gap_exits = 0

    for index in range(len(data)):
        candle = data.iloc[index]

        # Aucune position ne traverse une interruption de cotation.
        # Liquidation au premier prix observe, sans fabriquer de bougie.
        is_gap = False
        if "time" in data.columns and index > 0:
            previous_time = pd.to_datetime(data.iloc[index - 1]["time"])
            current_time = pd.to_datetime(candle["time"])
            is_gap = current_time - previous_time > pd.Timedelta(minutes=1)

        if is_gap:
            pending_signal = None
            for trade in manager.trades[:]:
                if trade.status == "OPEN":
                    manager.close_trade(
                        trade,
                        float(candle["open"]),
                        "GAP_EXIT",
                        exit_reason="GAP_EXIT"
                    )
                    gap_exits += 1
            # Pas d'entree ni de nouveau signal sur la bougie de reprise.
            continue

        if (
            pending_signal is not None
            and not any(t.status == "OPEN" for t in manager.trades)
        ):
            direction = pending_signal.get(
                "direction", pending_signal.get("signal")
            )

            required = ["stop_loss", "structural_target"]

            if direction in ("BUY", "SELL") and all(
                key in pending_signal for key in required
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

        for trade in manager.trades[:]:
            if trade.status == "OPEN":
                manager.update_trade(trade, candle)

        if any(t.status == "OPEN" for t in manager.trades):
            continue

        history = data.iloc[:index + 1]
        signal_data = signal_function(index, history)

        if signal_data is not None:
            pending_signal = signal_data

    summary = manager.get_summary()
    summary["gap_exits"] = gap_exits
    return summary


def run_backtest_with_timeframes(data, signal_function=None):
    """
    Backtest multi-timeframe H4/M15/M1.

    Si aucune fonction n'est fournie,
    le moteur AURA FLOW est utilisé automatiquement.
    """

    if "time" not in data.columns:
        raise ValueError(
            "La colonne time est obligatoire pour le backtest multi-timeframe."
        )

    uses_default_strategy = signal_function is None
    cache_reset = None
    if signal_function is None:
        from engine.aura_flow_strategy import (
            generate_aura_flow_signal,
            reset_strategy_cache
        )

        reset_strategy_cache()
        cache_reset = reset_strategy_cache
        signal_function = generate_aura_flow_signal

    prepared_timeframes = prepare_all_timeframes(data)
    last_decision_time = [None]

    def timeframe_signal(index, history):
        current_time = history.iloc[-1]["time"]
        if last_decision_time[0] is not None:
            elapsed = (
                pd.to_datetime(current_time)
                - pd.to_datetime(last_decision_time[0])
            )
            if elapsed > pd.Timedelta(minutes=1) and cache_reset is not None:
                cache_reset()
        last_decision_time[0] = current_time

        if uses_default_strategy:
            m1_end = prepared_timeframes["M1"]["time"].searchsorted(
                pd.to_datetime(current_time),
                side="right"
            )
            if m1_end == 0:
                return None
            latest_bos = prepared_timeframes["M1_STRUCTURED"].iloc[
                m1_end - 1
            ]["bos"]
            if latest_bos not in ("BULLISH", "BEARISH"):
                return None

        timeframes = prepare_timeframes_at(
            history,
            current_time,
            prepared_timeframes=prepared_timeframes
        )

        return signal_function(
            index,
            history,
            timeframes
        )

    return run_backtest(data, timeframe_signal)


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
    print("Sorties de sécurité après interruption :", results.get("gap_exits", 0))

    print("--------------------------------")
    print("Taux de réussite :", results["win_rate"], "%")
    print("Résultat total :", results["total_r"], "R")
    print("Moyenne par trade :", results["average_r"], "R")
    print("--------------------------------")
    print("Solde initial :", results["initial_balance"], "$")
    print("Solde final :", results["final_balance"], "$")
    print("Résultat brut théorique :", results["net_profit"], "$")
    print("Rendement brut théorique :", results["return_percent"], "%")
    print("--------------------------------")
    print("ATTENTION : frais de trading non intégrés.")
    print("Spread, slippage et commissions sont actuellement à zéro.")
    print("Les montants ne représentent pas un résultat net broker.")

    print("================================\n")
