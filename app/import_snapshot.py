"""One-time, offline import of the original validated JSON snapshot."""

import json
from datetime import datetime
from uuid import UUID

from app.access import current_profile
from app.database import STORAGE, session
from app.store import active, begin_run, fail_run, publish


def main():
    scope = current_profile(importer=True).project.scope
    with session(scope) as conn:
        if active(conn, scope):
            print("Already initialized. No snapshot replaced.")
            return
    root = STORAGE / scope.project_id
    version = UUID(hex=(root / "current").read_text().strip()).hex
    data = json.loads((root / version / "snapshot.json").read_text())
    timestamp = datetime.fromisoformat(data["synced_at"])
    if data["project"] != scope.project_id or timestamp.tzinfo is None:
        raise ValueError("Invalid legacy project or timestamp")
    run_id = begin_run(scope, "legacy")
    try:
        publish(
            scope,
            run_id,
            data["products"],
            data["vectors"],
            data["embedding"],
            synced_at=timestamp,
            legacy=True,
        )
    except Exception:
        fail_run(scope, run_id, "legacy")
        raise
    print(f"Published {len(data['products'])} products from {timestamp.isoformat()}.")


if __name__ == "__main__":
    main()
