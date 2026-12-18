"""Progress reporting shared by long-running backtest stages."""

import os


def report_progress(message):
    """Write progress to stdout and, when configured, an append-only file."""
    print(message, flush=True)
    path = os.environ.get("AURA_FLOW_PROGRESS_PATH")
    if path:
        with open(path, "a", encoding="utf-8") as progress_file:
            progress_file.write(message + "\n")
            progress_file.flush()
