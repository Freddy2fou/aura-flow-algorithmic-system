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

### The two H4/M15-aligned contexts

**Context 1 — price enters an H4 zone**

- Price retests either Fibonacci-qualified H4 level.
- Only after that completed H4 retest, inspect subsequent M15 candles.
- Select the latest M15 BOS in the same direction as H4.
- Keep the two Fibonacci-qualified M15 levels described below.
- Wait for price to retest either M15 level, then apply the M3 wedge entry.

**Context 2 — price remains outside all H4 zones**

- No Fibonacci-qualified H4 level has been retested after the latest H4 BOS.
- Keep the latest H4 BOS as the directional reference.
- On M15, select the latest BOS that follows that H4 BOS and is in the same
  direction as H4. An opposing latest M15 BOS does not qualify.
- Select the M15 broken resistance/support and the last swing point that
  created that BOS. Apply Fibonacci to both and retain the levels on the
  correct side (Discount for bullish; Premium for bearish).
- Wait for price to retest either qualified M15 level, then apply the same
  M3 wedge entry.

Both contexts are part of the same AURA PRICE ACTION strategy. The outside-zone
context is not a separate strategy and does not permit H4/M15 opposition.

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

## H4 origin-candle zone clarification

For a bullish H4 BOS, the origin zone is the complete low-to-high range of the
last bearish candle immediately before the impulsive move that caused the BOS.
For a bearish H4 BOS, it is the complete low-to-high range of the last bullish
candle immediately before the impulsive move that caused the BOS. The broken
support/resistance remains a separate qualified level. A prior retest followed
by a complete exit places price back in the outside-H4-zone context; price is
inside only while it remains within a qualified zone after a retest.

## Implementation boundaries and assumptions

- The strategy module receives completed candles only.
- Broken support/resistance is represented by its exact structural price
  level (bottom = top = level). The BOS-origin candle zone uses that candle's
  complete low-to-high range; no arbitrary width is added.
- Premium/Discount is split at Fibonacci equilibrium (50%).
- AURA FLOW and AURA PRICE ACTION each receive a separate TradeManager and
  separate trade ledger. The comparison therefore does not mix positions or
  outcomes between strategies.
- Results are research outputs, not evidence of a profitable edge until the
  new common-history backtest and robustness checks are reviewed.
