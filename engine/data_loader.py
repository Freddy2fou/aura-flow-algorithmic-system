
# AURA FLOW — Historical Data Loader
# Version 5.0.0 — HistData + MT5 compatible
# HistData timestamps are fixed EST (UTC-5), without daylight-saving adjustments.
# Keep source timestamps naive; do not apply New York DST conversion during loading.

import pandas as pd


REQUIRED_COLUMNS = ["time", "open", "high", "low", "close"]

HISTDATA_COLUMNS = [
    "date", "time", "open", "high",
    "low", "close", "volume"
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


def normalize_name(column):
    name = str(column).strip().lower()
    name = name.replace("<", "").replace(">", "")
    return name.replace(" ", "_")


def load_market_data(file_path, return_report=False):
    """Charge les CSV HistData/MT5; optionnellement renvoie le bilan de nettoyage."""

    # Detect the separator from the first physical line. MT5 exports
    # are commonly tab-separated, while Dukascopy/HistData use commas.
    # Explicit detection is more reliable than pandas' CSV sniffer for
    # angle-bracket MT5 headers and headerless HistData files.
    with open(file_path, "r", encoding="utf-8-sig", newline="") as source:
        first_line = source.readline()
    separators = [",", "\t", ";"]
    separator = max(separators, key=lambda item: first_line.count(item))
    if first_line.count(separator) == 0:
        separator = ","
    raw = pd.read_csv(
        file_path,
        sep=separator,
        header=None,
        encoding="utf-8-sig"
    )

    if raw.empty:
        raise ValueError("Le fichier CSV est vide.")

    first_row = [normalize_name(x) for x in raw.iloc[0].tolist()]
    known_names = set(ALIASES)

    has_header = any(name in known_names for name in first_row)

    if has_header:
        raw.columns = first_row
        data = raw.iloc[1:].copy()
    else:
        if len(raw.columns) != 7:
            raise ValueError(
                "CSV sans en-tête non reconnu : "
                "7 colonnes Date, Time, Open, High, Low, Close, Volume attendues."
            )
        raw.columns = HISTDATA_COLUMNS
        data = raw.copy()

    normalized = {
        column: ALIASES.get(normalize_name(column), normalize_name(column))
        for column in data.columns
    }
    data = data.rename(columns=normalized)

    if "date" in data.columns and "time" in data.columns:
        date_values = data["date"].astype(str).str.strip()
        time_values = data["time"].astype(str).str.strip()

        data["time"] = pd.to_datetime(
            date_values + " " + time_values,
            format="mixed",
            errors="coerce"
        )
        data = data.drop(columns=["date"])

    elif "date" in data.columns:
        data = data.rename(columns={"date": "time"})

    missing = [
        column for column in REQUIRED_COLUMNS
        if column not in data.columns
    ]

    if missing:
        raise ValueError(f"Colonnes manquantes : {missing}")

    # Dukascopy timestamps are Unix epoch milliseconds in UTC.
    # Other supported sources use readable date/time strings.
    time_values = data["time"]
    numeric_time = pd.to_numeric(time_values, errors="coerce")
    if (
        not pd.api.types.is_datetime64_any_dtype(time_values)
        and numeric_time.notna().all()
        and len(numeric_time)
        and numeric_time.abs().median() >= 1e11
    ):
        data["time"] = pd.to_datetime(
            numeric_time,
            unit="ms",
            utc=True,
            errors="coerce"
        ).dt.tz_localize(None)
    else:
        data["time"] = pd.to_datetime(
            time_values,
            format="mixed",
            errors="coerce"
        )

    rows_read = len(data)
    report = {"rows_read": rows_read}

    numeric_columns = ["open", "high", "low", "close"]

    for column in numeric_columns:
        data[column] = pd.to_numeric(
            data[column],
            errors="coerce"
        )

    for column in ["volume", "tick_volume", "spread"]:
        if column in data.columns:
            data[column] = pd.to_numeric(
                data[column],
                errors="coerce"
            )

    valid_required = data[REQUIRED_COLUMNS].notna().all(axis=1)
    report["rows_missing_or_unparseable"] = int((~valid_required).sum())
    data = data.loc[valid_required].copy()

    import numpy as np
    finite_mask = pd.Series(
        np.isfinite(data[numeric_columns].to_numpy(dtype=float)).all(axis=1),
        index=data.index
    )
    report["rows_non_finite_ohlc"] = int((~finite_mask).sum())
    data = data.loc[finite_mask].copy()

    positive_mask = (data[numeric_columns] > 0).all(axis=1)
    report["rows_non_positive_ohlc"] = int((~positive_mask).sum())
    data = data.loc[positive_mask].copy()

    invalid = (
        (data["high"] < data["low"]) |
        (data["high"] < data["open"]) |
        (data["high"] < data["close"]) |
        (data["low"] > data["open"]) |
        (data["low"] > data["close"])
    )

    report["rows_incoherent_ohlc"] = int(invalid.sum())
    data = data.loc[~invalid].copy()

    # Supprimer les lignes strictement identiques.
    before = len(data)
    data = data.drop_duplicates()
    report["exact_duplicate_rows"] = before - len(data)

    # Trier chronologiquement puis conserver une seule bougie
    # par horodatage, comme dans les anciens tests du projet.
    data = data.sort_values("time")
    before = len(data)
    data = data.drop_duplicates(subset="time", keep="last")
    report["duplicate_timestamp_rows"] = before - len(data)

    data = data.reset_index(drop=True)

    if data.empty:
        raise ValueError(
            "Aucune bougie OHLC exploitable dans le fichier."
        )

    report["rows_loaded"] = len(data)
    report["rows_removed_total"] = rows_read - len(data)
    if return_report:
        return data, report
    return data
