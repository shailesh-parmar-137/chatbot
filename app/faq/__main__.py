"""Review synthetic examples with local Ollama. Never load a real project."""

import argparse
import re
from datetime import UTC, datetime

from app.faq import FaqIndex
from app.faq.records import Access, Source, Version
from app.projects import Models, Scope
from app.provider import provider_for
from app.providers import ModelUnavailable, ReindexRequired
from app.rag.query import HINGLISH

SCOPE = Scope(tenant_id="example", project_id="demo")
ACCESS = Access(
    scope=SCOPE,
    region="in",
    timezone="Asia/Kolkata",
    enabled=True,
    sources=(Source(name="Demo handbook"),),
    min_similarity=0.20,
)
STAMP = datetime(2026, 11, 1, tzinfo=UTC)
REVIEW = datetime(2026, 12, 21, tzinfo=UTC)


def example(topic, title, wording, aliases=(), version="1", **dates):
    return Version(
        scope=SCOPE,
        region="in",
        topic=topic,
        source="Demo handbook",
        section=topic,
        version=version,
        title=title,
        aliases=aliases,
        wording=wording,
        status="published",
        approved=True,
        starts_at=datetime(2026, 11, 1),
        **dates,
    )


RECORDS = (
    example(
        "shipping",
        "Delivery estimates",
        "Delivery times are estimates and may vary.",
        (
            "How long does delivery take?",
            "Delivery rules",
            "Delivery ka time kya hai?",
            "डिलीवरी में कितना समय लगता है?",
        ),
    ),
    example(
        "refunds",
        "Refund policy",
        "Refund requests are reviewed individually.",
        ("Refund policy kya hai?", "रिफंड पॉलिसी क्या है?"),
    ),
    example(
        "pickup",
        "Pickup policy",
        "Pickup requires an appointment.",
        expires_at=datetime(2026, 12, 1),
    ),
    example("exchange", "Exchange policy", "Exchanges require the receipt."),
    example(
        "exchange",
        "Exchange policy",
        "Exchanges do not require a receipt.",
        version="2",
    ),
)


def show(index, model, question):
    language = "en"
    if re.search(r"[\u0900-\u097f]", question):
        language = "hi"
    elif HINGLISH.intersection(question.casefold().rstrip("?").split()):
        language = "hinglish"
    result = index.answer(question, ACCESS, model, at=REVIEW, language=language)
    print(result["status"], "·", result["answer"])
    for ref in result["citations"]:
        print(
            " ",
            ref["source"],
            "·",
            ref["title"],
            "·",
            ref["section"],
            "· v" + ref["version"],
            "· from",
            ref["starts_at"],
            "· snapshot",
            ref["synced_at"],
        )
    return result["status"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--interactive", action="store_true", help="Ask about the fictional handbook"
    )
    args = parser.parse_args()
    print("Synthetic FAQ demo · 21 December 2026 · No real store policies")
    model = provider_for(
        Models(provider="ollama", embedding="embeddinggemma", chat="llama3.2")
    )
    try:
        index = FaqIndex.build(ACCESS, RECORDS, model, synced_at=STAMP)
        for question, expected in [
            ("How long does delivery take?", "answered"),
            ("What is the refund policy?", "answered"),
            ("Process my refund", "unavailable"),
            ("Pickup policy", "unavailable"),
            ("Exchange policy", "conflict"),
        ]:
            print(question)
            if show(index, model, question) != expected:
                raise SystemExit("Unexpected FAQ demo outcome.")
        if args.interactive:
            print("Use fictional questions only. Press Enter to exit.")
            while question := input("> ").strip():
                show(index, model, question)
    except (EOFError, KeyboardInterrupt):
        return
    except (ModelUnavailable, ReindexRequired):
        raise SystemExit(
            "Local FAQ search unavailable. Check Ollama and EmbeddingGemma."
        ) from None


if __name__ == "__main__":
    main()
