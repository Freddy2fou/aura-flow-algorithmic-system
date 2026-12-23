"""AURA FLOW — routeur des configurations multi-timeframes."""
import pandas as pd

from engine.h4_m15_reaction import detect_h4_m15_reaction
from engine.m15_continuation import detect_m15_mss_retracement_bos
from engine.m15_direct_sweep import detect_m15_direct_sweep
from engine.m15_entry_poi import detect_m15_entry_poi
from engine.market_structure import detect_market_structure
from engine.m15_fvg_liquidity_setup import detect_m15_fvg_liquidity_setup
from engine.liquidity_sweep import detect_liquidity_sweeps
from engine.structure_sequence import validate_m1_sweep_mss_bos_sequence


def _closed_m1_sequence(m1_data, after_time, current_time=None,
                         include_boundary=False, preserve_sweep_context=False):
    if m1_data is None or m1_data.empty or "time" not in m1_data.columns:
        return m1_data.iloc[0:0].copy() if m1_data is not None else None
    data = m1_data.copy()
    data["time"] = pd.to_datetime(data["time"])
    data["close_time"] = data["time"] + pd.Timedelta(minutes=1)
    boundary = pd.to_datetime(after_time)
    if current_time is not None:
        data = data[data["close_time"] <= pd.to_datetime(current_time)].copy()
    if preserve_sweep_context:
        # Keep pre-sweep OHLC so liquidity levels can be detected, but prevent
        # any earlier MSS/BOS from satisfying the post-sweep structure sequence.
        before = data["close_time"] <= boundary
        for column in ("mss", "bos"):
            if column in data.columns:
                data.loc[before, column] = None
        mask = (
            data["close_time"] >= boundary
            if include_boundary else data["close_time"] > boundary
        )
        if not mask.any():
            return data.iloc[0:0].copy()
        return data.copy()
    mask = (
        data["close_time"] >= boundary
        if include_boundary else data["close_time"] > boundary
    )
    return data.loc[mask].copy()


def _m1_confirms(sequence, direction, sweep_after_time=None):
    if sequence is None or sequence.empty:
        return False
    if not all(column in sequence.columns for column in ("mss", "bos")):
        return False
    return validate_m1_sweep_mss_bos_sequence(
        sequence, direction, sweep_after_time=sweep_after_time
    )


def _m15_poi_touch(m15_data, continuation):
    """Retourne la première clôture M15 qui revient dans la zone Fibonacci."""
    zone = continuation.get("fibonacci_zone", {})
    bos_close = continuation.get("bos_close_time")
    if not zone or bos_close is None or m15_data is None or m15_data.empty:
        return None
    data = m15_data.copy()
    data["time"] = pd.to_datetime(data["time"])
    data["close_time"] = data["time"] + pd.Timedelta(minutes=15)
    after_bos = data[data["close_time"] > pd.to_datetime(bos_close)]
    touched = after_bos[
        (after_bos["low"].astype(float) <= float(zone["top"]))
        & (after_bos["high"].astype(float) >= float(zone["bottom"]))
    ]
    if touched.empty:
        return None
    return touched.iloc[0]["close_time"]


def _m1_sweep_in_poi(m1_data, direction, poi_touch_close, zone,
                     current_time=None, swing_lookback=2):
    """Repère un sweep M1 dans le POI en conservant les swings antérieurs."""
    if m1_data is None or m1_data.empty:
        return None
    data = m1_data.copy().reset_index(drop=True)
    data["time"] = pd.to_datetime(data["time"])
    data["close_time"] = data["time"] + pd.Timedelta(minutes=1)
    if current_time is not None:
        data = data[data["close_time"] <= pd.to_datetime(current_time)].reset_index(drop=True)
    if data.empty:
        return None
    # Les niveaux de liquidité peuvent s'être formés avant le retour dans le POI.
    # La détection elle-même ne voit que des bougies déjà clôturées.
    sweeps = detect_liquidity_sweeps(data, swing_lookback=swing_lookback)
    mask = data["close_time"] > pd.to_datetime(poi_touch_close)
    if current_time is not None:
        mask &= data["close_time"] <= pd.to_datetime(current_time)
    expected = "BUY_SIDE" if direction == "BEARISH" else "SELL_SIDE"
    in_zone = (
        (data["low"].astype(float) <= float(zone["top"]))
        & (data["high"].astype(float) >= float(zone["bottom"]))
    )
    candidates = [
        pos for pos, side in enumerate(sweeps["liquidity_sweep"])
        if side == expected and bool(mask.iloc[pos]) and bool(in_zone.iloc[pos])
    ]
    if not candidates:
        return None
    pos = candidates[-1]
    return {
        "sweep_time": data.iloc[pos]["time"],
        "sweep_close_time": data.iloc[pos]["close_time"],
        "liquidity_side": expected,
        "swept_level": float(sweeps.iloc[pos]["swept_level"]),
        "sweep_position": pos,
    }


