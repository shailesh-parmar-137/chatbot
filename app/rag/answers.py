"""Only validated fields and source excerpts can reach visitors."""

from app.knowledge.passages import BOUNDARY, MAX_SENTENCES
from app.provider import Selector
from app.rag.retrieval import Matches

CONFLICT = {
    "en": "The catalog has conflicting details for this product. I can’t verify the answer.",
    "hi": "इस प्रोडक्ट की जानकारी कैटलॉग में अलग-अलग है। जवाब की पुष्टि नहीं हो सकी।",
    "hinglish": "Catalog mein is product ki details alag-alag hain. Jawab verify nahi ho paya.",
}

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
    if matches.reason == "conflict":
        return result("conflict", CONFLICT[matches.language])
    if not docs:
        return result()
    if matches.reason in {"ambiguous", "browse"}:
        clarify_needed = matches.reason == "ambiguous"
        labels = [p["name"] + (" · " + p["pack"] if p["pack"] else "") for p in docs]
        response = result(
            "clarify" if clarify_needed else "answered",
            (clarify if clarify_needed else catalog)
            + "\n"
            + "\n".join("• " + label for label in labels),
            docs,
        )
        for source, label in zip(response["sources"], labels, strict=True):
            source["label"] = label
        return response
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
    label = p["name"]
    if matches.reason == "selected" and p["pack"] and field != "pack":
        label += " · " + p["pack"]
    return result("answered", label + "\n" + text, [p])
