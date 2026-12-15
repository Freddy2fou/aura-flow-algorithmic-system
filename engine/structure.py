# AURA FLOW — Market Structure
# Version 0.1.0

def detect_bos(data, lookback=5):
    """
    Détection provisoire d'une cassure structurelle.
    La validation définitive utilisera les swings confirmés.
    """

    if len(data) <= lookback:
        return None

    current = data.iloc[-1]
    previous = data.iloc[-lookback - 1:-1]

    previous_high = previous["high"].max()
    previous_low = previous["low"].min()

    if current["close"] > previous_high:
        return "BULLISH"

    if current["close"] < previous_low:
        return "BEARISH"

    return None


def detect_mss(previous_direction, new_bos):
    """
    Détection provisoire d'un changement de structure.
    """

    if new_bos is None:
        return None

    if previous_direction == "BEARISH" and new_bos == "BULLISH":
        return "BULLISH_MSS"

    if previous_direction == "BULLISH" and new_bos == "BEARISH":
        return "BEARISH_MSS"

    return None
