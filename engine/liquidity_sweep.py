# AURA FLOW — Liquidity Sweep

import pandas as pd


def detect_liquidity_sweeps(data, swing_lookback=2):

    result = data.copy()

    result["liquidity_sweep"] = None
    result["swept_level"] = None

    for i in range(swing_lookback, len(result)):

        previous = result.iloc[:i]

        previous_high = previous["high"].max()
        previous_low = previous["low"].min()

        candle = result.iloc[i]

        # Prise de liquidité au-dessus d'un High
        if (
            candle["high"] > previous_high
            and candle["close"] < previous_high
        ):
            result.at[result.index[i], "liquidity_sweep"] = "BUY_SIDE"

            result.at[result.index[i], "swept_level"] = previous_high

        # Prise de liquidité sous un Low
        elif (
            candle["low"] < previous_low
            and candle["close"] > previous_low
        ):
            result.at[result.index[i], "liquidity_sweep"] = "SELL_SIDE"

            result.at[result.index[i], "swept_level"] = previous_low

    return result
