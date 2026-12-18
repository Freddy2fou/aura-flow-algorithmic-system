# AURA FLOW — Swing Detection

import numpy as np
import pandas as pd
from numpy.lib.stride_tricks import sliding_window_view


def detect_swings(data, left=2, right=2):
    required = ["high", "low"]

    if not all(col in data.columns for col in required):
        raise ValueError("Colonnes High/Low manquantes.")

    if left < 1 or right < 1:
        raise ValueError("left et right doivent être positifs.")

    result = data.copy()
    size = len(result)
    swing_high = np.zeros(size, dtype=bool)
    swing_low = np.zeros(size, dtype=bool)

    window_size = left + right + 1
    if size >= window_size:
        highs = pd.to_numeric(result["high"], errors="coerce").to_numpy(dtype=float)
        lows = pd.to_numeric(result["low"], errors="coerce").to_numpy(dtype=float)

        high_windows = sliding_window_view(highs, window_size)
        low_windows = sliding_window_view(lows, window_size)

        centers_high = high_windows[:, left]
        centers_low = low_windows[:, left]

        valid_high = (
            (centers_high > high_windows[:, :left].max(axis=1))
            & (centers_high > high_windows[:, left + 1:].max(axis=1))
        )
        valid_low = (
            (centers_low < low_windows[:, :left].min(axis=1))
            & (centers_low < low_windows[:, left + 1:].min(axis=1))
        )

        start = left
        stop = size - right
        swing_high[start:stop] = valid_high
        swing_low[start:stop] = valid_low

    result["swing_high"] = swing_high
    result["swing_low"] = swing_low
    return result
