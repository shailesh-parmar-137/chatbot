"""Operator-only inspection of one project. Never starts a sync or repair."""

import argparse
import json
from datetime import UTC, datetime

import psycopg

from app import store
from app.access import current_profile
from app.database import session
from app.intent import state as intent_state
from app.privacy import BlockedContent
from app.provider import compatible, provider_for
from app.providers import ModelUnavailable

REASONS = {
    "timeout",
    "connection",
    "redirect",
    "http_status",
    "invalid_catalog",
    "embedding",
    "publication",
    "interrupted",
    "blocked_content",
}


INTENT_ACTIONS = {
    "missing": "Train the local intent model: python -m app.train_intent, review, then --promote.",
    "invalid": "Restore storage/intent-v1.previous.json or retrain: python -m app.train_intent, then --promote.",
    "dataset_changed": "Training examples changed. Retrain the intent model: python -m app.train_intent, then --promote.",
    "embedding_changed": "The search model changed since training. Retrain the intent model: python -m app.train_intent, then --promote.",
    "unknown": "Check local Ollama, then confirm the intent model matches the search model.",
}


def history(conn, scope):
    # Find the last success even when more than ten attempts have failed since.
    def latest(rebuild=False, success=False):
        row = conn.execute(
            """SELECT source, status, started_at, finished_at, failure_reason
               FROM chatbot.sync_runs
               WHERE tenant_id=%s AND project_id=%s AND (source='reindex')=%s
                 AND (NOT %s OR status='published')
               ORDER BY CASE WHEN %s THEN finished_at ELSE started_at END DESC, run_id DESC
               LIMIT 1""",
            (scope.tenant_id, scope.project_id, rebuild, success, success),
        ).fetchone()
        if not row:
            return None
        # Source and status are closed enums in the database.
        result = {
            "source": row["source"],
            "status": row["status"],
            "started_at": row["started_at"].isoformat(),
            "finished_at": row["finished_at"].isoformat()
            if row["finished_at"]
            else None,
        }
        if row["status"] == "failed":
            reason = row["failure_reason"]
            result["reason"] = reason if reason in REASONS else "unknown"
        return result

    return {
        "last_success": latest(success=True),
        "last_attempt": latest(),
        "last_reindex": latest(rebuild=True),
    }


def catalog(conn, scope, now):
    try:
        snapshot = store.active(conn, scope)
        if not snapshot:
            return {"state": "empty", "products": 0, "passages": 0}, None
        store.Index(conn, snapshot)
    except BlockedContent:
        return {"state": "blocked_content"}, None
    except ValueError:
        return {"state": "invalid"}, None
    return {
        "state": "verified",
        "snapshot_id": str(snapshot["snapshot_id"]),
        "products": snapshot["product_count"],
        "passages": snapshot["passage_count"],
        "source_date": snapshot["synced_at"].isoformat(),
        "age_hours": round((now - snapshot["synced_at"]).total_seconds() / 3600, 1),
        "published_at": snapshot["published_at"].isoformat(),
    }, snapshot


def probe(provider, snapshot):
    # A tag listing alone does not exercise either inference path.
    try:
        identity = provider.identity
        if snapshot and not compatible(snapshot["embedding_model"], identity):
            search = "reindex_required"
        else:
            vector = provider.embed(["Vanilla Cake"])[0]
            search = (
                "ready"
                if not snapshot or len(vector) == snapshot["dimensions"]
                else "dimension_mismatch"
            )
    except ModelUnavailable:
        search = "unavailable"
    try:
        selected = provider.select(
            "Describe Vanilla Cake", ["Vanilla Cake is a light sponge cake."]
        )
        answer = "ready" if selected == 0 else "abstained"
    except ModelUnavailable:
        answer = "unavailable"
    return {"search": search, "answer": answer}


def summarize(project, active, runs, models):
    actions = []
    if active["state"] != "verified":
        actions.append(
            {
                "empty": "Set up an approved catalog before serving chat.",
                "invalid": "Check catalog integrity and the verified backup.",
                "blocked_content": "Review public catalog fields before reimporting.",
            }[active["state"]]
        )
    if models["search"] == "reindex_required":
        actions.append(
            "Review the selected search model before rebuilding the local index."
        )
    elif models["search"] != "ready":
        actions.append("Check local Ollama and search model compatibility.")
    if models.get("intent", "ready") != "ready":
        actions.append(INTENT_ACTIONS[models["intent"]])
    if models["answer"] != "ready":
        actions.append("Check the local answer model before requesting descriptions.")
    for key in ("last_attempt", "last_reindex"):
        run = runs[key]
        if (
            key == "last_reindex"
            and run
            and runs["last_success"]
            and run["started_at"] < runs["last_success"]["started_at"]
        ):
            # A later complete import replaced the index involved in this failure.
            continue
        if run and run["status"] == "failed":
            actions.append(
                "Review the failed source import."
                if key == "last_attempt"
                else "Review the failed local rebuild."
            )
    usable = active["state"] == "verified" and models["search"] == "ready"
    return {
        "project_id": project.scope.project_id,
        "state": "blocked" if not usable else "degraded" if actions else "ready",
        "search_usable": usable,
        "catalog": active,
        **runs,
        "models": models,
        "next_actions": actions
        or ["No repair needed. Review the source date for freshness."],
    }


def inspect_project():
    profile = current_profile()
    project = profile.project
    with session(project.scope, importer=True, inspect=True) as conn:
        active, snapshot = catalog(conn, project.scope, datetime.now(UTC))
        runs = history(conn, project.scope)
    provider = provider_for(project.models)
    models = probe(provider, snapshot)
    try:
        models["intent"] = intent_state(provider.identity)
    except ModelUnavailable:
        models["intent"] = "unknown"
    if current_profile() != profile:
        raise ValueError("Profile changed")
    return summarize(project, active, runs, models)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args(argv)
    try:
        report = inspect_project()
    except (ValueError, psycopg.Error, OSError):
        parser.exit(
            2, "Status unavailable. Check project access and local PostgreSQL.\n"
        )
    print(json.dumps(report, indent=2))
    if report["state"] != "ready":
        parser.exit(1)


if __name__ == "__main__":
    main()
