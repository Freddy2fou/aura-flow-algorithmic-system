# AURA FLOW — Fibonacci Analysis
# Version 0.2.0

from engine.swings import detect_swings


def calculate_fibonacci(low, high):
    """Niveaux Fibonacci ascendants (0 = low, 1 = high)."""
    if high <= low:
        raise ValueError("High must be greater than low")

    distance = high - low
    return {
        "0.0": low,
        "0.236": low + distance * 0.236,
        "0.382": low + distance * 0.382,
        "0.5": low + distance * 0.5,
        "0.618": low + distance * 0.618,
        "0.705": low + distance * 0.705,
        "0.786": low + distance * 0.786,
        "1.0": high
    }


def calculate_directional_fibonacci(direction, low, high):
    """
    BUY : 0 au creux, 1 au sommet.
    SELL : 0 au sommet, 1 au creux.
    Les niveaux restent des prix et sont orientés dans le sens de l'impulsion.
    """
    if high <= low:
        raise ValueError("High must be greater than low")

    distance = high - low
    ratios = (0.0, 0.236, 0.382, 0.5, 0.618, 0.705, 0.786, 1.0)

    if direction == "BULLISH":
        return {
            str(ratio): low + distance * ratio
            for ratio in ratios
        }

    if direction == "BEARISH":
        return {
            str(ratio): high - distance * ratio
            for ratio in ratios
        }

    raise ValueError("Direction must be BULLISH or BEARISH")


def calculate_mss_fibonacci(data, direction, mss_position, left=2, right=2):
    """
    Construit le Fibonacci de l'impulsion qui confirme le MSS M15.

    SELL : dernier swing high confirmé avant le MSS -> plus bas de l'impulsion.
    BUY  : dernier swing low confirmé avant le MSS -> plus haut de l'impulsion.

    mss_position est une position entière (iloc), pas une étiquette d'index.
    Un swing n'est utilisable qu'après ses bougies de confirmation (right),
    afin d'éviter d'utiliser une information future.
    """
    if direction not in ("BULLISH", "BEARISH"):
        return {"status": "INVALID_DIRECTION"}

    required = ("high", "low")
    if data is None or len(data) == 0 or not all(c in data.columns for c in required):
        return {"status": "WAIT_FOR_M15_DATA"}

    if not isinstance(mss_position, int) or mss_position < 0 or mss_position >= len(data):
        return {"status": "INVALID_MSS_POSITION"}

    if left < 1 or right < 1:
        return {"status": "INVALID_SWING_SETTINGS"}

    swings = detect_swings(data, left=left, right=right)
    last_confirmable_pivot = mss_position - right
    pivot_column = "swing_high" if direction == "BEARISH" else "swing_low"

    candidates = [
        pos for pos in range(mss_position)
        if pos <= last_confirmable_pivot and bool(swings.iloc[pos][pivot_column])
    ]

    if not candidates:
        return {"status": "WAIT_FOR_FIBONACCI_ANCHOR"}

    anchor_position = candidates[-1]
    anchor_price = float(
        data.iloc[anchor_position]["high" if direction == "BEARISH" else "low"]
    )
    impulse = data.iloc[anchor_position:mss_position + 1]

    if direction == "BEARISH":
        extreme_position = anchor_position + int(impulse["low"].to_numpy().argmin())
        extreme_price = float(data.iloc[extreme_position]["low"])
        low, high = extreme_price, anchor_price
    else:
        extreme_position = anchor_position + int(impulse["high"].to_numpy().argmax())
        extreme_price = float(data.iloc[extreme_position]["high"])
        low, high = anchor_price, extreme_price

    if high <= low:
        return {"status": "INVALID_FIBONACCI_RANGE"}

    return {
        "status": "FIBONACCI_CONFIRMED",
        "direction": direction,
        "anchor_position": anchor_position,
        "anchor_index": data.index[anchor_position],
        "anchor_price": anchor_price,
        "extreme_position": extreme_position,
        "extreme_index": data.index[extreme_position],
        "extreme_price": extreme_price,
        "low": low,
        "high": high,
        "levels": calculate_directional_fibonacci(direction, low, high)
    }


def identify_premium_discount(price, low, high):
    """Identifie si le prix est en Premium ou Discount."""
    equilibrium = (low + high) / 2

    if price < equilibrium:
        zone = "DISCOUNT"
    elif price > equilibrium:
        zone = "PREMIUM"
    else:
        zone = "EQUILIBRIUM"

    return {
        "equilibrium": equilibrium,
        "zone": zone
    }
