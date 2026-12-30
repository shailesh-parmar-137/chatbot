"""Read-only orchestration. Business connectors are not part of the chat path."""

import re
from uuid import UUID

from app import dialogue, media, route, store, tips
from app.conversation import Context
from app.database import session
from app.privacy import action_only, data_change, secret_ask
from app.projects import WINKIES, Project
from app.provider import IntentClassifier, Provider, compatible, provider_for
from app.providers import ModelUnavailable, ReindexRequired
from app.rag import compose
from app.rag.answers import limit_list, refused, render, verify_citations
from app.rag.categories import (
    LINK,
    all_products,
    buy_product,
    category_answer,
    category_listing,
    claim_check,
    currency_answer,
    delivery_answer,
    more_products,
    other_shop,
    product_count,
    product_picture,
    product_range,
    products_link,
    website_link,
    where_to_buy,
    without_link_words,
)
from app.rag.compare import compare_answer
from app.rag.contact import contact_answer
from app.rag.gaps import general_gap, ingredient_gap
from app.rag.nutrition import nutrient_rank, nutrition_answer
from app.rag.opensite import open_site_answer
from app.rag.plans import catalog_reply
from app.rag.query import parse
from app.rag.retrieval import CatalogIndex, retrieve
from app.rag.shopping import interpret, price_range
from app.rag.site import NO_PAGE, REFUND_POLICY, permitted, phrase, site_answer

IDENTITY = re.compile(
    r"(?:(?:hi|hey|hello|namaste|नमस्ते)[, !]+)?"
    r"(?:who are (?:you|u)|what are you|what(?: is|'s|’s) your name|are you (?:a bot|an ai)"
    r"|(?:tum|aap|ap|tu) (?:kon|kaun|kya) (?:ho|hai|hain)"
    r"|(?:kon|kaun) (?:ho|hai|hain) (?:tum|aap|ap|tu)"
    r"|(?:tumhara|tumara|aapka|apka|tera) (?:naam|nam|name) kya (?:hai|h)"
    r"|(?:तुम|आप|तू) (?:कौन|क्या) (?:हो|है|हैं)|(?:आपका|तुम्हारा|तेरा) नाम क्या है)"
)
INTRO = {
    "hinglish": "Main {name} ka AI chatbot hoon. Mujhse products, prices, pack sizes aur policies ke baare mein pooch sakte ho.",
    "hi": "मैं {name} का एआई चैटबॉट हूँ। आप मुझसे प्रोडक्ट, कीमत, पैक के साइज़ और नीतियों के बारे में पूछ सकते हैं।",
    "en": "I'm the AI chatbot for {name}. I can help with products, prices, pack sizes and policies.",
}


def introduction(project: Project, question: str, language: str):
    """Answer only direct identity questions using the approved project profile."""
    if not IDENTITY.fullmatch(phrase(question)):
        return None
    return profile_reply(project, parse(question, project, language).language)


def profile_reply(project, lang):
    return {
        "status": "introduction",
        "wording": "profile",
        "language": lang,
        "answer": INTRO[lang].format(name=project.name),
        "sources": [],
        "citations": [],
        "missing_fields": [],
    }


class ExpiredChoice(ValueError):
    """The visitor must choose again against the current catalog."""


def answer(
    question: str,
    index: CatalogIndex,
    provider: Provider,
    language="auto",
    *,
    project: Project,
    selected_slug: str | None = None,
):
    matches = retrieve(question, index, provider, project, language, selected_slug)
    return render(matches, provider, index, project)


def reread(project, question, language, result, kwargs):
    """The rules could not answer. Let the model re-read the message as a clear question,
    then answer that through the very same checked pipeline. The model never supplies a fact."""
    if result.get("status") != "unavailable" or result.get("wording") not in {
        None,
        "unknown",
    }:
        return result
    try:
        said, clear = compose.understand(question, provider_for(project.models))
    except Exception:
        return result
    if said != "winkies" or not clear or clear.casefold() == question.casefold():
        return result
    try:
        lang = parse(question, project, language).language
        again = _ask(project, clear, lang, **kwargs)
    except Exception:
        return result
    if again.get("status") == "answered" or again.get("wording") in {
        "unsupported",
        "health",
    }:
        again["understood_as"] = clear
        return again
    return result


