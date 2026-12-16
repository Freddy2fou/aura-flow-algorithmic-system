
# AURA FLOW — Historical Data Loader
# Version 3.0.0

import pandas as pd


REQUIRED_COLUMNS = [
    "time",
    "open",
    "high",
    "low",
    "close"
]


def load_market_data(file_path):
    """Charge, nettoie et vérifie les données historiques OHLC."""

    data = pd.read_csv(file_path)

    missing = [
        column for column in REQUIRED_COLUMNS
        if column not in data.columns
    ]

    if missing:
        raise ValueError(
            f"Colonnes manquantes : {missing}"
        )

    data["time"] = pd.to_datetime(
        data["time"],
        errors="coerce"
    )

    numeric_columns = [
        "open", "high", "low", "close"
    ]

    for column in numeric_columns:
        data[column] = pd.to_numeric(
            data[column],
            errors="coerce"
        )

    data = data.dropna(
        subset=REQUIRED_COLUMNS
    )

    data = data.sort_values("time")

    data = data.drop_duplicates(
        subset="time",
        keep="last"
    )

    invalid_candles = (
        (data["high"] < data["low"]) |
        (data["high"] < data["open"]) |
        (data["high"] < data["close"]) |
        (data["low"] > data["open"]) |
        (data["low"] > data["close"])
    )

    data = data.loc[~invalid_candles]

    data = data.reset_index(drop=True)

    if data.empty:
        raise ValueError(
            "Aucune bougie OHLC exploitable dans le fichier."
        )

    return data
