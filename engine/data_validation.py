# AURA FLOW — Data Validation

REQUIRED_COLUMNS = [
    "time",
    "open",
    "high",
    "low",
    "close"
]


def validate_market_data(data):

    errors = []

    # Vérifier les colonnes
    missing = [
        col for col in REQUIRED_COLUMNS
        if col not in data.columns
    ]

    if missing:
        errors.append(
            f"Colonnes manquantes : {missing}"
        )
        return {
            "valid": False,
            "errors": errors
        }

    if data.empty:
        errors.append("Aucune donnée disponible.")

    # Vérifier les valeurs manquantes
    if data[REQUIRED_COLUMNS].isnull().any().any():
        errors.append("Valeurs manquantes détectées.")

    # Vérifier les doublons temporels
    if data["time"].duplicated().any():
        errors.append("Horodatages en double.")

    # Vérifier la cohérence des bougies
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

    return {
        "valid": len(errors) == 0,
        "candles": len(data),
        "errors": errors
    }
