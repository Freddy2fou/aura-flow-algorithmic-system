"""AURA FLOW — unique H4/M15-aligned strategy connector.

The H4 BOS/MSS defines the only allowed direction. Execution has two contexts:
inside a qualified H4 zone, or outside it. Both use M15 POIs and M1 MSS->BOS.
"""
import pandas as pd

from engine.aura_flow_unified import (
    evaluate_aura_flow_context,
    reset_aura_flow_cache,
)
from engine.signal_engine import generate_signal


def reset_strategy_cache():
    """Clear cached H4/M15 structure and POIs between independent backtests."""
    reset_aura_flow_cache()


def generate_aura_flow_signal(index, history, timeframes):
    """Generate a signal only through the user's unified AURA FLOW rules."""
    if history is None or history.empty or "time" not in history.columns:
        return None

    h4_data = timeframes.get("H4_STRUCTURED", timeframes.get("H4"))
    m15_data = timeframes.get("M15_STRUCTURED", timeframes.get("M15"))
    m1_data = timeframes.get("M1_STRUCTURED", timeframes.get("M1"))
    if any(data is None or data.empty for data in (h4_data, m15_data, m1_data)):
        return None

    # Do not impose an unrequested time limit on valid structure or retests.
    # The supplied timeframe frames already contain only candles available
    # at the current decision time.
    h4_recent = h4_data.copy()
    m15_recent = m15_data.copy()
    m1_recent = m1_data.copy()
    current_price = float(history.iloc[-1]["close"])
    current_time = (
        pd.to_datetime(history.iloc[-1]["time"]) + pd.Timedelta(minutes=1)
    )

    context = evaluate_aura_flow_context(
        h4_recent,
        m15_recent,
        m1_recent,
        current_price=current_price,
        current_time=current_time,
    )
    if context.get("status") != "AURA_FLOW_ENTRY_READY":
        return None

    direction = context["direction"]
    result = generate_signal(
        h4_bias=direction,
        m15_direction=direction,
        price_in_h4_zone=context["price_in_h4_zone"],
        m15_sweep=None,
        m1_mss=None,
        m1_bos=None,
        entry=current_price,
        m1_data=m1_recent,
        m1_sequence_data=context["m1_sequence"],
        h4_data=h4_recent,
        m15_data=m15_recent,
        confirmed_direction=direction,
        setup_type=context["scenario"],
    )
    if result.get("status") != "ENTRY_CONFIRMED":
        return None

    return {
        "signal": result["signal"],
        "direction": result["signal"],
        "stop_loss": result["stop_loss"],
        "structural_target": result["structural_target"],
        "scenario": result["scenario"],
        "target_timeframe": result["target_timeframe"],
        "diagnostics": {
            "strategy": "AURA_FLOW_UNIFIED_H4_M15_ALIGNED",
            "h4_bias": direction,
            "m15_direction": direction,
            "execution_context": context["scenario"],
            "price_in_h4_zone": context["price_in_h4_zone"],
            "h4_structure": context["h4_structure"],
            "h4_zone": context["h4_zone"],
            "m15_structure": context["m15_structure"],
            "m15_zone": context["m15_zone"],
            "m1_confirmation": "MSS_THEN_DISTINCT_BOS",
        },
    }
