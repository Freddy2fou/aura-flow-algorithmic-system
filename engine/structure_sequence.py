
# AURA FLOW — Structure Sequence Validator
# Version 1.1.0


def validate_mss_bos_sequence(data, direction):

    if direction not in ("BULLISH", "BEARISH"):
        raise ValueError("Direction invalide.")

    required = ["mss", "bos"]

    if not all(column in data.columns for column in required):
        raise ValueError("Colonnes MSS et BOS manquantes.")

    pending_mss = False

    for _, candle in data.iterrows():

        mss = candle["mss"]
        bos = candle["bos"]

        # Ignorer les valeurs manquantes (None ou NaN).
        mss_present = mss is not None and mss == mss
        bos_present = bos is not None and bos == bos

        # Un MSS opposé annule la séquence.
        if mss_present and mss != direction:
            pending_mss = False

        # Enregistrer le MSS attendu.
        if mss_present and mss == direction:
            pending_mss = True

        # Un BOS opposé invalide le MSS en attente.
        if bos_present and bos != direction:
            pending_mss = False
            continue

        # Le BOS attendu doit arriver après le MSS,
        # jamais sur la même bougie.
        if pending_mss and bos_present and bos == direction:
            if not (mss_present and mss == direction):
                return True

    return False
