"""Indicative spread-cost sensitivity for AURA FLOW trade ledgers.

This is a price-unit overlay, not a broker execution replay: the source OHLC
history has no bid/ask or historical spread series. One full quoted spread is
charged per completed trade as a transparent approximation.
"""
import argparse
from pathlib import Path

import pandas as pd

REQUIRED = {"entry", "stop_loss_initial", "realized_r", "status"}
DEFAULT_SPREAD_PRICE = 0.32


def analyze_ledger(path, spread_price=DEFAULT_SPREAD_PRICE):
    if spread_price < 0:
        raise ValueError("Le spread ne peut pas être négatif.")

    data = pd.read_csv(path)
    missing = REQUIRED - set(data.columns)
    if missing:
        raise ValueError(f"Colonnes manquantes dans {path}: {sorted(missing)}")

    closed = data[data["status"].astype(str).str.upper() == "CLOSED"].copy()
    if closed.empty:
        raise ValueError(f"Aucun trade clôturé dans {path}.")

    for column in ("entry", "stop_loss_initial", "realized_r"):
        closed[column] = pd.to_numeric(closed[column], errors="coerce")
    if closed[["entry", "stop_loss_initial", "realized_r"]].isna().any().any():
        raise ValueError(f"Valeurs numériques invalides dans {path}.")

    risk_distance = (closed["entry"] - closed["stop_loss_initial"]).abs()
    if (risk_distance <= 0).any():
        raise ValueError(f"Distance de stop nulle ou négative dans {path}.")

    closed["spread_cost_r"] = spread_price / risk_distance
    closed["estimated_net_r"] = closed["realized_r"] - closed["spread_cost_r"]

    return {
        "file": Path(path).name,
        "closed_trades": int(len(closed)),
        "spread_price_units_per_trade": float(spread_price),
        "gross_total_r": float(closed["realized_r"].sum()),
        "estimated_spread_cost_r": float(closed["spread_cost_r"].sum()),
        "estimated_net_r": float(closed["estimated_net_r"].sum()),
        "gross_average_r": float(closed["realized_r"].mean()),
        "estimated_net_average_r": float(closed["estimated_net_r"].mean()),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ledgers", nargs="+", help="CSV trade ledger(s)")
    parser.add_argument("--spread-price", type=float, default=DEFAULT_SPREAD_PRICE)
    parser.add_argument("--output", default="aura_flow_hfm_spread_sensitivity.csv")
    args = parser.parse_args()

    reports = [
        analyze_ledger(path, args.spread_price)
        for path in args.ledgers
    ]
    result = pd.DataFrame(reports)
    result.to_csv(args.output, index=False)

    print("\nAURA FLOW — ESTIMATION INDICATIVE DU SPREAD")
    print(f"Spread appliqué : {args.spread_price:.2f} unité(s) de prix par trade clôturé")
    print("ATTENTION : approximation, pas une simulation d'exécution HFM.")
    print("Les historiques OHLC ne contiennent ni Bid/Ask ni spread historique.")
    print(result.to_string(index=False))
    print(f"\nRapport enregistré : {args.output}")


if __name__ == "__main__":
    main()
