# AURA FLOW — Multi-Timeframe Manager

import pandas as pd


TIMEFRAMES = {
    "H4": "4h",
    "M15": "15min",
    "M1": "1min"
}


def prepare_timeframe(data, timeframe):
    """
    Transforme les données M1 en H4 ou M15.
    Les données doivent contenir :
    time, open, high, low, close.
    """

    if timeframe not in TIMEFRAMES:
        raise ValueError("Timeframe non reconnu.")

    required = ["time", "open", "high", "low", "close"]

    if not all(col in data.columns for col in required):
        raise ValueError("Colonnes OHLC manquantes.")

    candles = data.copy()

    candles["time"] = pd.to_datetime(candles["time"])
    candles = candles.sort_values("time")
    candles = candles.set_index("time")

    if timeframe == "M1":
        return candles.reset_index()

    result = candles.resample(
        TIMEFRAMES[timeframe],
        label="left",
        closed="left"
    ).agg({
        "open": "first",
        "high": "max",
        "low": "min",
        "close": "last"
    })

    result = result.dropna().reset_index()

    return result


def prepare_all_timeframes(m1_data):

    return {
        "H4": prepare_timeframe(m1_data, "H4"),
        "M15": prepare_timeframe(m1_data, "M15"),
        "M1": prepare_timeframe(m1_data, "M1")
    }
