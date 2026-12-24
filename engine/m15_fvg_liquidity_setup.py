"""AURA FLOW — seconde séquence : MSS M15, FVG, liquidité, puis M1.

Ce module isole la préparation du setup M15. Il ne déclenche pas une entrée.
L'appelant doit d'abord confirmer que la réaction dans la zone H4 est terminée.
"""

import pandas as pd

from engine.market_structure import detect_market_structure
from engine.swings import detect_swings


def detect_m15_fvg_liquidity_setup(
    m15_data,
    direction,
    h4_reaction_confirmed=False,
    swing_lookback=2,
    after_time=None,
):
    """Repère le MSS M15, le FVG du déplacement et le swing à balayer.

    SELL : MSS baissier, FVG baissier, dernier swing high confirmé.
    BUY  : MSS haussier, FVG haussier, dernier swing low confirmé.

    Le balayage doit survenir après le MSS et réintégrer le niveau
    (mèche au-delà, clôture de retour de l'autre côté).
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
    structure = detect_market_structure(
        data, left=swing_lookback, right=swing_lookback
    )
    reaction_time = (
        pd.to_datetime(after_time) if after_time is not None else None
    )
    all_mss_positions = [
        i for i, value in enumerate(structure["mss"])
        if (
            value in ("BULLISH", "BEARISH")
            and (
                reaction_time is None
                or data.iloc[i]["close_time"] > reaction_time
            )
        )
    ]
    if not all_mss_positions:
        return {"status": "WAIT_FOR_M15_MSS"}
    mss_position = all_mss_positions[-1]
    if structure.iloc[mss_position]["mss"] != direction:
        return {
            "status": "WAIT_FOR_M15_MSS",
            "last_mss": structure.iloc[mss_position]["mss"],
        }

    swings = detect_swings(data, left=swing_lookback, right=swing_lookback)
    if direction == "BEARISH":
        pivot_column = "swing_high"
        pivot_price_column = "high"
        sweep_side = "BUY_SIDE"
    else:
        pivot_column = "swing_low"
        pivot_price_column = "low"
        sweep_side = "SELL_SIDE"

    # Ancrer la recherche du FVG au dernier swing opposé confirmé avant
    # le MSS, puis retenir le FVG directionnel le plus récent du déplacement.
    anchor_positions = [
        pos for pos in range(max(0, mss_position - swing_lookback + 1))
        if bool(swings.iloc[pos][pivot_column])
    ]
    if not anchor_positions:
        return {
            "status": "WAIT_FOR_M15_FVG_ANCHOR",
            "direction": direction,
            "mss_position": mss_position,
        }
    impulse_anchor = anchor_positions[-1]
    fvg_position = None
    fvg = None
    for pos in range(max(impulse_anchor + 1, 2), mss_position + 1):
        first = data.iloc[pos - 2]
        third = data.iloc[pos]
        if direction == "BEARISH" and float(third["high"]) < float(first["low"]):
            fvg_position = pos
            fvg = {
                "bottom": float(third["high"]),
                "top": float(first["low"]),
            }
        elif direction == "BULLISH" and float(third["low"]) > float(first["high"]):
            fvg_position = pos
            fvg = {
                "bottom": float(first["high"]),
                "top": float(third["low"]),
            }

    if fvg is None:
        return {
            "status": "WAIT_FOR_M15_FVG",
            "direction": direction,
            "mss_position": mss_position,
            "mss_time": data.iloc[mss_position]["time"],
        }
    # Le niveau surveillé est le dernier swing confirmé disponible
    # au moment de chaque bougie post-MSS : il peut donc évoluer si un
    # nouveau swing se forme avant le balayage.
    liquidity_position = None
    liquidity_price = None
    sweep_position = None
    for pos in range(mss_position + 1, len(data)):
        last_confirmable = pos - swing_lookback
        pivots = [
            pivot for pivot in range(max(0, last_confirmable + 1))
            if bool(swings.iloc[pivot][pivot_column])
        ]
        if not pivots:
            continue
        liquidity_position = pivots[-1]
        liquidity_price = float(
            data.iloc[liquidity_position][pivot_price_column]
        )
        candle = data.iloc[pos]
        if direction == "BEARISH":
            swept = (
                float(candle["high"]) > liquidity_price
                and float(candle["close"]) < liquidity_price
            )
        else:
            swept = (
                float(candle["low"]) < liquidity_price
                and float(candle["close"]) > liquidity_price
            )
        if swept:
            sweep_position = pos
            break

    if liquidity_position is None:
        return {
            "status": "WAIT_FOR_M15_LIQUIDITY_LEVEL",
            "direction": direction,
            "mss_position": mss_position,
            "fvg": fvg,
        }

    base = {
        "direction": direction,
        "mss_position": mss_position,
        "mss_time": data.iloc[mss_position]["time"],
        "fvg": fvg,
        "fvg_position": fvg_position,
        "impulse_anchor_position": impulse_anchor,
        "liquidity_side": sweep_side,
        "liquidity_position": liquidity_position,
        "liquidity_price": liquidity_price,
    }
    if sweep_position is None:
        return {"status": "WAIT_FOR_M15_LIQUIDITY_SWEEP", **base}

    return {
        "status": "M15_SETUP_CONFIRMED",
        **base,
        "sweep_position": sweep_position,
        "sweep_time": data.iloc[sweep_position]["time"],
        "sweep_close_time": data.iloc[sweep_position]["close_time"],
        "sweep_close": float(data.iloc[sweep_position]["close"]),
    }
