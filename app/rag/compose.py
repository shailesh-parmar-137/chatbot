"""The model writes the visitor-facing reply. Code only lets it through if it kept the facts.

The retrieved, code-built answer is the fact sheet. The model rewrites it in a natural voice
and in the visitor's language. If anything is added, dropped or unsafe, the fact sheet itself
(the older template text) is shown instead, so a bad model reply can never reach a visitor.
"""

import os
import re

from app.dialogue import HEALTH
from app.privacy import unsafe_text
from app.providers import ModelUnavailable
from app.rag.answers import COMMERCIAL

# Safety refusals and system notices keep their reviewed wording.
FIXED = {
    "blocked", "boundary", "unsupported", "imagegen", "health", "busy", "action",
    "readonly", "private", "scope", "claim_check",
}  # fmt: skip
# Conversation kinds carry no facts: the model answers the person, not a data question.
CHAT = {
    "welcome", "thanks", "wellbeing", "feedback", "complaint", "complaint_named",
    "vague", "bye", "help", "unknown", "which", "offtopic",
}  # fmt: skip
NUMBER = re.compile(r"\d+(?:[.,]\d+)?")
NEGATION = re.compile(r"\b(?:not|no|never|without|nahi|nahin|na)\b|n't|नहीं", re.I)
# The assistant has no gender: reject a reply that speaks of itself in the feminine.
FEMININE = re.compile(
    r"\b(?:sakti|karungi|rahi hoon|rahi hun|gayi hoon|chahti|karti hoon|dungi|batungi)\b|सकती|करूंगी|रही हूँ",
    re.I,
)
GREETING = re.compile(r"^(?:hello|hi|hey|namaste|namaskar|नमस्ते)\b[\s!,.:-]*", re.I)
LINK = re.compile(r"https?://|www\.|@", re.I)
# The pattern that caught the message is only a hint about WHICH reply type applies; it must
# not tell the model what the visitor meant, because the pattern can be wrong.
SITUATION = {
    "offtopic": "The message is not about the bakery brand (unrelated, adult, abusive or gibberish). Say calmly that you only help with the brand's products, prices, pack sizes, nutrition and website pages. Do not repeat or describe the message.",
    "which": "The visitor mentioned a detail but not which product. Ask which product.",
}
DEFAULT_SITUATION = "No data question was recognised. Read the message and reply."


def enabled():
    return os.environ.get("CHATBOT_COMPOSE", "0").strip().lower() in {
        "1",
        "true",
        "yes",
    }


def acceptable(text, facts, names, question=""):
    """True when the reply kept the facts and added none."""
    if not isinstance(text, str):
        return False
    text = " ".join(text.split())
    if not 3 <= len(text) <= 900:
        return False
    if FEMININE.search(text):
        return False
    if unsafe_text(text) or LINK.search(text) and not LINK.search(facts):
        return False
    if HEALTH.search(text) and not HEALTH.search(facts):
        return False
    # Money or sales words (discount, offer, stock, delivery…) must already be in the facts.
    if any(
        m.group(0).casefold() not in facts.casefold() for m in COMMERCIAL.finditer(text)
    ):
        return False
    if set(NUMBER.findall(text)) != set(NUMBER.findall(facts)):
        return False
    if any(name.casefold() not in text.casefold() for name in names):
        return False
    if facts and len(NEGATION.findall(text)) > len(NEGATION.findall(facts)) + 1:
        return False
    return len(text) <= max(300, 2 * len(facts) + 120)


def compose(result, question, project, provider):
    """Replace the template text with a model reply that passed `acceptable`; else do nothing."""
    write = getattr(provider, "compose", None)
    wording = result.get("wording")
    if not callable(write) or wording in FIXED:
        return False
    chat = wording in CHAT
    if not chat and result.get("status") not in {"answered", "unavailable"}:
        return False
    facts = "" if chat else result.get("answer", "")
    if not chat and not facts:
        return False
    sources = result.get("sources") or []
    # A product named in the facts must stay named; a page label that is not in the text need not.
    names = [
        s["name"]
        for s in sources
        if isinstance(s, dict)
        and s.get("name")
        and s["name"].casefold() in facts.casefold()
    ]
    situation = SITUATION.get(
        wording, DEFAULT_SITUATION if chat else "Answer using the facts."
    )
    try:
        text = write(question, facts, result["language"], situation)
    except (ModelUnavailable, ValueError, TypeError, KeyError):
        return False
    if not acceptable(text, facts, names):
        return False
    text = text.strip()
    if wording != "welcome":
        # Only a greeting from the visitor deserves a greeting back; never open other replies with one.
        text = GREETING.sub("", text, count=1).strip()
        text = text[:1].upper() + text[1:]
    result["reply"] = text
    result["template"] = result.get("answer")
    if chat or not sources:
        result["answer"] = text
    result["composed"] = True
    return True


READ = {}


def understand(question, provider):
    """('winkies' | 'other', clear English rewrite) by the model's reading; (None, '') if unsure."""
    key = (getattr(provider, "chat", id(provider)), question)
    if key in READ:
        return READ[key]
    judge = getattr(provider, "judge", None)
    if not callable(judge):
        return None, ""
    for _ in range(2):  # one retry: a single timeout must not turn a real question away
        try:
            value = judge(question)
        except (ModelUnavailable, ValueError, TypeError, KeyError):
            continue
        if isinstance(value, str):
            value = (value, "")
        if len(READ) >= 256:
            READ.clear()
        READ[key] = value
        return value
    return None, ""


def topic(question, provider):
    return understand(question, provider)[0]
