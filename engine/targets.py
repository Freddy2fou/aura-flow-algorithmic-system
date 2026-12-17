
# AURA FLOW — Structural Targets
# Version 2.0.0

from math import isfinite

from engine.market_structure import detect_market_structure


def identify_liquidity_target(
    direction,
    high_before_retracement,
    low_before_retracement
):
    """Identifie la cible de liquidité dans le sens du trade."""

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
    Détecte automatiquement la cible structurelle.

    BUY :
    1. Swing high avant le retracement.
    2. Swing low du retracement.
    3. MSS haussier confirmé après le retracement.
    4. Le swing high devient la cible.

    SELL :
    1. Swing low avant le retracement.
    2. Swing high du retracement.
    3. MSS baissier confirmé après le retracement.
    4. Le swing low devient la cible.

    Seuls les swings confirmés sont utilisés.
    Le dernier MSS doit correspondre à la direction demandée.
    """

    if direction not in ("BULLISH", "BEARISH"):
        raise ValueError("Direction must be BULLISH or BEARISH")

    if swing_lookback < 1:
        raise ValueError("swing_lookback must be positive")

    required = ["high", "low", "close"]

    if not all(column in data.columns for column in required):
        raise ValueError("Colonnes High/Low/Close manquantes.")

    def wait_result(target_type=None, reason=None):
        result = {
            "target": None,
            "target_type": target_type,
            "status": "WAIT_FOR_STRUCTURAL_TARGET"
        }

        if reason is not None:
            result["reason"] = reason

        return result

    if data.empty:
        return wait_result(reason="NO_DATA")

    candles = data.reset_index(drop=True).copy()

    if candles[required].isnull().any().any():
        raise ValueError("Données de marché incomplètes.")

    try:
        for column in required:
            candles[column] = candles[column].astype(float)
    except (TypeError, ValueError):
        raise ValueError("Données de marché non numériques.")

    if not all(
        isfinite(value)
        for column in required
        for value in candles[column]
    ):
        raise ValueError("Données de marché invalides.")

    if (candles["high"] < candles["low"]).any():
        raise ValueError("High inférieur au Low.")

    structure = detect_market_structure(
        candles,
        left=swing_lookback,
        right=swing_lookback
    )

    mss_events = structure[
        structure["mss"].isin(("BULLISH", "BEARISH"))
    ]

    if mss_events.empty:
        return wait_result(reason="NO_CONFIRMED_MSS")

    last_mss = mss_events.iloc[-1]
    mss_index = mss_events.index[-1]

    if last_mss["mss"] != direction:
        return wait_result(
            reason="LATEST_MSS_HAS_OPPOSITE_DIRECTION"
        )

    if direction == "BULLISH":
        retracement_candidates = structure[
            (structure.index < mss_index)
            & structure["swing_low"]
        ]

        if retracement_candidates.empty:
            return wait_result(
                target_type="HIGH",
                reason="NO_CONFIRMED_RETRACEMENT_LOW"
            )

        retracement_index = retracement_candidates.index[-1]

        target_candidates = structure[
            (structure.index < retracement_index)
            & structure["swing_high"]
        ]

        target_type = "HIGH"
        price_column = "high"

    else:
        retracement_candidates = structure[
            (structure.index < mss_index)
            & structure["swing_high"]
        ]

        if retracement_candidates.empty:
            return wait_result(
                target_type="LOW",
                reason="NO_CONFIRMED_RETRACEMENT_HIGH"
            )

        retracement_index = retracement_candidates.index[-1]

        target_candidates = structure[
            (structure.index < retracement_index)
            & structure["swing_low"]
        ]

        target_type = "LOW"
        price_column = "low"

    if target_candidates.empty:
        return wait_result(
            target_type=target_type,
            reason="NO_SWING_BEFORE_RETRACEMENT"
        )

    target_index = target_candidates.index[-1]
    target = float(target_candidates.iloc[-1][price_column])

    if not isfinite(target):
        return wait_result(
            target_type=target_type,
            reason="INVALID_TARGET_PRICE"
        )

    return {
        "target": target,
        "target_type": target_type,
        "status": "STRUCTURAL_TARGET_CONFIRMED",
        "swing_index": int(target_index),
        "retracement_index": int(retracement_index),
        "mss_index": int(mss_index),
        "direction": direction
    }
