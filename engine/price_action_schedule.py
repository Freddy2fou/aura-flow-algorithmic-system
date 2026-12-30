"""Côte d'Ivoire entry schedule for AURA PRICE ACTION.

The engine receives naive timestamps on the raw HistData fixed UTC-5 clock.
Convert them to Côte d'Ivoire time (UTC) before applying the user's windows.
"""
import pandas as pd


PRICE_ACTION_TIMEZONE = "Côte d'Ivoire (UTC)"
HISTDATA_UTC_OFFSET_HOURS = -5

# Python weekday(): Monday=0 ... Sunday=6. Windows are [start, end), in CI time.
ALLOWED_ENTRY_WINDOWS = {
    0: ((22, 23),),          # Monday 22:00-23:00
    1: ((0, 6),),            # Tuesday 00:00-06:00
    2: ((0, 6), (22, 23)),   # Wednesday 00:00-06:00 and 22:00-23:00
    3: ((22, 23),),          # Thursday 22:00-23:00
}


def is_price_action_entry_time(timestamp):
    """Return whether a naive HistData timestamp falls in a CI entry window."""
    value = pd.Timestamp(timestamp)
    if value.tzinfo is not None:
        raise ValueError(
            "AURA PRICE ACTION schedule expects naive raw HistData UTC-5 timestamps."
        )

    # UTC-5 -> UTC (Côte d'Ivoire): +5 hours. This also correctly
    # rolls weekday boundaries for the Tuesday/Wednesday/Thursday windows.
    cote_ivoire_time = value + pd.Timedelta(hours=-HISTDATA_UTC_OFFSET_HOURS)
    for start_hour, end_hour in ALLOWED_ENTRY_WINDOWS.get(
        cote_ivoire_time.weekday(), ()
    ):
        if start_hour <= cote_ivoire_time.hour < end_hour:
            return True
    return False
