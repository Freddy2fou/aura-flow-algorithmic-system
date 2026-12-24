
# AURA FLOW — Backtest Runner V8

import time

import numpy as np
import pandas as pd

from engine.trade_manager import TradeManager
from engine.daily_loss_guard import ConsecutiveLossGuard
from engine.hfm_xauusd import calculate_xauusd_position_size, get_xauusd_contract
from engine.multi_timeframe import (
    prepare_timeframes_at,
    prepare_all_timeframes
)
from engine.backtest_config import (
    INITIAL_BALANCE, RISK_PERCENT, MAX_SIMULTANEOUS_TRADES,
    MINIMUM_STRUCTURAL_RR, BREAK_EVEN_AT_R, PARTIAL_CLOSE_AT_R,
    PARTIAL_CLOSE_PERCENT, FINAL_TARGET_R, COMMISSION_PER_LOT, validate_config
)
from engine.progress import report_progress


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

    if (values <= 0).any():
        row, column = np.argwhere(values <= 0)[0]
        raise ValueError(
            f"Prix OHLC nul ou négatif à la ligne {data.index[row]} "
            f"({required[column]})."
        )

    if "time" in data.columns:
        timestamps = pd.to_datetime(data["time"], errors="coerce")
        if timestamps.isna().any():
            row = int(np.flatnonzero(timestamps.isna().to_numpy())[0])
            raise ValueError(
                f"Horodatage invalide ou manquant à la ligne {data.index[row]}."
            )
        if timestamps.duplicated().any():
            row = int(np.flatnonzero(timestamps.duplicated().to_numpy())[0])
            raise ValueError(
                f"Horodatage en double à la ligne {data.index[row]}."
            )
        if not timestamps.is_monotonic_increasing:
            raise ValueError(
                "Les données doivent être strictement chronologiques."
            )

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


