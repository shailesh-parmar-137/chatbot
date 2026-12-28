"""Retrieve public CMS excerpts without searching across products or tenants."""

import re

from app.knowledge.sections import PAGES
from app.labels import source as source_label
from app.privacy import normalized, unsafe_request, unsafe_text
from app.projects import WINKIES
from app.rag.answers import refused
from app.rag.plans import LAUNCH
from app.rag.query import DIGITS, FILLER, correct, parse, tokens

TOPICS = {
    "privacy-policy": "privacy cookie cookies data protection security प्राइवेसी गोपनीयता कुकीज़",
    "term-and-conditions": "terms conditions eligibility नियम शर्तें",
    "shipping-policy": "shipping delivery डिलीवरी शिपिंग",
    "refund-policy": "refund return रिफंड वापसी",
    "csr": "csr corporate responsibility community सीएसआर",
    "contact": "contact support reach संपर्क",
    "blogs": "blogs blog fondant ब्लॉग",
    "campaign": "campaign campaigns ads advertisement अभियान",
    "home": "home homepage होम",
    "about-us": "stores outlets tonnes history journey brand company started start founded launch launched mission factories milestones statistics story shuru kab शुरुआत इतिहास ब्रांड कंपनी कब",
}
ALIASES = {
    "केक": "cakes",
    "cake": "cakes",
    "rolls": "roll",
    "स्विस": "swiss",
    "रोल": "roll",
    "store": "stores",
    "outlet": "outlets",
    "protect": "security",
    "secure": "security",
    "shuruaat": "launch",
    "shuruat": "launch",
    "गरम": "warm",
    "गर्म": "warm",
    "garam": "warm",
    "allergens": "allergy",
    "nuts": "nut",
    "cooked": "manufactured",
    "produced": "manufactured",
    "baked": "manufactured",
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
    "heat": "warm",
    "microwave": "warm",
    "microwaving": "warm",
    "warming": "warm",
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
children jelly heat microwave bake bakery warm untouched employees checks smaller quality ingredients non""".split()
)
PAGE_NAMES = set(
    """faq faqs blog blogs campaign campaigns contact support reach csr home homepage ads privacy
terms conditions shipping refund delivery return history milestones इतिहास नियम शर्तें प्राइवेसी
गोपनीयता रिफंड शिपिंग डिलीवरी अभियान ब्लॉग सीएसआर होम वापसी""".split()
)
TOPIC_WORDS = {
    w for v in TOPICS.values() for w in v.split() if len(w) >= 5 and w.isascii()
}
REQUIRED = set(
    "launch brand cookie eggless fssai category highlights security factories stores outlets tonnes".split()
)
LOCATION = {"where", "kaha", "kahan", "kidhar", "कहाँ", "कहां"}
FAQ_GENERIC = {
    "cakes",
    "roll",
    "swiss",
    "fruit",
    "products",
    "use",
    "your",
    "cake",
    "veg",
    "non",
    "bake",
    "manufactured",
}
YEAR = re.compile(r"^(?:19|20)[0-9]{2}$")
BRAND_EVENT = re.compile(
    r"^(?:the )?(?P<brand>winkies) brand (?:is |was )?(?:officially )?launched[.!](?: |$)",
    re.I,
)

SKIP = set(
    """ye yeh hia hae hi located location details detail detailed info information show dikhao dikhaiye batao bataiye winkies where when can does did why if or up us our to from their contain contains was were bana bataye made
saal year happened during kidhar aapke jaate mein with my any how me many about site website policy policies please may on like want us contact pe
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
    # "campaignes" is still campaigns: typos of page-name words only.
    question = " ".join(
        correct(w, TOPIC_WORDS)
        for w in re.findall(r"[a-z]+|[^\sa-z]+", question.lower())
    )
    words = tokens(question.translate(DIGITS), ALIASES)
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
    years = {w for w in words if YEAR.fullmatch(w)}
    if years and words & {
        "history",
        "milestones",
        "happened",
        "during",
        "mein",
        "में",
        "hua",
        "हुआ",
    }:
        # Only an explicit timeline query can select a year. Do not discard named variants.
        if len(years) != 1 or query.terms & specific or query.fields:
            return None
        terms = keywords(question.translate(DIGITS)) - {"हुआ", "mein"}
        if terms == years:
            return "about-us", years
        return None
    if words & {"launch", "started", "start", "shuru", "founded"} and not words & {
        "delivery",
        "shipping",
        "privacy",
        "refund",
        "return",
    }:
        # A brand launch is different from the company history and individual product events.
        subject = keywords(question) - {
            "launch",
            "saal",
            "हुआ",
            "था",
            "हुई",
            "है",
            "in",
            "को",
            "साल",
            "किस",
            "वर्ष",
        }
        if subject - {"cakes", "roll", "slice", "veg", "fruit"} and any(
            subject <= keywords(row["name"]) for row in index.products.values()
        ):
            return "about-us", subject | {"launch"}
        if (
            not subject
            and words & {"winkies", "brand"}
            and not words & {"company", "कंपनी", "founded"}
        ):
            return "about-us", {"launch", "brand"}
        return None
    if query.terms & specific:
        return None
    if words & {"swiss", "roll", "chocoluv", "fruit"} and words & {
        "egg",
        "eggless",
        "nut",
        "allergy",
        "gelatin",
        "preservatives",
        "ingredients",
        "fats",
        "oils",
    }:
        # General FAQ guidance cannot establish a variant or family ingredient claim.
        return None
    if "pack" in query.fields and not words & {
        "smaller",
        "eggless",
        "wrapper",
        "packaging",
    }:
        return None
    if words & {
        "shipping",
        "delivery",
        "return",
        "refund",
        "रिफंड",
        "वापसी",
        "शिपिंग",
        "डिलीवरी",
    }:
        slug = (
            "shipping-policy"
            if words & {"shipping", "delivery", "शिपिंग", "डिलीवरी"}
            else "refund-policy"
        )
    elif words & {"privacy", "security", "cookie", "data", "गोपनीयता", "प्राइवेसी"}:
        slug = "privacy-policy"
    elif words & FAQ_WORDS:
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
    if (
        slug == "about-us"
        and words & {"kab", "कब"}
        and not words & {"history", "journey", "milestones", "mission", "statistics"}
    ):
        return None
    keys = keywords(question) - keywords(PAGES[slug]) - PAGE_NAMES
    if (
        slug == "faqs"
        and words & LOCATION
        and words & {"bake", "manufactured", "factories", "bakery"}
    ):
        keys = (keys - {"bake", "bakery", "factories"}) | {"manufactured"}
    if slug == "privacy-policy" and "security" in words:
        keys -= {"information", "personal"}
    if (
        slug == "about-us"
        and words & {"company", "founded"}
        and not keys
        and not words & {"about", "story", "history", "baare"}
    ):
        return None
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
        if "brand" in keys and not BRAND_EVENT.search(page.body):
            continue
        if "launch" in keys and "brand" not in keys:
            # Match the subject in the same sentence as an affirmative launch.
            if not re.match(r"^\d{4} · ", page.title):
                continue
            event = page.body.split(".", 1)[0]
            if not re.search(
                r"\b(?:launch(?:ed)?|rolls? out)\b", event, re.I
            ) or re.search(
                r"\b(?:not|never|may|might|planned|cancelled)\b", event, re.I
            ):
                continue
            if keys - {"launch"} <= keywords(event):
                return page
            continue
        if any(
            YEAR.fullmatch(k) and not page.title.startswith(k + " · ") for k in keys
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
        if slug == "faqs":
            if "manufactured" in keys and not LOCATION.intersection(
                tokens(page.title, ALIASES)
            ):
                if not keys & {"pest", "hygiene", "certified", "iso", "fssai"}:
                    continue
            if not (matched & title - FAQ_GENERIC or "manufactured" in title & keys):
                continue
            if (
                keys
                - evidence
                - FAQ_GENERIC
                - {
                    "artificial",
                    "identify",
                    "daily",
                    "pack",
                    "check",
                    "back",
                    "before",
                    "eating",
                    "free",
                }
            ):
                continue
        value = score + len(matched) / len(keys) + 0.4 * len(title & keys) / len(keys)
        if value > best_score:
            best_score, best = value, page
    return best


def confirm_faq(question, page, rows, threshold, provider):
    """For paraphrases require model agreement with the checked retrieval result."""
    literal = (
        (tokens(question, {}) & tokens(page.title, {})) - FILLER - SKIP - FAQ_GENERIC
    )
    if literal:
        return page, "section_search"
    candidates = tuple(item for item, score, _ in rows if score >= threshold)[:4]
    if page in candidates:
        choice = provider.choose_faq(
            normalized(question), [item.title for item in candidates]
        )
        if (
            type(choice) is int
            and 0 <= choice < len(candidates)
            and candidates[choice] == page
        ):
            return page, "model_confirmed"
    return None, None


def verified_sections(index, rows, page, listing, year, threshold):
    """Bind every displayed paragraph to the verified snapshot, including qualifiers."""
    selected = [(item, n) for item, _, n in rows if item == page][:1]
    if listing:
        selected = [(item, n) for item, score, n in rows if score >= threshold]
    elif year:
        selected = [
            (item, n) for item, _, n in rows if item.title.startswith(year + " · ")
        ]
    elif page.slug in {"privacy-policy", "term-and-conditions", "csr"} and re.match(
        r"^\d+\.", page.title
    ):
        # Keep all paragraphs of a numbered clause together, including exceptions.
        selected = [(item, n) for item, _, n in rows if item.title == page.title]
    saved = index.sections()
    if not selected or any(
        type(n) is not int or not 0 <= n < len(saved) or saved[n] != item
        for item, n in selected
    ):
        raise ValueError("Unverified page reference")
    return sorted(selected, key=lambda pair: pair[1])


AGE = re.compile(
    r"\b(?:how old|since when|how long (?:has|have|is)|kitne\s+(?:saal|saale|sal|year|years|varsh|sal)\s+se"
    r"|kitna\s+purana|kitn[ae]\s+purane|kab\s+se)\b|कितने\s+साल|कब\s+से",
    re.I,
)
AGE_LEAD = {
    "en": "The Winkies About Us page says:",
    "hinglish": "Winkies ke About Us page par ye likha hai:",
    "hi": "विंकीज़ के About Us पेज पर यह लिखा है:",
}


def age_answer(question, index, project, language):
    """The page gives several dates (a mission line, the company, the brand). Show them as written."""
    if "about-us" not in index.snapshot["page_slugs"] or not AGE.search(
        normalized(question).casefold()
    ):
        return None
    saved = index.sections()
    picks = [
        (item, n)
        for n, item in enumerate(saved)
        if item.slug == "about-us"
        and (
            re.search(r"\bsince\s+(?:19|20)\d{2}\b", item.body, re.I)
            or item.title.startswith("2000 · ")
            or item.title.startswith("2016 · ")
        )
    ]
    # Several saved copies of the same section can exist across snapshots; keep one each.
    seen, selected = set(), []
    for item, n in picks:
        if item.title not in seen:
            seen.add(item.title)
            selected.append((item, n))
    if len(selected) < 2:
        return None
    lang = parse(question, project, language).language
    name = PAGES.get("about-us", "About Us")
    body = "\n\n".join(f"{item.title}\n{item.body}" for item, _ in selected)
    source = {"slug": "about-us", "name": name}
    result = refused(lang, index.snapshot)
    return result | {
        "status": "answered",
        "answer": name + "\n" + body,
        "reply": AGE_LEAD[lang] + "\n\n" + body,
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
                "selection": "age_dates",
            }
        ],
    }


