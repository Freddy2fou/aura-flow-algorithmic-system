"""AURA FLOW — reconnaissance de la continuation M15 MSS → retracement → BOS.

Toutes les décisions sont prises sur des bougies M15 clôturées. Le détecteur
rejoue l'historique disponible à l'instant d'analyse : une séquence déjà formée
est donc reconnue sans être reconstruite artificiellement dans le futur.
"""
import pandas as pd

from engine.market_structure import detect_market_structure
from engine.swings import detect_swings


FIBONACCI_LEVELS = (0.382, 0.5, 0.618, 0.705, 0.79)


def detect_m15_mss_retracement_bos(
    m15_data,
    direction,
    h4_reaction_confirmed=False,
    swing_lookback=2,
    after_time=None,
    current_time=None,
):
    """Reconnaît un MSS M15, un retracement structurel, puis un BOS distinct.

    Le retracement est matérialisé par un swing opposé confirmé entre le MSS
    et le BOS. Le Fibonacci est ancré sur ce swing de retracement et l'extrême
    atteint par l'impulsion qui clôture le BOS.
    """
    if direction not in ("BULLISH", "BEARISH"):
        return {"status": "INVALID_DIRECTION"}
    if not h4_reaction_confirmed:
        return {"status": "WAIT_FOR_H4_REACTION"}
    required = ("time", "high", "low", "close")
    if m15_data is None or m15_data.empty:
        return {"status": "WAIT_FOR_M15_DATA"}
    if not all(column in m15_data.columns for column in required):
        raise ValueError("Colonnes M15 time/high/low/close manquantes.")
    if swing_lookback < 1:
        raise ValueError("swing_lookback doit être positif.")

    data = m15_data.copy().reset_index(drop=True)
    data["time"] = pd.to_datetime(data["time"])
    data["close_time"] = data["time"] + pd.Timedelta(minutes=15)
    if current_time is not None:
        data = data[data["close_time"] <= pd.to_datetime(current_time)]
    if after_time is not None:
        # Keep the full context for swing detection, but require the MSS
        # itself to close strictly after the confirmed H4 reaction.
        reaction_close = pd.to_datetime(after_time)
    else:
        reaction_close = None
    data = data.reset_index(drop=True)
    if data.empty:
        return {"status": "WAIT_FOR_CLOSED_CANDLES"}

    # Calcul déterministe à chaque snapshot : évite de réutiliser une structure
    # calculée sur un historique différent partageant la même dernière bougie.
    structure = detect_market_structure(
        data, left=swing_lookback, right=swing_lookback
    )
    swings = detect_swings(data, left=swing_lookback, right=swing_lookback)

    mss_positions = [
        i for i, value in enumerate(structure["mss"])
        if value in ("BULLISH", "BEARISH")
        and (reaction_close is None or data.iloc[i]["close_time"] > reaction_close)
    ]
    if not mss_positions:
        return {"status": "WAIT_FOR_M15_MSS"}

    mss_position = mss_positions[-1]
    mss_direction = structure.iloc[mss_position]["mss"]
    if mss_direction != direction:
        return {"status": "WAIT_FOR_M15_MSS", "last_mss": mss_direction}

    bos_positions = [
        i for i in range(mss_position + 1, len(data))
        if structure.iloc[i]["bos"] == direction
    ]
    if not bos_positions:
        return {
            "status": "WAIT_FOR_M15_BOS",
            "direction": direction,
            "mss_position": mss_position,
            "mss_time": data.iloc[mss_position]["time"],
        }
    bos_position = bos_positions[0]

    if direction == "BEARISH":
        retracement_column = "swing_high"
        anchor_column = "high"
        anchor_positions = [
            i for i in range(mss_position + 1, bos_position)
            if (
                bool(swings.iloc[i][retracement_column])
                and i + swing_lookback < bos_position
            )
        ]
    else:
        retracement_column = "swing_low"
        anchor_column = "low"
        anchor_positions = [
            i for i in range(mss_position + 1, bos_position)
            if bool(swings.iloc[i][retracement_column])
        ]

    if not anchor_positions:
        return {
            "status": "WAIT_FOR_M15_RETRACEMENT",
            "direction": direction,
            "mss_position": mss_position,
            "mss_time": data.iloc[mss_position]["time"],
            "bos_position": bos_position,
            "bos_time": data.iloc[bos_position]["time"],
        }

    retracement_position = anchor_positions[-1]
    anchor_price = float(data.iloc[retracement_position][anchor_column])
    impulse = data.iloc[retracement_position + 1:bos_position + 1]
    if impulse.empty:
        return {"status": "WAIT_FOR_M15_BOS", "direction": direction}

    if direction == "BEARISH":
        extreme_price = float(impulse["low"].min())
        span = anchor_price - extreme_price
        if span <= 0:
            return {"status": "INVALID_M15_FIBONACCI_RANGE"}
        fib = {
            str(level): extreme_price + span * level
            for level in FIBONACCI_LEVELS
        }
    else:
        extreme_price = float(impulse["high"].max())
        span = extreme_price - anchor_price
        if span <= 0:
            return {"status": "INVALID_M15_FIBONACCI_RANGE"}
        # En BUY, le retracement est mesuré depuis l'extrême haut vers le bas.
        fib = {
            str(level): extreme_price - span * level
            for level in FIBONACCI_LEVELS
        }

    return {
        "status": "M15_MSS_RETRACEMENT_BOS_CONFIRMED",
        "direction": direction,
        "mss_position": mss_position,
        "mss_time": data.iloc[mss_position]["time"],
        "retracement_position": retracement_position,
        "retracement_time": data.iloc[retracement_position]["time"],
        "fibonacci_anchor": anchor_price,
        "fibonacci_extreme": extreme_price,
        "bos_position": bos_position,
        "bos_time": data.iloc[bos_position]["time"],
        "bos_close_time": data.iloc[bos_position]["close_time"],
        "fibonacci": fib,
        # Le POI couvre le demi-range directionnel complet, sans plafond 0.618.
        # BUY : du swing bas d'ancrage jusqu'à juste sous l'équilibre.
        # SELL : juste au-dessus de l'équilibre jusqu'au swing haut d'ancrage.
        "equilibrium": fib["0.5"],
        "fibonacci_zone": {
            "bottom": (
                anchor_price if direction == "BULLISH"
                else fib["0.5"] + max(abs(span) * 1e-9, 1e-9)
            ),
            "top": (
                fib["0.5"] - max(abs(span) * 1e-9, 1e-9)
                if direction == "BULLISH" else anchor_price
            ),
            "side": "DISCOUNT" if direction == "BULLISH" else "PREMIUM",
            "equilibrium_excluded": True,
        },
    }
