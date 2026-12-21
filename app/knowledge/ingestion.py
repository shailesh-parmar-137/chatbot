"""Ingest one complete normalized catalog, independently of source and model."""

from app import store
from app.connectors import Connector
from app.projects import Scope
from app.provider import Embedder


def refresh(scope: Scope, collect: Connector, embedder: Embedder) -> int:
    run = store.begin_run(scope, "staging")
    stage = "collect"
    try:
        products = collect()
        store.validate_products(products)
        stage = "embed"
        identity = embedder.identity
        vectors = embedder.embed([store.document(p) for p in products])
        stage = "publish"
        store.publish(scope, run, products, vectors, identity)
        return len(products)
    except Exception:
        store.fail_run(scope, run, stage)
        raise
