# AURA — Dual Strategy Backtest Specification

The two strategies are evaluated independently on the same XAUUSD M1 history.
They do not share signal conditions or setup state. They share only the market
data, execution engine, account configuration and trade-management framework.

## AURA FLOW

AURA FLOW remains the single aligned H4/M15 strategy already specified in
`AURA_FLOW_OFFICIAL_RULES.md`:

- H4 BOS/MSS defines direction.
- H4 and M15 zones are Fibonacci-qualified FVGs or origin-liquidity levels.
- Inside an H4 zone: M15 MSS, or BOS after MSS, aligned with H4.
- Outside an H4 zone: latest M15 BOS aligned with H4.
- Both contexts require a distinct M1 MSS followed by M1 BOS in the H4 direction.
- Existing management is unchanged: break-even at 1R, 50% partial at 2R,
  remaining position to 3R / the strategy's structural target.

## AURA PRICE ACTION

### H4 structure and zones

1. The latest confirmed H4 BOS defines the direction.
2. Identify the broken structural level:
   - bullish: the last resistance / swing high broken by the BOS;
   - bearish: the last support / swing low broken by the BOS.
3. Identify the latest opposite swing before the BOS that drove the break:
   - bullish: the last swing low;
   - bearish: the last swing high.
4. Fibonacci is evaluated from that origin swing to the post-BOS impulse extreme.
5. Keep each candidate level independently when it lies on the correct side of
   the 50% equilibrium:
   - bullish supports must be in Discount;
   - bearish resistances must be in Premium.
6. Keep both qualified levels; do not select only one of them.

When price touches either H4 level, wait for an M15 BOS in the H4 direction.
The previously specified outside-H4 context is also retained: if no H4 level
has been retested, the aligned M15 setup may form after the H4 BOS.

### M15 structure and zones

After the qualifying H4 context, repeat the same structural and Fibonacci
process on M15. Keep both independently qualified levels:
- broken resistance/support;
- last swing low/high that created the M15 BOS.

Wait for price to return to either saved M15 level.

### M3 wedge and entry

- Bullish context: descending wedge; enter long after an upside breakout.
- Bearish context: ascending wedge; enter short after a downside breakout.
- The breakout candle is candle zero.
- Wait for two additional complete M3 candles to close.
- Enter at the close of the second candle after the breakout, not at the
  breakout close and not after only one subsequent candle.
- Cancel the pending entry if the technical stop is hit or the 3R objective
  from the breakout reference is reached before entry.
- Stop: beyond the latest confirmed internal wedge swing
  (0.01 XAUUSD price buffer in the current implementation).
- Target: 3R from the actual entry. Existing management remains break-even at
  1R and 50% partial at 2R, with the remainder targeted at 3R.

## Implementation boundaries and assumptions

- The strategy module receives completed candles only.
- A support/resistance "zone" is represented by its exact structural price
  level in this implementation (bottom = top = level). No arbitrary zone width
  has been invented; a candle-range zone would require an explicit width rule.
- Premium/Discount is split at Fibonacci equilibrium (50%). The user's
  description specified the correct Premium/Discount side, not a narrower
  percentage band.
- AURA FLOW and AURA PRICE ACTION each receive a separate TradeManager and
  separate trade ledger. The comparison therefore does not mix positions or
  outcomes between strategies.
- Results are research outputs, not evidence of a profitable edge until the
  new common-history backtest and robustness checks are reviewed.
