"""Only validated fields and source excerpts can reach visitors."""

import re

from app.knowledge.passages import BOUNDARY, MAX_SENTENCES
from app.labels import source as source_label
from app.privacy import unsafe_text
from app.projects import Project
from app.provider import Selector
from app.rag.retrieval import CatalogIndex, Matches

CONFLICT = {
    "en": "The catalog has conflicting details for this product. I can’t verify the answer.",
    "hi": "इस प्रोडक्ट की जानकारी कैटलॉग में अलग-अलग है। जवाब की पुष्टि नहीं हो सकी।",
    "hinglish": "Catalog mein is product ki details alag-alag hain. Jawab verify nahi ho paya.",
}

MESSAGES = {
    "en": (
        'I can\'t confirm that, because I don\'t have it in the Winkies data. I only know product names, prices, pack sizes, nutrition labels and the website pages. You can ask, for example, "Choco Swiss Roll price", "cakes under 100" or "nutrition of English Tea Cake".',
        "Which product do you mean?",
        "Starting price",
        "Pack",
        "Matching products:",
    ),
    "hi": (
        'मैं यह पक्का नहीं कर सकता, क्योंकि विंकीज़ के डेटा में यह जानकारी नहीं है। मेरे पास सिर्फ़ प्रोडक्ट के नाम, कीमत, पैक साइज़, न्यूट्रिशन लेबल और वेबसाइट के पेज हैं। आप पूछ सकते हैं, जैसे "Choco Swiss Roll की कीमत", "100 से कम केक" या "English Tea Cake का न्यूट्रिशन"।',
        "कौन सा प्रोडक्ट चाहिए?",
        "शुरुआती कीमत",
        "पैक",
        "ये प्रोडक्ट मिले:",
    ),
    "hinglish": (
        'Ye main confirm nahi kar sakta, kyunki Winkies ke data me ye jaankari nahi hai. Mere paas sirf products ke naam, price, pack size, nutrition label aur website ke pages hain. Aap pooch sakte ho, jaise "Choco Swiss Roll ka price", "100 se kam cake" ya "English Tea Cake ka nutrition".',
        "Kaunsa product chahiye?",
        "Shuruaati price",
        "Pack",
        "Ye products mile:",
    ),
}


ONE_MATCH = {
    "en": "Matching product:",
    "hi": "ये प्रोडक्ट मिला:",
    "hinglish": "Ye product mila:",
}

PACK_PRICE_NOTE = {
    "en": "The catalog gives a starting price only. The exact price for this pack is unconfirmed.",
    "hi": "कैटलॉग में सिर्फ शुरुआती कीमत है। इस पैक की सटीक कीमत की पुष्टि नहीं हुई है।",
    "hinglish": "Catalog mein sirf shuruaati price hai. Is pack ki exact price confirm nahi hai.",
}

MISSING = {
    "en": {
        "price": "Starting price unavailable.",
        "pack": "Pack size unavailable.",
        "description": "Description unavailable.",
    },
    "hi": {
        "price": "शुरुआती कीमत उपलब्ध नहीं है।",
        "pack": "पैक का साइज़ उपलब्ध नहीं है।",
        "description": "विवरण उपलब्ध नहीं है।",
    },
    "hinglish": {
        "price": "Shuruaati price nahi mili.",
        "pack": "Pack size nahi mila.",
        "description": "Description nahi mili.",
    },
}

# Description selection cannot bypass structured prices or promise live availability.
COMMERCIAL = re.compile(
    r"[₹$€£]|\b(?:inr|rs|rupees?|price|mrp|discount|offer|stock|orders?|delivery)\b"
    r"|कीमत|रुपये|ऑर्डर|डिलीवरी|https?://",
    re.IGNORECASE,
)


def supported(doc, index: CatalogIndex, project: Project):
    """Check every displayed field against the original scoped record."""
    source = index.products.get(doc["slug"])
    if not source or index.scope != project.scope:
        return False
    if any(unsafe_text(source[key]) for key in ("name", "slug", "pack", "description")):
        return False
    if any(doc[key] != source[key] for key in ("slug", "name", "price")):
        return False
    if doc["pack"] != (source["pack"] if "pack" in project.allowed_fields else ""):
        return False
    # A passage can be a subset of the full description, but never a clipped
    # sentence such as "added sugar" taken from "contains no added sugar".
    whole = BOUNDARY.split(source["description"].strip())
    parts = BOUNDARY.split(doc["description"].strip())
    return any(whole[i : i + len(parts)] == parts for i in range(len(whole)))


def select_excerpt(name, text, selector):
    excerpts = tuple(
        sentence
        for sentence in BOUNDARY.split(text.strip())[:MAX_SENTENCES]
        if sentence and not COMMERCIAL.search(sentence)
    )
    if not excerpts:
        return None
    # Give the adapter a copy so it cannot mutate the verified source text.
    # The model needs only a verified product name and candidate sentences.
    choice = selector.select(f"Describe {name}", list(excerpts))
    if type(choice) is not int or not 0 <= choice < len(excerpts):
        return None
    return excerpts[choice]