def run_backtest(data, signal_function, signal_indices=None, hfm_account_type=None, close_before_gap=False, process_gap_orders=False):
    validate_config()
    validate_market_data(data)

    manager = TradeManager(
        initial_balance=INITIAL_BALANCE,
        risk_percent=RISK_PERCENT,
        max_simultaneous_trades=MAX_SIMULTANEOUS_TRADES,
        minimum_structural_rr=MINIMUM_STRUCTURAL_RR,
        break_even_at_r=BREAK_EVEN_AT_R,
        partial_close_at_r=PARTIAL_CLOSE_AT_R,
        partial_close_percent=PARTIAL_CLOSE_PERCENT,
        final_target_r=FINAL_TARGET_R,
        commission_per_lot_per_side=COMMISSION_PER_LOT
    )
    hfm_contract = (
        get_xauusd_contract(hfm_account_type)
        if hfm_account_type is not None else None
    )
    pending_signal = None
    active_trade = None
    rejected_signals = 0
    loss_guard = ConsecutiveLossGuard(limit=3, timezone="America/New_York")

    # Extraction vectorisée pour les historiques annuels volumineux.
    opens = pd.to_numeric(data["open"], errors="coerce").to_numpy(dtype=float)
    highs = pd.to_numeric(data["high"], errors="coerce").to_numpy(dtype=float)
    lows = pd.to_numeric(data["low"], errors="coerce").to_numpy(dtype=float)
    closes = pd.to_numeric(data["close"], errors="coerce").to_numpy(dtype=float)
    timestamps = (
        pd.to_datetime(data["time"]).to_numpy()
        if "time" in data.columns else None
    )

    ordered_signal_indices = (
        sorted(signal_indices) if signal_indices is not None else None
    )
    signal_cursor = 0
    index = 0
    last_progress_index = 0
    started_at = time.monotonic()

    while index < len(data):
        if index - last_progress_index >= 25000:
            elapsed = time.monotonic() - started_at
            report_progress(
                f"Progression backtest : {index}/{len(data)} bougies "
                f"({index / len(data):.1%}), {elapsed:.0f}s écoulées."
            )
            last_progress_index = index

        # Sans position ni signal en attente, les minutes ordinaires n'ont
        # aucun effet : avancer directement au prochain BOS M1 confirmé.
        if (
            ordered_signal_indices is not None
            and active_trade is None
            and pending_signal is None
        ):
            while (
                signal_cursor < len(ordered_signal_indices)
                and ordered_signal_indices[signal_cursor] < index
            ):
                signal_cursor += 1

            if signal_cursor >= len(ordered_signal_indices):
                break

            if ordered_signal_indices[signal_cursor] > index:
                index = ordered_signal_indices[signal_cursor]

        candle = {
            "open": opens[index],
            "high": highs[index],
            "low": lows[index],
            "close": closes[index],
            "time": (
                pd.Timestamp(timestamps[index]).isoformat()
                if timestamps is not None else None
            )
        }

        day_blocked = loss_guard.is_blocked(candle["time"])

        is_gap = (
            timestamps is not None
            and index > 0
            and timestamps[index] - timestamps[index - 1]
            > np.timedelta64(1, "m")
        )

        if is_gap:
            pending_signal = None
            if active_trade is not None and active_trade.status == "OPEN":
                if close_before_gap:
                    exit_price = float(closes[index - 1])
                    exit_time = (
                        pd.Timestamp(timestamps[index - 1]).isoformat()
                        if timestamps is not None else None
                    )
                    manager.close_trade(
                        active_trade,
                        exit_price,
                        "PRE_GAP_EXIT",
                        exit_reason="PRE_GAP_EXIT",
                        exit_time=exit_time
                    )
                else:
                    if process_gap_orders:
                        # Politique expérimentale réservée à AURA PRICE ACTION :
                        # exécuter les niveaux traversés au prix d'ouverture.
                        manager.update_trade(active_trade, candle)
                        if active_trade.status == "OPEN":
                            manager.close_trade(
                                active_trade,
                                float(candle["open"]),
                                "GAP_EXIT",
                                exit_reason="GAP_EXIT",
                                exit_time=candle["time"]
                            )
                    else:
                        # Comportement historique inchangé pour AURA FLOW.
                        manager.close_trade(
                            active_trade,
                            float(candle["open"]),
                            "GAP_EXIT",
                            exit_reason="GAP_EXIT",
                            exit_time=candle["time"]
                        )
                if active_trade.status == "CLOSED":
                    loss_guard.record_closed_trade(
                        active_trade,
                        active_trade.exit_time or candle["time"]
                    )
            active_trade = None
            index += 1
            continue

        if day_blocked:
            pending_signal = None

        if (
            not day_blocked
            and pending_signal is not None
            and (active_trade is None or active_trade.status != "OPEN")
        ):
            # Un signal est consommé une seule fois à l'ouverture suivante.
            # Un format invalide est comptabilisé, jamais réessayé en silence.
            if not isinstance(pending_signal, dict):
                rejected_signals += 1
            else:
                direction = pending_signal.get(
                    "direction", pending_signal.get("signal")
                )
                required = ("stop_loss", "structural_target")
                diagnostics = pending_signal.get("diagnostics")

                valid_signal = (
                    direction in ("BUY", "SELL")
                    and all(key in pending_signal for key in required)
                    and (diagnostics is None or isinstance(diagnostics, dict))
                )

                if not valid_signal:
                    rejected_signals += 1
                else:
                    try:
                        entry_price = float(
                            pending_signal.get("entry_price", candle["open"])
                        )
                        entry_time = pending_signal.get("entry_time") or candle["time"]
                        stop_price = float(pending_signal["stop_loss"])
                        sizing = None
                        if hfm_contract is not None:
                            sizing = calculate_xauusd_position_size(
                                hfm_contract.account_type,
                                manager.balance,
                                RISK_PERCENT,
                                entry_price,
                                stop_price
                            )
                        target_r = pending_signal.get("target_r")
                        if target_r is not None:
                            target_r = float(target_r)
                            if target_r <= 0:
                                raise ValueError("target_r must be positive")
                            risk_distance = abs(entry_price - stop_price)
                            target_price = (
                                entry_price + target_r * risk_distance
                                if direction == "BUY"
                                else entry_price - target_r * risk_distance
                            )
                        else:
                            target_price = float(pending_signal["structural_target"])
                        active_trade = manager.open_trade(
                            direction=direction,
                            entry=entry_price,
                            stop_loss=stop_price,
                            structural_target=target_price,
                            entry_time=entry_time,
                            entry_timing=pending_signal.get("entry_timing"),
                            diagnostics=diagnostics,
                            risk_amount_override=(
                                sizing["estimated_stop_loss"]
                                if sizing is not None else None
                            ),
                            lots=sizing["lots"] if sizing else None
                        )
                        active_trade.account_currency = (
                            sizing["account_currency"] if sizing
                            else "USD"
                        )
                    except (ValueError, TypeError, OverflowError):
                        active_trade = None
                        rejected_signals += 1

        pending_signal = None

        if active_trade is not None and active_trade.status == "OPEN":
            closing_trade = active_trade
            manager.update_trade(active_trade, candle)
            if active_trade.status != "OPEN":
                loss_guard.record_closed_trade(closing_trade, candle["time"])
                active_trade = None

        if active_trade is not None and active_trade.status == "OPEN":
            index += 1
            continue

        if day_blocked:
            index += 1
            continue

        if signal_indices is not None and index not in signal_indices:
            index += 1
            continue

        history = data.iloc[:index + 1]
        signal_data = signal_function(index, history)

        if signal_data is not None:
            pending_signal = signal_data

        index += 1

    summary = manager.get_summary()
    if not summary["cash_reconciliation_ok"]:
        raise RuntimeError("Cash ledger does not reconcile with account balance")
    summary["rejected_signals"] = rejected_signals
    summary.update(loss_guard.summary())
    summary["account_currency"] = (
        hfm_contract.account_currency if hfm_contract is not None else "USD"
    )
    summary["hfm_account_type"] = (
        hfm_contract.account_type if hfm_contract is not None else None
    )
    add_usd_equivalents(summary)
    report_progress(
        "Fin de boucle backtest : "
        f"index {min(index, len(data))}/{len(data)} atteint, "
        f"{summary['closed_trades']} trades clôturés, "
        f"{summary['open_trades']} encore ouverts, "
        f"{sum(trade.realized_r for trade in manager.trades):.4f}R cumulés."
    )
    return summary


