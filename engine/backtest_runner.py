
# AURA FLOW — Backtest Runner V8

import numpy as np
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

    numeric = data[required].apply(pd.to_numeric, errors="coerce")
    values = numeric.to_numpy(dtype=float)

    invalid = ~np.isfinite(values)
    if invalid.any():
        row, column = np.argwhere(invalid)[0]
        raise ValueError(
            f"Valeur OHLC invalide à la ligne {data.index[row]} "
            f"({required[column]})."
        )

    open_prices, high_prices, low_prices, close_prices = values.T

    bad_high = high_prices < np.maximum(open_prices, close_prices)
    if bad_high.any():
        row = int(np.flatnonzero(bad_high)[0])
        raise ValueError(f"High incohérent à la ligne {data.index[row]}.")

    bad_low = low_prices > np.minimum(open_prices, close_prices)
    if bad_low.any():
        row = int(np.flatnonzero(bad_low)[0])
        raise ValueError(f"Low incohérent à la ligne {data.index[row]}.")

    bad_range = high_prices < low_prices
    if bad_range.any():
        row = int(np.flatnonzero(bad_range)[0])
        raise ValueError(f"Bougie OHLC incohérente à la ligne {data.index[row]}.")

    return True


def run_backtest(data, signal_function, signal_indices=None):
    validate_market_data(data)

    manager = TradeManager(
        initial_balance=INITIAL_BALANCE,
        risk_percent=RISK_PERCENT
    )
    pending_signal = None

    gap_exits = 0

    # Extraction vectorisée : évite de construire une Series pandas à chaque
    # minute sur les historiques annuels de plusieurs centaines de milliers de lignes.
    opens = pd.to_numeric(data["open"], errors="coerce").to_numpy(dtype=float)
    highs = pd.to_numeric(data["high"], errors="coerce").to_numpy(dtype=float)
    lows = pd.to_numeric(data["low"], errors="coerce").to_numpy(dtype=float)
    closes = pd.to_numeric(data["close"], errors="coerce").to_numpy(dtype=float)
    timestamps = (
        pd.to_datetime(data["time"]).to_numpy()
        if "time" in data.columns else None
    )

    for index in range(len(data)):
        candle = {
            "open": opens[index],
            "high": highs[index],
            "low": lows[index],
            "close": closes[index]
        }

        # Aucune position ne traverse une interruption de cotation.
        # Liquidation au premier prix observe, sans fabriquer de bougie.
        is_gap = (
            timestamps is not None
            and index > 0
            and timestamps[index] - timestamps[index - 1]
            > np.timedelta64(1, "m")
        )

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

        if signal_indices is not None and index not in signal_indices:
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

    signal_indices = None
    if uses_default_strategy:
        bos_events = prepared_timeframes["M1_STRUCTURED"]["bos"].isin(
            ("BULLISH", "BEARISH")
        ).to_numpy()
        signal_indices = set(np.flatnonzero(bos_events))

    return run_backtest(
        data,
        timeframe_signal,
        signal_indices=signal_indices
    )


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