OWNER = re.compile(
    r"\b(?:owners?|owns|owned|ownership|founders?|malik|maalik|kiski company|kis company)\b|मालिक",
    re.I,
)
OWNER_FACT = re.compile(r"[^.]*?\(\s*DBPL\s*\),\s*owners of the brand [A-Za-z]+", re.I)
OWNER_LEAD = {
    "en": "The Winkies website says:",
    "hinglish": "Winkies ki website par ye likha hai:",
    "hi": "विंकीज़ की वेबसाइट पर यह लिखा है:",
}


def owner_answer(question, index, project, language):
    """One short line from the page, word for word. No person's name is saved anywhere."""
    if not OWNER.search(normalized(question)):
        return None
    saved = index.sections()
    for n, item in enumerate(saved):
        match = OWNER_FACT.search(item.body)
        if match and item.slug in index.snapshot["page_slugs"]:
            fact = " ".join(match.group(0).split()).removeprefix("At ").strip()
            lang = parse(question, project, language).language
            name = PAGES.get(item.slug, item.title)
            source = {"slug": item.slug, "name": name}
            result = refused(lang, index.snapshot)
            return result | {
                "status": "answered",
                "answer": name + "\n" + fact,
                "reply": OWNER_LEAD[lang] + "\n" + fact,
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
                        "section_ids": [n],
                        "selection": "owner_line",
                    }
                ],
            }
    return None


