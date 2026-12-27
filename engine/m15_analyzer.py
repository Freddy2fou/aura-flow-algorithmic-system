
# AURA FLOW — M15 Analyzer
# Version 1.1.0

from engine.liquidity_sweep import detect_liquidity_sweeps
from engine.market_structure import detect_market_structure


def analyze_m15(data, swing_lookback=2):
    """
    Détermine la direction M15 à partir :
    1. De la dernière prise de liquidité.
    2. Du dernier MSS confirmé après cette prise.

    Le dernier MSS confirmé est prioritaire.
    Un ancien MSS ne peut pas maintenir un scénario
    si un MSS opposé apparaît ensuite.
    """

    required = ["high", "low", "close"]

    if not all(column in data.columns for column in required):
        raise ValueError("Colonnes High/Low/Close manquantes.")

    if data.empty:
        return {
            "direction": None,
            "sweep": None,
            "status": "WAIT_FOR_M15_DATA"
        }

    sweeps = detect_liquidity_sweeps(
        data,
        swing_lookback=swing_lookback
    )

    structure = detect_market_structure(
        data,
        left=swing_lookback,
        right=swing_lookback
    )

    valid_sweeps = [
        (index, row["liquidity_sweep"])
        for index, row in sweeps.iterrows()
        if row["liquidity_sweep"] in ("BUY_SIDE", "SELL_SIDE")
    ]

    if not valid_sweeps:
        return {
            "direction": None,
            "sweep": None,
            "status": "WAIT_FOR_M15_SWEEP"
        }

    sweep_index, sweep_type = valid_sweeps[-1]

    expected_direction = (
        "BEARISH" if sweep_type == "BUY_SIDE"
        else "BULLISH"
    )

    later_mss = structure.loc[
        structure.index > sweep_index
    ]

    confirmed_mss = later_mss[
        later_mss["mss"].isin(("BULLISH", "BEARISH"))
    ]

    if confirmed_mss.empty:
        return {
            "direction": None,
            "sweep": sweep_type,
            "status": "WAIT_FOR_M15_MSS"
        }

    last_mss = confirmed_mss.iloc[-1]["mss"]
    last_mss_index = confirmed_mss.index[-1]

    if last_mss != expected_direction:
        return {
            "direction": None,
            "sweep": sweep_type,
            "status": "WAIT_FOR_M15_MSS",
            "last_mss": last_mss,
            "mss_index": last_mss_index
        }

    return {
        "direction": expected_direction,
        "sweep": sweep_type,
        "status": "M15_CONFIRMED",
        "sweep_index": sweep_index,
        "mss_index": last_mss_index
    }


def detect_m15_bias(data, swing_lookback=2):
    """Retourne le dernier biais structurel M15 confirmé (BOS/MSS).

    Cette lecture de contexte est indépendante des déclencheurs d'entrée :
    un setup sweep direct ne doit pas être forcé à produire un MSS M15.
    Les données fournies doivent contenir uniquement des bougies clôturées.
    """
    required = ("high", "low", "close")
    if data is None or data.empty:
        return {"status": "WAIT_FOR_M15_DATA", "direction": None}
    if not all(column in data.columns for column in required):
        raise ValueError("Colonnes High/Low/Close manquantes.")
    if swing_lookback < 1:
        raise ValueError("swing_lookback doit être positif.")

    structure = detect_market_structure(
        data, left=swing_lookback, right=swing_lookback
    )
    confirmed = structure["structure"].dropna()
    if confirmed.empty:
        return {"status": "WAIT_FOR_M15_STRUCTURE", "direction": None}
    direction = confirmed.iloc[-1]
    if direction not in ("BULLISH", "BEARISH"):
        return {"status": "WAIT_FOR_M15_STRUCTURE", "direction": None}
    return {
        "status": "M15_DIRECTION_CONFIRMED",
        "direction": direction,
        "structure_position": int(confirmed.index[-1]),
        "last_bos": (
            structure.loc[structure["bos"].isin(("BULLISH", "BEARISH")), "bos"].iloc[-1]
            if structure["bos"].isin(("BULLISH", "BEARISH")).any() else None
        ),
        "last_mss": (
            structure.loc[structure["mss"].isin(("BULLISH", "BEARISH")), "mss"].iloc[-1]
            if structure["mss"].isin(("BULLISH", "BEARISH")).any() else None
        ),
    }
