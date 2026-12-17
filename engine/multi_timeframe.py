
# AURA FLOW — Multi-Timeframe Manager V2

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
    Seules les bougies terminées sont conservées.
    """

    if timeframe not in TIMEFRAMES:
        raise ValueError("Timeframe non reconnu.")

    required = ["time", "open", "high", "low", "close"]

    if not all(col in data.columns for col in required):
        raise ValueError("Colonnes OHLC manquantes.")

    candles = data.copy()
    candles["time"] = pd.to_datetime(candles["time"])
    candles = candles.sort_values("time").set_index("time")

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
    }).dropna()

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


def prepare_timeframes_at(m1_data, current_time):
    """
    Prépare les timeframes uniquement avec les données
    disponibles à l'instant de la décision M1.
    """

    if "time" not in m1_data.columns:
        raise ValueError("Colonne time manquante.")

    candles = m1_data.copy()
    candles["time"] = pd.to_datetime(candles["time"])

    decision_time = pd.to_datetime(current_time)

    available_data = candles[
        candles["time"] <= decision_time
    ].copy()

    if available_data.empty:
        raise ValueError("Aucune donnée disponible à cet instant.")

    return prepare_all_timeframes(available_data)
