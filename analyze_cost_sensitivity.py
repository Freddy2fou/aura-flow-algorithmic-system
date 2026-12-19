""""Indicative spread-cost sensitivity for AURA FLOW trade ledgers.

This is a price-unit overlay, not a broker execution replay: the source OHLC
history has no bid/ask or historical spread series. One full quoted spread is
charged per completed trade as a transparent approximation.
"""
import argparse
from math import isfinite
from pathlib import Path

import pandas as pd

REQUIRED = {"entry", "stop_loss_initial", "realized_r", "status"}
DEFAULT_SPREAD_PRICE = 0.32
DEFAULT_SPREAD_PRICES = (0.32, 0.50, 0.75, 1.00)


def analyze_ledger(path, spread_price=DEFAULT_SPREAD_PRICE):
    if not isfinite(float(spread_price)) or spread_price < 0:
        raise ValueError("Le spread doit être un nombre fini positif ou nul.")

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


def analyze_sensitivity(ledgers, spread_prices=DEFAULT_SPREAD_PRICES):
    prices = [float(value) for value in spread_prices]
    if not prices or any(not isfinite(value) or value < 0 for value in prices):
        raise ValueError("Fournir au moins un spread fini positif ou nul.")
    return [
        analyze_ledger(path, spread_price=price)
        for path in ledgers
        for price in prices
    ]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ledgers", nargs="+", help="CSV trade ledger(s)")
    spread_group = parser.add_mutually_exclusive_group()
    spread_group.add_argument(
        "--spread-prices", nargs="+", type=float,
        default=list(DEFAULT_SPREAD_PRICES),
        help="Scénarios hypothétiques de spread en unités de prix."
    )
    spread_group.add_argument(
        "--spread-price", type=float,
        help="Compatibilité : un seul scénario de spread."
    )
    parser.add_argument("--output", default="aura_flow_hfm_spread_sensitivity.csv")
    args = parser.parse_args()

    prices = (
        [args.spread_price]
        if args.spread_price is not None
        else args.spread_prices
    )
    result = pd.DataFrame(analyze_sensitivity(args.ledgers, prices))
    result.to_csv(args.output, index=False)

    print("\\nAURA FLOW — ESTIMATION INDICATIVE DU SPREAD")
    print("Scénarios de spread :", ", ".join(f"{value:.2f}" for value in prices))
    print("ATTENTION : approximation, pas une simulation d'exécution HFM.")
    print("Les historiques OHLC ne contiennent ni Bid/Ask ni spread historique.")
    print(result.to_string(index=False))
    print(f"\\nRapport enregistré : {args.output}")


if __name__ == "__main__":
    main()
