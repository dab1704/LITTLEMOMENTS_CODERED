"""Score the validated EPDS. The wording lives in the yaml files, never in code."""
from pathlib import Path

import yaml

from backend.safety.rules import combine

# Both language files must use the same directions; scoring reads the English one.
FORM_FILE = Path(__file__).parent / "epds_en.yaml"

# Config: the two score tiers.
# 13 or more -> REFER. docs/SPEC.md, citing Fernandes et al. 2011 (PubMed 21061137).
#   TODO: confirm in the paper; that Kannada validation was done during pregnancy.
# 10 to 12   -> MONITOR. The official English sheet marks 10 or more as "possible".
REFER_AT = 13
MONITOR_AT = 10


def load_form():
    return yaml.safe_load(FORM_FILE.read_text(encoding="utf-8"))


def load_items():
    return load_form()["items"]


def source():
    """Attribution for the scale. It must travel with every use."""
    return load_form()["source"]


def score(answers):
    """answers = the chosen option index (0 to 3) for each of the 10 items."""
    if len(answers) != 10 or any(type(a) is not int or not 0 <= a <= 3 for a in answers):
        raise ValueError("need 10 answers, each 0, 1, 2 or 3")
    points = []
    for item, chosen in zip(load_items(), answers, strict=True):
        if item["direction"] not in ("forward", "reverse"):
            raise ValueError(f"item {item['number']}: unknown direction")
        points.append(chosen if item["direction"] == "forward" else 3 - chosen)
    total = sum(points)
    return {"total": total, "item10_points": points[9], "flag": total >= REFER_AT}


def level_for(result):
    """Item 10 above 0 is EMERGENCY whatever the total. combine() never lowers."""
    return combine([
        "MONITOR" if result["total"] >= MONITOR_AT else "ROUTINE",
        "REFER" if result["flag"] else "ROUTINE",
        "EMERGENCY" if result["item10_points"] > 0 else "ROUTINE",
    ])