POLICY_ASK = re.compile(r"\bpolic(?:y|ies)\b|पॉलिसी|नीति(?:यां|याँ)?", re.I)
POLICY_SPECIFIC = re.compile(
    r"\b(?:privacy|terms?|conditions?|csr|refund|return|shipping|delivery|cookies?|cookie|data|security|"
    r"corporate|responsibility|eligibility|faqs?|egg|allerg\w*|quality)\b|प्राइवेसी|रिफंड|शिपिंग",
    re.I,
)
POLICY_SLUGS = (
    "privacy-policy",
    "term-and-conditions",
    "csr",
    "shipping-policy",
    "refund-policy",
)
POLICY_LEAD = {
    "en": "Policies on the Winkies website:",
    "hinglish": "Winkies website par ye policies hain:",
    "hi": "विंकीज़ वेबसाइट पर ये नीतियाँ हैं:",
}
POLICY_TAIL = {
    "en": 'Ask about any of them, for example "privacy policy".',
    "hinglish": 'Kisi ke baare mein poochhiye, jaise "privacy policy".',
    "hi": 'किसी के बारे में पूछें, जैसे "privacy policy".',
}


def policy_list(question, index, project, language):
    """A bare "tell me about policy" lists the saved policy pages instead of guessing one."""
    text = normalized(question)
    if not POLICY_ASK.search(text) or POLICY_SPECIFIC.search(text):
        return None
    slugs = [s for s in POLICY_SLUGS if s in index.snapshot["page_slugs"]]
    if not slugs:
        return None
    saved = index.sections()
    ids = []
    for slug in slugs:
        first = next((n for n, item in enumerate(saved) if item.slug == slug), None)
        if first is None:
            return None
        ids.append(first)
    lang = parse(question, project, language).language
    names = [PAGES[s] for s in slugs]
    source = {"slug": "policies", "name": "Policies"}
    result = refused(lang, index.snapshot)
    return result | {
        "status": "answered",
        "answer": "Policies\n" + "\n".join("• " + n for n in names),
        "reply": POLICY_LEAD[lang]
        + "\n"
        + "\n".join("• " + n for n in names)
        + "\n"
        + POLICY_TAIL[lang],
        "wording": "policy_list",
        "sources": [source],
        "citations": [
            source
            | {
                "source": source_label(project.name, "website"),
                "project_id": project.scope.project_id,
                "snapshot_id": str(index.snapshot_id),
                "synced_at": index.synced_at,
                "fields": ["title"],
                "section_ids": ids,
                "selection": "policy_pages",
            }
        ],
    }


