"""Only the manual importer selects a source. Adapters return complete catalogs."""

from collections.abc import Callable
from dataclasses import dataclass
from typing import NamedTuple

from app.knowledge.sections import Section
from app.projects import WINKIES, Project


class Counts(NamedTuple):
    pages: int
    fetched: int
    skipped: int

    @property
    def accepted(self) -> int:
        return self.fetched - self.skipped


@dataclass(frozen=True)
class CatalogBatch:
    products: list[dict[str, str]]
    counts: Counts
    sections: tuple[Section, ...] = ()
    page_report: tuple[str, ...] = ()
    label_hashes: tuple[tuple[str, str], ...] = ()

    def __post_init__(self):
        pages, fetched, skipped = self.counts
        if (
            any(type(n) is not int for n in self.counts)
            or not 1 <= pages <= fetched
            or not 0 <= skipped < fetched
            or len(self.products) != self.counts.accepted
        ):
            raise ValueError("Incomplete catalog counts")


Connector = Callable[[], CatalogBatch]


def connector_for(project: Project) -> Connector:
    if project.connector == "synnnc_catalog" and project.scope == WINKIES:
        from app.connectors.synnnc import collect

        return lambda: collect(include_site=True)
    raise ValueError("No approved staging source for this project")
