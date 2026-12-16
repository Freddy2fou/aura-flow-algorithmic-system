
# AURA FLOW — Multi-Timeframe Manager

import pandas as pd


TIMEFRAMES = {
    "H4": "4h",
    "M15": "15min",
    "M1": "1min"
}


def prepare_timeframe(data, timeframe):
    """
    Construit les bougies depuis les données M1.

    Les timestamps représentent l'ouverture des bougies.
    Seules les bougies M15/H4 entièrement terminées
    sont conservées.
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

    duration = pd.Timedelta(TIMEFRAMES[timeframe])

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

    result = result.dropna()

    # Une bougie est complète si sa fin
    # ne dépasse pas la fin de la dernière M1 disponible.
    last_m1_close = candles.index.max() + pd.Timedelta(minutes=1)

    result = result[
        result.index + duration <= last_m1_close
    ]

    return result.reset_index()


def prepare_all_timeframes(m1_data):

    return {
        "H4": prepare_timeframe(m1_data, "H4"),
        "M15": prepare_timeframe(m1_data, "M15"),
        "M1": prepare_timeframe(m1_data, "M1")
    }
