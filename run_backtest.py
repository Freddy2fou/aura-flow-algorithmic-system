
# AURA FLOW — Main Backtest Launcher V1

import argparse
import sys
from pathlib import Path

from engine.data_loader import load_market_data
from engine.data_validation import validate_market_data
from engine.backtest_runner import (
    run_backtest_with_timeframes,
    print_backtest_report
)
from engine.backtest_config import validate_config
from engine.gap_analysis import analyze_gaps


def ensure_no_unclassified_gaps(data):
    gaps = analyze_gaps(data)
    unresolved = [
        gap for gap in gaps
        if gap["classification"] == "data_gap"
    ]

    if unresolved:
        examples = "; ".join(
            f'{gap["start"]} -> {gap["end"]} '
            f'({gap["duration_minutes"]} min)'
            for gap in unresolved[:5]
        )
        suffix = (
            f" Exemples : {examples}."
            if examples else ""
        )
        raise ValueError(
            f"Backtest bloqué : {len(unresolved)} interruption(s) "
            "non classée(s) doivent être vérifiées avant le test."
            + suffix
        )

    return True


def main():
    parser = argparse.ArgumentParser(
        description="Lancer un backtest AURA FLOW sur XAUUSD."
    )

    parser.add_argument(
        "file",
        help="Chemin du fichier historique CSV de MT5."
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
        print("Configuration valide.")

        print("\n2. Chargement de l'historique...")
        data = load_market_data(str(file_path))
        print(f"{len(data)} bougies chargées.")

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
        ensure_no_unclassified_gaps(data)
        print("Aucune interruption non classée.")

        print("\n5. Lancement du moteur AURA FLOW...")
        results = run_backtest_with_timeframes(data)

        print_backtest_report(results)

        print("Backtest terminé.")

        return 0

    except Exception as error:
        print("\nERREUR DURANT LE BACKTEST :", error)
        return 1


if __name__ == "__main__":
    sys.exit(main())
