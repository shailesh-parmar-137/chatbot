"""Private operator CLI. No administration routes or runtime grants."""

import argparse
import os
import pwd

import psycopg
from psycopg.types.json import Jsonb

from app.database import connection_options
from app.projects import WINKIES, load_project, validate_profile


def manage(conn, action):
    key = WINKIES.tenant_id, WINKIES.project_id
    row = conn.execute(
        """SELECT enabled, profile, revision FROM chatbot.projects
           WHERE tenant_id=%s AND project_id=%s FOR UPDATE""",
        key,
    ).fetchone()
    if row is None:
        raise ValueError("Missing pilot project")
    if action == "status" or (action == "bootstrap" and row["profile"] is not None):
        return row
    if action in ("bootstrap", "apply"):
        draft = load_project()
        return conn.execute(
            """UPDATE chatbot.projects SET name=%s, profile=%s, revision=revision+1
               WHERE tenant_id=%s AND project_id=%s RETURNING enabled,revision""",
            (draft.name, Jsonb(draft.model_dump()), *key),
        ).fetchone()
    if action == "enable":
        validate_profile(row["profile"], WINKIES)
    elif action != "disable":
        raise ValueError("Unknown action")
    return conn.execute(
        """UPDATE chatbot.projects SET enabled=%s, revision=revision+1
           WHERE tenant_id=%s AND project_id=%s RETURNING enabled,revision""",
        (action == "enable", *key),
    ).fetchone()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "action", choices=["bootstrap", "apply", "status", "enable", "disable"]
    )
    action = parser.parse_args().action
    try:
        owner = pwd.getpwuid(os.getuid()).pw_name
        with psycopg.connect(user=owner, **connection_options()) as conn:
            row = manage(conn, action)
    except (ValueError, OSError, psycopg.Error):
        parser.exit(
            1, "Project unavailable. Check the local profile and database access.\n"
        )
    print(f"Winkies enabled={row['enabled']} revision={row['revision']}")


if __name__ == "__main__":
    main()
