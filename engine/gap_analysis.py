# AURA FLOW — Market Gap Classification
# Version 1.4.0

import pandas as pd


NEW_YORK_TIMEZONE = "America/New_York"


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

    # Fermeture hebdomadaire : vendredi vers 17 h,
    # reprise dimanche vers 18 h, heure de New York.
    if (
        previous.weekday() == 4
        and previous.hour == 16
        and previous.minute >= 55
        and following.weekday() == 6
        and following.hour == 18
        and following.minute <= 15
    ):
        return "weekend_closure_candidate"

    # Fermeture quotidienne : environ 17 h à 18 h,
    # heure de New York.
    if (
        previous.date() == following.date()
        and previous.weekday() < 5
        and previous.hour == 16
        and previous.minute >= 55
        and following.hour == 18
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
