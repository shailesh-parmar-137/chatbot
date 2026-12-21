"""Read-only orchestration. Business connectors are not part of the chat path."""

from app import store
from app.database import session
from app.projects import Project
from app.provider import Provider, provider_for
from app.rag.answers import render
from app.rag.retrieval import CatalogIndex, retrieve


def answer(
    question: str,
    index: CatalogIndex,
    provider: Provider,
    language="auto",
    *,
    project: Project,
):
    matches = retrieve(question, index, provider, project, language)
    return render(question, matches, provider, index.synced_at, project.currency)


def ask(project: Project, question: str, language: str):
    with session(project.scope) as conn:
        snapshot = store.active(conn, project.scope)
        if not snapshot:
            raise ValueError("No catalog")
        provider = provider_for(project.models)
        if provider.identity != snapshot["embedding_model"]:
            raise ValueError("Reindex required")
        index = store.Index(conn, snapshot)
        result = answer(question, index, provider, language, project=project)
        if store.active(conn, project.scope) != snapshot:
            raise ValueError("Snapshot changed during request")
        return result | {"snapshot_id": str(snapshot["snapshot_id"])}
