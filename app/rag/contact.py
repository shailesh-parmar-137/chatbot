"""Brand contact details and sales platforms, read verbatim from saved public pages."""

import re

from app.labels import source as source_label
from app.privacy import normalized
from app.projects import WINKIES
from app.rag.answers import refused
from app.rag.query import parse

WORD = r"(?<![\w])(?:{})(?![\w])"
CONTACT = re.compile(
    WORD.format(
        r"contact|contact us|phone|mobile number|call|calling|help\s*line|helpline|toll[\s-]?free|"
        r"customer\s+(?:care|support|service)|support|e-?mail|mail\s+id|reach|office|hq|"
        r"head\s*office|headquarters?|registered|address|sampark|bulk|corporate gifting|"
        r"distribution|partnership|dealership|franchise|feedback|complaint|number|located|location|situated|"
        r"संपर्क|फोन|फ़ोन|नंबर|ईमेल|पता|हेल्पलाइन"
    ),
    re.I,
)
EMAIL = re.compile(WORD.format(r"e-?mail|mail|ईमेल"), re.I)
PHONE = re.compile(
    WORD.format(
        r"phone|call|calling|ring|number|no|help\s*line|helpline|toll[\s-]?free|mobile|whatsapp|फोन|फ़ोन|नंबर|हेल्पलाइन|timing|timings|hours"
    ),
    re.I,
)
ADDRESS = re.compile(
    WORD.format(
        r"address|office|hq|head\s*office|headquarters?|registered|location|located|pata|पता"
    ),
    re.I,
)
TOPIC = re.compile(
    WORD.format(
        r"bulk|corporate gifting|distribution|partnership|dealership|franchise"
    ),
    re.I,
)
WHERE_TO_BUY = re.compile(
    r"\bavailable\s+on\b|\b(?:blinkit|zepto|instamart|swiggy)\b"
    r"|\b(?:where|kahan|kaha|kidhar)\b.{0,30}\b(?:buy|purchase|order|kharid\w*|milega|milta|mil\s+sakta|le\s+sakta|available)\b"
    r"|\bhow\s+(?:can|do|to)\s+(?:i\s+)?(?:buy|order|get|purchase)\b"
    r"|\b(?:kese|kaise|kaisey)\b.{0,30}\b(?:buy|purchase|order|kharid\w*|le|lu|milega|milta|mil\s+sakta)\b"
    r"|\b(?:buy|order)\s+(?:online|kahan)\b|कहाँ\s+से\s+(?:खरीद|मिल)|कहां\s+से\s+(?:खरीद|मिल)",
    re.I,
)
LEAD = {
    "en": "",
    "hinglish": "Winkies ki website par ye likha hai:\n",
    "hi": "विंकीज़ की वेबसाइट पर लिखा है:\n",
}
LABEL = re.compile(r"^Contact · ")


def kind(body):
    if "@" in body:
        return "email"
    if re.search(r"(?<!\d)\d{10,11}(?!\d)", body):
        return "phone"
    return "address"


MAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+")
NUMBER = re.compile(r"(?<!\d)(\d{10,11})(?!\d)")


def contact_links(bodies):
    """Tap targets read from the saved contact text itself: email, phone and address."""
    out = []
    for body in bodies:
        found = kind(body)
        if found == "email" and (m := MAIL.search(body)):
            out.append({"type": "email", "value": m.group(0)})
        elif found == "phone" and (m := NUMBER.search(body)):
            out.append({"type": "phone", "value": m.group(1)})
        elif found == "address":
            out.append({"type": "map", "value": " ".join(body.split())})
    return out[:4]


def contact_answer(question, index, project, language):
    """Deterministic answer from the saved contact page. None if not a contact question."""
    text = normalized(question)
    buying = bool(WHERE_TO_BUY.search(text))
    wanted = bool(CONTACT.search(text))
    if (not buying and not wanted) or project.scope != WINKIES:
        return None
    if index.scope != WINKIES:
        return None
    query = parse(question, project, language)
    # A named product keeps the stricter catalog path.
    names = {
        word
        for row in index.products.values()
        for word in re.findall(r"[a-z]+", row["name"].lower())
    } - {"winkies", "cake", "cakes", "roll", "swiss", "slice", "fruit", "veg", "mini"}
    if set(re.findall(r"[a-z]+", text.lower())) & names or {"price", "pack"} & set(
        query.fields
    ):
        return None
    sections = getattr(index, "sections", None)
    saved = sections() if callable(sections) else []
    if buying and not wanted:
        pool = [(n, s) for n, s in enumerate(saved) if s.title == "Also available on"]
        label = "Also available on"
    else:
        pool = [(n, s) for n, s in enumerate(saved) if LABEL.match(s.title)]
        label = "Contact"
        details = [(n, s) for n, s in pool if "How can we help" not in s.title]
        if TOPIC.search(text):
            pool = [(n, s) for n, s in pool if "How can we help" in s.title] + [
                (n, s) for n, s in details if kind(s.body) == "email"
            ]
        else:
            asked = [
                name
                for name, pattern in (
                    ("email", EMAIL),
                    ("phone", PHONE),
                    ("address", ADDRESS),
                )
                if pattern.search(text)
            ]
            pool = [(n, s) for n, s in details if kind(s.body) in asked] or details
    pool = [(n, s) for n, s in pool if s.slug in {"contact", "home"}]
    if not pool:
        return None
    language = query.language
    body = "\n\n".join(
        f"{s.title.removeprefix('Contact · ')}: {s.body}"
        if label == "Contact"
        else s.body
        for _, s in pool
    )
    result = refused(language, index.snapshot)
    source = {"slug": pool[0][1].slug, "name": label}
    links = contact_links(s.body for _, s in pool) if label == "Contact" else []
    return result | {
        "contact_links": links,
        "status": "answered",
        "answer": label + "\n" + body,
        "reply": LEAD[language] + body if language != "en" else body,
        "wording": "source_excerpt",
        "sources": [source],
        "citations": [
            source
            | {
                "source": source_label(project.name, "website"),
                "project_id": project.scope.project_id,
                "snapshot_id": str(index.snapshot_id),
                "synced_at": index.synced_at,
                "fields": ["title", "body"],
                "section_ids": [n for n, _ in pool],
                "selection": "contact_details",
            }
        ],
    }
