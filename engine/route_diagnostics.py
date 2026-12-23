"""Append-only diagnostics for AURA FLOW router outcomes.

Diagnostics are opt-in through AURA_FLOW_ROUTER_DIAGNOSTICS_PATH.
They never affect setup selection or trade execution.
"""
import json
import os


def record_router_result(variant, result):
    path = os.environ.get("AURA_FLOW_ROUTER_DIAGNOSTICS_PATH")
    if not path:
        return
    reaction = result.get("reaction") or {}
    setup = result.get("m15_setup") or result.get("continuation_setup") or {}
    row = {
        "variant": str(variant),
        "status": result.get("status"),
        "direction": result.get("direction"),
        "reaction_status": reaction.get("status"),
        "reaction_direction": reaction.get("direction"),
        "reaction_type": reaction.get("h4_reaction_type"),
        "reaction_close_time": (
            str(reaction.get("h4_reaction_close_time"))
            if reaction.get("h4_reaction_close_time") is not None else None
        ),
        "m15_status": setup.get("status"),
        "m15_setup": result.get("setup"),
    }
    with open(path, "a", encoding="utf-8") as handle:
        handle.write(json.dumps(row, default=str, sort_keys=True) + "\\n")
