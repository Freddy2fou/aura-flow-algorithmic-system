"""Illustrative XAUUSD spread sensitivity from an existing trade ledger.

Spread values are price units (USD per ounce), not broker observations.
The model charges one full quoted spread on the original position volume,
with no slippage or commission. It does not alter the backtest ledger.
"""
import argparse
import json
from pathlib import Path

import pandas as pd

TICK_SIZE = 0.01
CENT_TICK_VALUE = 1.0  # USC per 0.01 price move, per lot
SPREAD_SCENARIOS = (0.0, 0.10, 0.20, 0.30, 0.50, 0.75, 1.00)
REQUIRED = {"entry_time", "realized_r", "lots", "risk_amount"}


def calculate_sensitivity(ledger, spreads=SPREAD_SCENARIOS):
    missing = REQUIRED.difference(ledger.columns)
    if missing:
        raise ValueError(f"Missing ledger columns: {sorted(missing)}")
    data = ledger.copy()
    for col in ("realized_r", "lots", "risk_amount"):
        data[col] = pd.to_numeric(data[col], errors="coerce")
    data["entry_time"] = pd.to_datetime(data["entry_time"], errors="coerce")
    if data[list(REQUIRED)].isna().any().any():
        raise ValueError("Ledger contains invalid dates or numeric values.")
    if (data["lots"] <= 0).any() or (data["risk_amount"] <= 0).any():
        raise ValueError("Lots and risk_amount must be positive.")

    results = []
    for spread in spreads:
        if spread < 0:
            raise ValueError("Spread scenarios cannot be negative.")
        cost = spread / TICK_SIZE * CENT_TICK_VALUE * data["lots"]
        net_r = data["realized_r"] - cost / data["risk_amount"]
        gains = float(net_r[net_r > 0].sum())
        losses = float(net_r[net_r < 0].sum())
        equity = net_r.cumsum()
        dd = equity - equity.cummax()
        results.append({
            "spread_price_units": float(spread),
            "assumption": "one full spread charged per trade; no slippage/commission",
            "total_cost_usc": round(float(cost.sum()), 2),
            "net_r": round(float(net_r.sum()), 4),
            "profit_factor": round(gains / abs(losses), 4) if losses else None,
            "max_drawdown_r": round(float(dd.min()), 4),
            "positive_trades": int((net_r > 0).sum()),
            "negative_trades": int((net_r < 0).sum()),
            "zero_trades": int((net_r == 0).sum()),
        })
    return results


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--ledger", default="aura_flow_xauusd_2020_2024_official_ledger.csv")
    parser.add_argument("--json", default="aura_flow_xauusd_2020_2024_cost_sensitivity.json")
    parser.add_argument("--csv", default="aura_flow_xauusd_2020_2024_cost_sensitivity.csv")
    args = parser.parse_args()
    ledger = pd.read_csv(args.ledger)
    results = calculate_sensitivity(ledger)
    payload = {
        "data_source": "Dukascopy XAUUSD M1 bid",
        "account_currency": "USC",
        "tick_size": TICK_SIZE,
        "tick_value_per_lot": CENT_TICK_VALUE,
        "warning": "Illustrative assumptions only; not historical HFM spreads or a live-performance estimate.",
        "results": results,
    }
    Path(args.json).write_text(json.dumps(payload, indent=2), encoding="utf-8")
    pd.DataFrame(results).to_csv(args.csv, index=False)
    print(json.dumps(payload, indent=2))


if __name__ == "__main__":
    main()
