"""Read CHATBOT_* settings from a local .env file. Real environment variables win.

Only plain KEY=VALUE lines are read, never executed. Only CHATBOT_* names and
CHAT_MODEL are accepted, so a stray line cannot change anything else.
"""

import os
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LINE = re.compile(r"^\s*((?:CHATBOT_[A-Z_]+)|CHAT_MODEL)\s*=\s*(.*?)\s*$")


def load(path=None):
    if path is None:
        if os.environ.get("CHATBOT_ENV_FILE") == "off":
            return
        path = ROOT / ".env"
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return
    for line in text.splitlines():
        found = LINE.match(line)
        if not found or line.lstrip().startswith("#"):
            continue
        name, value = found.groups()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "'\"":
            value = value[1:-1]
        if value:
            os.environ.setdefault(name, value)
