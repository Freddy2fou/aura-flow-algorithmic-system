
# AURA FLOW — Data Validation

import pandas as pd


REQUIRED_COLUMNS = [
    "time",
    "open",
    "high",
    "low",
    "close"
]


def validate_market_data(data):

    errors = []
    warnings = []

    missing = [
        col for col in REQUIRED_COLUMNS
        if col not in data.columns
    ]

    if missing:
        errors.append(f"Colonnes manquantes : {missing}")
        return {
            "valid": False,
            "errors": errors,
            "warnings": warnings
        }

    if data.empty:
        errors.append("Aucune donnée disponible.")

    if data[REQUIRED_COLUMNS].isnull().any().any():
        errors.append("Valeurs manquantes détectées.")

    if data["time"].duplicated().any():
        errors.append("Horodatages en double.")

    invalid_high = (
        data["high"] < data[["open", "close"]].max(axis=1)
    )

    invalid_low = (
        data["low"] > data[["open", "close"]].min(axis=1)
    )

    invalid_range = data["high"] < data["low"]

    if invalid_high.any():
        errors.append("Bougies avec un High incorrect.")

    if invalid_low.any():
        errors.append("Bougies avec un Low incorrect.")

    if invalid_range.any():
        errors.append("Bougies avec une amplitude incorrecte.")

    # Détecter les interruptions dans les données M1
    if not data.empty and not data["time"].isnull().any():
        timestamps = pd.to_datetime(
            data["time"],
            errors="coerce"
        ).dropna().sort_values()

        gaps = timestamps.diff().dropna()
        gaps = gaps[gaps > pd.Timedelta(minutes=1)]

        if not gaps.empty:
            warnings.append(
                f"{len(gaps)} interruption(s) temporelle(s) détectée(s). "
                "Vérifier les horaires de marché avant le backtest."
            )

    return {
        "valid": len(errors) == 0,
        "candles": len(data),
        "errors": errors,
        "warnings": warnings
    }
