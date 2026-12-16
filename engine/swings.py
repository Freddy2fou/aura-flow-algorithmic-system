# AURA FLOW — Swing Detection

import pandas as pd


def detect_swings(data, left=2, right=2):

    required = ["high", "low"]

    if not all(col in data.columns for col in required):
        raise ValueError("Colonnes High/Low manquantes.")

    if left < 1 or right < 1:
        raise ValueError("left et right doivent être positifs.")

    result = data.copy()

    result["swing_high"] = False
    result["swing_low"] = False

    for i in range(left, len(result) - right):

        previous = result.iloc[i - left:i]
        following = result.iloc[i + 1:i + right + 1]

        high = result.iloc[i]["high"]
        low = result.iloc[i]["low"]

        # Sommet confirmé
        if (
            high > previous["high"].max()
            and high > following["high"].max()
        ):
            result.iloc[
                result.index.get_loc(result.index[i]),
                result.columns.get_loc("swing_high")
            ] = True

        # Creux confirmé
        if (
            low < previous["low"].min()
            and low < following["low"].min()
        ):
            result.iloc[
                result.index.get_loc(result.index[i]),
                result.columns.get_loc("swing_low")
            ] = True

    return result
