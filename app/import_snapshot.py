"""One-time, offline import of the original validated JSON snapshot."""

import json
import re
import sys
from datetime import datetime
from uuid import UUID

from app.access import current_profile
from app.database import STORAGE, session
from app.privacy import BlockedContent
from app.store import active, begin_run, fail_run, publish


def main():
    project = current_profile(importer=True).project
    scope = project.scope
    with session(scope) as conn:
        if active(conn, scope):
            print("Already initialized. No snapshot replaced.")
            return
    root = STORAGE / scope.project_id
    version = UUID(hex=(root / "current").read_text().strip()).hex
    data = json.loads((root / version / "snapshot.json").read_text())
    timestamp = datetime.fromisoformat(data["synced_at"])
    if (
        data["project"] != scope.project_id
        or timestamp.tzinfo is None
        or not re.fullmatch(r"embeddinggemma:[0-9a-f]{64}", data["embedding"])
    ):
        raise ValueError("Invalid legacy project or timestamp")
    run_id = begin_run(scope, "legacy")
    try:
        # Old vectors cannot be safely reused when project fields are restricted.
        if set(project.allowed_fields) != {"price", "pack", "description"}:
            raise BlockedContent
        publish(
            scope,
            run_id,
            data["products"],
            data["vectors"],
            data["embedding"],
            synced_at=timestamp,
            legacy=True,
        )
    except BlockedContent:
        fail_run(scope, run_id, "legacy", reason="blocked_content")
        raise
    except Exception:
        fail_run(scope, run_id, "legacy")
        raise
    print(f"Published {len(data['products'])} products from {timestamp.isoformat()}.")


if __name__ == "__main__":
    try:
        main()
    except BlockedContent:
        sys.exit("Legacy import blocked. Review public fields.")
    except Exception:
        sys.exit(
            "Legacy import unavailable. Check the approved backup and local database."
        )
