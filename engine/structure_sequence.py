
# AURA FLOW — Structure Sequence Validator
# Version 1.0.0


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

        # Un MSS opposé annule la séquence précédente.
        if mss is not None and mss != direction:
            pending_mss = False

        # Le MSS attendu doit être confirmé en premier.
        if mss == direction:
            pending_mss = True
            continue

        # Le BOS doit être distinct et postérieur au MSS.
        if pending_mss and bos == direction:
            return True

    return False
