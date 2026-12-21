"""Manual sync entry point. Never called by the HTTP service."""

from app.access import current_profile
from app.connectors import connector_for
from app.knowledge.ingestion import refresh
from app.provider import provider_for


def main():
    project = current_profile(importer=True).project
    count = refresh(project.scope, connector_for(project), provider_for(project.models))
    print(f"Published {count} active products to the local pgvector snapshot.")


if __name__ == "__main__":
    main()
