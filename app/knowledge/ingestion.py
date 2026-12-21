"""Ingest one complete normalized catalog, independently of source and model."""

import httpx

from app import store
from app.connectors import Connector, Counts
from app.knowledge.passages import split
from app.privacy import BlockedContent
from app.projects import Scope
from app.provider import Embedder, compatible


class SyncFailure(ValueError):
    """Only fixed labels from this module may be shown to operators."""


def _reason(stage, error):
    if isinstance(error, BlockedContent):
        return "blocked_content"
    if isinstance(error, KeyboardInterrupt):
        return "interrupted"
    if stage == "embed":
        return "embedding"
    if stage == "publish":
        return "publication"
    if isinstance(error, httpx.TimeoutException):
        return "timeout"
    if isinstance(error, httpx.HTTPStatusError):
        return "redirect" if error.response.is_redirect else "http_status"
    if isinstance(error, httpx.TransportError):
        return "connection"
    return "invalid_catalog"


def _public_fields(products, allowed_fields):
    """Keep the fixed storage schema but remove disabled values before embedding."""
    if allowed_fields is None:
        return products
    hidden = {"price", "pack", "description"}.difference(allowed_fields)
    return [product | dict.fromkeys(hidden, "") for product in products]


def _encode(products, embedder, sections, allowed_fields):
    identity = embedder.identity
    documents = [
        part.document(product) for product in products for part in split(product)
    ]
    count = len(documents)
    if allowed_fields is not None and "description" not in allowed_fields:
        sections = ()
    documents.extend(page.document() for page in sections)
    vectors = []
    for offset in range(0, len(documents), 32):
        texts = documents[offset : offset + 32]
        result = embedder.embed(texts)
        if len(result) != len(texts):
            raise ValueError("Incomplete embedding batch")
        vectors.extend(result)
    extra = {}
    if sections:
        extra["sections"] = list(zip(sections, vectors[count:], strict=True))
    return vectors[:count], identity, extra


def refresh(
    scope: Scope, collect: Connector, embedder: Embedder, *, allowed_fields=None
) -> Counts:
    run = store.begin_run(scope, "staging")
    stage = "collect"
    counts = None
    try:
        batch = collect()
        store.validate_products(batch.products)
        products = _public_fields(batch.products, allowed_fields)
        counts = batch.counts
        stage = "embed"
        vectors, identity, extra = _encode(
            products, embedder, batch.sections, allowed_fields
        )
        stage = "publish"
        store.publish(scope, run, products, vectors, identity, counts=counts, **extra)
        return counts
    except (Exception, KeyboardInterrupt) as error:
        reason = _reason(stage, error)
        store.fail_run(scope, run, stage, reason=reason, counts=counts)
        raise SyncFailure(f"Sync failed ({stage}/{reason}).") from None


def reindex(scope: Scope, embedder: Embedder, *, allowed_fields=None):
    """Reuse only the verified active copy. No connector or business request."""
    with store.session(scope) as conn:
        base = store.active(conn, scope)
        if not base:
            raise SyncFailure("No local catalog to rebuild.")
        index = store.Index(conn, base)
        records = list(index.products.values())
        sections = index.sections()
        products = _public_fields(records, allowed_fields)
        if (
            (not sections or allowed_fields is None or "description" in allowed_fields)
            and products == records
            and compatible(base["embedding_model"], embedder.identity)
        ):
            return None
    run = store.begin_run(scope, "reindex")
    stage = "embed"
    try:
        vectors, identity, extra = _encode(products, embedder, sections, allowed_fields)
        stage = "publish"
        store.publish(
            scope, run, products, vectors, identity, base_snapshot=base, **extra
        )
        return run
    except (Exception, KeyboardInterrupt) as error:
        reason = _reason(stage, error)
        store.fail_run(scope, run, stage, reason=reason)
        raise SyncFailure(f"Reindex failed ({stage}/{reason}).") from None
