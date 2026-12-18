
# AURA FLOW — M1 Risk Levels
# Version 1.0.0

from engine.swings import detect_swings


def calculate_m1_stop_loss(data, direction, swing_lookback=2):
    """
    Calcule le Stop Loss sous le dernier swing low
    confirmé pour un BUY, ou au-dessus du dernier
    swing high confirmé pour un SELL.
    """

    if direction not in ("BUY", "SELL"):
        raise ValueError("Direction invalide.")

    required = ["high", "low"]

    if not all(column in data.columns for column in required):
        raise ValueError("Colonnes High/Low manquantes.")

    if data.empty:
        return {
            "stop_loss": None,
            "status": "WAIT_FOR_M1_DATA"
        }

    if all(column in data.columns for column in ("swing_high", "swing_low")):
        swings = data
    else:
        swings = detect_swings(
            data,
            left=swing_lookback,
            right=swing_lookback
        )

    if direction == "BUY":
        candidates = swings[swings["swing_low"]]

        if candidates.empty:
            return {
                "stop_loss": None,
                "status": "WAIT_FOR_CONFIRMED_SWING_LOW"
            }

        swing_index = candidates.index[-1]
        stop_loss = float(candidates.iloc[-1]["low"])

    else:
        candidates = swings[swings["swing_high"]]

        if candidates.empty:
            return {
                "stop_loss": None,
                "status": "WAIT_FOR_CONFIRMED_SWING_HIGH"
            }

        swing_index = candidates.index[-1]
        stop_loss = float(candidates.iloc[-1]["high"])

    return {
        "stop_loss": stop_loss,
        "swing_index": swing_index,
        "status": "STOP_LOSS_CONFIRMED"
    }
