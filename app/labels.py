"""The word shown beside every source. "Staging" while the data is staging, empty for live.

One place, so a citation and the check that verifies it can never disagree.
"""

import os
import re

_raw = os.environ.get("CHATBOT_STAGE_LABEL", "Staging").strip()
STAGE = _raw if re.fullmatch(r"[A-Za-z]{0,20}", _raw) else "Staging"


def source(project_name: str, kind: str) -> str:
    return (
        f"{project_name} · {STAGE} {kind}"
        if STAGE
        else f"{project_name} · {kind[0].upper()}{kind[1:]}"
    )
