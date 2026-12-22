# AURA FLOW — Structure Sequence Validator V2

import numpy as np
import pandas as pd


def validate_mss_bos_sequence(data, direction):

    if direction not in ("BULLISH", "BEARISH"):
        raise ValueError("Direction invalide.")

    required = ["mss", "bos"]
    if not all(column in data.columns for column in required):
        raise ValueError("Colonnes MSS et BOS manquantes.")

    mss = data["mss"].to_numpy(dtype=object)
    bos = data["bos"].to_numpy(dtype=object)

    # Un événement opposé annule le MSS en attente.
    mss_present = ~pd.isna(mss)
    bos_present = ~pd.isna(bos)
    resets = (
        (mss_present & (mss != direction))
        | (bos_present & (bos != direction))
    )
    reset_indices = np.flatnonzero(resets)
    expected_mss = np.flatnonzero(mss == direction)
    expected_bos = np.flatnonzero(bos == direction)

    if expected_mss.size == 0 or expected_bos.size == 0:
        return False

    # Une configuration déjà formée reste valide après quelques bougies
    # neutres, mais pas si un nouveau MSS est apparu après le dernier BOS.
    event_positions = np.flatnonzero(mss_present | bos_present)
    if event_positions.size == 0:
        return False
    last_event = int(event_positions[-1])
    if bos[last_event] != direction:
        return False

    # Pour chaque BOS attendu, il faut un MSS antérieur et aucun événement
    # opposé entre les deux. Un MSS et un BOS sur la même bougie sont refusés.
    last_reset_positions = np.searchsorted(
        reset_indices, expected_bos, side="right"
    ) - 1
    previous_mss_positions = np.searchsorted(
        expected_mss, expected_bos, side="left"
    ) - 1

    has_prior_mss = previous_mss_positions >= 0
    safe = np.zeros(expected_bos.size, dtype=bool)
    valid = has_prior_mss

    if valid.any():
        previous_mss_indices = expected_mss[
            previous_mss_positions[valid]
        ]
        reset_positions = last_reset_positions[valid]
        last_reset_indices = np.full(
            reset_positions.size, -1, dtype=int
        )
        has_reset = reset_positions >= 0
        last_reset_indices[has_reset] = reset_indices[
            reset_positions[has_reset]
        ]
        safe[valid] = previous_mss_indices > last_reset_indices

    return bool(safe.any())



def validate_m1_sweep_mss_bos_sequence(
    data, direction, swing_lookback=2, sweep_after_time=None
):
    """Valide un sweep M1 directionnel, puis MSS, puis BOS distinct.

    BUY : sweep SELL_SIDE avant MSS/BOS haussiers.
    SELL : sweep BUY_SIDE avant MSS/BOS baissiers.
    Les sweeps et structures sont détectés uniquement avec les bougies
    présentes dans le snapshot fourni.
    """
    from engine.liquidity_sweep import detect_liquidity_sweeps

    if direction not in ("BULLISH", "BEARISH"):
        raise ValueError("Direction invalide.")
    required = ("high", "low", "close", "mss", "bos")
    if data is None or data.empty or not all(c in data.columns for c in required):
        return False

    expected_sweep = "SELL_SIDE" if direction == "BULLISH" else "BUY_SIDE"
    sweeps = detect_liquidity_sweeps(data, swing_lookback=swing_lookback)
    sweep_positions = [
        i for i, side in enumerate(sweeps["liquidity_sweep"])
        if side == expected_sweep
        and (
            sweep_after_time is None
            or (
                "time" in data.columns
                and pd.to_datetime(data.iloc[i]["time"])
                    >= pd.to_datetime(sweep_after_time)
            )
        )
    ]
    if not sweep_positions:
        return False

    mss = data["mss"].to_numpy(dtype=object)
    bos = data["bos"].to_numpy(dtype=object)
    event_positions = np.flatnonzero(
        (~pd.isna(mss)) | (~pd.isna(bos))
    )
    if event_positions.size == 0:
        return False
    last_event = int(event_positions[-1])
    if bos[last_event] != direction:
        return False

    # Un MSS attendu doit suivre le sweep, et un BOS distinct doit suivre ce MSS.
    for mss_pos in np.flatnonzero(mss == direction):
        prior_sweeps = [p for p in sweep_positions if p < mss_pos]
        if not prior_sweeps:
            continue
        later_bos = [
            p for p in np.flatnonzero(bos == direction)
            if p > mss_pos
        ]
        if not later_bos:
            continue
        bos_pos = later_bos[0]
        # Aucun événement structurel opposé entre MSS et BOS.
        opposite_between = any(
            (not pd.isna(mss[p]) and mss[p] != direction)
            or (not pd.isna(bos[p]) and bos[p] != direction)
            for p in range(mss_pos + 1, bos_pos)
        )
        if not opposite_between:
            return True
    return False
