
# AURA FLOW — Entry Confirmation V2

from engine.market_structure import detect_market_structure


def detect_entry_confirmation(data):

    result = detect_market_structure(data)

    result["entry_confirmation"] = None

    # MSS en attente d'un BOS distinct
    pending_mss = None

    for index, row in result.iterrows():

        mss = row["mss"]
        bos = row["bos"]

        # 1. Détection d'un nouveau MSS
        if mss in ("BULLISH", "BEARISH"):

            # Un nouveau MSS remplace l'ancien
            pending_mss = mss

            # Le BOS doit être ultérieur au MSS
            continue

        # 2. Attendre un BOS dans le même sens
        if pending_mss is not None:

            if bos == pending_mss:

                result.at[
                    index,
                    "entry_confirmation"
                ] = (
                    "BUY"
                    if pending_mss == "BULLISH"
                    else "SELL"
                )

                # Confirmation consommée
                pending_mss = None

    return result
