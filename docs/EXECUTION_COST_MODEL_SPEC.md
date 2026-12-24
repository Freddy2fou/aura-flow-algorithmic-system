# Execution Cost Model — Specification

Status: design contract; **not yet implemented in the backtest engine**.

## 1. Current data limitation

The current 2025 XAUUSD M1 source contains OHLC and volume only. It has no historical spread, Bid, or Ask columns, and its quote side (Bid, Ask, or midpoint) has not been established. The engine must not silently assume a quote side or reconstruct historical Bid/Ask from this file.

The existing spread-sensitivity script is an indicative trade-level overlay. It is not an execution replay and must never be reported as actual HFM costs.

## 2. Required explicit market-data metadata

A cost-aware run must declare:

- quote_basis: BID, ASK, or MID; mandatory.
- spread_source: HISTORICAL, SCENARIO, or NONE.
- spread_unit: explicit unit such as price units or points; mandatory when spread is supplied.
- point_size: mandatory when spread is supplied in points.
- slippage_model: explicit NONE or a named scenario/model.
- commission_model: explicit NONE or a documented instrument/account schedule.

Missing or contradictory metadata must fail validation. No default may silently turn unknown historical prices into Bid or Ask.

## 3. Side-aware quote handling

If the source is verified as Bid OHLC and a valid spread is available:
- BUY entry executes on Ask (Bid + spread); BUY exits execute on Bid.
- SELL entry executes on Bid; SELL exits execute on Ask (Bid + spread).

If the source is verified as Ask OHLC, the mapping is reversed. Midpoint data requires explicit reconstruction rules and must be labelled as an approximation. Bar-level spread cannot recreate tick-level execution or intrabar quote paths.

## 4. Cost accounting

Costs must be applied to every actual execution event, not once per completed trade:
- initial entry;
- partial close(s), including the current 50% partial exit;
- final close, including TP, SL, BE, GAP_EXIT and PRE_GAP_EXIT.

Each event must record timestamp, side, requested and executed price, volume/lots, spread cost, slippage cost, commission, account currency, and source/model identifiers. Costs must be charged exactly once. Partial fills must reduce remaining volume and must not be charged again at final close.

Cash ledger and R-multiple reporting must both reflect costs. Position sizing must state whether the risk budget includes estimated entry/exit costs. USC and USD accounting must remain isolated by account type.

## 5. Validation requirements before enabling costs

Tests must cover:
- BUY and SELL entry/exit quote-side mapping;
- price-unit and points-to-price conversion;
- invalid/missing metadata rejection;
- zero-cost configuration;
- partial close followed by final close without duplicate charges;
- SL, BE, TP, GAP_EXIT and PRE_GAP_EXIT;
- USC and USD account currency isolation;
- deterministic results for identical data/configuration;
- reconciliation of event costs to the final cash ledger.

## 6. Release gate

Do not label a result “HFM net performance” until quote basis and spread units are verified against the source, commission terms are documented for the exact account/instrument, and slippage assumptions are explicit. If historical Bid/Ask or reliable spread data are unavailable, keep cost scenarios separate and label them hypothetical.

The default historical backtest must remain reproducible and unchanged while the cost-aware model is developed on the experimental branch.
