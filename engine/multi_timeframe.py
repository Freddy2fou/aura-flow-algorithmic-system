
# AURA FLOW — Multi-Timeframe Manager
# Version 4.0.0 — Complete candle validation

import time

import pandas as pd

from engine.market_structure import detect_market_structure
from engine.progress import report_progress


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


def prepare_m1_structure(m1_data):
    """Calcule la structure M1 séparément sur chaque segment sans trou."""
    if m1_data.empty:
        return detect_market_structure(m1_data)

    timestamps = pd.to_datetime(m1_data["time"])
    gap_starts = (
        timestamps.diff() > pd.Timedelta(minutes=1)
    ).to_numpy().nonzero()[0].tolist()

    boundaries = [0] + gap_starts + [len(m1_data)]
    segments = []

    total_segments = len(boundaries) - 1
    preparation_started = time.monotonic()
    processed = 0

    for segment_id, (start, end) in enumerate(
        zip(boundaries[:-1], boundaries[1:])
    ):
        segment = m1_data.iloc[start:end]
        if not segment.empty:
            segment_started = time.monotonic()
            report_progress(
                f"Structure M1 — segment {segment_id + 1}/{total_segments} "
                f"({len(segment)} bougies), début.",
            )
            structured = detect_market_structure(segment)
            structured["structure_segment"] = segment_id
            segments.append(structured)
            processed += len(segment)
            report_progress(
                f"Structure M1 — segment {segment_id + 1}/{total_segments} "
                f"terminé en {time.monotonic() - segment_started:.1f}s "
                f"({processed}/{len(m1_data)} bougies cumulées).",
            )

    report_progress(
        f"Structure M1 terminée : {processed}/{len(m1_data)} bougies, "
        f"{total_segments} segments, "
        f"{time.monotonic() - preparation_started:.1f}s."
    )
    return pd.concat(segments).sort_index()


def prepare_all_timeframes(m1_data):
    m1 = prepare_timeframe(m1_data, "M1")
    h4 = prepare_timeframe(m1_data, "H4")
    m15 = prepare_timeframe(m1_data, "M15")
    # Precompute structure once per timeframe. detect_market_structure only
    # confirms a pivot after its right-hand candles, so slicing this result at
    # a decision timestamp is identical to calculating structure on that
    # closed-candle prefix. This changes computation reuse, not strategy rules.
    return {
        "H4": h4,
        "H4_STRUCTURED": detect_market_structure(h4),
        "M15": m15,
        "M15_STRUCTURED": detect_market_structure(m15),
        "M1": m1,
        "M1_STRUCTURED": prepare_m1_structure(m1)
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
        # Les index temporels sont deja tries : searchsorted donne la borne
        # de chaque timeframe en O(log n), sans recopier tout l'historique.
        h4 = prepared_timeframes["H4"]
        h4_structured = prepared_timeframes.get("H4_STRUCTURED", h4)
        m15 = prepared_timeframes["M15"]
        m15_structured = prepared_timeframes.get("M15_STRUCTURED", m15)
        m1 = prepared_timeframes["M1"]
        m1_structured = prepared_timeframes.get("M1_STRUCTURED", m1)

        h4_end = h4["time"].searchsorted(
            available_close - pd.Timedelta(hours=4),
            side="right"
        )
        m15_end = m15["time"].searchsorted(
            available_close - pd.Timedelta(minutes=15),
            side="right"
        )
        m1_end = m1["time"].searchsorted(
            decision_time,
            side="right"
        )

        return {
            "H4": h4_structured.iloc[:h4_end],
            "M15": m15_structured.iloc[:m15_end],
            "M1": m1.iloc[:m1_end],
            "M1_STRUCTURED": m1_structured.iloc[:m1_end]
        }

    candles = m1_data.copy()
    candles["time"] = pd.to_datetime(candles["time"])

    available_data = candles[
        candles["time"] <= decision_time
    ].copy()

    if available_data.empty:
        raise ValueError("Aucune donnée disponible à cet instant.")

    return prepare_all_timeframes(available_data)
