"""Historical entry schedule for AURA PRICE ACTION.

The selected windows were measured on raw HistData timestamps, which use
fixed UTC-5 (no daylight-saving adjustment). Keep this filter in that clock;
do not convert to New York DST or Côte d'Ivoire time before evaluating it.
"""
import pandas as pd


PRICE_ACTION_TIMEZONE = "HistData fixed UTC-5"

# Python weekday(): Monday=0 ... Sunday=6. Windows are [start, end).
ALLOWED_ENTRY_WINDOWS = {
    0: ((22, 23),),          # Monday
    1: ((0, 6),),            # Tuesday
    2: ((0, 6), (22, 23)),   # Wednesday
    3: ((22, 23),),          # Thursday
}


def is_price_action_entry_time(timestamp):
    """Return whether a naive HistData timestamp is inside a selected window."""
    value = pd.Timestamp(timestamp)
    if value.tzinfo is not None:
        raise ValueError(
            "AURA PRICE ACTION schedule expects naive raw HistData UTC-5 timestamps."
        )
    for start_hour, end_hour in ALLOWED_ENTRY_WINDOWS.get(value.weekday(), ()):
        if start_hour <= value.hour < end_hour:
            return True
    return False
