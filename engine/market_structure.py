# AURA FLOW — Market Structure V2

from engine.swings import detect_swings


def detect_market_structure(data, left=2, right=2):

    result = detect_swings(data, left, right)

    result["bos"] = None
    result["mss"] = None
    result["structure"] = None

    last_high = None
    last_low = None
    trend = None

    for i in range(len(result)):

        confirmed_index = i - right

        if confirmed_index >= 0:
            swing = result.iloc[confirmed_index]

            if swing["swing_high"]:
                last_high = swing["high"]

            if swing["swing_low"]:
                last_low = swing["low"]

        candle = result.iloc[i]

        bullish_break = (
            last_high is not None
            and candle["close"] > last_high
        )

        bearish_break = (
            last_low is not None
            and candle["close"] < last_low
        )

        if bullish_break:

            if trend == "BEARISH":
                result.at[result.index[i], "mss"] = "BULLISH"
                trend = "BULLISH"

            elif trend is None or trend == "BULLISH":
                result.at[result.index[i], "bos"] = "BULLISH"
                trend = "BULLISH"

            last_high = None

        elif bearish_break:

            if trend == "BULLISH":
                result.at[result.index[i], "mss"] = "BEARISH"
                trend = "BEARISH"

            elif trend is None or trend == "BEARISH":
                result.at[result.index[i], "bos"] = "BEARISH"
                trend = "BEARISH"

            last_low = None

        result.at[result.index[i], "structure"] = trend

    return result
