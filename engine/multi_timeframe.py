
# AURA FLOW — Multi-Timeframe Manager
# Version 3.0.0 — New York H4 alignment

import pandas as pd


TIMEFRAMES = {
    "H4": "4h",
    "M15": "15min",
    "M1": "1min"
}

SOURCE_TIMEZONE = "Etc/GMT+5"
NEW_YORK_TIMEZONE = "America/New_York"


def prepare_timeframe(data, timeframe):
    """Construit les timeframes sans utiliser de données futures."""

    if timeframe not in TIMEFRAMES:
        raise ValueError("Timeframe non reconnu.")

    required = ["time", "open", "high", "low", "close"]

    if not all(col in data.columns for col in required):
        raise ValueError("Colonnes OHLC manquantes.")

    candles = data.copy()
    candles["time"] = pd.to_datetime(candles["time"])
    candles = candles.sort_values("time").set_index("time")

    if candles.empty:
        return candles.reset_index()

    if timeframe == "M1":
        return candles.reset_index()

    duration = pd.Timedelta(TIMEFRAMES[timeframe])

    if timeframe == "H4":
        # HistData utilise l'EST fixe UTC-5.
        source_index = candles.index.tz_localize(
            SOURCE_TIMEZONE,
            ambiguous="raise",
            nonexistent="raise"
        )

        ny_index = source_index.tz_convert(NEW_YORK_TIMEZONE)
        candles.index = ny_index

        result = candles.resample(
            "4h",
            origin="start_day",
            offset="18h",
            label="left",
            closed="left"
        ).agg({
            "open": "first",
            "high": "max",
            "low": "min",
            "close": "last"
        }).dropna()

        # Écarter la première bougie si les données
        # commencent au milieu de sa période.
        result = result[result.index >= candles.index.min()]

        last_m1_close = candles.index.max() + pd.Timedelta(minutes=1)

        result = result[
            result.index + duration <= last_m1_close
        ]

        # Restituer les horaires dans le fuseau source EST fixe.
        result.index = (
            result.index
            .tz_convert(SOURCE_TIMEZONE)
            .tz_localize(None)
        )

        return result.reset_index()

    result = candles.resample(
        "15min",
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
    """Utilise uniquement les données disponibles à la décision."""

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