def site_answer(question, index, project, provider, language):
    if (
        project.scope != WINKIES
        or index.scope != project.scope
        or not permitted(question)
        or "description" not in project.allowed_fields
    ):
        return None
    aged = (
        owner_answer(question, index, project, language)
        or policy_list(question, index, project, language)
        or age_answer(question, index, project, language)
    )
    if aged:
        return aged
    query = parse(question, project, language)
    target = route(question, index, project, query)
    if not target:
        return None
    slug, keys = target
    if slug not in index.snapshot["page_slugs"]:
        return refused(query.language, index.snapshot) | {
            "answer": NO_PAGE[query.language]
        }
    # Preserve word order for local pgvector search. Any subsequent model
    # confirmation is limited to approved input and a small set of FAQ titles.
    rows = index.rank_sections(provider.embed([normalized(question)])[0], [slug])
    if any(page.slug != slug or unsafe_text(page.document()) for page, _, _ in rows):
        raise ValueError("Page mismatch")
    if slug.startswith("products/"):
        record = index.products[slug.split("/", 1)[1]]
        label = "Category" if "category" in keys else "Highlights"
        rows = [row for row in rows if row[0].title == record["name"] + " · " + label]
    page = select(rows, slug, keys, project.min_similarity)
    listing = slug in {"faqs", "campaign"} and not keys
    chosen_by = "section_search"
    if page and slug == "faqs" and not listing:
        page, chosen_by = confirm_faq(
            question, page, rows, project.min_similarity, provider
        )
    result = refused(query.language, index.snapshot)
    if not page:
        return result | {"answer": NO_PAGE[query.language]}
    if (
        keys == {"brand", "launch"}
        and len(
            {item.title[:4] for item, _, _ in rows if BRAND_EVENT.search(item.body)}
        )
        > 1
    ):
        return result | {"status": "conflict", "answer": NO_PAGE[query.language]}
    year = (
        next((k for k in keys if YEAR.fullmatch(k)), None)
        if slug == "about-us"
        else None
    )
    selected = verified_sections(
        index, rows, page, listing, year, project.min_similarity
    )
    name = PAGES.get(slug, page.title)
    heading = " ".join(
        (page.title if name == page.title else name + " · " + page.title).split()
    )
    source = {"slug": slug, "name": heading}
    body = "\n\n".join(item.body for item, _ in selected)
    wording = heading + "\n" + body
    if listing:
        source["name"] = name
        wording = name + "\n" + "\n".join("• " + item.title for item, _ in selected)
    elif year:
        source["name"] = name + " · " + year
        wording = "\n\n".join(item.title + "\n" + item.body for item, _ in selected)
    if slug == "contact":
        wording += "\n/contact"
    if (
        slug == "about-us"
        and keys == {"launch", "brand"}
        and (event := BRAND_EVENT.search(page.body))
        and YEAR.fullmatch(page.title[:4])
        and re.match(r"^\d{4}(?: · |$)", page.title)
    ):
        result["reply"] = LAUNCH[query.language].format(
            name=event["brand"], year=page.title[:4]
        )
        result["wording"] = "brand_milestone"
    else:
        result["wording"] = "source_excerpt"
        if (
            not listing
            and not year
            and slug in {"faqs", "privacy-policy", "term-and-conditions", "csr"}
        ):
            result["reply"] = (
                body
                if query.language == "en"
                else (
                    ("FAQ" if slug == "faqs" else name)
                    + (
                        " mein likha hai"
                        if query.language == "hinglish"
                        else " में लिखा है"
                    )
                    + "\n"
                    + body
                )
            )
    return result | {
        "status": "answered",
        "answer": wording,
        "sources": [source],
        "citations": [
            source
            | {
                "source": source_label(project.name, "website"),
                "project_id": project.scope.project_id,
                "snapshot_id": str(index.snapshot_id),
                "synced_at": index.synced_at,
                "fields": ["title"] if listing else ["title", "body"],
                "section_ids": [n for _, n in selected],
                "selection": chosen_by,
            }
        ],
    }