def _route_aura_flow_setups_impl(h4_data, m15_data, m1_data,
                           current_time=None, swing_lookback=2, variant="A",
                           direction_override=None, m15_event_close_time=None):
    """Reconnaît les chemins déjà formés et les confirmations encore attendues."""
    reaction = detect_h4_m15_reaction(
        h4_data, m15_data, current_time=current_time,
        swing_lookback=swing_lookback,
    )
    has_reaction = reaction.get("status") == "H4_REACTION_CONFIRMED"
    scenario_a_countertrend = (
        variant == "A" and direction_override in ("BULLISH", "BEARISH")
        and m15_event_close_time is not None
    )
    aligned_without_reaction = (
        variant in ("B", "C")
        and direction_override in ("BULLISH", "BEARISH")
    )
    if not has_reaction and not scenario_a_countertrend and not aligned_without_reaction:
        return {"status": reaction.get("status", "WAIT_FOR_H4_REACTION"),
                "reaction": reaction}

    direction = reaction["direction"] if has_reaction else direction_override
    h4_close = reaction.get("h4_reaction_close_time")

    if scenario_a_countertrend:
        event_close = pd.to_datetime(m15_event_close_time)
        poi = detect_m15_entry_poi(
            m15_data, direction, after_time=event_close,
            swing_lookback=swing_lookback, current_time=current_time,
        )
        if poi.get("status") != "M15_ENTRY_POI_RETESTED":
            return {"status": poi.get("status", "WAIT_FOR_M15_ENTRY_POI"),
                    "variant": variant, "direction": direction,
                    "reaction": reaction, "m15_setup": poi}
        sweep = _m1_sweep_in_poi(
            m1_data, direction, poi["poi_retest_close_time"],
            poi["poi_zone"], current_time=current_time,
            swing_lookback=swing_lookback,
        )
        if sweep is None:
            return {"status": "WAIT_FOR_M1_POI_SWEEP", "variant": variant,
                    "direction": direction, "reaction": reaction,
                    "m15_setup": poi}
        sequence = _closed_m1_sequence(
            m1_data, sweep["sweep_close_time"], current_time,
            include_boundary=True, preserve_sweep_context=True,
        )
        if not _m1_confirms(sequence, direction, sweep_after_time=sweep["sweep_time"]):
            return {"status": "WAIT_FOR_M1_SEQUENCE", "variant": variant,
                    "direction": direction, "reaction": reaction,
                    "m15_setup": {**poi, **sweep}}
        return {
            "status": "AURA_FLOW_SETUP_CONFIRMED",
            "setup": "A_SCENARIO_OPPOSED_OUTSIDE_M15_POI_M1",
            "variant": variant, "direction": direction,
            "reaction": reaction, "m15_setup": {**poi, **sweep},
            "m1_sequence_data": sequence,
        }

    # D1 : MSS M15 seul, puis POI distinct (FVG OU raid) et retest.
    # D2/B/C/A aligné : MSS -> retracement -> BOS M15, puis nouveau POI.
    if variant in ("A", "B", "C", "D1", "D2"):
        m15 = m15_data.copy().reset_index(drop=True)
        m15["time"] = pd.to_datetime(m15["time"])
        m15["close_time"] = m15["time"] + pd.Timedelta(minutes=15)
        closed = m15 if current_time is None else m15[
            m15["close_time"] <= pd.to_datetime(current_time)
        ]
        if variant == "D1":
            structure = detect_market_structure(
                closed, left=swing_lookback, right=swing_lookback
            )
            mss_positions = [
                i for i, value in enumerate(structure["mss"])
                if value in ("BULLISH", "BEARISH")
                and closed.iloc[i]["close_time"] > pd.to_datetime(h4_close)
            ]
            if not mss_positions:
                return {"status": "WAIT_FOR_M15_MSS", "variant": variant,
                        "direction": direction, "reaction": reaction}
            mss_pos = mss_positions[-1]
            if structure.iloc[mss_pos]["mss"] != direction:
                return {"status": "WAIT_FOR_M15_MSS", "variant": variant,
                        "direction": direction, "reaction": reaction,
                        "last_mss": structure.iloc[mss_pos]["mss"]}
            event_close = closed.iloc[mss_pos]["close_time"]
            m15_event = {"mss_position": mss_pos,
                         "mss_time": closed.iloc[mss_pos]["time"],
                         "mss_close_time": event_close}
        else:
            continuation = detect_m15_mss_retracement_bos(
                m15_data, direction, h4_reaction_confirmed=True,
                swing_lookback=swing_lookback,
                after_time=(None if aligned_without_reaction else h4_close),
                current_time=current_time,
            )
            if continuation.get("status") != "M15_MSS_RETRACEMENT_BOS_CONFIRMED":
                return {"status": continuation.get("status", "WAIT_FOR_M15_BOS"),
                        "variant": variant, "direction": direction,
                        "reaction": reaction, "m15_setup": continuation}
            event_close = continuation["bos_close_time"]
            m15_event = continuation

        poi = detect_m15_entry_poi(
            m15_data, direction, after_time=event_close,
            swing_lookback=swing_lookback, current_time=current_time,
        )
        if poi.get("status") != "M15_ENTRY_POI_RETESTED":
            return {"status": poi.get("status", "WAIT_FOR_M15_ENTRY_POI"),
                    "variant": variant, "direction": direction,
                    "reaction": reaction, "m15_setup": {**m15_event, **poi}}
        sweep = _m1_sweep_in_poi(
            m1_data, direction, poi["poi_retest_close_time"],
            poi["poi_zone"], current_time=current_time,
            swing_lookback=swing_lookback,
        )
        if sweep is None:
            return {"status": "WAIT_FOR_M1_POI_SWEEP", "variant": variant,
                    "direction": direction, "reaction": reaction,
                    "m15_setup": {**m15_event, **poi}}
        sequence = _closed_m1_sequence(
            m1_data, sweep["sweep_close_time"], current_time,
            include_boundary=True, preserve_sweep_context=True,
        )
        if not _m1_confirms(
            sequence, direction, sweep_after_time=sweep["sweep_time"]
        ):
            return {"status": "WAIT_FOR_M1_SEQUENCE", "variant": variant,
                    "direction": direction, "reaction": reaction,
                    "m15_setup": {**m15_event, **poi, **sweep}}
        return {
            "status": "AURA_FLOW_SETUP_CONFIRMED",
            "setup": variant + "_M15_POI_M1",
            "variant": variant,
            "direction": direction,
            "reaction": reaction,
            "m15_setup": {**m15_event, **poi, **sweep},
            "m1_sequence_data": sequence,
        }

    if variant == "D3":
        direct = detect_m15_direct_sweep(
            m15_data, direction, h4_reaction_confirmed=True,
            after_time=h4_close, swing_lookback=swing_lookback,
            current_time=current_time,
        )
        if direct.get("status") != "M15_DIRECT_SWEEP_CONFIRMED":
            return {"status": direct.get("status", "WAIT_FOR_M15_LIQUIDITY_SWEEP"),
                    "variant": variant, "direction": direction,
                    "reaction": reaction, "m15_setup": direct}
        sequence = _closed_m1_sequence(
            m1_data, direct["sweep_close_time"], current_time,
            preserve_sweep_context=True,
        )
        if not _m1_confirms(
            sequence, direction,
            sweep_after_time=direct["sweep_close_time"],
        ):
            return {"status": "WAIT_FOR_M1_SEQUENCE", "variant": variant,
                    "direction": direction, "reaction": reaction,
                    "m15_setup": direct}
        return {
            "status": "AURA_FLOW_SETUP_CONFIRMED",
            "setup": "D3_DIRECT_M15_SWEEP_M1",
            "variant": variant, "direction": direction,
            "reaction": reaction, "m15_setup": direct,
            "m1_sequence_data": sequence,
        }

    # Chemin continuation : MSS M15 → retracement → BOS distinct → retour
    # Fibonacci → sweep M1 dans le POI → MSS + BOS distincts sur M1.
    continuation = detect_m15_mss_retracement_bos(
        m15_data, direction, h4_reaction_confirmed=True,
        swing_lookback=swing_lookback, after_time=h4_close,
        current_time=current_time,
    )
    if continuation.get("status") == "M15_MSS_RETRACEMENT_BOS_CONFIRMED":
        poi_touch_close = _m15_poi_touch(m15_data, continuation)
        if poi_touch_close is not None:
            sweep = _m1_sweep_in_poi(
                m1_data, direction, poi_touch_close,
                continuation["fibonacci_zone"],
                current_time=current_time, swing_lookback=swing_lookback,
            )
            if sweep is not None:
                # Inclure la bougie qui porte le sweep M1 : la séquence
                # validée doit prouver sweep → MSS → BOS, pas seulement MSS/BOS.
                sequence = _closed_m1_sequence(
                    m1_data, sweep["sweep_close_time"], current_time,
                    include_boundary=True, preserve_sweep_context=True,
                )
                if _m1_confirms(
                    sequence, direction, sweep_after_time=sweep["sweep_time"]
                ):
                    return {
                        "status": "AURA_FLOW_SETUP_CONFIRMED",
                        "setup": "M15_MSS_BOS_FIB_M1",
                        "direction": direction,
                        "reaction": reaction,
                        "m15_setup": {
                            **continuation,
                            "poi_touch_close_time": poi_touch_close,
                            **sweep,
                        },
                        "m1_sequence_data": sequence,
                    }
                continuation = {
                    **continuation,
                    "status": "WAIT_FOR_M1_SEQUENCE",
                    "poi_touch_close_time": poi_touch_close,
                    **sweep,
                }
            else:
                continuation = {
                    **continuation,
                    "status": "WAIT_FOR_M1_POI_SWEEP",
                    "poi_touch_close_time": poi_touch_close,
                }
        else:
            continuation = {
                **continuation,
                "status": "WAIT_FOR_M15_FIBONACCI_RETURN",
            }

    # Chemin FVG/liquidité historique conservé comme route distincte.
    fvg_setup = detect_m15_fvg_liquidity_setup(
        m15_data, direction, h4_reaction_confirmed=True,
        swing_lookback=swing_lookback, after_time=h4_close,
    )
    if fvg_setup.get("status") == "M15_SETUP_CONFIRMED":
        sweep_close = fvg_setup.get("sweep_close_time")
        if sweep_close is not None:
            sequence = _closed_m1_sequence(
                m1_data, sweep_close, current_time,
                preserve_sweep_context=True,
            )
            if _m1_confirms(sequence, direction, sweep_after_time=sweep_close):
                return {
                    "status": "AURA_FLOW_SETUP_CONFIRMED",
                    "setup": "M15_FVG_LIQUIDITY",
                    "direction": direction,
                    "reaction": reaction,
                    "m15_setup": fvg_setup,
                    "m1_sequence_data": sequence,
                }

    # Chemin direct : sweep/réintégration M15 après réaction H4,
    # sans exiger de MSS M15, puis MSS + BOS distincts en M1.
    direct = detect_m15_direct_sweep(
        m15_data, direction, h4_reaction_confirmed=True,
        after_time=h4_close, swing_lookback=swing_lookback,
        current_time=current_time,
    )
    if direct.get("status") == "M15_DIRECT_SWEEP_CONFIRMED":
        sequence = _closed_m1_sequence(
            m1_data, direct["sweep_close_time"], current_time,
            preserve_sweep_context=True,
        )
        if _m1_confirms(sequence, direction, sweep_after_time=direct["sweep_close_time"]):
            return {
                "status": "AURA_FLOW_SETUP_CONFIRMED",
                "setup": "DIRECT_M15_SWEEP",
                "direction": direction,
                "reaction": reaction,
                "m15_setup": direct,
                "m1_sequence_data": sequence,
            }

    if continuation.get("status") in (
        "M15_MSS_RETRACEMENT_BOS_CONFIRMED",
        "WAIT_FOR_M1_SEQUENCE",
        "WAIT_FOR_M15_FIBONACCI_RETURN",
        "WAIT_FOR_M1_POI_SWEEP",
    ):
        return {
            "status": continuation.get("status"),
            "setup": "M15_MSS_BOS_FIB_M1",
            "direction": direction,
            "reaction": reaction,
            "m15_setup": continuation,
        }
    if fvg_setup.get("status") == "M15_SETUP_CONFIRMED":
        return {"status": "WAIT_FOR_M1_SEQUENCE",
                "setup": "M15_FVG_LIQUIDITY", "direction": direction,
                "reaction": reaction, "m15_setup": fvg_setup}
    if direct.get("status") == "M15_DIRECT_SWEEP_CONFIRMED":
        return {"status": "WAIT_FOR_M1_SEQUENCE",
                "setup": "DIRECT_M15_SWEEP", "direction": direction,
                "reaction": reaction, "m15_setup": direct}
    return {
        "status": "WAIT_FOR_M15_SETUP",
        "direction": direction,
        "reaction": reaction,
        "continuation_setup": continuation,
        "fvg_setup": fvg_setup,
        "direct_setup": direct,
    }


def route_aura_flow_setups(h4_data, m15_data, m1_data,
                           current_time=None, swing_lookback=2, variant="A",
                           direction_override=None, m15_event_close_time=None):
    """Instrumente les statuts du routeur sans modifier ses décisions."""
    result = _route_aura_flow_setups_impl(
        h4_data, m15_data, m1_data,
        current_time=current_time,
        swing_lookback=swing_lookback,
        variant=variant,
        direction_override=direction_override,
        m15_event_close_time=m15_event_close_time,
    )
    try:
        from engine.route_diagnostics import record_router_result
        record_router_result(variant, result)
    except Exception as error:
        # Les diagnostics ne doivent jamais interrompre un backtest.
        print(f"AVERTISSEMENT diagnostic routeur: {error}", flush=True)
    return result
