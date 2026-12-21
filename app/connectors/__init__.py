"""Connector selection is only available to the manual importer."""

from collections.abc import Callable

from app.projects import WINKIES, Project

Connector = Callable[[], list[dict[str, str]]]


def connector_for(project: Project) -> Connector:
    if project.connector == "synnnc_catalog" and project.scope == WINKIES:
        from app.connectors.synnnc import collect

        return collect
    raise ValueError("No approved staging source for this project")
