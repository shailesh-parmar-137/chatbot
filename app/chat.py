"""Grounded catalog search. The LLM may select an excerpt but never write facts."""

import re

from app.provider import Provider
from app.store import Index

ALIASES = {
    "cakes": "cake",
    "rolls": "roll",
    "vanila": "vanilla",
    "chocolate": "choco",
    "केक": "cake",
    "वनीला": "vanilla",
    "वैनिला": "vanilla",
    "वेनिला": "vanilla",
    "वैनिलाः": "vanilla",
    "नोवो": "novo",
    "फिंगर": "finger",
    "चॉकलेट": "choco",
    "चोको": "choco",
    "विंकीज": "winkies",
    "स्विस": "swiss",
    "रोल": "roll",
    "स्ट्रॉबेरी": "strawberry",
    "फ्रूट": "fruit",
    "बटर": "butter",
    "स्लाइस": "slice",
    "मिनी": "mini",
    "टी": "tea",
}
FILLER = set(
    """winkies a the is are there about which tell me show i want list all please do you have
of how what s for in give your products product options catalogue catalog flavours flavors available
ka ke ki ko starting hai hain h kya kitne kitna kitni batao bataiye btao dikhao kaun konse kaunse se sa wale wala
wali mujhe mein mai aur milta milti milega chahiye baare bare
की का के है हैं क्या कितना कितनी कितने बताओ बताइए बारे में मुझे कौन से सभी दिखाओ""".split()
)
FIELDS = {
    "price": set(
        "price prices cost rate much daam dam kimat keemat rupaye कीमत दाम रेट प्राइस".split()
    ),
    "pack": set("pack weight size wajan vajan grams वजन पैक".split()),
    "description": set(
        "info information detail details description describe jankari जानकारी विवरण".split()
    ),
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


def tokens(text):
    words = re.findall(r"[a-z0-9]+|[\u0900-\u097f]+", text.lower())
    return {ALIASES.get(w, w) for w in words}


def answer(question: str, index: Index, provider: Provider, language="auto"):
    words = tokens(question)
    if language == "auto":
        language = (
            "hi"
            if re.search(r"[\u0900-\u097f]", question)
            else (
                "hinglish"
                if words.intersection(
                    "ka ki ke hai hain batao kya kitna dikhao mujhe".split()
                )
                else "en"
            )
        )
    unknown, clarify, price, pack, catalog = MESSAGES[language]

    def result(status="unavailable", text=unknown, docs=()):
        return {
            "status": status,
            "answer": text,
            "synced_at": index.synced_at,
            "sources": [{"name": p["name"], "slug": p["slug"]} for p in docs],
        }

    fields = [key for key, vocab in FIELDS.items() if words & vocab]
    query = words.difference(FILLER, *FIELDS.values())
    if len(fields) > 1 or not words:
        return result()
    browse = (
        not query
        and not fields
        and bool(words & {"products", "catalog", "catalogue", "flavours", "flavors"})
    )
    if not query and not browse:
        return result()
    # Require all identifying terms. A nearby vector alone cannot establish a product.
    possible = {
        p["slug"] for p in index.products.values() if query <= tokens(p["name"])
    }
    if not possible:
        return result()
    vector = provider.embed([" ".join(sorted(query)) or "Winkies products"])[0]
    ranked = [(p, score) for p, score in index.rank(vector) if p["slug"] in possible]
    if not ranked or ranked[0][1] < 0.20:
        return result()
    docs = [p for p, _ in ranked]
    exact = [p for p in docs if tokens(p["name"]) - FILLER == query]
    if len(exact) == 1:
        docs = exact
    if len(docs) > 1 or browse:
        return result(
            "clarify" if fields else "answered",
            (clarify if fields else catalog)
            + "\n"
            + "\n".join("• " + p["name"] for p in docs),
            docs,
        )
    p = docs[0]
    field = fields[0] if fields else "description"
    value = p[field]
    if not value:
        return result()
    if field == "price":
        text = f"{price} · ₹{value}"
    elif field == "pack":
        text = f"{pack} · {value}"
    else:
        excerpts = re.split(r"(?<=[.!?])\s+", value)[:8]
        choice = provider.select(question, excerpts)
        if type(choice) is not int or not 0 <= choice < len(excerpts):
            return result()
        text = excerpts[choice]
    return result("answered", p["name"] + "\n" + text, [p])
