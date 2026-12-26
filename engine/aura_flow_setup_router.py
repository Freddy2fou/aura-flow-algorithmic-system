"""AURA FLOW — routeur des configurations multi-timeframes."""
import pandas as pd

from engine.h4_m15_reaction import detect_h4_m15_reaction
from engine.m15_continuation import detect_m15_mss_retracement_bos
from engine.m15_direct_sweep import detect_m15_direct_sweep
from engine.m15_mss_liquidity import detect_m15_mss_liquidity_setup
from engine.liquidity_sweep import detect_liquidity_sweeps
from engine.structure_sequence import validate_mss_bos_sequence


def _closed_m1_sequence(m1_data, after_time, current_time=None):
    if m1_data is None or m1_data.empty or "time" not in m1_data.columns:
        return m1_data.iloc[0:0].copy() if m1_data is not None else None
    data = m1_data.copy()
    data["time"] = pd.to_datetime(data["time"])
    data["close_time"] = data["time"] + pd.Timedelta(minutes=1)
    mask = data["close_time"] > pd.to_datetime(after_time)
    if current_time is not None:
        mask &= data["close_time"] <= pd.to_datetime(current_time)
    return data.loc[mask].copy()


def _m1_confirms(sequence, direction):
    if sequence is None or sequence.empty:
        return False
    if not all(column in sequence.columns for column in ("mss", "bos")):
        return False
    return validate_mss_bos_sequence(sequence, direction)


def _m15_poi_touch(m15_data, continuation):
    """Retourne la première clôture M15 qui revient dans la zone Fibonacci."""
    zone = continuation.get("fibonacci_zone", {})
    bos_close = continuation.get("bos_close_time")
    if not zone or bos_close is None or m15_data is None or m15_data.empty:
        return None
    data = m15_data.copy()
    data["time"] = pd.to_datetime(data["time"])
    data["close_time"] = data["time"] + pd.Timedelta(minutes=15)
    after_bos = data[data["close_time"] > pd.to_datetime(bos_close)]
    touched = after_bos[
        (after_bos["low"].astype(float) <= float(zone["top"]))
        & (after_bos["high"].astype(float) >= float(zone["bottom"]))
    ]
    if touched.empty:
        return None
    return touched.iloc[0]["close_time"]


def _m1_liquidity_sweep_after(m1_data, direction, after_time,
                             current_time=None, swing_lookback=2):
    """Exige un sweep M1 directionnel après le setup M15."""
    if m1_data is None or m1_data.empty or "time" not in m1_data.columns:
        return None
    data = m1_data.copy().reset_index(drop=True)
    data["time"] = pd.to_datetime(data["time"])
    data["close_time"] = data["time"] + pd.Timedelta(minutes=1)
    mask = data["close_time"] > pd.to_datetime(after_time)
    if current_time is not None:
        mask &= data["close_time"] <= pd.to_datetime(current_time)
    sweeps = detect_liquidity_sweeps(data, swing_lookback=swing_lookback)
    expected = "BUY_SIDE" if direction == "BEARISH" else "SELL_SIDE"
    candidates = [pos for pos, side in enumerate(sweeps["liquidity_sweep"])
                  if side == expected and bool(mask.iloc[pos])]
    for pos in reversed(candidates):
        sweep_close_time = data.iloc[pos]["close_time"]
        sequence = data.loc[data["close_time"] > sweep_close_time]
        if not _m1_confirms(sequence, direction):
            continue
        return {
            "sweep_time": data.iloc[pos]["time"],
            "sweep_close_time": sweep_close_time,
            "liquidity_side": expected,
            "swept_level": float(sweeps.iloc[pos]["swept_level"]),
            "sweep_position": pos,
        }
    return None


