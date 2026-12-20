"""AURA FLOW — Routeur des deux chemins après réaction H4.

Le balayage M15 qui confirme la réaction H4 est commun aux deux chemins.
Le setup direct passe ensuite en M1. Le setup FVG exige en plus MSS M15,
FVG du déplacement et balayage du swing M15 suivant.
"""
import pandas as pd

from engine.h4_m15_reaction import detect_h4_m15_reaction
from engine.m15_fvg_liquidity_setup import detect_m15_fvg_liquidity_setup
from engine.structure_sequence import validate_mss_bos_sequence


def _closed_m1_sequence(m1_data, after_time, current_time=None):
    if m1_data is None or m1_data.empty or "time" not in m1_data.columns:
        return m1_data.iloc[0:0].copy() if m1_data is not None else None

    data = m1_data.copy()
    data["time"] = pd.to_datetime(data["time"])
    data["close_time"] = data["time"] + pd.Timedelta(minutes=1)
    cutoff = pd.to_datetime(after_time)
    mask = data["close_time"] > cutoff

    if current_time is not None:
        now = pd.to_datetime(current_time)
        mask &= data["close_time"] <= now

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


def route_aura_flow_setups(
    h4_data,
    m15_data,
    m1_data,
    current_time=None,
    swing_lookback=2,
):
    """Retourne le premier chemin AURA FLOW entièrement confirmé."""
    reaction = detect_h4_m15_reaction(
        h4_data,
        m15_data,
        current_time=current_time,
        swing_lookback=swing_lookback,
    )
    if reaction.get("status") != "M15_REACTION_CONFIRMED":
        return {
            "status": reaction.get("status", "WAIT_FOR_H4_M15_REACTION"),
            "reaction": reaction,
        }

    direction = reaction["direction"]
    reaction_close = reaction["m15_sweep_close_time"]

    # Chemin FVG prioritaire : après la réaction, MSS M15 + FVG + nouveau sweep du swing.
    fvg_setup = detect_m15_fvg_liquidity_setup(
        m15_data,
        direction,
        h4_reaction_confirmed=True,
        swing_lookback=swing_lookback,
        after_time=reaction_close,
    )
    if fvg_setup.get("status") != "M15_SETUP_CONFIRMED":
        return {
            "status": fvg_setup.get("status", "WAIT_FOR_M15_FVG_SETUP"),
            "setup": "M15_FVG_LIQUIDITY",
            "direction": direction,
            "reaction": reaction,
            "m15_setup": fvg_setup,
        }

    fvg_sweep_close = fvg_setup.get("sweep_close_time")
    if fvg_sweep_close is None:
        return {
            "status": "WAIT_FOR_M15_SWEEP_CLOSE_TIME",
            "setup": "M15_FVG_LIQUIDITY",
            "direction": direction,
            "reaction": reaction,
            "m15_setup": fvg_setup,
        }

    fvg_sequence = _closed_m1_sequence(
        m1_data, fvg_sweep_close, current_time=current_time
    )
    if not _m1_confirms(fvg_sequence, direction):
        return {
            "status": "WAIT_FOR_M1_SEQUENCE",
            "setup": "M15_FVG_LIQUIDITY",
            "direction": direction,
            "reaction": reaction,
            "m15_setup": fvg_setup,
            "m1_sequence_data": fvg_sequence,
        }

    return {
        "status": "AURA_FLOW_SETUP_CONFIRMED",
        "setup": "M15_FVG_LIQUIDITY",
        "direction": direction,
        "reaction": reaction,
        "m15_setup": fvg_setup,
        "m1_sequence_data": fvg_sequence,
    }


    # Chemin direct : le balayage M15 de réaction est lui-même le déclencheur
    # du passage en M1. Aucun MSS M15 supplémentaire n'est demandé.
    direct_sequence = _closed_m1_sequence(
        m1_data, reaction_close, current_time=current_time
    )
    if _m1_confirms(direct_sequence, direction):
        return {
            "status": "AURA_FLOW_SETUP_CONFIRMED",
            "setup": "DIRECT_M15_SWEEP",
            "direction": direction,
            "reaction": reaction,
            "m15_setup": None,
            "m1_sequence_data": direct_sequence,
        }

