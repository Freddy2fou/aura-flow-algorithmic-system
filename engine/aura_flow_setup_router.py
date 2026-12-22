"""AURA FLOW — routeur des configurations multi-timeframes."""
import pandas as pd

from engine.h4_m15_reaction import detect_h4_m15_reaction
from engine.m15_continuation import detect_m15_mss_retracement_bos
from engine.m15_direct_sweep import detect_m15_direct_sweep
from engine.m15_fvg_liquidity_setup import detect_m15_fvg_liquidity_setup
from engine.liquidity_sweep import detect_liquidity_sweeps
from engine.structure_sequence import validate_m1_sweep_mss_bos_sequence


def _closed_m1_sequence(m1_data, after_time, current_time=None, include_boundary=False):
    if m1_data is None or m1_data.empty or "time" not in m1_data.columns:
        return m1_data.iloc[0:0].copy() if m1_data is not None else None
    data = m1_data.copy()
    data["time"] = pd.to_datetime(data["time"])
    data["close_time"] = data["time"] + pd.Timedelta(minutes=1)
    boundary = pd.to_datetime(after_time)
    mask = (
        data["close_time"] >= boundary
        if include_boundary else data["close_time"] > boundary
    )
    if current_time is not None:
        mask &= data["close_time"] <= pd.to_datetime(current_time)
    return data.loc[mask].copy()


def _m1_confirms(sequence, direction):
    if sequence is None or sequence.empty:
        return False
    if not all(column in sequence.columns for column in ("mss", "bos")):
        return False
    return validate_m1_sweep_mss_bos_sequence(sequence, direction)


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
    """Reconnaît les chemins déjà formés et les confirmations encore attendues."""
    reaction = detect_h4_m15_reaction(
        h4_data, m15_data, current_time=current_time,
        swing_lookback=swing_lookback,
    )
    if reaction.get("status") != "H4_REACTION_CONFIRMED":
        return {"status": reaction.get("status", "WAIT_FOR_H4_REACTION"),
                "reaction": reaction}

    direction = reaction["direction"]
    h4_close = reaction["h4_reaction_close_time"]

    # Chemin continuation : MSS M15 → retracement → BOS distinct → retour
    # Fibonacci → sweep M1 dans le POI → MSS + BOS distincts sur M1.
    continuation = detect_m15_mss_retracement_bos(
        m15_data, direction, h4_reaction_confirmed=True,
        swing_lookback=swing_lookback, after_time=h4_close,
        current_time=current_time,
    )
    if continuation.get("status") == "M15_MSS_RETRACEMENT_BOS_CONFIRMED":
        poi_touch_close = _m15_poi_touch(m15_data, continuation)
        if poi_touch_close is not None:
            sweep = _m1_sweep_in_poi(
                m1_data, direction, poi_touch_close,
                continuation["fibonacci_zone"],
                current_time=current_time, swing_lookback=swing_lookback,
            )
            if sweep is not None:
                # Inclure la bougie qui porte le sweep M1 : la séquence
                # validée doit prouver sweep → MSS → BOS, pas seulement MSS/BOS.
                sequence = _closed_m1_sequence(
                    m1_data, sweep["sweep_close_time"], current_time,
                    include_boundary=True,
                )
                if _m1_confirms(sequence, direction):
                    return {
                        "status": "AURA_FLOW_SETUP_CONFIRMED",
                        "setup": "M15_MSS_BOS_FIB_M1",
                        "direction": direction,
                        "reaction": reaction,
                        "m15_setup": {
                            **continuation,
                            "poi_touch_close_time": poi_touch_close,
                            **sweep,
                        },
                        "m1_sequence_data": sequence,
                    }
                continuation = {
                    **continuation,
                    "status": "WAIT_FOR_M1_SEQUENCE",
                    "poi_touch_close_time": poi_touch_close,
                    **sweep,
                }
            else:
                continuation = {
                    **continuation,
                    "status": "WAIT_FOR_M1_POI_SWEEP",
                    "poi_touch_close_time": poi_touch_close,
                }
        else:
            continuation = {
                **continuation,
                "status": "WAIT_FOR_M15_FIBONACCI_RETURN",
            }

    # Chemin FVG/liquidité historique conservé comme route distincte.
    fvg_setup = detect_m15_fvg_liquidity_setup(
        m15_data, direction, h4_reaction_confirmed=True,
        swing_lookback=swing_lookback, after_time=h4_close,
    )
    if fvg_setup.get("status") == "M15_SETUP_CONFIRMED":
        sweep_close = fvg_setup.get("sweep_close_time")
        if sweep_close is not None:
            sequence = _closed_m1_sequence(m1_data, sweep_close, current_time)
            if _m1_confirms(sequence, direction):
                return {
                    "status": "AURA_FLOW_SETUP_CONFIRMED",
                    "setup": "M15_FVG_LIQUIDITY",
                    "direction": direction,
                    "reaction": reaction,
                    "m15_setup": fvg_setup,
                    "m1_sequence_data": sequence,
                }

    # Chemin direct : sweep/réintégration M15 après réaction H4,
    # sans exiger de MSS M15, puis MSS + BOS distincts en M1.
    direct = detect_m15_direct_sweep(
        m15_data, direction, h4_reaction_confirmed=True,
        after_time=h4_close, swing_lookback=swing_lookback,
    )
    if direct.get("status") == "M15_DIRECT_SWEEP_CONFIRMED":
        sequence = _closed_m1_sequence(
            m1_data, direct["sweep_close_time"], current_time
        )
        if _m1_confirms(sequence, direction):
            return {
                "status": "AURA_FLOW_SETUP_CONFIRMED",
                "setup": "DIRECT_M15_SWEEP",
                "direction": direction,
                "reaction": reaction,
                "m15_setup": direct,
                "m1_sequence_data": sequence,
            }

    if continuation.get("status") in (
        "M15_MSS_RETRACEMENT_BOS_CONFIRMED",
        "WAIT_FOR_M1_SEQUENCE",
        "WAIT_FOR_M15_FIBONACCI_RETURN",
        "WAIT_FOR_M1_POI_SWEEP",
    ):
        return {
            "status": continuation.get("status"),
            "setup": "M15_MSS_BOS_FIB_M1",
            "direction": direction,
            "reaction": reaction,
            "m15_setup": continuation,
        }
    if fvg_setup.get("status") == "M15_SETUP_CONFIRMED":
        return {"status": "WAIT_FOR_M1_SEQUENCE",
                "setup": "M15_FVG_LIQUIDITY", "direction": direction,
                "reaction": reaction, "m15_setup": fvg_setup}
    if direct.get("status") == "M15_DIRECT_SWEEP_CONFIRMED":
        return {"status": "WAIT_FOR_M1_SEQUENCE",
                "setup": "DIRECT_M15_SWEEP", "direction": direction,
                "reaction": reaction, "m15_setup": direct}
    return {
        "status": "WAIT_FOR_M15_SETUP",
        "direction": direction,
        "reaction": reaction,
        "continuation_setup": continuation,
        "fvg_setup": fvg_setup,
        "direct_setup": direct,
    }