def run_backtest_with_timeframes(data, signal_function=None, hfm_account_type=None, close_before_gap=False, variant="A", scenario=None):
    """
    Backtest multi-timeframe H4/M15/M1.

    Si aucune fonction n'est fournie,
    le moteur AURA FLOW est utilisé automatiquement.
    """

    validate_config()
    from engine.variant_rules import validate_variant
    variant = validate_variant(variant)
    if scenario is not None:
        scenario = validate_variant(scenario)

    if "time" not in data.columns:
        raise ValueError(
            "La colonne time est obligatoire pour le backtest multi-timeframe."
        )

    # Refuser les historiques invalides avant toute préparation H4/M15/M1,
    # qui peut être coûteuse sur plusieurs centaines de milliers de bougies.
    validate_market_data(data)

    uses_default_strategy = signal_function is None
    cache_reset = None
    if signal_function is None:
        from engine.aura_flow_strategy import (
            generate_aura_flow_signal,
            generate_official_aura_flow_signal,
            reset_strategy_cache
        )

        reset_strategy_cache()
        cache_reset = reset_strategy_cache
        if variant == "A" and scenario is None:
            signal_function = generate_official_aura_flow_signal
        else:
            signal_function = generate_aura_flow_signal

    preparation_started = time.monotonic()
    print(
        f"Préparation multi-timeframe démarrée : {len(data)} bougies M1.",
        flush=True
    )
    prepared_timeframes = prepare_all_timeframes(data)
    print(
        "Préparation multi-timeframe terminée en "
        f"{time.monotonic() - preparation_started:.1f}s.",
        flush=True
    )
    decision_timestamps = pd.to_datetime(data["time"]).to_numpy()
    gap_indices = np.flatnonzero(
        np.diff(decision_timestamps) > np.timedelta64(1, "m")
    ) + 1
    gap_cursor = [0]

    def timeframe_signal(index, history):
        current_time = history.iloc[-1]["time"]
        gap_count = int(np.searchsorted(gap_indices, index, side="right"))
        if gap_count > gap_cursor[0] and cache_reset is not None:
            cache_reset()
        gap_cursor[0] = gap_count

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

        if uses_default_strategy:
            # Garder la compatibilité avec les connecteurs de test ou extensions
            # historiques qui n'exposent pas encore le paramètre variant.
            import inspect
            inspected_callable = getattr(signal_function, "side_effect", None)
            if not callable(inspected_callable):
                inspected_callable = signal_function
            parameters = inspect.signature(inspected_callable).parameters
            accepts_variant = (
                "variant" in parameters
                or any(
                    parameter.kind == inspect.Parameter.VAR_KEYWORD
                    for parameter in parameters.values()
                )
            )
            if signal_function is generate_official_aura_flow_signal:
                return signal_function(index, history, timeframes)
            if accepts_variant:
                return signal_function(
                    index, history, timeframes,
                    variant=(scenario or variant)
                )
        return signal_function(index, history, timeframes)

    signal_indices = None
    if uses_default_strategy:
        bos_events = prepared_timeframes["M1_STRUCTURED"]["bos"].isin(
            ("BULLISH", "BEARISH")
        ).to_numpy()
        signal_indices = set(np.flatnonzero(bos_events))

    return run_backtest(
        data,
        timeframe_signal,
        signal_indices=signal_indices,
        hfm_account_type=hfm_account_type,
        close_before_gap=close_before_gap
    )


