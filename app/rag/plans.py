"""Build optional conversational replies from checked, language-independent facts."""

import re
from dataclasses import dataclass

from app.knowledge.passages import BOUNDARY, MAX_SENTENCES
from app.privacy import unsafe_text
from app.providers import ModelUnavailable
from app.rag.answers import COMMERCIAL, PACK_PRICE_NOTE

# Wording is authored. Product, amount and unit always come from the current row.
PRODUCT = {
    "en": (
        "The starting price for {name} is {price}.",
        "{name} comes in a {pack} pack.",
    ),
    "hi": ("{name} की शुरुआती कीमत {price} है।", "{name} का पैक {pack} का है।"),
    "hinglish": (
        "{name} ki shuruaati price {price} hai.",
        "{name} ka pack {pack} ka hai.",
    ),
}
BOTH = {
    "en": "{name} has a listed pack size of {pack} and a starting price of {price}.",
    "hi": "{name} का पैक {pack} का है और शुरुआती कीमत {price} है।",
    "hinglish": "{name} ka pack {pack} ka hai aur shuruaati price {price} hai.",
}
LAUNCH = {
    "en": "The {name} brand launched in {year}.",
    "hi": "{name} ब्रांड {year} में लॉन्च हुआ था।",
    "hinglish": "{name} brand {year} mein launch hua tha.",
}


@dataclass(frozen=True)
class ProductPlan:
    slug: str
    language: str
    fields: frozenset[str]

    def sentence(self, index, project):
        if index.scope != project.scope or self.language not in project.languages:
            raise ValueError("Invalid reply scope")
        record = index.products[self.slug]
        if not self.fields <= set(project.allowed_fields) or not all(
            record[f] for f in self.fields
        ):
            raise ValueError("Unsupported fact")
        if self.fields == {"price", "pack"}:
            template = BOTH[self.language]
        elif self.fields in ({"price"}, {"pack"}):
            template = PRODUCT[self.language][int("pack" in self.fields)]
        else:
            raise ValueError("Unsupported reply fields")
        wording = template.format(
            name=record["name"],
            pack=record["pack"],
            price=project.currency + record["price"],
        )
        if self.fields == {"pack", "price"}:
            wording += " " + PACK_PRICE_NOTE[self.language]
        return wording


# A catalog match proves no availability, delivery, offer or dietary claim.
UNSUPPORTED = re.compile(
    r"\b(?:stock|available|availability|deliver\w*|order\w*|offers?|discounts?|mrp|"
    r"cart|buy|purchase|shipping|egg\w*|vegan|vegetarian|sugar\w*|healthy|fresh\w*|"
    r"guarantee\w*|free|best|cheap\w*|only|limited|hurry|rs|inr|rupees?|uplabdh|"
    r"sabse|taaza|taza|per|each|every)\b"
    r"|स्टॉक|उपलब्ध|डिलीवरी|ऑर्डर|ऑफर|डिस्काउंट|एगलेस|ताज़ा|ताजा|सेहत|मुफ़्त|खरीद|सबसे|रुपये|रुपए",
    re.I,
)
DEVANAGARI = re.compile("[\u0900-\u097f]")
LATIN_TEXT = re.compile("[\x00-\x7f’‘“”–—]*")


# A catalog price is a starting price. The wording must say so.
STARTING = re.compile(r"\b(?:start(?:s|ing)?|from|shuru\w*)\b|शुरुआती|शुरू", re.I)


def checked_wording(text, name, price, pack, language):
    """Return the model sentence only when it adds nothing beyond the facts."""
    if not isinstance(text, str):
        return None
    text = " ".join(text.split())
    required = [name, *(v for v in (price, pack) if v)]
    if (
        not 10 <= len(text) <= 220
        or any(text.count(value) != 1 for value in required)
        or unsafe_text(text)
    ):
        return None
    rest = text
    for value in required:
        rest = rest.replace(value, " ")
    if (
        re.search(r"\d|[₹$€£%]|https?|www\.", rest)
        or UNSUPPORTED.search(rest)
        or (price and not STARTING.search(rest))
        or len(re.findall(r"[^\W\d_]|[\u0900-\u097f]", rest)) < 6
    ):
        return None
    if language == "hi":
        return text if DEVANAGARI.search(rest) else None
    return text if LATIN_TEXT.fullmatch(rest) else None


# Verified wording per exact facts. A changed price or pack is a new key, so a
# stale sentence can never be shown. Temporary model failures are not stored.
NATURAL: dict[tuple, str | None] = {}
NATURAL_LIMIT = 512


