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