def add_usd_equivalents(summary):
    """Add USD display equivalents without changing account-currency accounting."""
    currency = summary.get("account_currency", "USD")
    if currency == "USC":
        divisor = 100.0
    elif currency == "USD":
        divisor = 1.0
    else:
        return summary

    for field in ("initial_balance", "final_balance", "net_profit"):
        if field in summary and summary[field] is not None:
            summary[field + "_usd"] = round(float(summary[field]) / divisor, 2)
    return summary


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
    print("Sorties gap (interruption ou stop traversé) :", results.get("gap_exits", 0))
    print("Sorties avant interruption (mode B2) :", results.get("pre_gap_exits", 0))
    print("Signaux rejetés :", results.get("rejected_signals", 0))
    print("Réconciliation du journal :", results.get("cash_reconciliation_ok", False))

    print("--------------------------------")
    print("Taux de réussite :", results["win_rate"], "%")
    print("Résultat total :", results["total_r"], "R")
    print("Moyenne par trade :", results["average_r"], "R")
    print("--------------------------------")
    currency = results.get("account_currency", "USD")
    print("Devise du compte :", currency)
    print("Solde initial :", results["initial_balance"], currency)
    print("Solde final :", results["final_balance"], currency)
    print("Résultat brut théorique :", results["net_profit"], currency)
    print("Rendement brut théorique :", results["return_percent"], "%")
    if currency == "USC":
        print("--------------------------------")
        print("Équivalent USD (affichage seulement, USC / 100) :")
        print("Solde initial :", results.get("initial_balance_usd"), "USD")
        print("Solde final :", results.get("final_balance_usd"), "USD")
        print("Résultat brut :", results.get("net_profit_usd"), "USD")
    print("--------------------------------")
    print("Commissions débitées :", results.get("total_execution_costs", 0), currency)
    print("Spread et slippage : non intégrés (base historique non vérifiée).")
    print("Le résultat net tient compte uniquement de la commission configurée.")
    print("Ce n'est pas un relevé ni une performance broker garantie.")

    print("================================\n")
