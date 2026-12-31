"""A small sliding-window limit on questions, per visitor and overall.

Every question can cost the AI provider several calls, so one visitor (or a script) must not be
able to use up the daily quota for everyone. Limits come from the environment:
CHATBOT_RATE_PER_MINUTE (per visitor, default 10) and CHATBOT_RATE_GLOBAL (all visitors, default
30) and CHATBOT_MODEL_PER_MINUTE (AI calls, default 12). Set a value to 0 to turn that limit off.
"""

import os
import threading
import time
from collections import defaultdict, deque

WINDOW = 60.0
_lock = threading.Lock()
_visitors = defaultdict(deque)
_everyone = deque()


def _limit(name, default):
    try:
        return max(0, int(os.environ.get(name, default)))
    except ValueError:
        return default


def visitor_id(request):
    """The visitor's address. Behind a tunnel or proxy the first forwarded address is the visitor."""
    forwarded = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
    if forwarded and len(forwarded) <= 64:
        return forwarded
    return request.client.host if request.client else "unknown"


def retry_after(who, now=None):
    """Seconds to wait when this visitor (or everyone) is over the limit, else 0. Counts one question."""
    now = time.monotonic() if now is None else now
    per, total = (
        _limit("CHATBOT_RATE_PER_MINUTE", 20),
        _limit("CHATBOT_RATE_GLOBAL", 150),
    )
    with _lock:
        for line in (_visitors[who], _everyone):
            while line and now - line[0] >= WINDOW:
                line.popleft()
        if per and len(_visitors[who]) >= per:
            return max(1, int(WINDOW - (now - _visitors[who][0])) + 1)
        if total and len(_everyone) >= total:
            return max(1, int(WINDOW - (now - _everyone[0])) + 1)
        _visitors[who].append(now)
        _everyone.append(now)
        if len(_visitors) > 5000:  # forget visitors who have gone quiet
            for key in [k for k, line in _visitors.items() if not line][:1000]:
                del _visitors[key]
    return 0


_model = deque()


def model_slot(reserve=0, now=None):
    """Take one AI call from this minute's budget, or say no.

    The free AI plan allows only a few calls a minute for the whole project (15 now), and one
    question can use several. The optional calls (wording, re-reading) stop a little early so the
    ones that matter still get through. CHATBOT_MODEL_PER_MINUTE=0 turns this off.
    """
    now = time.monotonic() if now is None else now
    budget = _limit("CHATBOT_MODEL_PER_MINUTE", 12)
    if not budget:
        return True
    with _lock:
        while _model and now - _model[0] >= WINDOW:
            _model.popleft()
        if len(_model) >= budget - reserve:
            return False
        _model.append(now)
    return True


def reset():
    with _lock:
        _visitors.clear()
        _everyone.clear()
        _model.clear()
