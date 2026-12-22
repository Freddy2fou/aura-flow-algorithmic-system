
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

    # A directional BOS can initiate the setup without a prior sweep/MSS.
    # The downstream route must still require POI retracement and M1 confirmation.
    if "bos" in structure.columns:
        bos_positions = [i for i, value in enumerate(structure["bos"]) if value in ("BULLISH", "BEARISH")]
        mss_positions = [i for i, value in enumerate(structure["mss"]) if value in ("BULLISH", "BEARISH")]
        last_bos = bos_positions[-1] if bos_positions else -1
        last_mss = mss_positions[-1] if mss_positions else -1
        if last_bos > last_mss:
            return {
                "direction": structure.iloc[last_bos]["bos"],
                "sweep": None,
                "status": "M15_BOS_CONFIRMED",
                "bos_index": last_bos,
                "setup_type": "BOS_FIRST",
            }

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

    # BOS-first branch: BOS M15 can initiate a scenario without a prior
    # M15 MSS. Retracement to a valid POI and mandatory M1 sequence follow.
    bos_events = (
        structure["bos"].isin(("BULLISH", "BEARISH"))
        if "bos" in structure.columns
        else structure["mss"].iloc[0:0].isin(("BULLISH", "BEARISH"))
    )
    bos_positions = list(structure.index[bos_events])
    last_mss_position = int(confirmed_mss.index[-1]) if not confirmed_mss.empty else -1
    last_bos_position = int(bos_positions[-1]) if bos_positions else -1

    if last_bos_position > last_mss_position:
        return {
            "direction": structure.loc[last_bos_position, "bos"],
            "sweep": sweep_type,
            "status": "M15_BOS_CONFIRMED",
            "sweep_index": sweep_index,
            "bos_index": last_bos_position,
            "setup_type": "BOS_FIRST",
        }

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
        "mss_index": last_mss_index,
        "setup_type": "SWEEP_MSS",
    }
