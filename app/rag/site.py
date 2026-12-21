"""Retrieve public CMS excerpts without searching across products or tenants."""

import re

from app.knowledge.sections import PAGES
from app.privacy import normalized, unsafe_request, unsafe_text
from app.projects import WINKIES
from app.rag.answers import refused
from app.rag.query import FILLER, parse, tokens

TOPICS = {
    "privacy-policy": "privacy cookie cookies data protection प्राइवेसी गोपनीयता कुकीज़",
    "term-and-conditions": "terms conditions eligibility नियम शर्तें",
    "shipping-policy": "shipping delivery डिलीवरी शिपिंग",
    "refund-policy": "refund return रिफंड वापसी",
    "csr": "csr corporate responsibility community सीएसआर",
    "contact": "contact support reach संपर्क",
    "blogs": "blogs blog fondant ब्लॉग",
    "campaign": "campaign campaigns ads advertisement अभियान",
    "home": "home homepage होम",
    "about-us": "history journey brand company started start founded launch launched mission factories milestones statistics story shuru kab शुरुआत इतिहास ब्रांड कंपनी कब",
}
ALIASES = {
    "केक": "cakes",
    "विंकीज": "winkies",
    "विंकीज़": "winkies",
    "विंकिज": "winkies",
    "संपर्क": "contact",
    "फैक्ट्री": "factories",
    "फैक्ट्रियां": "factories",
    "कंपनी": "company",
    "पॉलिसी": "policy",
    "launched": "launch",
    "लॉन्च": "launch",
    "मिशन": "mission",
    "शुरू": "launch",
    "cookies": "cookie",
    "शुरुआत": "launch",
    "made": "manufactured",
    "banate": "manufactured",
    "banaye": "manufactured",
    "manufacturing": "manufactured",
    "safety": "safe",
    "एगलेस": "eggless",
    "अंडा": "egg",
    "factory": "factories",
    "ब्रांड": "brand",
    "कुकीज़": "cookie",
    "bante": "manufactured",
    "banti": "manufactured",
    "banta": "manufactured",
    "बनते": "manufactured",
    "बनती": "manufactured",
    "प्रिजर्वेटिव": "preservatives",
    "preservative": "preservatives",
}
FAQ_WORDS = set(
    """faq faqs egg eggless gelatin oven allergy preservatives fssai iso hygiene
manufactured certified audits bpa packaging wrapper taste tastes looks nut pest fats oils
children jelly warm untouched employees checks smaller quality ingredients non""".split()
)
PAGE_NAMES = set(
    """faq faqs blog campaign contact support reach csr home homepage ads privacy
terms conditions shipping refund delivery return history milestones इतिहास नियम शर्तें प्राइवेसी
गोपनीयता रिफंड शिपिंग डिलीवरी अभियान ब्लॉग सीएसआर होम वापसी""".split()
)
REQUIRED = set("launch brand cookie eggless fssai category highlights".split())
SKIP = set(
    """winkies where when can does did why if or up us our to from their contain contains was were bana bataye made
with my any how me many about site website policy policies please may on like want us contact pe
कब कहाँ कैसे बारे बताएं kya kab kahan kaha kaise kis hote hoti hota karte bata tha thi and pehchane kare karu
company brand history story journey shuru hui hua start started founded जानकारी क्या पॉलिसी""".split()
)
REFUND_POLICY = re.compile(
    r"(?:what is (?:the )?)?(?:winkies )?refund policy(?: kya hai)?|रिफंड पॉलिसी(?: क्या है)?"
)
NO_PAGE = {
    "hinglish": "Is sawaal ka verified jawab abhi Winkies ke public pages mein nahi mila.",
    "en": "I couldn't verify that in the available Winkies pages.",
    "hi": "इस सवाल का जवाब विंकीज़ के उपलब्ध पेजों में नहीं मिला।",
}


def phrase(question):
    return normalized(question).casefold().strip(" ?!.।")


def permitted(question):
    # Only the informational policy name can be a safe exception to the action filter.
    return not unsafe_request(question) or bool(
        REFUND_POLICY.fullmatch(phrase(question))
    )


def keywords(text):
    return tokens(text, ALIASES) - FILLER - SKIP


