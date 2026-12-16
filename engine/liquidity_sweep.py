
# AURA FLOW — Liquidity Sweep
# Version 2.0.0

from engine.swings import detect_swings


def detect_liquidity_sweeps(data, swing_lookback=2):

    required = ["high", "low", "close"]

    if not all(column in data.columns for column in required):
        raise ValueError("Colonnes High/Low/Close manquantes.")

    if swing_lookback < 1:
        raise ValueError("swing_lookback doit être positif.")

    result = detect_swings(
        data,
        left=swing_lookback,
        right=swing_lookback
    )

    result["liquidity_sweep"] = None
    result["swept_level"] = None

    last_swing_high = None
    last_swing_low = None

    for i in range(len(result)):

        # Les swings précédents sont déjà confirmés.
        # Le swing de la bougie actuelle n'est pas utilisé.
        if i > 0:

            previous = result.iloc[i - 1]

            if previous["swing_high"]:
                last_swing_high = previous["high"]

            if previous["swing_low"]:
                last_swing_low = previous["low"]

        candle = result.iloc[i]

        swept_high = (
            last_swing_high is not None
            and candle["high"] > last_swing_high
            and candle["close"] < last_swing_high
        )

        swept_low = (
            last_swing_low is not None
            and candle["low"] < last_swing_low
            and candle["close"] > last_swing_low
        )

        if swept_high and swept_low:

            result.at[
                result.index[i], "liquidity_sweep"
            ] = "BOTH_SIDES"

        elif swept_high:

            result.at[
                result.index[i], "liquidity_sweep"
            ] = "BUY_SIDE"

            result.at[
                result.index[i], "swept_level"
            ] = last_swing_high

        elif swept_low:

            result.at[
                result.index[i], "liquidity_sweep"
            ] = "SELL_SIDE"

            result.at[
                result.index[i], "swept_level"
            ] = last_swing_low

    return result
