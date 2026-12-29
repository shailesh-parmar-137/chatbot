"""Manual local operator tool. The HTTP service never invokes this module."""

import argparse
from dataclasses import replace
from pathlib import Path

from app import media, store
from app.access import current_profile
from app.connectors import Counts, connector_for
from app.knowledge.ingestion import SyncFailure, refresh
from app.knowledge.nutrition import read_reviews, reviewed_sections
from app.provider import provider_for


def summary(counts: Counts):
    return (
        f"pages={counts.pages} fetched={counts.fetched} "
        f"skipped={counts.skipped} accepted={counts.accepted}"
    )


def history(scope):
    runs = store.recent_runs(scope)
    if not runs:
        print("No sync runs.")
    for row in runs:
        info = "source counts unavailable"
        if row["page_count"] is not None:
            info = summary(
                Counts(row["page_count"], row["fetched_count"], row["skipped_count"])
            )
        if row["product_count"] is not None:
            info += f" products={row['product_count']}"
        if row["failure_code"]:
            info += (
                f" failure={row['failure_code']}/{row['failure_reason'] or 'unknown'}"
            )
        print(row["started_at"].isoformat(), row["source"], row["status"], info)


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Manually import the approved staging catalog."
    )
    parser.add_argument(
        "--history", action="store_true", help="Only list the last ten local runs."
    )
    parser.add_argument(
        "--media",
        action="store_true",
        help="Only refresh product pictures and platform links. No embeddings are used.",
    )
    parser.add_argument(
        "--nutrition-review",
        type=Path,
        help="Per-100 g transcriptions bound to staging image hashes.",
    )
    args = parser.parse_args(argv)
    try:
        project = current_profile(importer=True).project
        if args.history:
            history(project.scope)
            return
        if args.media:
            items = media.refresh(project.scope)
            linked = sum(1 for m in items.values() if m["links"])
            pictured = sum(1 for m in items.values() if m["image"])
            print(
                f"Media {len(items)} products, {pictured} pictures, {linked} with links"
            )
            return
        collect = connector_for(project)
        report = []

        def collect_with_report():
            batch = collect()
            if "description" in project.allowed_fields:
                report.extend(batch.page_report)
                if batch.label_hashes or args.nutrition_review:
                    reviews = (
                        read_reviews(args.nutrition_review)
                        if args.nutrition_review
                        else {}
                    )
                    with store.session(project.scope) as conn:
                        active = store.active(conn, project.scope)
                        previous = (
                            store.Index(conn, active).sections() if active else ()
                        )
                    labels = tuple(
                        reviewed_sections(
                            batch.products, dict(batch.label_hashes), reviews, previous
                        )
                    )
                    report.append(
                        f"Nutrition labels={len(labels)} of {len(batch.products)}"
                    )
                    batch = replace(batch, sections=batch.sections + labels)
            return batch

        counts = refresh(
            project.scope,
            collect_with_report,
            provider_for(project.models),
            allowed_fields=project.allowed_fields,
        )
        print("Published", summary(counts))
        try:
            items = media.refresh(project.scope)
            print(
                f"Media {len(items)} products, {sum(1 for m in items.values() if m['links'])} with links"
            )
        except Exception:
            print("Media not refreshed. Run: python -m app.sync --media")
        for line in report:
            print(line)
    except SyncFailure as exc:
        parser.exit(1, f"{exc}\n")
    except (Exception, KeyboardInterrupt):
        parser.exit(
            1, "Operation unavailable. Check local database and project permissions.\n"
        )


if __name__ == "__main__":
    main()
