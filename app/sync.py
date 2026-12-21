"""Manual sync entry point. Never called by the HTTP service."""

from app.connectors import connector_for
from app.knowledge.ingestion import refresh
from app.projects import PILOT
from app.provider import provider_for


def main():
    count = refresh(PILOT.scope, connector_for(PILOT), provider_for(PILOT.models))
    print(f"Published {count} active products to the local pgvector snapshot.")


if __name__ == "__main__":
    main()
