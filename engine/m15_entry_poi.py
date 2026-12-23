"""AURA FLOW — POI M15 post-événement, indépendant du retracement pré-BOS."""
import pandas as pd

from engine.liquidity_sweep import detect_liquidity_sweeps
from engine.swings import detect_swings


def detect_m15_entry_poi(m15_data, direction, after_time, swing_lookback=2,
                         current_time=None):
    """Cherche un FVG OU un raid de liquidité après l'événement M15, puis son retest.

    Le range PD est construit avec le dernier swing opposé confirmé avant
    l'événement et l'extrême directionnel observé après celui-ci.
    """
    if direction not in ("BULLISH", "BEARISH"):
        return {"status": "INVALID_DIRECTION"}
    if m15_data is None or m15_data.empty:
        return {"status": "WAIT_FOR_M15_DATA"}
    required = ("time", "high", "low", "close")
    if not all(c in m15_data.columns for c in required):
        raise ValueError("Colonnes M15 time/high/low/close manquantes.")
    if swing_lookback < 1:
        raise ValueError("swing_lookback doit être positif.")

    data = m15_data.copy().reset_index(drop=True)
    data["time"] = pd.to_datetime(data["time"])
    data["close_time"] = data["time"] + pd.Timedelta(minutes=15)
    if current_time is not None:
        data = data[data["close_time"] <= pd.to_datetime(current_time)]
    data = data.reset_index(drop=True)
    event_close = pd.to_datetime(after_time)
    if not (data["close_time"] > event_close).any():
        return {"status": "WAIT_FOR_POST_EVENT_CANDLES"}
    event_positions = [i for i in range(len(data))
                       if data.iloc[i]["close_time"] <= event_close]
    if not event_positions:
        return {"status": "WAIT_FOR_POST_EVENT_CANDLES"}
    event_pos = event_positions[-1]

    from engine.swings import detect_swings
    swings = detect_swings(data, left=swing_lookback, right=swing_lookback)
    if direction == "BULLISH":
        anchors = [i for i in range(max(0, event_pos - swing_lookback + 1))
                   if bool(swings.iloc[i]["swing_low"])]
        side = "DISCOUNT"
        sweep_side = "SELL_SIDE"
    else:
        anchors = [i for i in range(max(0, event_pos - swing_lookback + 1))
                   if bool(swings.iloc[i]["swing_high"])]
        side = "PREMIUM"
        sweep_side = "BUY_SIDE"
    if not anchors:
        return {"status": "WAIT_FOR_PD_ANCHOR"}
    anchor_pos = anchors[-1]
    post = data.iloc[event_pos + 1:]
    if post.empty:
        return {"status": "WAIT_FOR_POST_EVENT_IMPULSE"}
    if direction == "BULLISH":
        low, high = float(data.iloc[anchor_pos]["low"]), float(post["high"].max())
    else:
        low, high = float(post["low"].min()), float(data.iloc[anchor_pos]["high"])
    if high <= low:
        return {"status": "INVALID_PD_RANGE"}
    equilibrium = (low + high) / 2.0

    def equilibrium_at(position):
        # Only use the impulse visible when this POI forms; later extremes
        # must never move the equilibrium used to classify an earlier POI.
        impulse = data.iloc[event_pos + 1:position + 1]
        if impulse.empty:
            return None
        if direction == "BULLISH":
            impulse_low = float(data.iloc[anchor_pos]["low"])
            impulse_high = float(impulse["high"].max())
        else:
            impulse_low = float(impulse["low"].min())
            impulse_high = float(data.iloc[anchor_pos]["high"])
        if impulse_high <= impulse_low:
            return None
        return (impulse_low + impulse_high) / 2.0

    # Entire POI must sit strictly in the correct half at formation time.
    candidates = []
    for pos in range(max(event_pos + 1, 2), len(data)):
        first, third = data.iloc[pos - 2], data.iloc[pos]
        if direction == "BULLISH" and float(third["low"]) > float(first["high"]):
            zone = {"bottom": float(first["high"]), "top": float(third["low"])}
        elif direction == "BEARISH" and float(third["high"]) < float(first["low"]):
            zone = {"bottom": float(third["high"]), "top": float(first["low"])}
        else:
            continue
        candidate_equilibrium = equilibrium_at(pos)
        if candidate_equilibrium is None:
            continue
        valid = (zone["top"] < candidate_equilibrium if direction == "BULLISH"
                 else zone["bottom"] > candidate_equilibrium)
        if valid:
            candidates.append((pos, "FVG", zone, candidate_equilibrium))
    sweeps = detect_liquidity_sweeps(data, swing_lookback=swing_lookback)
    for pos in range(event_pos + 1, len(data)):
        if sweeps.iloc[pos]["liquidity_sweep"] != sweep_side:
            continue
        level = float(sweeps.iloc[pos]["swept_level"])
        # Zone is the swept level ± the raid candle's actual excursion.
        candle = data.iloc[pos]
        zone = ({"bottom": float(candle["low"]), "top": level}
                if direction == "BULLISH"
                else {"bottom": level, "top": float(candle["high"])})
        candidate_equilibrium = equilibrium_at(pos)
        if candidate_equilibrium is None:
            continue
        valid = (zone["top"] < candidate_equilibrium if direction == "BULLISH"
                 else zone["bottom"] > candidate_equilibrium)
        if valid and zone["top"] > zone["bottom"]:
            candidates.append((pos, "LIQUIDITY_RAID", zone, candidate_equilibrium))
    if not candidates:
        return {"status": "WAIT_FOR_M15_FVG_OR_LIQUIDITY_POI",
                "equilibrium": equilibrium, "pd_side": side}
    # Prefer the latest POI that has already been revisited. A newer,
    # still-unretested FVG/raid must not hide an older valid POI whose retest
    # has occurred; otherwise every new POI can indefinitely reset the wait.
    candidates.sort(key=lambda item: item[0])
    selected = None
    for candidate in reversed(candidates):
        candidate_pos, candidate_type, candidate_zone, candidate_equilibrium = candidate
        for retest_pos in range(candidate_pos + 1, len(data)):
            candle = data.iloc[retest_pos]
            if (
                float(candle["low"]) <= candidate_zone["top"]
                and float(candle["high"]) >= candidate_zone["bottom"]
            ):
                selected = (
                    candidate_pos, candidate_type, candidate_zone,
                    candidate_equilibrium, retest_pos
                )
                break
        if selected is not None:
            break

    if selected is None:
        poi_pos, poi_type, zone, equilibrium = candidates[-1]
        base = {"direction": direction, "pd_side": side, "equilibrium": equilibrium,
                "poi_type": poi_type, "poi_zone": zone, "poi_position": poi_pos,
                "poi_time": data.iloc[poi_pos]["time"]}
        return {"status": "WAIT_FOR_M15_POI_RETEST", **base}

    poi_pos, poi_type, zone, equilibrium, pos = selected
    base = {"direction": direction, "pd_side": side, "equilibrium": equilibrium,
            "poi_type": poi_type, "poi_zone": zone, "poi_position": poi_pos,
            "poi_time": data.iloc[poi_pos]["time"]}
    return {"status": "M15_ENTRY_POI_RETESTED", **base,
            "poi_retest_position": pos,
            "poi_retest_time": data.iloc[pos]["time"],
            "poi_retest_close_time": data.iloc[pos]["close_time"]}
