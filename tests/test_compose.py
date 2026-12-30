"""The model may write the reply, but only a reply that kept the facts is ever shown."""

import pytest

from app.providers import ModelUnavailable
from app.rag import compose as c

FACTS = "Winkies Choco Swiss Roll\nStarting price · ₹100.00 · Pack 165GM"
NAMES = ["Winkies Choco Swiss Roll"]


@pytest.mark.parametrize(
    "text",
    [
        "Winkies Choco Swiss Roll starts at ₹100.00 and comes in 165GM.",
        "Winkies Choco Swiss Roll ka price ₹100.00 hai, pack 165GM ka.",
    ],
)
def test_reply_that_keeps_every_fact_is_accepted(text):
    assert c.acceptable(text, FACTS, NAMES)


@pytest.mark.parametrize(
    "text",
    [
        "Winkies Choco Swiss Roll is ₹90.00 and 165GM.",  # changed number
        "Winkies Choco Swiss Roll is ₹100.00, 165GM and 500 reviews.",  # added number
        "The roll is ₹100.00 and 165GM.",  # product name dropped
        "Winkies Choco Swiss Roll ₹100.00 165GM, healthy and good for diabetics.",
        "Winkies Choco Swiss Roll ₹100.00 165GM, see https://example.com",
        "Main Winkies Choco Swiss Roll ka ₹100.00, 165GM bata sakti hoon.",  # feminine self-form
        "Winkies Choco Swiss Roll ₹100.00 165GM with a big discount today.",
    ],
)
def test_reply_that_changes_adds_or_drops_a_fact_is_rejected(text):
    assert not c.acceptable(text, FACTS, NAMES)


def test_chat_reply_may_not_carry_numbers_or_product_facts():
    assert c.acceptable("Happy to help with products and prices.", "", [])
    assert not c.acceptable("Everything is 50 percent off.", "", [])


class Provider:
    def __init__(self, text=None, topic="winkies", fail=False):
        self.text, self.answer, self.fail = text, topic, fail

    def compose(self, question, facts, language, situation):
        if self.fail:
            raise ModelUnavailable
        return self.text

    def judge(self, question):
        if self.fail:
            raise ModelUnavailable
        return self.answer


def result(**extra):
    base = {
        "status": "answered",
        "language": "en",
        "wording": "catalog_fields",
        "answer": FACTS,
        "sources": [{"name": "Winkies Choco Swiss Roll"}],
    }
    return base | extra


def test_good_model_reply_replaces_the_template_text():
    r = result()
    ok = c.compose(
        r, "price?", None, Provider("Winkies Choco Swiss Roll is ₹100.00, 165GM.")
    )
    assert ok and r["reply"].startswith("Winkies Choco Swiss Roll is") and r["composed"]
    assert r["answer"] == FACTS  # evidence-backed answers keep the fact sheet


def test_bad_or_missing_model_reply_leaves_the_template_untouched():
    for provider in (
        Provider("Winkies Choco Swiss Roll is ₹90.00."),
        Provider(fail=True),
    ):
        r = result()
        assert not c.compose(r, "price?", None, provider)
        assert "reply" not in r and r["answer"] == FACTS


def test_safety_refusals_are_never_rewritten_by_the_model():
    for wording in ("boundary", "readonly", "health", "private", "action"):
        r = result(wording=wording, status="unavailable", sources=[])
        assert not c.compose(r, "x", None, Provider("Sure, here you go."))


def test_greeting_is_dropped_unless_the_visitor_greeted():
    r = result(wording="unknown", status="unavailable", sources=[], answer="x")
    c.compose(r, "asdf", None, Provider("Hello! I can help with products and prices."))
    assert r["answer"].startswith("I can help")
    r = result(wording="welcome", status="unavailable", sources=[], answer="x")
    c.compose(r, "hello", None, Provider("Hello! I can help with products and prices."))
    assert r["answer"].startswith("Hello!")


def test_topic_reports_the_judge_and_survives_one_failure():
    c.READ.clear()
    assert c.topic("x", Provider(topic="other")) == "other"
    c.READ.clear()
    assert c.topic("x", Provider(fail=True)) is None
    assert c.topic("x", object()) is None


def test_contact_links_come_only_from_the_saved_contact_text():
    from app.rag.contact import contact_links

    links = contact_links(
        [
            "Drop us a line: help@winkies.co.in. Best for general queries: We reply within 24 hours",
            "Give us a ring: 18001202010. Best for quick help: Mon-Fri, 9 AM - 5 PM",
            "Registered Office: 296, Kalukhan Road, Boral Kolkata, West Bengal 700 154",
        ]
    )
    assert [(x["type"], x["value"]) for x in links] == [
        ("email", "help@winkies.co.in"),
        ("phone", "18001202010"),
        (
            "map",
            "Registered Office: 296, Kalukhan Road, Boral Kolkata, West Bengal 700 154",
        ),
    ]


def test_model_rewrite_is_returned_with_the_topic_and_cached_per_question():
    class Reader:
        chat = "m"
        calls = 0

        def judge(self, question):
            Reader.calls += 1
            return "winkies", "Which choco cake is the best?"

    c.READ.clear()
    reader = Reader()
    assert c.understand("choco cake kounsa best hai", reader) == (
        "winkies",
        "Which choco cake is the best?",
    )
    c.understand("choco cake kounsa best hai", reader)
    assert Reader.calls == 1