def verify_citations(result, index: CatalogIndex, project: Project):
    """Fail closed if a record reference no longer belongs to this response."""
    sources = result["sources"]
    if bool(sources) != (result["status"] in {"answered", "clarify"}):
        raise ValueError("Missing or unexpected source")
    for source, citation in zip(sources, result["citations"], strict=True):
        record = index.products.get(source["slug"])
        if (
            not record
            or index.scope != project.scope
            or citation["project_id"] != project.scope.project_id
            or citation["source"] != source_label(project.name, "catalog")
            or citation["slug"] != record["slug"]
            or citation["name"] != record["name"]
            or source["name"] != record["name"]
            or citation["snapshot_id"] != str(index.snapshot_id)
            or citation["synced_at"] != index.synced_at
            or "name" not in citation["fields"]
            or not set(citation["fields"]) <= {"name", *project.allowed_fields}
            or any(not record[field] for field in citation["fields"])
        ):
            raise ValueError("Invalid catalog citation")


# A long catalog must not become a wall of text in a small chat window.
LIST_LIMIT = 4
MORE = {
    "en": "…and {k} more not shown.",
    "hinglish": "…aur {k} products baaki hain.",
    "hi": "…और {k} प्रोडक्ट बाकी हैं।",
}


def limit_list(result, language, limit=LIST_LIMIT):
    """Keep the first few bullets. Sources and citations shrink with them, so they still match."""
    lines = result["answer"].split("\n")
    head, bullets = lines[0], lines[1:]
    if len(bullets) <= limit or len(result["sources"]) != len(bullets):
        return 0
    k = len(bullets) - limit
    if k == 1:  # a lone hidden item is no saving: show it
        return 0
    result["answer"] = "\n".join(
        [
            head,
            *bullets[:limit],
            MORE[language if language in MORE else "en"].format(k=k),
        ]
    )
    result["sources"] = result["sources"][:limit]
    result["citations"] = result["citations"][:limit]
    return k


def refused(language, snapshot):
    return {
        "status": "unavailable",
        "language": language,
        "answer": MESSAGES[language][0],
        "synced_at": snapshot["synced_at"].isoformat(),
        "snapshot_id": str(snapshot["snapshot_id"]),
        "sources": [],
        "citations": [],
        "missing_fields": [],
    }


def render(
    matches: Matches,
    selector: Selector,
    index: CatalogIndex,
    project: Project,
):
    language = matches.language
    unknown, clarify, price, pack, catalog = MESSAGES[language]
    snapshot_id = str(index.snapshot_id)

    def result(status="unavailable", text=unknown, docs=(), facts=(), missing=()):
        return {
            "status": status,
            "language": language,
            "answer": text,
            "synced_at": index.synced_at,
            "snapshot_id": snapshot_id,
            "sources": [{"name": p["name"], "slug": p["slug"]} for p in docs],
            "citations": [
                {
                    "source": source_label(project.name, "catalog"),
                    "project_id": project.scope.project_id,
                    "name": p["name"],
                    "slug": p["slug"],
                    "snapshot_id": snapshot_id,
                    "synced_at": index.synced_at,
                    "fields": ["name", *fields],
                }
                for p, fields in zip(docs, facts, strict=True)
            ],
            "missing_fields": list(missing),
        }

    docs = matches.docs
    if matches.reason == "conflict":
        return result("conflict", CONFLICT[language])
    if not docs or not all(supported(p, index, project) for p in docs):
        return result()
    if matches.reason in {"ambiguous", "browse"}:
        clarify_needed = matches.reason == "ambiguous"
        priced = (
            matches.reason == "browse"
            and "price" in matches.fields
            and set(matches.fields) <= {"price", "pack"}
        )
        with_pack = priced and "pack" in matches.fields
        if priced and (
            "price" not in project.allowed_fields or any(not p["price"] for p in docs)
        ):
            return result()
        labels = [
            p["name"]
            + (
                f" · {price} {project.currency}{p['price']}"
                + (f" · {pack} {p['pack']}" if with_pack and p["pack"] else "")
                if priced
                else (" · " + p["pack"] if p["pack"] else "")
            )
            for p in docs
        ]
        response = result(
            "clarify" if clarify_needed else "answered",
            (
                clarify
                if clarify_needed
                else catalog
                if len(docs) > 1
                else ONE_MATCH[language]
            )
            + "\n"
            + "\n".join("• " + label for label in labels),
            docs,
            [
                ["price", *(["pack"] if with_pack and p["pack"] else [])]
                if priced
                else (["pack"] if p["pack"] else [])
                for p in docs
            ],
        )
        for source, label in zip(response["sources"], labels, strict=True):
            source["label"] = label
        return response

    p = docs[0]
    facts, lines, missing = [], [], []
    for field in matches.fields or ("description",):
        value = p[field] if field in project.allowed_fields else ""
        if field == "description" and value:
            value = select_excerpt(p["name"], value, selector)
        if not value or not value.strip():
            missing.append(field)
            continue
        facts.append(field)
        if field == "price":
            lines.append(f"{price} · {project.currency}{value}")
        elif field == "pack":
            lines.append(f"{pack} · {value}")
        else:
            lines.append(value)
    gaps = [MISSING[language][field] for field in missing]
    if not facts:
        return result(text="\n".join(gaps), missing=missing)
    label = p["name"]
    identified_pack = p["pack"] and (
        matches.reason == "selected" or matches.pack_matched
    )
    if identified_pack and "pack" not in facts:
        label += " · " + p["pack"]
        facts.append("pack")
    if identified_pack and "price" in facts:
        lines.append(PACK_PRICE_NOTE[language])
    lines.extend(gaps)
    return result("answered", "\n".join([label, *lines]), [p], [facts], missing)