def ask(project, question, language, **kwargs):
    """Answer one question. A busy AI provider gives a plain retry message, never an error page."""
    try:
        result = _ask(project, question, language, **kwargs)
        if (
            compose.enabled()
            and project.scope == WINKIES
            and not kwargs.get("selected_slug")
        ):
            result = reread(project, question, language, result, kwargs)
        if compose.enabled() and project.scope == WINKIES:
            try:
                compose.compose(result, question, project, provider_for(project.models))
            except Exception:  # the template reply is already complete and safe
                pass
        return result
    except ModelUnavailable:
        with session(project.scope) as conn:
            snapshot = store.active(conn, project.scope)
        if not snapshot:
            raise
        lang = parse(question, project, language).language
        if project.scope == WINKIES:
            copy = dialogue.COPY["busy"].get(lang) or dialogue.COPY["busy"]["en"]
            return refused(lang, snapshot) | {
                "wording": "busy",
                "answer": copy.format(name=project.name),
            }
        raise


def _ask(
    project: Project,
    question: str,
    language: str,
    *,
    selected_slug: str | None = None,
    selected_snapshot: UUID | None = None,
    classifier: IntentClassifier | None = None,
    previous: Context | None = None,
):
    if not project.connector:
        raise ValueError("Source unavailable")
    with session(project.scope) as conn:
        snapshot = store.active(conn, project.scope)
        if not snapshot:
            raise ValueError("No catalog")
        if selected_slug is not None and selected_snapshot != snapshot["snapshot_id"]:
            raise ExpiredChoice("Expired catalog choice")
        if previous and previous.snapshot_id != snapshot["snapshot_id"]:
            raise ExpiredChoice("Expired conversation")
        if not permitted(question):
            lang = parse(question, project, language).language
            result = refused(lang, snapshot)
            if project.scope == WINKIES:
                kind = (
                    "readonly"
                    if data_change(question)
                    else "private"
                    if secret_ask(question)
                    else "action"
                    if action_only(question)
                    else "blocked"
                )
                result.update(
                    wording=kind,
                    answer=dialogue.COPY[kind][lang].format(name=project.name),
                )
            return result
        if project.scope == WINKIES:
            question, language, kind = dialogue.prepare(question, project, language)
            if not permitted(question):
                return refused(language, snapshot) | {"show_question": False}
            if selected_slug is None:
                if kind == "help" or IDENTITY.fullmatch(phrase(question)):
                    return profile_reply(project, language)
                if kind in {"feedback", "complaint"} and (
                    product := dialogue.named_product(
                        question, store.Index(conn, snapshot), project
                    )
                ):
                    return refused(language, snapshot) | {
                        "status": "conversation",
                        "wording": "complaint",
                        "answer": dialogue.COPY["complaint_named"][language].format(
                            product=product
                        ),
                    }
                if kind:
                    return refused(language, snapshot) | {
                        "status": "unavailable"
                        if kind in {"scope", "unsupported", "health", "imagegen"}
                        else "conversation",
                        "wording": kind,
                        "answer": dialogue.COPY[kind][language].format(
                            name=project.name
                        ),
                    }
        if REFUND_POLICY.fullmatch(
            phrase(question)
        ) and "refund-policy" not in snapshot.get("page_slugs", ()):
            lang = parse(question, project, language).language
            return refused(lang, snapshot) | {"answer": NO_PAGE[lang]}
        provider = provider_for(project.models)
        if not compatible(snapshot["embedding_model"], provider.identity):
            raise ReindexRequired
        if (
            project.scope == WINKIES
            and selected_slug is None
            and route.refuses(question, provider)
        ):
            # By meaning this asks to change or delete data. No loose rule may answer it.
            lang = parse(question, project, language).language
            return refused(lang, snapshot) | {
                "wording": "readonly",
                "answer": dialogue.COPY["readonly"][lang].format(name=project.name),
            }
        index = store.Index(conn, snapshot)
        asked = question
        gap, question, note = ingredient_gap(
            question, index, project, provider, language, previous, selected_slug
        )
        page = (
            gap
            or (
                selected_slug is None
                and nutrient_rank(question, index, project, provider, language)
            )
            or nutrition_answer(
                question, index, project, provider, language, previous, selected_slug
            )
        )
        if page is None and selected_slug is None:
            page = claim_check(question, index, project, language)
        if page is None and selected_slug is None:
            page = compare_answer(question, index, project, provider, language)
        if page is None and selected_slug is None:
            page = more_products(question, index, project, provider, language, previous)
            if page is None:
                page = price_range(question, index, project, provider, language)
            if page is None:
                page = product_range(question, index, project, provider, language)
            if page is None:
                page = category_answer(question, index, project, language)
            if page is None:
                page = product_count(question, index, project, language)
            if page is None:
                page = products_link(question, index, project, language)
            if page is None:
                page = website_link(question, index, project, language)
            if page is None:
                page = product_picture(
                    question, index, project, language, conn, previous
                )
            if page is None:
                page = delivery_answer(question, index, project, language)
            if page is None:
                page = other_shop(question, index, project, language)
            if page is None:
                page = buy_product(question, index, project, language, conn, previous)
            if page is None:
                page = where_to_buy(question, index, project, language)
            if page is None:
                page = currency_answer(question, index, project, language)
            if page is None:
                page = all_products(question, index, project, provider, language)
            if page is None and LINK.search(question):
                question = without_link_words(question)
            if page is None:
                page = category_listing(question, index, project, provider, language)
        if page is None and selected_slug is None:
            page = contact_answer(question, index, project, language)
        if (
            page is not None
            and page.get("wording") == "which"
            and selected_slug is None
        ):
            # A general site question that only sounded like a product question.
            page = (
                open_site_answer(question, index, project, provider, language) or page
            )
        result = page or answer(
            question,
            index,
            provider,
            language,
            project=project,
            selected_slug=selected_slug,
        )
        if (
            page is None
            and selected_slug is None
            and result.get("status") == "unavailable"
            and not result.get("missing_fields")
        ):
            page = site_answer(question, index, project, provider, language)
            if page:
                result = page
        scoped_browse = (
            previous and previous.budget and parse(question, project, language).browse
        )
        if (
            classifier
            and page is None
            and not result["missing_fields"]
            and (
                result["status"] == "unavailable"
                or (scoped_browse and result["status"] == "answered")
            )
        ):
            turn = interpret(
                question,
                index,
                project,
                provider,
                language,
                classifier,
                previous,
                selected_slug,
            )
            if turn == "identity":
                return profile_reply(
                    project, parse(question, project, language).language
                )
            if turn:
                result = turn
            elif scoped_browse:
                # Never silently drop an earlier cap on an ambiguous switch.
                result = refused(result["language"], snapshot)
        if (
            project.scope == WINKIES
            and selected_slug is None
            and result.get("status") == "unavailable"
            and not result.get("missing_fields")
            and result.get("wording")
            not in {
                "unsupported",
                "health",
                "imagegen",
                "action",
                "blocked",
                "readonly",
                "private",
            }
        ):
            # A question the rules missed, clearly like a learned kind of question.
            try:
                picked = route.route(question, provider)
            except ModelUnavailable:
                picked = None
            if (
                picked
                and picked[0] in route.HANDLERS
                and (
                    not compose.enabled()
                    or compose.topic(question, provider) == "winkies"
                )
            ):
                found = route.handler(
                    picked[0], question, index, project, provider, language
                )
                if found:
                    found["routed"] = picked[0]
                    page, result = found, found
        if (
            selected_slug is None
            and result.get("status") == "unavailable"
            and not result.get("missing_fields")
            and result.get("wording")
            not in {
                "unsupported",
                "health",
                "imagegen",
                "action",
                "blocked",
                "readonly",
                "private",
            }
        ):
            # Last resort, after the catalog and its classifier had their chance.
            if (
                project.scope == WINKIES
                and compose.enabled()
                and compose.topic(question, provider) == "other"
            ):
                # The model read it as not about the brand: say so, never "no data".
                lang = result["language"]
                result.update(
                    wording="offtopic",
                    answer=dialogue.COPY["offtopic"][lang].format(name=project.name),
                )
                found = None
            else:
                found = open_site_answer(question, index, project, provider, language)
            if found:
                page, result = found, found
        if (
            project.scope == WINKIES
            and selected_slug is None
            and not previous
            and (gap := general_gap(asked, result, language))
        ):
            # "Allergen information" with no product: say what the catalog lacks.
            page, result = gap, gap
        if store.active(conn, project.scope) != snapshot:
            raise ValueError("Snapshot changed during request")
        if (
            result["snapshot_id"] != str(snapshot["snapshot_id"])
            or result["synced_at"] != snapshot["synced_at"].isoformat()
        ):
            raise ValueError("Stale answer")
        if page is None:
            verify_citations(result, index, project)
            catalog_reply(result, index, project, provider)
            if note and result["status"] == "answered" and len(result["sources"]) == 1:
                # The answered fields stay verified. The gap is stated, not guessed.
                result["reply"] = (
                    (result.get("reply") or result["answer"]) + "\n" + note
                )
                result["missing_fields"] = [*result["missing_fields"], "ingredients"]
            if (
                project.scope == WINKIES
                and result["status"] == "unavailable"
                and not result["missing_fields"]
            ):
                dialogue.clarify(result, question, project, index, previous)
        if result.get("status") == "answered":
            # Any long list, whichever path built it, stays short in a chat window.
            limit_list(result, result["language"])
        if (
            result.get("status") == "answered"
            and isinstance(getattr(index, "products", None), dict)
            and (shown := media.cards(result, index, project, conn))
        ):
            result["cards"] = shown
        if (
            result.get("status") == "unavailable"
            and not result.get("sources")
            and not result.get("tips")
        ):
            result["tips"] = tips.make(question, index, project)
        return result
