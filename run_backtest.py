# AURA FLOW — Main Backtest Launcher V1

import argparse
import os
import sys
from pathlib import Path

import pandas as pd

from engine.data_loader import load_market_data
from engine.data_validation import validate_market_data
from engine.backtest_runner import (
    run_backtest_with_timeframes,
    print_backtest_report
)
from engine.backtest_config import validate_config
from engine.gap_analysis import analyze_gaps
from engine.hfm_xauusd import get_xauusd_contract


def ensure_no_unclassified_gaps(data):
    gaps = analyze_gaps(data)
    unresolved = [
        gap for gap in gaps
        if gap["classification"] == "data_gap"
    ]

    # Les interruptions inconnues ne sont jamais requalifiees en fermetures.
    # Le moteur les gere en annulant les signaux en attente et en liquidant
    # les positions au premier open observe apres chaque interruption.
    if unresolved and "time" not in data.columns:
        raise ValueError(
            "Impossible de securiser les interruptions : colonne time absente."
        )

    return {
        "total_gaps": len(gaps),
        "unclassified_gaps": len(unresolved)
    }


def print_spread_data_status(data):
    """Report whether the source contains usable historical spread values."""
    if "spread" not in data.columns:
        print(
            "Spread historique : ABSENT. "
            "Aucune simulation Bid/Ask historique possible avec ce fichier."
        )
        return

    spread = pd.to_numeric(data["spread"], errors="coerce")
    valid = spread.notna()
    if not valid.any():
        print(
            "Colonne Spread présente, mais aucune valeur numérique exploitable."
        )
        return

    print(
        "Spread historique : colonne présente | "
        f"{int(valid.sum())}/{len(data)} valeurs numériques | "
        f"min={spread[valid].min()} max={spread[valid].max()}."
    )
    print(
        "Attention : l'unité du spread doit être confirmée dans les "
        "paramètres d'export du broker avant toute conversion en prix."
    )


def main():
    parser = argparse.ArgumentParser(
        description="Lancer un backtest AURA FLOW sur XAUUSD."
    )

    parser.add_argument(
        "file",
        help="Chemin du fichier historique CSV de MT5."
    )

    parser.add_argument(
        "--variant", choices=("A",), default="A",
        help="Stratégie officielle AURA FLOW (A = six scénarios réunis)."
    )
    parser.add_argument(
        "--scenario", choices=("A", "B", "C", "D1", "D2", "D3"),
        default=None,
        help="Recherche isolée d'un scénario; sans cette option, A évalue les six."
    )

    args = parser.parse_args()
    file_path = Path(args.file)

    print("\n================================")
    print("       AURA FLOW BACKTEST")
    print("================================")

    if not file_path.is_file():
        print(f"ERREUR : fichier introuvable : {file_path}")
        return 1

    try:
        print("\n1. Vérification de la configuration...")
        validate_config()
        hfm_account_type = os.getenv("AURA_FLOW_HFM_ACCOUNT_TYPE", "").strip().upper() or None
        if hfm_account_type is not None:
            contract = get_xauusd_contract(hfm_account_type)
            print(
                f"Compte HFM : {contract.account_type} | "
                f"devise : {contract.account_currency} | "
                f"solde initial : {os.getenv('AURA_FLOW_INITIAL_BALANCE', '1000.0')} "
                f"{contract.account_currency}"
            )
        else:
            print("Mode générique USD (aucun compte HFM sélectionné).")
        print("Configuration valide.")

        print("\n2. Chargement de l'historique...")
        data = load_market_data(str(file_path))
        print(f"{len(data)} bougies chargées.")
        print_spread_data_status(data)

        print("\n3. Validation des données...")
        validation = validate_market_data(data)

        for error in validation["errors"]:
            print("ERREUR :", error)

        for warning in validation["warnings"]:
            print("AVERTISSEMENT :", warning)

        if not validation["valid"]:
            print("\nBacktest annulé : données invalides.")
            return 1

        print("Données historiques valides.")

        print("\n4. Vérification des interruptions...")
        gap_audit = ensure_no_unclassified_gaps(data)
        print(
            f'{gap_audit["total_gaps"]} interruptions détectées, '
            f'{gap_audit["unclassified_gaps"]} non classées.'
        )
        close_before_gap = os.getenv(
            "AURA_FLOW_CLOSE_BEFORE_GAP", "0"
        ).strip().lower() in ("1", "true", "yes")
        if close_before_gap:
            print(
                "Mode B2 activé : liquidation au dernier close observé "
                "avant chaque interruption."
            )
        else:
            print(
                "Mode standard : liquidation au premier open observé "
                "après chaque interruption."
            )
        print("Aucune bougie manquante n'est reconstruite.")

        mode_label = (f"scénario isolé {args.scenario}" if args.scenario else "stratégie officielle A (six scénarios)")
        print(f"\n5. Lancement du moteur AURA FLOW — {mode_label}...")
        results = run_backtest_with_timeframes(
            data,
            hfm_account_type=hfm_account_type,
            close_before_gap=close_before_gap,
            variant=args.variant,
            scenario=args.scenario
        )

        ledger = results.get("trades", [])
        if ledger:
            ledger_path = Path(os.getenv(
                "AURA_FLOW_LEDGER_PATH",
                "aura_flow_xauusd_2025_trade_ledger.csv"
            ))
            pd.DataFrame(ledger).to_csv(ledger_path, index=False)
            print(f"Journal détaillé enregistré : {ledger_path}")

        print_backtest_report(results)

        print("Backtest terminé.")

        return 0

    except Exception as error:
        print("\nERREUR DURANT LE BACKTEST :", error)
        return 1


if __name__ == "__main__":
    sys.exit(main())
