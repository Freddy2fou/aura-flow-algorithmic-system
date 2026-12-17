
# AURA FLOW — Structural Targets
# Version 1.0.0

from math import isfinite

from engine.swings import detect_swings


def identify_liquidity_target(
    direction,
    high_before_retracement,
    low_before_retracement
):
    """Identifie une cible structurelle à partir du dernier swing."""

    if direction == "BULLISH":
        return {
            "direction": direction,
            "target_type": "HIGH",
            "target": high_before_retracement
        }

    if direction == "BEARISH":
        return {
            "direction": direction,
            "target_type": "LOW",
            "target": low_before_retracement
        }

    raise ValueError("Direction must be BULLISH or BEARISH")


def identify_structural_target(data, direction, swing_lookback=2):
    """
    Recherche le dernier swing confirmé :
    - BULLISH : dernier swing high.
    - BEARISH : dernier swing low.

    Les swings non confirmés sont ignorés.
    """

    if direction not in ("BULLISH", "BEARISH"):
        raise ValueError("Direction must be BULLISH or BEARISH")

    if swing_lookback < 1:
        raise ValueError("swing_lookback must be positive")

    required = ["high", "low"]

    if not all(column in data.columns for column in required):
        raise ValueError("Colonnes High/Low manquantes.")

    if data.empty:
        return {
            "target": None,
            "status": "WAIT_FOR_STRUCTURAL_TARGET"
        }

    swings = detect_swings(
        data,
        left=swing_lookback,
        right=swing_lookback
    )

    if direction == "BULLISH":
        candidates = swings[swings["swing_high"]]
        target_type = "HIGH"
        price_column = "high"

    else:
        candidates = swings[swings["swing_low"]]
        target_type = "LOW"
        price_column = "low"

    if candidates.empty:
        return {
            "target": None,
            "target_type": target_type,
            "status": "WAIT_FOR_STRUCTURAL_TARGET"
        }

    last_swing = candidates.iloc[-1]

    target = float(last_swing[price_column])

    if not isfinite(target):
        return {
            "target": None,
            "target_type": target_type,
            "status": "WAIT_FOR_STRUCTURAL_TARGET"
        }

    return {
        "target": target,
        "target_type": target_type,
        "status": "STRUCTURAL_TARGET_CONFIRMED",
        "swing_index": candidates.index[-1]
    }
