import datetime
from types import SimpleNamespace

import pytest

from app.knowledge.sections import Section
from app.projects import load_project
from app.rag.opensite import keywords, open_site_answer

SECTIONS = [
    Section(
        slug="faqs",
        title="Do you conduct regular hygiene audits at your facilities?",
        body="We run a tight ship. Audits happen every quarter.",
    ),
    Section(
        slug="faqs",
        title="Do you have pest control measures?",
        body="Our perimeter is impenetrable.",
    ),
    Section(
        slug="csr",
        title="3. Focus Areas",
        body="Education is the yeast. Clean Ganga Fund support.",
    ),
    Section(
        slug="term-and-conditions",
        title="9. General Provisions",
        body="DBPL may update these terms.",
    ),
    Section(slug="privacy-policy", title="5. Rights", body="DBPL protects data."),
    Section(
        slug="about-us",
        title="Statistics",
        body="37,000+ Tonnes Of Happiness Baked Yearly",
    ),
    Section(
        slug="about-us",
        title="2002 · Hello, Bangalore",
        body="We open a second home in Bangalore.",
    ),
]
SCORES = {0: 0.65, 1: 0.45, 2: 0.2, 3: 0.3, 4: 0.3, 5: 0.3, 6: 0.3}


class Provider:
    def __init__(self, choice=None):
        self.choice = choice
        self.calls = []

    def embed(self, texts):
        return [[0.0]]

    def choose_section(self, question, excerpts):
        self.calls.append(excerpts)
        return self.choice


def world(scores=None):
    project = load_project()
    table = scores or SCORES

    def rank(vector, slugs):
        rows = [(s, table[n], n) for n, s in enumerate(SECTIONS) if s.slug in slugs]
        return sorted(rows, key=lambda r: -r[1])

    index = SimpleNamespace(
        scope=project.scope,
        products={"a": {"name": "Winkies Choco Slice", "slug": "a"}},
        sections=lambda: SECTIONS,
        rank_sections=rank,
        snapshot={
            "synced_at": datetime.datetime.now(),
            "snapshot_id": "00000000-0000-0000-0000-000000000000",
            "page_slugs": sorted({s.slug for s in SECTIONS}),
        },
        snapshot_id="00000000-0000-0000-0000-000000000000",
        synced_at="2026-12-22T00:00:00+00:00",
    )
    return project, index


def test_keywords_drop_filler_and_match_simple_word_forms():
    assert keywords("hygiene audit hota hai?") == {"hygiene", "audit"}
    assert "law" in keywords("governing laws") and "govern" in keywords("governing")


def test_all_keywords_present_and_close_vector_answers_without_the_model():
    project, index = world()
    provider = Provider(choice=None)
    result = open_site_answer(
        "hygiene audits hote hain?", index, project, provider, "auto"
    )
    assert result["status"] == "answered" and result["wording"] == "source_excerpt"
    assert "Audits happen every quarter" in result["answer"]
    assert result["citations"][0]["section_ids"] == [0] and not provider.calls


def test_unrelated_questions_are_refused():
    project, index = world()
    assert (
        open_site_answer(
            "who is the prime minister of mars", index, project, Provider(), "en"
        )
        is None
    )


@pytest.mark.parametrize(
    "question",
    [
        "do you deliver to bangalore",
        "can I return a cake",
        "refund for the cake",
        "Choco Slice hygiene audits",
        "expiry date",
        "what is the shelf life",
    ],
)
def test_uncovered_topics_and_named_products_never_borrow_a_nearby_section(question):
    project, index = world()
    assert open_site_answer(question, index, project, Provider(choice=0), "en") is None


def test_one_shared_word_cannot_choose_between_many_sections():
    project, index = world()
    index_scores = dict(SCORES) | {3: 0.55, 4: 0.5}
    SECTIONS.extend(
        [
            Section(slug="faqs", title=f"DBPL fact {n}", body="DBPL is mentioned here.")
            for n in range(3)
        ]
    )
    try:
        project, index = world(index_scores | {7: 0.3, 8: 0.3, 9: 0.3})
        assert (
            open_site_answer(
                "DBPL kya hai", index, project, Provider(choice=0), "hinglish"
            )
            is None
        )
    finally:
        del SECTIONS[7:]


def test_model_may_only_choose_a_listed_section_and_can_decline():
    project, index = world(dict(SCORES) | {5: 0.57})
    question = "tonnes of cake baked per day"
    assert open_site_answer(question, index, project, Provider(choice=-1), "en") is None
    assert open_site_answer(question, index, project, Provider(choice=99), "en") is None
    assert (
        open_site_answer(question, index, project, Provider(choice="0"), "en") is None
    )
    ok = open_site_answer(question, index, project, Provider(choice=0), "en")
    assert ok and ok["sources"][0]["slug"] == "about-us"


def test_without_a_choice_model_only_certain_matches_are_shown():
    project, index = world(dict(SCORES) | {5: 0.57})
    provider = SimpleNamespace(embed=lambda texts: [[0.0]])
    assert (
        open_site_answer("tonnes of cake baked per day", index, project, provider, "en")
        is None
    )


def test_model_cannot_pick_a_section_that_shares_no_question_word():
    # "give me blog details" once returned an unrelated home page section.
    project, index = world(dict(SCORES) | {5: 0.57})
    result = open_site_answer(
        "tell me blog details", index, project, Provider(choice=0), "en"
    )
    assert result is None


def test_page_name_with_a_generic_word_still_reaches_the_page_router():
    from app.rag.site import SKIP

    assert {"details", "info", "information"} <= SKIP


class HindiProvider(Provider):
    def __init__(self, english, choice=None):
        super().__init__(choice)
        self.english = english
        self.seen = []

    def translate_query(self, question):
        self.seen.append(question)
        return self.english


def test_hindi_question_is_searched_through_an_english_version_but_shows_source_text():
    project, index = world()
    provider = HindiProvider("Do you conduct hygiene audits?")
    result = open_site_answer("हाइजीन ऑडिट होता है क्या", index, project, provider, "hi")
    assert (
        result["status"] == "answered"
        and "Audits happen every quarter" in result["answer"]
    )
    assert (
        "Audits happen every quarter" in result["reply"] and result["reply"][0] != "W"
    )
    assert provider.seen == ["हाइजीन ऑडिट होता है क्या"]


@pytest.mark.parametrize(
    "question", ["डिलीवरी कब होगी", "क्या ये शाकाहारी है", "रिफंड कैसे मिलेगा"]
)
def test_hindi_delivery_refund_and_diet_questions_are_never_searched(question):
    project, index = world()
    provider = HindiProvider("Do you conduct hygiene audits?")
    assert open_site_answer(question, index, project, provider, "hi") is None
    assert provider.seen == []


def test_hindi_without_a_usable_translation_gives_no_guess():
    project, index = world()
    for english in (None, ""):
        provider = HindiProvider(english)
        assert open_site_answer("हाइजीन ऑडिट", index, project, provider, "hi") is None
