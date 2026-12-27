"""Run AURA FLOW and AURA PRICE ACTION separately on the same XAUUSD history."""
import argparse
import json
import os
from pathlib import Path

import pandas as pd

from engine.backtest_runner import run_backtest_with_timeframes, print_backtest_report
from engine.data_loader import load_market_data
from engine.data_validation import validate_market_data
from run_aura_price_backtest import run_price_action_backtest


def main():
    parser = argparse.ArgumentParser(
        description="Compare AURA FLOW and AURA PRICE ACTION on one common XAUUSD M1 dataset."
    )
    parser.add_argument("file", help="CSV XAUUSD M1")
    args = parser.parse_args()
    source = Path(args.file)
    if not source.is_file():
        raise SystemExit(f"Fichier introuvable : {source}")

    data = load_market_data(str(source))
    validation = validate_market_data(data)
    if not validation["valid"]:
        raise SystemExit(f"Données invalides : {validation}")
    data = data.sort_values("time").reset_index(drop=True)
    account_type = os.getenv("AURA_FLOW_HFM_ACCOUNT_TYPE", "").strip().upper() or None
    results_dir = Path(os.getenv("AURA_DUAL_RESULTS_DIR", "results"))
    results_dir.mkdir(parents=True, exist_ok=True)

    print("\n========================================")
    print("AURA FLOW — BACKTEST INDÉPENDANT")
    print("========================================")
    flow = run_backtest_with_timeframes(
        data,
        hfm_account_type=account_type,
        close_before_gap=os.getenv("AURA_FLOW_CLOSE_BEFORE_GAP", "0").lower()
            in ("1", "true", "yes"),
    )
    if flow.get("trades"):
        pd.DataFrame(flow["trades"]).to_csv(
            results_dir / "aura_flow_trade_ledger.csv", index=False
        )
    print_backtest_report(flow)

    price_action_first_close = run_price_action_backtest(
        data,
        hfm_account_type=account_type,
        ledger_path=str(results_dir / "aura_price_action_first_m3_close_ledger.csv"),
        entry_closes_after_breakout=1,
    )
    price_action_second_close = run_price_action_backtest(
        data,
        hfm_account_type=account_type,
        ledger_path=str(results_dir / "aura_price_action_second_m3_close_ledger.csv"),
        entry_closes_after_breakout=2,
    )

    summary = {
        "market": "XAUUSD",
        "source_timeframe": "M1",
        "strategies_are_backtested_independently": True,
        "aura_flow": {
            key: value for key, value in flow.items()
            if key != "trades"
        },
        "aura_price_action_first_m3_close": {
            key: value for key, value in price_action_first_close.items()
            if key != "trades"
        },
        "aura_price_action_second_m3_close": {
            key: value for key, value in price_action_second_close.items()
            if key != "trades"
        },
    }
    (results_dir / "aura_dual_strategy_summary.json").write_text(
        json.dumps(summary, indent=2, default=str),
        encoding="utf-8",
    )
    print("\nAURA FLOW et les deux timings AURA PRICE ACTION ont été testés séparément sur le même historique.")
    print(f"Résumés et journaux : {results_dir.resolve()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
