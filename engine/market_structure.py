# AURA FLOW — Market Structure

from engine.swings import detect_swings


def detect_market_structure(data, left=2, right=2):

    result = detect_swings(data, left, right)

    result["bos"] = None
    result["mss"] = None
    result["structure"] = None

    last_swing_high = None
    last_swing_low = None
    trend = None

    for i in range(len(result)):

        # Les swings ne deviennent utilisables
        # qu'après leur confirmation.
        confirmed_index = i - right

        if confirmed_index >= 0:

            swing = result.iloc[confirmed_index]

            if swing["swing_high"]:
                last_swing_high = swing["high"]

            if swing["swing_low"]:
                last_swing_low = swing["low"]

        candle = result.iloc[i]

        bullish_break = (
            last_swing_high is not None
            and candle["close"] > last_swing_high
        )

        bearish_break = (
            last_swing_low is not None
            and candle["close"] < last_swing_low
        )

        if bullish_break:
            result.at[result.index[i], "bos"] = "BULLISH"

            if trend == "BEARISH":
                result.at[result.index[i], "mss"] = "BULLISH"

            trend = "BULLISH"
            last_swing_high = None

        elif bearish_break:
            result.at[result.index[i], "bos"] = "BEARISH"

            if trend == "BULLISH":
                result.at[result.index[i], "mss"] = "BEARISH"

            trend = "BEARISH"
            last_swing_low = None

        result.at[result.index[i], "structure"] = trend

    return result
