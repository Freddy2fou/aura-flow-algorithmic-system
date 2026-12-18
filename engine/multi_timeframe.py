
# AURA FLOW — Multi-Timeframe Manager
# Version 4.0.0 — Complete candle validation

import pandas as pd


TIMEFRAMES = {
    "H4": "4h",
    "M15": "15min",
    "M1": "1min"
}

SOURCE_TIMEZONE = "Etc/GMT+5"
NEW_YORK_TIMEZONE = "America/New_York"


def prepare_timeframe(data, timeframe):
    """Construit uniquement les bougies complètes."""

    if timeframe not in TIMEFRAMES:
        raise ValueError("Timeframe non reconnu.")

    required = ["time", "open", "high", "low", "close"]

    if not all(col in data.columns for col in required):
        raise ValueError("Colonnes OHLC manquantes.")

    candles = data.copy()
    candles["time"] = pd.to_datetime(candles["time"])
    candles = candles.sort_values("time")
    candles = candles.set_index("time")

    candles = candles[
        ~candles.index.duplicated(keep="last")
    ]

    if candles.empty:
        return candles.reset_index()

    if timeframe == "M1":
        return candles.reset_index()

    if timeframe == "H4":
        source_index = candles.index.tz_localize(
            SOURCE_TIMEZONE,
            ambiguous="raise",
            nonexistent="raise"
        )

        candles.index = source_index.tz_convert(
            NEW_YORK_TIMEZONE
        )

        rule = "4h"
        expected_minutes = 240

        aggregated = candles.resample(
            rule,
            origin="start_day",
            offset="18h",
            label="left",
            closed="left"
        ).agg({
            "open": "first",
            "high": "max",
            "low": "min",
            "close": "last"
        })

        counts = candles["close"].resample(
            rule,
            origin="start_day",
            offset="18h",
            label="left",
            closed="left"
        ).count()

        result = aggregated[counts == expected_minutes].dropna()

        result = result[
            result.index >= candles.index.min()
        ]

        last_m1_close = (
            candles.index.max() + pd.Timedelta(minutes=1)
        )

        result = result[
            result.index + pd.Timedelta(hours=4)
            <= last_m1_close
        ]

        result.index = (
            result.index
            .tz_convert(SOURCE_TIMEZONE)
            .tz_localize(None)
        )

        return result.reset_index()

    rule = "15min"
    expected_minutes = 15

    aggregated = candles.resample(
        rule,
        label="left",
        closed="left"
    ).agg({
        "open": "first",
        "high": "max",
        "low": "min",
        "close": "last"
    })

    counts = candles["close"].resample(
        rule,
        label="left",
        closed="left"
    ).count()

    result = aggregated[counts == expected_minutes].dropna()

    last_m1_close = (
        candles.index.max() + pd.Timedelta(minutes=1)
    )

    result = result[
        result.index + pd.Timedelta(minutes=15)
        <= last_m1_close
    ]

    return result.reset_index()


def prepare_all_timeframes(m1_data):
    return {
        "H4": prepare_timeframe(m1_data, "H4"),
        "M15": prepare_timeframe(m1_data, "M15"),
        "M1": prepare_timeframe(m1_data, "M1")
    }


def prepare_timeframes_at(
    m1_data,
    current_time,
    prepared_timeframes=None
):
    """Retourne les seules bougies disponibles à l'instant de décision.

    Les timeframes peuvent être pré-calculés une seule fois pour éviter
    de recalculer tout l'historique à chaque minute du backtest.
    """

    if "time" not in m1_data.columns:
        raise ValueError("Colonne time manquante.")

    decision_time = pd.to_datetime(current_time)
    available_close = decision_time + pd.Timedelta(minutes=1)

    if prepared_timeframes is not None:
        h4 = prepared_timeframes["H4"].copy()
        m15 = prepared_timeframes["M15"].copy()
        m1 = prepared_timeframes["M1"].copy()

        h4["time"] = pd.to_datetime(h4["time"])
        m15["time"] = pd.to_datetime(m15["time"])
        m1["time"] = pd.to_datetime(m1["time"])

        return {
            "H4": h4[
                h4["time"] + pd.Timedelta(hours=4)
                <= available_close
            ].reset_index(drop=True),
            "M15": m15[
                m15["time"] + pd.Timedelta(minutes=15)
                <= available_close
            ].reset_index(drop=True),
            "M1": m1[
                m1["time"] <= decision_time
            ].reset_index(drop=True)
        }

    candles = m1_data.copy()
    candles["time"] = pd.to_datetime(candles["time"])

    available_data = candles[
        candles["time"] <= decision_time
    ].copy()

    if available_data.empty:
        raise ValueError("Aucune donnée disponible à cet instant.")

    return prepare_all_timeframes(available_data)
