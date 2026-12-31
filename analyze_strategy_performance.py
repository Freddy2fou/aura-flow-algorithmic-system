"""Analyse the AURA FLOW trade ledger by strategy context.

The analysis is broker-neutral: gross R comes from the strategy ledger, while
net R deducts only explicitly recorded execution costs. It does not invent
sessions, spread, slippage, or missing quote-side information.
"""
import argparse
from pathlib import Path

import pandas as pd


REQUIRED_COLUMNS = {
    "entry_time", "direction", "h4_bias", "m15_direction", "scenario",
    "price_in_h4_zone", "m15_sweep", "status", "realized_r",
    "risk_amount", "execution_costs", "exit_reason"
}

MINIMUM_SAMPLE_TRADES = 100


GROUPS = (
    "scenario",
    "h4_alignment",
    "price_in_h4_zone",
    "m15_sweep",
    "direction",
    "exit_reason",
    "month",
    "weekday_ci",
    "hour_ci",
)


def load_ledger(path):
    data = pd.read_csv(path)
    missing = sorted(REQUIRED_COLUMNS - set(data.columns))
    if missing:
        raise ValueError(f"Colonnes manquantes dans le journal : {missing}")

    data = data.copy()
    data["realized_r"] = pd.to_numeric(data["realized_r"], errors="coerce")
    data["risk_amount"] = pd.to_numeric(data["risk_amount"], errors="coerce")
    data["execution_costs"] = pd.to_numeric(data["execution_costs"], errors="coerce")
    if data[["realized_r", "risk_amount", "execution_costs"]].isna().any().any():
        raise ValueError("Valeurs numériques invalides dans le journal.")
    if (data["risk_amount"] <= 0).any() or (data["execution_costs"] < 0).any():
        raise ValueError("Risque doit être positif et coûts non négatifs.")

    data["entry_time"] = pd.to_datetime(data["entry_time"], errors="coerce")
    if data["entry_time"].isna().any():
        raise ValueError("Horodatage d'entrée invalide dans le journal.")

    # Only closed trades can be used to judge performance.
    data = data[data["status"] == "CLOSED"].copy()
    data["gross_cash"] = data["realized_r"] * data["risk_amount"]
    data["net_cash"] = data["gross_cash"] - data["execution_costs"]
    data["net_r"] = data["net_cash"] / data["risk_amount"]

    h4 = data["h4_bias"].fillna("").astype(str).str.strip().str.upper()
    m15 = data["m15_direction"].fillna("").astype(str).str.strip().str.upper()
    known = h4.ne("") & m15.ne("")
    data["h4_alignment"] = "UNKNOWN"
    data.loc[known & h4.eq(m15), "h4_alignment"] = "ALIGNED"
    data.loc[known & h4.ne(m15), "h4_alignment"] = "COUNTER_H4"

    data["price_in_h4_zone"] = data["price_in_h4_zone"].map(
        {True: "YES", False: "NO", "True": "YES", "False": "NO"}
    ).fillna("UNKNOWN")
    data["m15_sweep"] = data["m15_sweep"].fillna("UNKNOWN")
    data["scenario"] = data["scenario"].fillna("UNKNOWN")
    data["direction"] = data["direction"].fillna("UNKNOWN")
    data["exit_reason"] = data["exit_reason"].fillna("UNKNOWN")
    # Backtest engine timestamps use the fixed UTC-5 clock. Convert to
    # Côte d'Ivoire UTC (+5h) for the weekday/hour performance breakdown.
    data["entry_time_ci"] = data["entry_time"] + pd.Timedelta(hours=5)
    data["month"] = data["entry_time_ci"].dt.strftime("%Y-%m")
    data["weekday_ci"] = data["entry_time_ci"].dt.day_name()
    data["hour_ci"] = data["entry_time_ci"].dt.hour
    return data


def _metrics(frame, experiment, dimension, value):
    gross = frame["realized_r"]
    net = frame["net_r"]
    positive = net[net > 0].sum()
    negative = -net[net < 0].sum()
    profit_factor = positive / negative if negative else (float("inf") if positive else 0.0)
    return {
        "experiment": experiment,
        "dimension": dimension,
        "value": str(value),
        "trades": int(len(frame)),
        "minimum_sample_trades": MINIMUM_SAMPLE_TRADES,
        "sample_adequate": bool(len(frame) >= MINIMUM_SAMPLE_TRADES),
        "wins": int((net > 0).sum()),
        "losses": int((net < 0).sum()),
        "breakeven": int((net == 0).sum()),
        "win_rate_pct": round((net > 0).mean() * 100, 2) if len(frame) else 0.0,
        "gross_total_r": round(gross.sum(), 4),
        "net_total_r": round(net.sum(), 4),
        "net_expectancy_r": round(net.mean(), 4) if len(frame) else 0.0,
        "profit_factor_net_r": round(profit_factor, 4) if pd.notna(profit_factor) else None,
        "execution_costs": round(frame["execution_costs"].sum(), 4),
    }


def analyse_ledger(path, experiment):
    data = load_ledger(path)
    rows = [_metrics(data, experiment, "ALL", "ALL")] if not data.empty else []
    for dimension in GROUPS:
        for value, group in data.groupby(dimension, dropna=False, sort=True):
            rows.append(_metrics(group, experiment, dimension, value))
    return pd.DataFrame(rows)


def main():
    parser = argparse.ArgumentParser(description="Analyse les performances AURA FLOW par contexte SMC.")
    parser.add_argument("--input", action="append", nargs=2, metavar=("EXPERIMENT", "CSV"), required=True)
    parser.add_argument("--output", default="aura_flow_strategy_diagnostics.csv")
    args = parser.parse_args()

    reports = []
    for experiment, filename in args.input:
        reports.append(analyse_ledger(filename, experiment))
    result = pd.concat(reports, ignore_index=True) if reports else pd.DataFrame()
    result.to_csv(args.output, index=False)
    print(f"Analyse stratégique enregistrée : {args.output}")
    if not result.empty:
        print(result[result["dimension"] == "ALL"].to_string(index=False))
        small = result[(result["dimension"] != "ALL") & (~result["sample_adequate"])]
        if not small.empty:
            print(f"Attention : {len(small)} segments ont moins de {MINIMUM_SAMPLE_TRADES} trades ; ne pas les interpréter comme statistiquement suffisants.")
    else:
        print("Aucun trade clôturé à analyser.")


if __name__ == "__main__":
    main()
