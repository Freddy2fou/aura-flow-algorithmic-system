
# AURA FLOW — Data Validation
# Version 3.0.0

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

    # 1. Vérifier les colonnes obligatoires
    missing = [
        col for col in REQUIRED_COLUMNS
        if col not in data.columns
    ]

    if missing:
        return {
            "valid": False,
            "candles": len(data),
            "errors": [f"Colonnes manquantes : {missing}"],
            "warnings": []
        }

    if data.empty:
        return {
            "valid": False,
            "candles": 0,
            "errors": ["Aucune donnée disponible."],
            "warnings": []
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
        # 4. Vérifier les prix positifs
        if (numeric <= 0).any().any():
            errors.append(
                "Prix nuls ou négatifs détectés."
            )

        # 5. Vérifier la cohérence des bougies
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

    # 6. Détecter les interruptions temporelles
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
