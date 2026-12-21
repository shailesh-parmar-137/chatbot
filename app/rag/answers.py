"""Only validated fields and source excerpts can reach visitors."""

from app.knowledge.passages import BOUNDARY, MAX_SENTENCES
from app.provider import Selector
from app.rag.retrieval import Matches

MESSAGES = {
    "en": (
        "I couldn't verify that in this catalog. Try a product name, starting price or pack size.",
        "Which product do you mean?",
        "Starting price",
        "Pack",
        "Catalog matches",
    ),
    "hi": (
        "कैटलॉग में यह जानकारी नहीं मिली। प्रोडक्ट का नाम, शुरुआती कीमत या पैक का साइज़ पूछें।",
        "कौन सा प्रोडक्ट चाहिए?",
        "शुरुआती कीमत",
        "पैक",
        "कैटलॉग में मिले प्रोडक्ट",
    ),
    "hinglish": (
        "Catalog mein ye information nahi mili. Product ka naam, starting price ya pack size pooch sakte ho.",
        "Kaunsa product chahiye?",
        "Shuruaati price",
        "Pack",
        "Catalog mein ye mile",
    ),
}


def render(
    question: str, matches: Matches, selector: Selector, synced_at: str, currency: str
):
    unknown, clarify, price, pack, catalog = MESSAGES[matches.language]

    def result(status="unavailable", text=unknown, docs=()):
        return {
            "status": status,
            "answer": text,
            "synced_at": synced_at,
            "sources": [{"name": p["name"], "slug": p["slug"]} for p in docs],
        }

    docs = matches.docs
    if not docs:
        return result()
    if len(docs) > 1 or matches.browse:
        return result(
            "clarify" if matches.field else "answered",
            (clarify if matches.field else catalog)
            + "\n"
            + "\n".join("• " + p["name"] for p in docs),
            docs,
        )
    p = docs[0]
    field = matches.field or "description"
    value = p[field]
    if not value:
        return result()
    if field == "price":
        text = f"{price} · {currency}{value}"
    elif field == "pack":
        text = f"{pack} · {value}"
    else:
        excerpts = BOUNDARY.split(value)[:MAX_SENTENCES]
        choice = selector.select(question, excerpts)
        if type(choice) is not int or not 0 <= choice < len(excerpts):
            return result()
        text = excerpts[choice]
    return result("answered", p["name"] + "\n" + text, [p])
