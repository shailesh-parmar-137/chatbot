"""Prepare model wording for the saved catalog before a visitor asks.

Nothing here is written by hand. Every sentence is generated from the saved
product fields and verified exactly like a live answer. Results are keyed by
those fields, so a new, changed or removed product needs no manual update: the
next manual sync publishes a new snapshot and the warm-up refills only what
changed.
"""

from contextlib import nullcontext
from time import sleep

from app import store
from app.database import session
from app.provider import compatible, provider_for
from app.rag.plans import ProductPlan, grounded_reply, natural_reply


def warm(project, guard=nullcontext(), stop=lambda: False, pause=0.0):
    """Fill the wording cache for the active snapshot. Returns counts or None."""
    with session(project.scope) as conn:
        snapshot = store.active(conn, project.scope)
        if not snapshot:
            return None
        provider = provider_for(project.models)
        if not compatible(snapshot["embedding_model"], provider.identity):
            return None
        index = store.Index(conn, snapshot)
    counts = {"products": 0, "summaries": 0, "wordings": 0}
    for slug, record in index.products.items():
        if stop():
            break
        counts["products"] += 1
        # Never hold the request lock: a visitor must not queue behind warm-up.
        with guard:
            if grounded_reply(provider, slug, "en", index, project):
                counts["summaries"] += 1
        sleep(pause)
        combos = []
        if record["price"] and "price" in project.allowed_fields:
            combos.append({"price"})
        if record["pack"] and "pack" in project.allowed_fields:
            combos.append({"pack"})
        if len(combos) == 2:
            combos.append({"price", "pack"})
        for language in project.languages:
            for fields in combos:
                if stop():
                    return counts
                with guard:
                    plan = ProductPlan(slug, language, frozenset(fields))
                    if natural_reply(provider, plan, index, project):
                        counts["wordings"] += 1
                sleep(pause)
    return counts
