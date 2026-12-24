"""Answer any question about the saved public site pages, always with verbatim source text.

The fixed topic router in site.py handles known pages. This is the safety net for
everything else: rank every saved page section by meaning and by shared words, and
show the best section only when both agree. A local model may only choose between
real sections. It never writes the answer.
"""

import re

from app.knowledge.sections import PAGES
from app.labels import source as source_label
from app.privacy import normalized, unsafe_text
from app.projects import WINKIES
from app.rag.answers import refused
from app.rag.query import DIGITS, FILLER, parse, tokens
from app.rag.site import ALIASES, NO_PAGE, SKIP, permitted, site_answer

VECTOR_FLOOR = 0.38
STRONG = 0.55
EXTRA_STOP = set(
    """karte karta karti hota hoti hote kaise kya hai hain ho kitna kitne kyu kyun mein me ke ka ki
liye wala wali apna apni aap aapke hum tum batao bataiye can i my what does do is are how who why when
which there any about tell me the a an of for in on to your you we our use uses used have has get give
make made gaya gayi chota chhota bada winkies cake cakes product products site website page pages please hi hello information info
detail details kaun konsa kaunsa kab kahan kaha please like want need bhi se par ya aur
क्या है हैं कैसे कौन कब कहाँ""".split()
)
# Topics the site has no saved page for. Never answer them from a loosely related section.
UNCOVERED = set(
    """deliver delivery delivers shipping ship ships shipped return returns refund refunds discount discounts
offer offers coupon cancel cancellation replacement exchange warranty emi cod courier track tracking
expiry expire expires expired expiring shelf freeze frozen refrigerate refrigerated fridge mfg""".split()
)
# A page cannot confirm a dietary claim for an unnamed product. Only the checked FAQ router may.
DIET = set(
    """veg vegetarian nonveg vegan eggless egg eggs halal jain gluten sugar diabetic keto protein
calorie calories""".split()
)
HINDI = re.compile(r"[\u0900-\u097f]")
HINDI_STOP = re.compile(
    r"डिलीवरी|शिपिंग|रिफंड|वापसी|ऑफर|ऑफ़र|डिस्काउंट|छूट|कूपन|रिटर्न|शाकाहारी|वेज|एगलेस|अंडा|अंडे|हलाल|जैन|ग्लूटेन|वीगन"
)
TRANSLATED = {}
LEAD = {
    "en": "",
    "hinglish": "Winkies ki website par ye likha hai:\n",
    "hi": "विंकीज़ की वेबसाइट पर लिखा है:\n",
}


def stem(word):
    for suffix in ("ing", "ed", "es", "s", "ly"):
        if len(word) > len(suffix) + 2 and word.endswith(suffix):
            return word[: -len(suffix)]
    return word


def keywords(text):
    words = tokens(normalized(text).translate(DIGITS), ALIASES)
    return {
        stem(w) for w in words - FILLER - SKIP - EXTRA_STOP if len(w) > 2 or w.isdigit()
    }


def coverage(wanted, section):
    if not wanted:
        return 0.0
    have = keywords(section.title + " " + section.body)
    return len(wanted & have) / len(wanted)


