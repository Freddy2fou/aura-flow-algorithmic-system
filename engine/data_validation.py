
# AURA FLOW — Data Validation
# Version 2.0.0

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

    # 1. Vérifier les colonnes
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
        return {
            "valid": False,
            "candles": 0,
            "errors": errors,
            "warnings": warnings
        }

    # 2. Vérifier les dates
    timestamps = pd.to_datetime(
        data["time"],
        errors="coerce"
    )

    if timestamps.isnull().any():
        errors.append("Dates invalides ou manquantes.")

    elif timestamps.duplicated().any():
        errors.append("Horodatages en double.")

    # 3. Vérifier les prix numériques
    numeric = data[
        ["open", "high", "low", "close"]
    ].apply(pd.to_numeric, errors="coerce")

    if numeric.isnull().any().any():
        errors.append(
            "Prix manquants ou valeurs OHLC non numériques."
        )

    else:
        # 4. Vérifier la cohérence des bougies
        invalid_high = (
            numeric["high"]
            < numeric[["open", "close"]].max(axis=1)
        )

        invalid_low = (
            numeric["low"]
            > numeric[["open", "close"]].min(axis=1)
        )

        invalid_range = (
            numeric["high"] < numeric["low"]
        )

        if invalid_high.any():
            errors.append("Bougies avec un High incorrect.")

        if invalid_low.any():
            errors.append("Bougies avec un Low incorrect.")

        if invalid_range.any():
            errors.append("Bougies avec une amplitude incorrecte.")

    # 5. Détecter les interruptions temporelles
    valid_times = timestamps.dropna().sort_values()

    gaps = valid_times.diff().dropna()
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