def natural_reply(provider, plan, index, project):
    """Optional model wording. Any failure leaves the authored sentence in place."""
    phrase = getattr(provider, "phrase", None)
    if not callable(phrase):
        return None
    record = index.products[plan.slug]
    facts = {"name": record["name"]}
    if "price" in plan.fields:
        facts["starting_price"] = project.currency + record["price"]
    if "pack" in plan.fields:
        facts["pack"] = record["pack"]
    key = (project.models.chat, plan.language, tuple(sorted(facts.items())))
    if key in NATURAL:
        text = NATURAL[key]
    else:
        try:
            text = checked_wording(
                phrase(facts, plan.language),
                facts["name"],
                facts.get("starting_price"),
                facts.get("pack"),
                plan.language,
            )
        except (ModelUnavailable, ValueError, TypeError):
            return None
        if len(NATURAL) >= NATURAL_LIMIT:
            NATURAL.clear()
        NATURAL[key] = text
    if text and plan.fields == {"pack", "price"}:
        text += " " + PACK_PRICE_NOTE[plan.language]
    return text


# Words that carry no product fact. Every other long word in a model summary
# must already appear in the saved description or the product name.
NEUTRAL = frozenset(
    """this that these those with from into over your their there where which while
about also each have has been being were was are the and for you our its them they than
then when what will would could should such more some very just here make makes made
comes come gives give gets get every like take takes bite single serve classic everyday
favorite favourite treat perfect perfectly simple simply light lightly featuring features delivers together create creates because""".split()
)
NEGATION = re.compile(r"\b(?:not|no|non|nor|never|without|cannot)\b|n't", re.I)
WORD = re.compile(r"[^\W\d_]+(?:['’][^\W\d_]+)?", re.UNICODE)


def stem(word):
    word = word.lower().replace("’", "'").split("'")[0]
    return word[:-1] if len(word) > 4 and word.endswith("s") else word


def checked_summary(text, name, sentences):
    """Return the model summary only if it restates the saved sentences."""
    if not isinstance(text, str):
        return None
    text = " ".join(text.split())
    source = " ".join(sentences)
    if (
        not 25 <= len(text) <= 420
        or len(BOUNDARY.split(text)) > 3
        or unsafe_text(text)
        or COMMERCIAL.search(text)
        or re.search(r"[₹$€£@#]|https?|www\.", text)
        or ("%" in text and "%" not in source)
    ):
        return None
    if set(re.findall(r"\d+(?:[.,]\d+)?", text)) - set(
        re.findall(r"\d+(?:[.,]\d+)?", source + " " + name)
    ):
        return None
    if len(NEGATION.findall(text)) > len(NEGATION.findall(source)):
        return None
    allowed = {stem(w) for w in WORD.findall(source + " " + name)} | {
        stem(w) for w in NEUTRAL
    }
    words = [w for w in WORD.findall(text) if len(w) >= 4]
    if len(words) < 4 or any(stem(w) not in allowed for w in words):
        return None
    return text


SUMMARY_LEAD = {
    "en": "",
    "hi": "{name} के बारे में (अंग्रेज़ी विवरण):\n",
    "hinglish": "{name} ke baare mein (English description):\n",
}


def grounded_reply(provider, slug, language, index, project):
    """Optional model summary of one saved description. Failure keeps the excerpt."""
    summarize = getattr(provider, "summarize", None)
    if not callable(summarize) or "description" not in project.allowed_fields:
        return None
    record = index.products[slug]
    sentences = [
        s
        for s in BOUNDARY.split(record["description"].strip())[:MAX_SENTENCES]
        if s and not COMMERCIAL.search(s)
    ]
    if not sentences:
        return None
    key = ("summary", project.models.chat, record["name"], tuple(sentences))
    if key in NATURAL:
        text = NATURAL[key]
    else:
        try:
            text = checked_summary(
                summarize(record["name"], sentences), record["name"], sentences
            )
        except (ModelUnavailable, ValueError, TypeError):
            return None
        if len(NATURAL) >= NATURAL_LIMIT:
            NATURAL.clear()
        NATURAL[key] = text
    return SUMMARY_LEAD[language].format(name=record["name"]) + text if text else None


def catalog_reply(result, index, project, provider=None):
    """After citation verification, preserve the existing API breakdown in answer."""
    if (
        result["status"] != "answered"
        or len(result["sources"]) != 1
        or result["missing_fields"]
    ):
        return
    citation = result["citations"][0]
    fields = frozenset(citation["fields"]) - {"name"}
    if "description" in fields:
        result["wording"] = "source_excerpt"
        if fields == {"description"} and (
            text := grounded_reply(
                provider, citation["slug"], result["language"], index, project
            )
        ):
            result["reply"] = text
            result["wording"] = "grounded_summary"
    elif (
        fields
        and "label" not in result["sources"][0]
        and PACK_PRICE_NOTE[result["language"]] not in result["answer"]
    ):
        plan = ProductPlan(citation["slug"], result["language"], fields)
        result["reply"] = plan.sentence(index, project)
        result["wording"] = "catalog_fields"
        if (text := natural_reply(provider, plan, index, project)) is not None:
            result["reply"] = text
            result["wording"] = "model_checked"