def route(question, index, project, query):
    words = tokens(question, ALIASES)
    extra = query.terms & {
        "features",
        "highlights",
        "special",
        "khas",
        "category",
        "खास",
    }
    if extra and not query.fields and not query.size:
        terms = query.terms - extra
        matches = [
            slug
            for slug, product in index.products.items()
            if terms and terms <= tokens(product["name"], project.aliases)
        ]
        exact = [
            slug
            for slug in matches
            if terms
            == tokens(index.products[slug]["name"], project.aliases)
            - tokens(project.name, project.aliases)
        ]
        if len(exact or matches) == 1:
            return "products/" + (exact or matches)[0], {
                "category" if "category" in extra else "highlights"
            }
        return None

    # Keep product-specific questions on the stricter catalog path. A generic
    # dietary FAQ cannot confirm anything about a particular variant.
    if query.size or "price" in query.fields or extra:
        return None
    specific = {
        word
        for p in index.products.values()
        for word in tokens(p["name"], project.aliases)
    }
    specific -= tokens(project.name, project.aliases) | {
        "cake",
        "roll",
        "swiss",
        "veg",
        "fruit",
        "chocoluv",
    }
    if query.terms & specific:
        return None
    if "pack" in query.fields and not words & {
        "smaller",
        "eggless",
        "wrapper",
        "packaging",
    }:
        return None
    if words & FAQ_WORDS:
        slug = "faqs"
    elif "factories" in words and not words & {
        "many",
        "kitni",
        "कितनी",
        "count",
        "statistics",
    }:
        slug = "faqs"
    elif words & {"about", "baare", "बारे", "bare"} and not (
        query.terms - {"us", "company", "brand"}
    ):
        slug = "about-us"
    else:
        slug = next(
            (
                slug
                for slug, vocabulary in TOPICS.items()
                if words.intersection(vocabulary.split())
            ),
            None,
        )
    if not slug:
        return None
    keys = keywords(question) - keywords(PAGES[slug]) - PAGE_NAMES
    if slug == "about-us" and words & {
        "launch",
        "shuru",
        "started",
        "founded",
        "start",
        "कब",
        "kab",
        "when",
    }:
        if not words & {"winkies", "brand"}:
            return None
        # Distinguish the launch of the brand from launches of individual cakes.
        keys.add("launch")
        keys.add("brand")
    return slug, keys


def select(rows, slug, keys, threshold):
    # Queries for a page by name use its introduction. More specific requests
    # need both topical overlap and a strong vector, never a random first row.
    if not keys:
        eligible = sorted(rows, key=lambda r: r[2])
        if slug == "privacy-policy":
            eligible = [r for r in eligible if len(r[0].body) > 75]
        return next((r[0] for r in eligible if r[1] >= threshold), None)
    best = None
    best_score = -1
    for page, score, _ in rows:
        if score < threshold:
            continue
        if "brand" in keys and not re.search(
            r"\bwinkies\s+brand\b.{0,40}\blaunch(?:ed)?\b", page.body, re.I
        ):
            continue
        title = keywords(page.title)
        evidence = (
            title | keywords(page.body) | (tokens(page.body, ALIASES) & {"brand"})
        )
        matched = keys & evidence
        if not matched or (len(matched) * 2 < len(keys)):
            continue
        if (keys & REQUIRED) - matched:
            continue
        if slug == "faqs" and not (
            matched & title - {"cake", "cakes", "products", "rolls", "swiss", "fruit"}
        ):
            continue
        value = score + len(matched) / len(keys) + 0.4 * len(title & keys) / len(keys)
        if value > best_score:
            best_score, best = value, page
    return best


def site_answer(question, index, project, provider, language):
    if (
        project.scope != WINKIES
        or index.scope != project.scope
        or not permitted(question)
        or "description" not in project.allowed_fields
    ):
        return None
    query = parse(question, project, language)
    target = route(question, index, project, query)
    if not target:
        return None
    slug, keys = target
    if slug not in index.snapshot["page_slugs"]:
        return refused(query.language, index.snapshot) | {
            "answer": NO_PAGE[query.language]
        }
    prompt = (PAGES.get(slug, slug) + " " + " ".join(sorted(keys))).strip()
    rows = index.rank_sections(provider.embed([prompt])[0], [slug])
    page = select(rows, slug, keys, project.min_similarity)
    listing = slug == "faqs" and not keys
    if listing and page:
        titles = [
            item.title
            for item, score, _ in sorted(rows, key=lambda row: row[2])
            if score >= project.min_similarity and item.slug == slug
        ]

    result = refused(query.language, index.snapshot)
    if not page:
        return result | {"answer": NO_PAGE[query.language]}
    if page.slug != slug or unsafe_text(page.document()):
        raise ValueError("Page mismatch")
    name = PAGES.get(slug, page.title)
    heading = " ".join(
        (page.title if name == page.title else name + " · " + page.title).split()
    )
    source = {"slug": slug, "name": heading}
    wording = heading + "\n" + page.body
    if listing:
        source["name"] = name
        wording = name + "\n" + "\n".join("• " + title for title in titles)
    if slug == "contact":
        wording += "\n/contact"
    return result | {
        "status": "answered",
        "answer": wording,
        "sources": [source],
        "citations": [
            source
            | {
                "source": project.name + " · Staging website",
                "project_id": project.scope.project_id,
                "snapshot_id": str(index.snapshot_id),
                "synced_at": index.synced_at,
                "fields": ["title"] if listing else ["title", "body"],
            }
        ],
    }