def _m1_sweep_in_poi(m1_data, direction, poi_touch_close, zone,
                     current_time=None, swing_lookback=2):
    """Repère un sweep M1 dans le POI en conservant les swings antérieurs."""
    if m1_data is None or m1_data.empty:
        return None
    data = m1_data.copy().reset_index(drop=True)
    data["time"] = pd.to_datetime(data["time"])
    data["close_time"] = data["time"] + pd.Timedelta(minutes=1)
    # Les niveaux de liquidité peuvent s'être formés avant le retour dans le POI.
    sweeps = detect_liquidity_sweeps(data, swing_lookback=swing_lookback)
    mask = data["close_time"] > pd.to_datetime(poi_touch_close)
    if current_time is not None:
        mask &= data["close_time"] <= pd.to_datetime(current_time)
    expected = "BUY_SIDE" if direction == "BEARISH" else "SELL_SIDE"
    in_zone = (
        (data["low"].astype(float) <= float(zone["top"]))
        & (data["high"].astype(float) >= float(zone["bottom"]))
    )
    candidates = [
        pos for pos, side in enumerate(sweeps["liquidity_sweep"])
        if side == expected and bool(mask.iloc[pos]) and bool(in_zone.iloc[pos])
    ]
    if not candidates:
        return None
    pos = candidates[-1]
    return {
        "sweep_time": data.iloc[pos]["time"],
        "sweep_close_time": data.iloc[pos]["close_time"],
        "liquidity_side": expected,
        "swept_level": float(sweeps.iloc[pos]["swept_level"]),
        "sweep_position": pos,
    }


