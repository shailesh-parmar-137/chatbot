"""Ingest one complete normalized catalog, independently of source and model."""

import httpx

from app import store
from app.connectors import Connector, Counts
from app.projects import Scope
from app.provider import Embedder


class SyncFailure(ValueError):
    """Only fixed labels from this module may be shown to operators."""


def _reason(stage, error):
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


def refresh(scope: Scope, collect: Connector, embedder: Embedder) -> Counts:
    run = store.begin_run(scope, "staging")
    stage = "collect"
    counts = None
    try:
        batch = collect()
        store.validate_products(batch.products)
        counts = batch.counts
        stage = "embed"
        identity = embedder.identity
        vectors = embedder.embed([store.document(p) for p in batch.products])
        stage = "publish"
        store.publish(scope, run, batch.products, vectors, identity, counts=counts)
        return counts
    except (Exception, KeyboardInterrupt) as error:
        reason = _reason(stage, error)
        store.fail_run(scope, run, stage, reason=reason, counts=counts)
        raise SyncFailure(f"Sync failed ({stage}/{reason}).") from None