def open_site_answer(question, index, project, provider, language):
    if (
        project.scope != WINKIES
        or index.scope != project.scope
        or not permitted(question)
        or "description" not in project.allowed_fields
    ):
        return None
    query = parse(question, project, language)
    if query.size or "price" in query.fields:
        return None
    # A named product keeps the stricter catalog path. A page cannot confirm a variant.
    product_words = (
        {w for p in index.products.values() for w in tokens(p["name"], project.aliases)}
        - tokens(project.name, project.aliases)
        - {"cake", "roll", "swiss", "veg", "fruit", "slice", "mini"}
    )
    if query.terms & product_words:
        return None
    slugs = [s for s in index.snapshot["page_slugs"] if s in PAGES]
    if not slugs:
        return None
    search = question
    if HINDI.search(question):
        if HINDI_STOP.search(question):
            return None
        # A Hindi question is searched through a short English version of itself.
        # The translation only finds sections. The shown text is always the source.
        if question not in TRANSLATED:
            translate = getattr(provider, "translate_query", None)
            try:
                TRANSLATED[question] = translate(question) if translate else None
            except Exception:  # noqa: BLE001 - a missed translation just means no answer
                TRANSLATED[question] = None
            if len(TRANSLATED) > 256:
                TRANSLATED.pop(next(iter(TRANSLATED)))
        english = TRANSLATED[question]
        if english:
            # Known topics (history, CSR, policies) have a checked router. Reuse it.
            routed = site_answer(english, index, project, provider, "hi")
            if routed and routed.get("status") == "answered":
                return routed
            search = english
    saved = index.sections()
    vector = provider.embed([normalized(search)])[0]
    ranked = index.rank_sections(vector, slugs)
    if any(unsafe_text(page.document()) for page, _, _ in ranked):
        raise ValueError("Page mismatch")
    wanted = keywords(search)
    diet = bool(tokens(normalized(search), {}) & DIET)
    if tokens(normalized(search), {}) & UNCOVERED or wanted & {
        stem(w) for w in UNCOVERED
    }:
        return None
    scored = []
    for page, vec, ordinal in ranked:
        if page.slug in {"contact", "home"} and page.title in {"Contact", "Home"}:
            continue
        cov = coverage(wanted, page)
        scored.append((vec + 0.35 * cov, vec, cov, page, ordinal))
    scored.sort(key=lambda row: row[0], reverse=True)
    top = [row for row in scored if row[1] >= 0.25 or row[2] > 0][:4]
    if not top:
        return None
    best = top[0]
    _, vec, cov, page, ordinal = best
    holders = len({row[3].title for row in scored if row[2] >= 1})
    vectors = sorted((row[1] for row in scored), reverse=True)
    clear = vec >= 0.5 and vec - vectors[1] >= 0.08 if len(vectors) > 1 else vec >= 0.5
    if len(wanted) == 1 and holders > 3:
        # One word that many sections share cannot pick a section.
        return None
    if diet and not (len(wanted) >= 3 and cov >= 1):
        # "Is it vegetarian?" needs a section that says so, not a nearby one.
        return None
    # One shared word is weak evidence ("how many employees" vs a health-check FAQ).
    decisive = (
        vec >= 0.6 and cov >= 0.5 and vec - vectors[1] >= 0.15
        if len(vectors) > 1
        else False
    )
    focused = len(wanted) == 1 and cov >= 1 and holders <= 2 and vec >= 0.45
    sure = (
        (len(wanted) >= 2 and cov >= 1 and vec >= VECTOR_FLOOR) or decisive or focused
    )
    maybe = (
        (bool(wanted) and cov >= 0.5 and vec >= 0.35)
        or (clear and (cov > 0 or not wanted))
        or (vec >= STRONG and (cov > 0 or not wanted))
    )
    if not sure and not maybe:
        return None
    if not sure:
        choose = getattr(provider, "choose_section", None)
        if not choose:
            return None
        excerpts = [f"{row[3].title}: {row[3].body[:200]}" for row in top]
        choice = choose(normalized(search), excerpts)
        if type(choice) is not int or not 0 <= choice < len(top):
            return None
        _, vec, cov, page, ordinal = top[choice]
        if wanted and cov == 0:
            # The model cannot pick a section that shares none of the question's words.
            return None
    rows = [r for r in ranked if r[0].slug == page.slug]
    selected = [(item, n) for item, _, n in rows if item == page][:1]
    if re.match(r"^\d+\.", page.title) or page.slug in {
        "privacy-policy",
        "term-and-conditions",
        "csr",
    }:
        selected = [(item, n) for item, _, n in rows if item.title == page.title]
    if page.slug == "faqs":
        selected = [(item, n) for item, _, n in rows if item == page][:1]
    saved_ok = bool(selected) and all(
        type(n) is int and 0 <= n < len(saved) and saved[n] == item
        for item, n in selected
    )
    if not saved_ok:
        raise ValueError("Unverified page reference")
    selected = sorted(selected, key=lambda pair: pair[1])
    name = PAGES[page.slug]
    heading = " ".join(
        (page.title if name == page.title else name + " · " + page.title).split()
    )
    body = "\n\n".join(item.body for item, _ in selected)
    language = query.language
    result = refused(language, index.snapshot)
    source = {"slug": page.slug, "name": heading}
    return result | {
        "status": "answered",
        "answer": heading + "\n" + body,
        "reply": (
            LEAD[language] + (heading + "\n" if page.slug != "faqs" else "") + body
        )
        if language != "en"
        else body
        if page.slug == "faqs"
        else heading + "\n" + body,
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
                "section_ids": [n for _, n in selected],
                "selection": "open_site_search",
            }
        ],
    }


__all__ = ["open_site_answer", "NO_PAGE"]