def route_aura_flow_setups(h4_data, m15_data, m1_data,
                           current_time=None, swing_lookback=2):
    """Évalue toutes les familles, sans priorité implicite au premier match."""
    reaction = detect_h4_m15_reaction(
        h4_data, m15_data, current_time=current_time,
        swing_lookback=swing_lookback,
    )
    if reaction.get("status") != "H4_REACTION_CONFIRMED":
        return {
            "status": reaction.get("status", "WAIT_FOR_H4_REACTION"),
            "reaction": reaction,
        }

    direction = reaction["direction"]
    h4_close = reaction["h4_reaction_close_time"]
    confirmed = []
    states = {}

    # Famille continuation : MSS M15, retracement structurel, BOS,
    # retour dans le Fibonacci, sweep M1 dans le POI, puis MSS+BOS M1.
    continuation = detect_m15_mss_retracement_bos(
        m15_data, direction, h4_reaction_confirmed=True,
        swing_lookback=swing_lookback, after_time=h4_close,
        current_time=current_time,
    )
    states["M15_MSS_BOS_FIB_M1"] = continuation
    if continuation.get("status") == "M15_MSS_RETRACEMENT_BOS_CONFIRMED":
        poi_touch = _m15_poi_touch(m15_data, continuation)
        if poi_touch is None:
            states["M15_MSS_BOS_FIB_M1"] = {
                **continuation, "status": "WAIT_FOR_M15_FIBONACCI_RETURN"
            }
        else:
            sweep = _m1_sweep_in_poi(
                m1_data, direction, poi_touch, continuation["fibonacci_zone"],
                current_time=current_time, swing_lookback=swing_lookback,
            )
            if sweep is None:
                states["M15_MSS_BOS_FIB_M1"] = {
                    **continuation, "status": "WAIT_FOR_M1_POI_SWEEP",
                    "poi_touch_close_time": poi_touch,
                }
            else:
                sequence = _closed_m1_sequence(
                    m1_data, sweep["sweep_close_time"], current_time
                )
                if _m1_confirms(sequence, direction):
                    confirmed.append({
                        "setup": "M15_MSS_BOS_FIB_M1",
                        "direction": direction,
                        "m15_setup": {
                            **continuation,
                            "poi_touch_close_time": poi_touch,
                            **sweep,
                        },
                        "m1_sequence_data": sequence,
                        "m1_sweep_close_time": sweep["sweep_close_time"],
                    })
                else:
                    states["M15_MSS_BOS_FIB_M1"] = {
                        **continuation, "status": "WAIT_FOR_M1_SEQUENCE",
                        "poi_touch_close_time": poi_touch, **sweep,
                    }

    # Famille MSS + liquidité : le FVG n'est pas une condition obligatoire.
    mss_liquidity = detect_m15_mss_liquidity_setup(
        m15_data, direction, h4_reaction_confirmed=True,
        swing_lookback=swing_lookback, after_time=h4_close,
        current_time=current_time,
    )
    states["M15_MSS_LIQUIDITY"] = mss_liquidity
    if mss_liquidity.get("status") == "M15_MSS_LIQUIDITY_CONFIRMED":
        m1_sweep = _m1_liquidity_sweep_after(
            m1_data, direction, mss_liquidity["sweep_close_time"],
            current_time=current_time, swing_lookback=swing_lookback,
        )
        if m1_sweep is not None:
            sequence = _closed_m1_sequence(
                m1_data, m1_sweep["sweep_close_time"], current_time
            )
            if _m1_confirms(sequence, direction):
                confirmed.append({
                    "setup": "M15_MSS_LIQUIDITY",
                    "direction": direction,
                    "m15_setup": {**mss_liquidity, **m1_sweep},
                    "m1_sequence_data": sequence,
                    "m1_sweep_close_time": m1_sweep["sweep_close_time"],
                })
            else:
                states["M15_MSS_LIQUIDITY"] = {
                    **mss_liquidity,
                    "status": "WAIT_FOR_M1_SEQUENCE",
                    **m1_sweep,
                }
        else:
            states["M15_MSS_LIQUIDITY"] = {
                **mss_liquidity,
                "status": "WAIT_FOR_M1_LIQUIDITY_SWEEP",
            }

    # Famille sweep M15 direct : aucun MSS/BOS M15 n'est demandé.
    direct = detect_m15_direct_sweep(
        m15_data, direction, h4_reaction_confirmed=True,
        after_time=h4_close, swing_lookback=swing_lookback,
    )
    states["DIRECT_M15_SWEEP"] = direct
    if direct.get("status") == "M15_DIRECT_SWEEP_CONFIRMED":
        m1_sweep = _m1_liquidity_sweep_after(
            m1_data, direction, direct["sweep_close_time"],
            current_time=current_time, swing_lookback=swing_lookback,
        )
        if m1_sweep is not None:
            sequence = _closed_m1_sequence(
                m1_data, m1_sweep["sweep_close_time"], current_time
            )
            if _m1_confirms(sequence, direction):
                confirmed.append({
                    "setup": "DIRECT_M15_SWEEP",
                    "direction": direction,
                    "m15_setup": {**direct, **m1_sweep},
                    "m1_sequence_data": sequence,
                    "m1_sweep_close_time": m1_sweep["sweep_close_time"],
                })
            else:
                states["DIRECT_M15_SWEEP"] = {
                    **direct, "status": "WAIT_FOR_M1_SEQUENCE", **m1_sweep
                }
        else:
            states["DIRECT_M15_SWEEP"] = {
                **direct, "status": "WAIT_FOR_M1_LIQUIDITY_SWEEP"
            }

    if confirmed:
        # Les familles confirmées sont toutes rapportées. Pour une seule
        # position, la séquence M1 la plus récente sert de confirmation commune;
        # aucun setup confirmé n'est masqué dans les diagnostics.
        selected = max(
            confirmed,
            key=lambda item: pd.to_datetime(item["m1_sweep_close_time"]),
        )
        return {
            "status": "AURA_FLOW_SETUP_CONFIRMED",
            "setup": selected["setup"],
            "setup_candidates": [item["setup"] for item in confirmed],
            "direction": direction,
            "reaction": reaction,
            "m15_setup": selected["m15_setup"],
            "m1_sequence_data": selected["m1_sequence_data"],
            "all_confirmed_setups": confirmed,
        }

    return {
        "status": "WAIT_FOR_M15_SETUP",
        "direction": direction,
        "reaction": reaction,
        "setup_states": states,
    }
