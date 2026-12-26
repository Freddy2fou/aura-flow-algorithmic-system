# AURA FLOW — M1 Risk Levels
# Version 1.1.0

from engine.swings import detect_swings


def calculate_m1_stop_loss(data, direction, swing_lookback=2):
    """
    Calcule le Stop Loss sur le dernier swing M1 réellement confirmé.

    Les swings pré-calculés sont marqués sur leur bougie pivot. On doit
    donc retirer les swing_lookback dernières bougies, dont les bougies
    de confirmation à droite ne sont pas encore clôturées à l'instant T.
    """

    if direction not in ("BUY", "SELL"):
        raise ValueError("Direction invalide.")
    if swing_lookback < 1:
        raise ValueError("swing_lookback doit être positif.")

    required = ["high", "low"]
    if not all(column in data.columns for column in required):
        raise ValueError("Colonnes High/Low manquantes.")
    if data.empty:
        return {"stop_loss": None, "status": "WAIT_FOR_M1_DATA"}

    # Le calcul est positionnel : l'index original peut être celui de
    # l'historique complet alors que data ne contient que le passé jusqu'à T.
    candles = data.reset_index(drop=True).copy()

    if all(column in candles.columns for column in ("swing_high", "swing_low")):
        swings = candles
    else:
        swings = detect_swings(
            candles,
            left=swing_lookback,
            right=swing_lookback
        )

    # Un pivot à p n'est confirmé qu'après la clôture des N bougies
    # suivantes. Les N derniers pivots possibles sont donc exclus.
    last_confirmed_pivot = len(swings) - 1 - swing_lookback
    if last_confirmed_pivot < 0:
        candidates = swings.iloc[0:0]
    elif direction == "BUY":
        candidates = swings.iloc[:last_confirmed_pivot + 1]
        candidates = candidates[candidates["swing_low"].astype(bool)]
    else:
        candidates = swings.iloc[:last_confirmed_pivot + 1]
        candidates = candidates[candidates["swing_high"].astype(bool)]

    if candidates.empty:
        status = (
            "WAIT_FOR_CONFIRMED_SWING_LOW"
            if direction == "BUY"
            else "WAIT_FOR_CONFIRMED_SWING_HIGH"
        )
        return {"stop_loss": None, "status": status}

    swing_index = int(candidates.index[-1])
    price_column = "low" if direction == "BUY" else "high"
    stop_loss = float(candidates.iloc[-1][price_column])

    return {
        "stop_loss": stop_loss,
        "swing_index": swing_index,
        "status": "STOP_LOSS_CONFIRMED"
    }
