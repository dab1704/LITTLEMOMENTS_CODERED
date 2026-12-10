"""Decides the final level. It can only go up, never down."""
from pathlib import Path

import yaml

RULES_FILE = Path(__file__).parent / "rules.yaml"
LEVELS = yaml.safe_load(RULES_FILE.read_text(encoding="utf-8"))["levels"]


def combine(levels):
    """Return the highest level in the list.

    Pass the safety gate level plus any other signals, for example:
        combine(["EMERGENCY", "ROUTINE"])  ->  "EMERGENCY"
    A misspelt level raises ValueError, so it is never silently ignored.
    """
    # LEVELS[0] (ROUTINE) is included so an empty list still gives an answer.
    return max([LEVELS[0], *levels], key=LEVELS.index)
