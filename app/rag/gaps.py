"""Plain answers for facts the saved Winkies data does not contain."""

import re

from app.projects import WINKIES
from app.rag.answers import refused, render
from app.rag.query import REFERENCE, parse
from app.rag.retrieval import Matches, retrieve

# Prefix patterns also catch common typos such as "ingradiants".
WORDS = re.compile(
    r"\b(?:ingr[a-z]{3,9}|allerg[a-z]{1,6})\b|सामग्री|इंग्रेडिएंट|इंग्रीडिएंट|एलर्जी",
    re.I,
)
MISSING = {
    "en": "I don't have the ingredient list for {name} in my catalog. Please check the label on your pack.",
    "hinglish": "{name} ki ingredient list mere catalog mein nahi hai. Apne pack ka label check karein.",
    "hi": "{name} की सामग्री की सूची मेरे कैटलॉग में नहीं है। कृपया अपने पैक का लेबल देखें।",
}
NOTE = {
    "en": "I don't have the ingredient list for this product. Please check the label on your pack.",
    "hinglish": "Is product ki ingredient list mere catalog mein nahi hai. Apne pack ka label check karein.",
    "hi": "इस प्रोडक्ट की सामग्री की सूची मेरे कैटलॉग में नहीं है। कृपया अपने पैक का लेबल देखें।",
}
WHICH = {
    "en": "Which Winkies product would you like the ingredients for?",
    "hinglish": "Aapko Winkies ke kis product ki ingredient list chahiye?",
    "hi": "आप किस Winkies प्रोडक्ट की सामग्री जानना चाहते हैं?",
}


def ingredient_gap(question, index, project, provider, language, previous, selected):
    """Return (result, question, note). The saved catalog has no ingredient lists.

    A question about ingredients alone gets a direct answer. A question that also
    asks for a supported field keeps answering that field, then adds the note.
    """
    if not WORDS.search(question) or project.scope != WINKIES:
        return None, question, None
    if index.scope != WINKIES:
        return None, question, None
    cleaned = " ".join(WORDS.sub(" ", question).split())
    query = parse(cleaned, project, language)
    if query.fields or query.size:
        return None, cleaned, NOTE[query.language]
    unavailable = refused(query.language, index.snapshot)
    names = query.terms - REFERENCE
    if names:
        records = retrieve(
            "about " + " ".join(sorted(names)),
            index,
            provider,
            project,
            language,
            selected,
        ).docs
    elif (
        previous
        and previous.scope == project.scope
        and previous.snapshot_id == index.snapshot_id
    ):
        records = [
            index.products[s] for s in previous.slugs if not selected or s == selected
        ]
    else:
        # A general question such as "What ingredients do you use?" is a FAQ.
        return None, question, None
    if not records:
        return (
            unavailable | {"wording": "which", "answer": WHICH[query.language]},
            question,
            None,
        )
    if len(records) > 1:
        if "pack" not in project.allowed_fields:
            records = [dict(p, pack="") for p in records]
        result = render(
            Matches(query.language, records, (), "ambiguous"), provider, index, project
        )
        if previous and not names:
            result["_budget"] = previous.budget
        return result, question, None
    result = unavailable | {
        "missing_fields": ["ingredients"],
        "answer": MISSING[query.language].format(name=records[0]["name"]),
        "wording": "missing_ingredients",
    }
    if previous and previous.slugs == (records[0]["slug"],):
        result["_keep_context"] = True
    return result, question, None


GENERAL = {
    "en": "I don't have ingredient or allergen lists in my catalog. Please check the label on your pack.",
    "hinglish": "Mere catalog mein ingredient ya allergen ki list nahi hai. Apne pack ka label check karein.",
    "hi": "मेरे कैटलॉग में सामग्री या एलर्जी की सूची नहीं है। कृपया अपने पैक का लेबल देखें।",
}


def general_gap(question, result, language):
    """A question about ingredients or allergens with no product and no page answer."""
    if not WORDS.search(question) or result.get("status") != "unavailable":
        return None
    if result.get("wording") not in {None, "which", "unknown"} or result.get("sources"):
        return None
    lang = result.get("language") or "en"
    return result | {
        "missing_fields": ["ingredients"],
        "answer": GENERAL[lang],
        "wording": "missing_ingredients",
    }
