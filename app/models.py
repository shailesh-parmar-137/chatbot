"""Inspect configured local model versions or explicitly rebuild the search index."""

import argparse

import psycopg

from app import store
from app.access import current_profile
from app.intent import state as intent_state
from app.knowledge.ingestion import SyncFailure, reindex
from app.privacy import BlockedContent
from app.provider import compatible, provider_for
from app.providers import ModelUnavailable


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument(
        "--reindex",
        action="store_true",
        help="Rebuild incompatible vectors or remove disabled fields from the active local copy.",
    )
    args = parser.parse_args(argv)
    try:
        project = current_profile(importer=args.reindex).project
        provider = provider_for(project.models)
        if args.reindex:
            run = reindex(
                project.scope, provider, allowed_fields=project.allowed_fields
            )
            print(
                f"Published local index {run}."
                if run
                else "Index already compatible. No changes."
            )
            return

        with store.session(project.scope) as conn:
            snapshot = store.active(conn, project.scope)
        search = provider.identity
        print("Search", search)
        ready = True
        try:
            print("Answer", provider.answer_identity)
        except ModelUnavailable:
            print(
                f"Answer model {project.models.chat} unavailable. Price and pack queries only need search."
            )
            ready = False
        intent = intent_state(search)
        print("Intent", intent)
        if intent != "ready":
            print("Retrain with python -m app.train_intent, then --promote.")
        if not snapshot:
            print("No local catalog. Setup required.")
            ready = False
        elif not compatible(snapshot["embedding_model"], search):
            print(
                "Search blocked. Check the selected model, then run python -m app.models --reindex."
            )
            ready = False
        else:
            print("Compatible with snapshot", snapshot["snapshot_id"])
        if not ready:
            parser.exit(1)
    except BlockedContent:
        parser.exit(
            1, "Rebuild blocked. Review public catalog fields and project settings.\n"
        )
    except ModelUnavailable:
        parser.exit(1, "Check local Ollama and the installed search model.\n")
    except SyncFailure as exc:
        parser.exit(1, f"{exc}\n")
    except store.InvalidSnapshot:
        parser.exit(1, "Catalog integrity check failed. Run python -m app.knowledge.\n")
    except (ValueError, psycopg.Error):
        parser.exit(1, "Check PostgreSQL, migrations and approved project settings.\n")


if __name__ == "__main__":
    main()
