# AURA FLOW — Market Structure V3

import time

from engine.swings import detect_swings
from engine.progress import report_progress


def detect_market_structure(data, left=2, right=2):
    result = detect_swings(data, left, right)

    swing_highs = result["swing_high"].to_numpy()
    swing_lows = result["swing_low"].to_numpy()
    highs = result["high"].to_numpy(dtype=float)
    lows = result["low"].to_numpy(dtype=float)
    closes = result["close"].to_numpy(dtype=float)

    bos = [None] * len(result)
    mss = [None] * len(result)
    structures = [None] * len(result)

    last_high = None
    last_low = None
    trend = None

    started_at = time.monotonic()
    last_report = 0

    for i in range(len(result)):
        if i - last_report >= 25000:
            elapsed = time.monotonic() - started_at
            print(
                f"Structure M1 : {i}/{len(result)} bougies "
                f"({i / max(len(result), 1):.1%}), {elapsed:.0f}s.",
                flush=True
            )
            last_report = i
        confirmed_index = i - right

        if confirmed_index >= 0:
            if swing_highs[confirmed_index]:
                last_high = highs[confirmed_index]
            if swing_lows[confirmed_index]:
                last_low = lows[confirmed_index]

        bullish_break = (
            last_high is not None and closes[i] > last_high
        )
        bearish_break = (
            last_low is not None and closes[i] < last_low
        )

        if bullish_break:
            if trend == "BEARISH":
                mss[i] = "BULLISH"
                trend = "BULLISH"
            elif trend is None or trend == "BULLISH":
                bos[i] = "BULLISH"
                trend = "BULLISH"
            last_high = None

        elif bearish_break:
            if trend == "BULLISH":
                mss[i] = "BEARISH"
                trend = "BEARISH"
            elif trend is None or trend == "BEARISH":
                bos[i] = "BEARISH"
                trend = "BEARISH"
            last_low = None

        structures[i] = trend

    result["bos"] = bos
    result["mss"] = mss
    result["structure"] = structures
    return result
