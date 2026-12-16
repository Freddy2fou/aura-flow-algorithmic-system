
# AURA FLOW — Historical Data Loader
# Version 4.0.0

import pandas as pd


REQUIRED_COLUMNS = [
    "time",
    "open",
    "high",
    "low",
    "close"
]


ALIASES = {
    "datetime": "time",
    "timestamp": "time",
    "date_time": "time",
    "date": "date",
    "time": "time",
    "open": "open",
    "high": "high",
    "low": "low",
    "close": "close",
    "tick_volume": "tick_volume",
    "tickvol": "tick_volume",
    "volume": "volume",
    "spread": "spread"
}


def load_market_data(file_path):
    """Charge et nettoie les historiques CSV, notamment MT5."""

    data = pd.read_csv(
        file_path,
        sep=None,
        engine="python",
        encoding="utf-8-sig"
    )

    # Normalisation des noms de colonnes
    normalized = {}

    for column in data.columns:
        name = str(column).strip().lower()
        name = name.replace("<", "").replace(">", "")
        name = name.replace(" ", "_")

        normalized[column] = ALIASES.get(name, name)

    data = data.rename(columns=normalized)

    # Assemblage de Date et Time si nécessaire
    if "date" in data.columns and "time" in data.columns:
        dates = data["date"].astype(str).str.strip()
        times = data["time"].astype(str).str.strip()

        data["time"] = pd.to_datetime(
            dates + " " + times,
            errors="coerce"
        )

        data = data.drop(columns=["date"])

    elif "date" in data.columns:
        data = data.rename(columns={"date": "time"})

    # Vérification des colonnes obligatoires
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

    # Conversion du volume si disponible
    if "tick_volume" in data.columns:
        data["tick_volume"] = pd.to_numeric(
            data["tick_volume"],
            errors="coerce"
        )

    # Nettoyage
    data = data.dropna(subset=REQUIRED_COLUMNS)

    data = data.sort_values("time")

    data = data.drop_duplicates(
        subset="time",
        keep="last"
    )

    # Vérification de la cohérence OHLC
    invalid = (
        (data["high"] < data["low"]) |
        (data["high"] < data["open"]) |
        (data["high"] < data["close"]) |
        (data["low"] > data["open"]) |
        (data["low"] > data["close"])
    )

    data = data.loc[~invalid]

    data = data.reset_index(drop=True)

    if data.empty:
        raise ValueError(
            "Aucune bougie OHLC exploitable dans le fichier."
        )

    return data
