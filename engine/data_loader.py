
# AURA FLOW — Historical Data Loader
# Version 2.0.0

import pandas as pd


REQUIRED_COLUMNS = [
    "time",
    "open",
    "high",
    "low",
    "close"
]


def load_market_data(file_path):
    """Charge et nettoie les données historiques OHLC."""

    data = pd.read_csv(file_path)

    missing = [
        column for column in REQUIRED_COLUMNS
        if column not in data.columns
    ]

    if missing:
        raise ValueError(
            f"Colonnes manquantes : {missing}"
        )

    # Conversion des dates
    data["time"] = pd.to_datetime(
        data["time"],
        errors="coerce"
    )

    # Conversion des prix
    numeric_columns = [
        "open", "high", "low", "close"
    ]

    for column in numeric_columns:
        data[column] = pd.to_numeric(
            data[column],
            errors="coerce"
        )

    # Supprimer les lignes inexploitables
    data = data.dropna(
        subset=REQUIRED_COLUMNS
    )

    # Trier chronologiquement
    data = data.sort_values("time")

    # Supprimer les doublons
    data = data.drop_duplicates(
        subset="time",
        keep="last"
    )

    # Vérifier la cohérence OHLC
    invalid_candles = (
        (data["high"] < data["low"]) |
        (data["high"] < data["open"]) |
        (data["high"] < data["close"]) |
        (data["low"] > data["open"]) |
        (data["low"] > data["close"])
    )

    data = data.loc[~invalid_candles]

    return data.reset_index(drop=True)
