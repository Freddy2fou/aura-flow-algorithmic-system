"""AURA FLOW — confirmation d'une réaction sur zone H4 clôturée.

Le résultat est mis en cache sur l'historique H4 clôturé exact. Le cache est
borné à une entrée : le backtest chronologique réutilise ainsi le même calcul
pour les nombreuses décisions M1 comprises dans une même bougie H4.
"""
from copy import deepcopy

import pandas as pd

from engine.h4_zones import detect_h4_zones


_REACTION_CACHE_KEY = None
_REACTION_CACHE_VALUE = None


def reset_h4_reaction_cache():
    """Réinitialise le cache, notamment entre deux backtests."""
    global _REACTION_CACHE_KEY, _REACTION_CACHE_VALUE
    _REACTION_CACHE_KEY = None
    _REACTION_CACHE_VALUE = None


def _cache_key(h4, swing_lookback):
    columns = ["time", "high", "low", "close"]
    digest = pd.util.hash_pandas_object(h4[columns], index=False).values.tobytes()
    return (int(swing_lookback), len(h4), digest)


def detect_h4_m15_reaction(h4_data, m15_data=None, current_time=None,
                           swing_lookback=2):
    global _REACTION_CACHE_KEY, _REACTION_CACHE_VALUE

    required = ("time", "high", "low", "close")
    if h4_data is None or h4_data.empty:
        return {"status": "WAIT_FOR_TIMEFRAME_DATA"}
    if not all(column in h4_data.columns for column in required):
        raise ValueError("Colonnes H4 time/high/low/close manquantes.")

    h4 = h4_data.copy().reset_index(drop=True)
    h4["time"] = pd.to_datetime(h4["time"])
    h4["close_time"] = h4["time"] + pd.Timedelta(hours=4)
    now = (
        pd.to_datetime(current_time)
        if current_time is not None
        else h4["close_time"].iloc[-1]
    )
    h4 = h4[h4["close_time"] <= now].reset_index(drop=True)
    if h4.empty:
        return {"status": "WAIT_FOR_CLOSED_CANDLES"}

    key = _cache_key(h4, swing_lookback)
    if key == _REACTION_CACHE_KEY:
        return deepcopy(_REACTION_CACHE_VALUE)

    zones = detect_h4_zones(h4, swing_lookback=swing_lookback)
    reactions = []

    for zone in zones:
        zone_type = zone.get("type")
        pos = zone.get("candle_index")
        direction = zone.get("direction")
        if not isinstance(pos, int) or not 0 <= pos < len(h4):
            continue

        if zone_type in ("H4_HIGH_SWEEP", "H4_LOW_SWEEP"):
            reactions.append({
                "position": pos,
                "direction": (
                    "BEARISH" if zone_type == "H4_HIGH_SWEEP" else "BULLISH"
                ),
                "type": zone_type,
                "zone": zone,
            })
            continue

        if (
            zone_type != "H4_FVG"
            or direction not in ("BULLISH", "BEARISH")
            or not all(key_name in zone for key_name in ("bottom", "top"))
        ):
            continue

        for reaction_pos in range(pos + 1, len(h4)):
            candle = h4.iloc[reaction_pos]
            overlaps = (
                float(candle["low"]) <= float(zone["top"])
                and float(candle["high"]) >= float(zone["bottom"])
            )
            rejected = (
                float(candle["close"]) > float(zone["top"])
                if direction == "BULLISH"
                else float(candle["close"]) < float(zone["bottom"])
            )
            if overlaps and rejected:
                reactions.append({
                    "position": reaction_pos,
                    "direction": direction,
                    "type": "H4_FVG_REJECTION",
                    "zone": zone,
                })

    if not reactions:
        result = {"status": "WAIT_FOR_H4_ZONE_REACTION"}
    else:
        latest = max(reactions, key=lambda item: item["position"])
        pos = latest["position"]
        row = h4.iloc[pos]
        result = {
            "status": "H4_REACTION_CONFIRMED",
            "direction": latest["direction"],
            "h4_reaction_type": latest["type"],
            "h4_zone": latest["zone"],
            "h4_reaction_time": row["time"],
            "h4_reaction_close_time": row["close_time"],
        }

    _REACTION_CACHE_KEY = key
    _REACTION_CACHE_VALUE = deepcopy(result)
    return deepcopy(result)
