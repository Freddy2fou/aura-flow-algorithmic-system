
# AURA FLOW — Data Validation
# Version 4.0.0

import numpy as np
import pandas as pd


REQUIRED_COLUMNS = [
    "time", "open", "high", "low", "close"
]


def validate_market_data(data):
    errors = []
    warnings = []
    gap_report = {
        "gap_count": 0,
        "missing_minutes": 0,
        "longest_gap_minutes": 0,
        "longest_gap_start": None,
        "longest_gap_end": None
    }

    missing = [
        col for col in REQUIRED_COLUMNS
        if col not in data.columns
    ]

    if missing:
        return {
            "valid": False,
            "candles": len(data),
            "errors": [f"Colonnes manquantes : {missing}"],
            "warnings": warnings,
            "gap_report": gap_report
        }

    if data.empty:
        return {
            "valid": False,
            "candles": 0,
            "errors": ["Aucune donnée disponible."],
            "warnings": warnings,
            "gap_report": gap_report
        }

    timestamps = pd.to_datetime(data["time"], errors="coerce")

    if timestamps.isnull().any():
        errors.append("Dates invalides ou manquantes.")
    else:
        if timestamps.duplicated().any():
            errors.append("Horodatages en double.")

        if not timestamps.is_monotonic_increasing:
            errors.append("Les données ne sont pas chronologiques.")

        if not timestamps.dt.second.eq(0).all():
            warnings.append(
                "Certains horodatages ne sont pas alignés sur une minute."
            )

        gaps = timestamps.sort_values().diff().dropna()
        gaps = gaps[gaps > pd.Timedelta(minutes=1)]

        if not gaps.empty:
            gap_report["gap_count"] = int(len(gaps))

            missing_minutes = (
                gaps.dt.total_seconds() / 60 - 1
            ).clip(lower=0)

            gap_report["missing_minutes"] = int(
                missing_minutes.sum()
            )

            longest_index = gaps.idxmax()
            longest = gaps.loc[longest_index]

            gap_report["longest_gap_minutes"] = int(
                longest.total_seconds() / 60
            )

            gap_report["longest_gap_end"] = str(
                timestamps.loc[longest_index]
            )

            gap_report["longest_gap_start"] = str(
                timestamps.loc[longest_index]
                - longest
            )

            warnings.append(
                f"{len(gaps)} interruption(s) détectée(s), "
                f"{gap_report['missing_minutes']} minute(s) absente(s). "
                f"Interruption maximale : "
                f"{gap_report['longest_gap_minutes']} minutes."
            )

    numeric = data[
        ["open", "high", "low", "close"]
    ].apply(pd.to_numeric, errors="coerce")

    if numeric.isnull().any().any():
        errors.append(
            "Prix manquants ou valeurs OHLC non numériques."
        )
    elif not np.isfinite(numeric.to_numpy(dtype=float)).all():
        errors.append("Valeurs OHLC infinies ou non finies détectées.")
    else:
        if (numeric <= 0).any().any():
            errors.append("Prix nuls ou négatifs détectés.")

        if (
            numeric["high"]
            < numeric[["open", "close"]].max(axis=1)
        ).any():
            errors.append("Bougies avec un High incorrect.")

        if (
            numeric["low"]
            > numeric[["open", "close"]].min(axis=1)
        ).any():
            errors.append("Bougies avec un Low incorrect.")

        if (
            numeric["high"] < numeric["low"]
        ).any():
            errors.append("Bougies avec une amplitude incorrecte.")

    return {
        "valid": len(errors) == 0,
        "candles": len(data),
        "errors": errors,
        "warnings": warnings,
        "gap_report": gap_report
    }
