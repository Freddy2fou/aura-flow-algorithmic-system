# AURA FLOW — Liquidity Detection
# Version 0.1.0

def detect_liquidity_sweep(data, lookback=5):
    """
    Détection provisoire d'une prise de liquidité.

    Bullish sweep :
    Le prix passe sous un ancien plus bas,
    puis clôture au-dessus de ce niveau.

    Bearish sweep :
    Le prix passe au-dessus d'un ancien plus haut,
    puis clôture en dessous de ce niveau.
    """

    if len(data) <= lookback:
        return None

    current = data.iloc[-1]
    previous = data.iloc[-lookback - 1:-1]

    previous_high = previous["high"].max()
    previous_low = previous["low"].min()

    if current["low"] < previous_low and current["close"] > previous_low:
        return "BULLISH_SWEEP"

    if current["high"] > previous_high and current["close"] < previous_high:
        return "BEARISH_SWEEP"

    return None
