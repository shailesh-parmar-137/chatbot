"""Read-only operator check. Does not load a connector or contact a model."""

import re
import sys

import psycopg

from app import store
from app.access import current_profile
from app.database import session
from app.knowledge.sections import coverage
from app.privacy import BlockedContent


def main():
    try:
        project = current_profile().project
        scope = project.scope
        with session(scope) as conn:
            snapshot = store.active(conn, scope)
            if snapshot:
                # Check older copies against current field rules.
                index = store.Index(conn, snapshot)
                sections = (
                    index.sections() if "description" in project.allowed_fields else []
                )
        if not snapshot:
            sys.exit("Setup required. Import an approved catalog before enabling chat.")
        if not re.fullmatch(
            r"(?:embeddinggemma:|ollama/embedding/embeddinggemma:latest@)[0-9a-f]{64}",
            snapshot["embedding_model"],
        ):
            sys.exit("Unrecognized embedding version. Check local model settings.")
        print(f"Verified snapshot {snapshot['snapshot_id']}")
        print(
            f"Products={snapshot['product_count']} passages={snapshot['passage_count']}"
        )
        print(
            f"Pack sizes={sum(bool(product['pack']) for product in index.products.values())} sections={len(sections)} FAQ entries={sum(section.slug == 'faqs' for section in sections)}"
        )
        for line in coverage(sections, project.allowed_fields):
            print(line)
        print(f"Source date={snapshot['synced_at'].isoformat()}")
        print(f"Published={snapshot['published_at'].isoformat()}")
        print(
            f"Embedding={snapshot['embedding_model']} dimensions={snapshot['dimensions']}"
        )
    except BlockedContent:
        sys.exit(
            "Public content blocked. Review the approved source before reimporting."
        )
    except store.InvalidSnapshot:
        sys.exit(
            "Integrity check failed. Search is blocked. Check local sync history with "
            "python -m app.sync --history. Restore a verified local backup or publish "
            "a fresh approved catalog, then rerun python -m app.knowledge."
        )
    except (psycopg.Error, ValueError):
        sys.exit("Check the local database, migrations and project access.")


if __name__ == "__main__":
    main()
