
# AURA FLOW — H4 Zone Detector
# Version 1.0.0

from engine.swings import detect_swings


def detect_h4_zones(data, swing_lookback=2):
    """
    Détecte les zones H4 :
    - FVG haussiers et baissiers.
    - Prises de High et de Low avec réintégration.

    Les données doivent contenir uniquement des bougies H4 clôturées.
    """

    required = ["high", "low", "close"]

    if not all(column in data.columns for column in required):
        raise ValueError("Colonnes High/Low/Close manquantes.")

    if swing_lookback < 1:
        raise ValueError("swing_lookback doit être positif.")

    if data.empty:
        return []

    candles = data.reset_index(drop=True).copy()

    if candles[required].isnull().any().any():
        raise ValueError("Données H4 incomplètes.")

    if (candles["high"] < candles["low"]).any():
        raise ValueError("High inférieur au Low.")

    swings = detect_swings(
        candles,
        left=swing_lookback,
        right=swing_lookback
    )

    zones = []

    # Détection des FVG H4
    for i in range(2, len(candles)):
        first = candles.iloc[i - 2]
        third = candles.iloc[i]

        if third["low"] > first["high"]:
            zones.append({
                "type": "H4_FVG",
                "direction": "BULLISH",
                "bottom": first["high"],
                "top": third["low"],
                "candle_index": i
            })

        elif third["high"] < first["low"]:
            zones.append({
                "type": "H4_FVG",
                "direction": "BEARISH",
                "bottom": third["high"],
                "top": first["low"],
                "candle_index": i
            })

    # Détection des prises de liquidité H4
    last_swing_high = None
    last_swing_low = None

    for i in range(len(swings)):
        confirmed_index = i - swing_lookback

        if confirmed_index >= 0:
            confirmed = swings.iloc[confirmed_index]

            if confirmed["swing_high"]:
                last_swing_high = confirmed["high"]

            if confirmed["swing_low"]:
                last_swing_low = confirmed["low"]

        candle = candles.iloc[i]

        # Prise de High : mèche au-dessus, clôture en dessous
        if (
            last_swing_high is not None
            and candle["high"] > last_swing_high
            and candle["close"] < last_swing_high
        ):
            zones.append({
                "type": "H4_HIGH_SWEEP",
                "direction": "BEARISH",
                "bottom": last_swing_high,
                "top": candle["high"],
                "candle_index": i
            })

            last_swing_high = None

        # Prise de Low : mèche en dessous, clôture au-dessus
        if (
            last_swing_low is not None
            and candle["low"] < last_swing_low
            and candle["close"] > last_swing_low
        ):
            zones.append({
                "type": "H4_LOW_SWEEP",
                "direction": "BULLISH",
                "bottom": candle["low"],
                "top": last_swing_low,
                "candle_index": i
            })

            last_swing_low = None

    return zones
