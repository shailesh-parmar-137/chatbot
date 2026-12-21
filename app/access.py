"""Resolve the approved deployment through the current role's RLS policy."""

from dataclasses import dataclass

from app.database import session
from app.projects import WINKIES, Project, runtime_model, validate_profile


class Unavailable(ValueError):
    pass


@dataclass(frozen=True)
class Profile:
    project: Project
    revision: int


def current_profile(*, importer=False) -> Profile:
    with session(WINKIES, importer=importer) as conn:
        row = conn.execute(
            """SELECT profile, revision FROM chatbot.projects
               WHERE tenant_id=%s AND project_id=%s AND enabled""",
            (WINKIES.tenant_id, WINKIES.project_id),
        ).fetchone()
    if not row or not row["profile"]:
        raise Unavailable("Project unavailable")
    project = validate_profile(row["profile"], WINKIES)
    return Profile(runtime_model(project), row["revision"])
