"""Read-only operator check. Does not load a connector or contact a model."""

import sys

import psycopg

from app import store
from app.access import current_profile
from app.database import session


def main():
    try:
        scope = current_profile().project.scope
        with session(scope) as conn:
            snapshot = store.active(conn, scope)
        if not snapshot:
            sys.exit("Setup required. Import an approved catalog before enabling chat.")
        print(f"Verified snapshot {snapshot['snapshot_id']}")
        print(
            f"Products={snapshot['product_count']} passages={snapshot['passage_count']}"
        )
        print(f"Source date={snapshot['synced_at'].isoformat()}")
        print(f"Published={snapshot['published_at'].isoformat()}")
        print(
            f"Embedding={snapshot['embedding_model']} dimensions={snapshot['dimensions']}"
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
