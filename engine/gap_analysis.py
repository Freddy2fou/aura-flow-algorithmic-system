# AURA FLOW — Market Gap Classification
# Version 1.5.0

import pandas as pd


NEW_YORK_TIMEZONE = "America/New_York"

# Cross-reference only: CME's published 2025 U.S. holiday calendar.
# These dates are NOT proof that the XAUUSD OTC feed was closed.
US_HOLIDAY_CALENDAR_2025 = {
    "2025-01-20": "MLK Day",
    "2025-02-17": "Presidents' Day",
    "2025-04-18": "Good Friday",
    "2025-05-26": "Memorial Day",
    "2025-06-19": "Juneteenth",
    "2025-07-04": "Independence Day",
    "2025-09-01": "Labor Day",
    "2025-11-27": "Thanksgiving",
    "2025-11-28": "Thanksgiving Friday",
    "2025-12-25": "Christmas"
}


def holiday_calendar_overlap(start_timestamp, end_timestamp):
    """Return calendar dates overlapping a gap; never changes its classification."""
    start = pd.Timestamp(start_timestamp).date()
    end = pd.Timestamp(end_timestamp).date()

    if end < start:
        return ""

    matches = []
    for day, label in US_HOLIDAY_CALENDAR_2025.items():
        holiday = pd.Timestamp(day).date()
        if start <= holiday <= end:
            matches.append(label)

    return "; ".join(matches)


def to_new_york(timestamp):
    value = pd.Timestamp(timestamp)

    # Les timestamps sans fuseau sont déjà des heures locales HistData :
    # on conserve leur heure murale, sans leur appliquer un décalage DST.
    if value.tzinfo is None:
        return value

    # Les timestamps explicitement zonés sont convertis en heure de New York.
    return value.tz_convert(NEW_YORK_TIMEZONE)


def classify_gap(previous_timestamp, next_timestamp):
    previous = to_new_york(previous_timestamp)
    following = to_new_york(next_timestamp)

    if following <= previous:
        return "data_gap"

    if following - previous <= pd.Timedelta(minutes=1):
        return "no_gap"

    # Horaires de fermeture hebdomadaire observés dans le CSV.
    if (
        previous.weekday() == 4
        and previous.hour in (15, 16)
        and previous.minute >= 55
        and following.weekday() == 6
        and following.hour in (17, 18)
        and following.minute <= 15
    ):
        return "weekend_closure_candidate"

    # Deux horaires quotidiens récurrents sont présents dans le CSV 2025.
    daily_schedule = (
        (previous.hour == 16 and following.hour == 18)
        or (previous.hour == 15 and following.hour == 17)
    )
    if (
        previous.date() == following.date()
        and previous.weekday() < 5
        and daily_schedule
        and previous.minute >= 55
        and following.minute <= 15
    ):
        return "daily_closure_candidate"

    return "data_gap"


def analyze_gaps(data):
    if "time" not in data.columns:
        raise ValueError("Colonne time manquante.")

    timestamps = pd.to_datetime(data["time"], errors="coerce")

    if timestamps.isnull().any():
        raise ValueError("Horodatages invalides.")

    timestamps = timestamps.sort_values().reset_index(drop=True)
    results = []

    for index in range(1, len(timestamps)):
        previous = timestamps.iloc[index - 1]
        following = timestamps.iloc[index]

        if following - previous <= pd.Timedelta(minutes=1):
            continue

        classification = classify_gap(previous, following)

        results.append({
            "start": str(previous),
            "end": str(following),
            "duration_minutes": int(
                (following - previous).total_seconds() / 60
            ),
            "classification": classification
        })

    return results
