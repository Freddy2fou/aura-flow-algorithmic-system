"""AURA FLOW — routeur des deux chemins après réaction H4."""
import pandas as pd

from engine.h4_m15_reaction import detect_h4_m15_reaction
from engine.m15_direct_sweep import detect_m15_direct_sweep
from engine.m15_fvg_liquidity_setup import detect_m15_fvg_liquidity_setup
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
    return (
        sequence.iloc[-1]["bos"] == direction
        and validate_mss_bos_sequence(sequence, direction)
    )


def route_aura_flow_setups(h4_data, m15_data, m1_data,
                           current_time=None, swing_lookback=2):
    """Évalue séparément sweep M15 direct et MSS/FVG/sweep M15."""
    reaction = detect_h4_m15_reaction(
        h4_data, m15_data, current_time=current_time,
        swing_lookback=swing_lookback,
    )
    if reaction.get("status") != "H4_REACTION_CONFIRMED":
        return {"status": reaction.get("status", "WAIT_FOR_H4_REACTION"),
                "reaction": reaction}

    direction = reaction["direction"]
    h4_close = reaction["h4_reaction_close_time"]

    # Chemin FVG : MSS M15 après clôture H4, FVG du déplacement,
    # puis sweep du dernier swing M15, enfin MSS + BOS distincts en M1.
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
        "fvg_setup": fvg_setup,
        "direct_setup": direct,
    }
