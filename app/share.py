"""Optional demo sharing through a tunnel (for example a VS Code forwarded port).

Off unless CHATBOT_SHARE_ORIGINS lists exact https origins, comma separated. Each one is added
to the same allow-list the local origins use, so every other check stays unchanged.
"""

import os
import re

from app import envfile

ORIGIN = re.compile(r"https://[a-z0-9]([a-z0-9.-]{0,120}[a-z0-9])?")


def origins() -> frozenset[str]:
    envfile.load()
    items = (
        item.strip().rstrip("/").lower()
        for item in os.environ.get("CHATBOT_SHARE_ORIGINS", "").split(",")
    )
    return frozenset(item for item in items if ORIGIN.fullmatch(item))
