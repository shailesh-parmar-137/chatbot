"""Project-scoped publication and exact cosine search over pgvector."""

import json
import math
import re
from datetime import UTC, datetime
from typing import TYPE_CHECKING
from uuid import uuid4

from app.database import session
from app.projects import Scope

if TYPE_CHECKING:
    from app.connectors import Counts


def document(product):
    return " ".join(product[key] for key in ("name", "pack", "description")).strip()


def vector_text(values, dimensions):
    if (
        not dimensions
        or len(values) != dimensions
        or any(type(v) not in (float, int) for v in values)
        or not 0 < math.hypot(*values) < math.inf
    ):
        raise ValueError("Invalid embedding")
    return json.dumps(values, allow_nan=False)


def validate_products(products):
    if not products or len({p["slug"] for p in products}) != len(products):
        raise ValueError("Empty or duplicate catalog")

    for product in products:
        if (
            set(product) != {"name", "slug", "price", "description", "pack"}
            or not all(isinstance(v, str) for v in product.values())
            or not product["name"].strip()
            or not re.fullmatch(r"[a-zA-Z0-9_-]{1,200}", product["slug"])
            or not re.fullmatch(r"(?:[0-9]{1,9}(?:\.[0-9]{1,2})?)?", product["price"])
        ):
            raise ValueError("Invalid product")


def validate(products, vectors, identity):
    validate_products(products)
    if not identity or len(products) != len(vectors):
        raise ValueError("Missing or incompatible snapshot")
    return [vector_text(v, len(vectors[0])) for v in vectors]


def begin_run(scope: Scope, source):
    run_id = uuid4()
    with session(scope, importer=True) as conn:
        conn.execute(
            """INSERT INTO chatbot.sync_runs (tenant_id,project_id,run_id,source)
                        VALUES (%s,%s,%s,%s)""",
            (scope.tenant_id, scope.project_id, run_id, source),
        )
    return run_id


def recent_runs(scope: Scope):
    with session(scope, importer=True) as conn:
        return conn.execute(
            """SELECT r.started_at, r.source, r.status, r.failure_code, r.failure_reason,
                      r.page_count, r.fetched_count, r.skipped_count, r.accepted_count,
                      s.product_count
                 FROM chatbot.sync_runs r
                 LEFT JOIN chatbot.snapshots s
                   ON (s.tenant_id,s.project_id,s.snapshot_id) =
                      (r.tenant_id,r.project_id,r.run_id)
                WHERE r.tenant_id=%s AND r.project_id=%s
                ORDER BY r.started_at DESC LIMIT 10""",
            (scope.tenant_id, scope.project_id),
        ).fetchall()


def fail_run(
    scope: Scope, run_id, stage, *, reason=None, counts: "Counts | None" = None
):
    with session(scope, importer=True) as conn:
        conn.execute(
            """UPDATE chatbot.sync_runs SET status='failed',finished_at=clock_timestamp(),
                        failure_code=%s, failure_reason=%s,
                        page_count=%s, fetched_count=%s, skipped_count=%s
                        WHERE run_id=%s AND status='running'""",
            (stage, reason, *(counts or (None, None, None)), run_id),
        )


def publish(
    scope: Scope,
    run_id,
    products,
    vectors,
    identity,
    *,
    synced_at=None,
    counts: "Counts | None" = None,
):
    if counts is not None and counts.accepted != len(products):
        raise ValueError("Catalog count mismatch")
    encoded = validate(products, vectors, identity)
    key = (scope.tenant_id, scope.project_id, run_id)
    with session(scope, importer=True) as conn:
        # Serialize concurrent publishers. An older run must never supersede a newer one.
        project = conn.execute(
            """SELECT active_snapshot FROM chatbot.projects
                       WHERE tenant_id=%s AND project_id=%s FOR UPDATE""",
            key[:2],
        ).fetchone()
        if not project:
            raise ValueError("Project unavailable")
        run = conn.execute(
            """SELECT started_at,source FROM chatbot.sync_runs
                       WHERE run_id=%s AND status='running'""",
            (run_id,),
        ).fetchone()
        if not run:
            raise ValueError("Inactive run")
        if project["active_snapshot"]:
            previous = conn.execute(
                "SELECT started_at FROM chatbot.sync_runs WHERE run_id=%s",
                (project["active_snapshot"],),
            ).fetchone()
            if run["source"] == "legacy" or run["started_at"] <= previous["started_at"]:
                raise ValueError("Refusing to overwrite a newer snapshot")
        conn.execute(
            """INSERT INTO chatbot.snapshots
                    (tenant_id,project_id,snapshot_id,synced_at,embedding_model,dimensions,product_count)
                    VALUES (%s,%s,%s,%s,%s,%s,%s)""",
            (
                *key,
                synced_at or datetime.now(UTC),
                identity,
                len(vectors[0]),
                len(products),
            ),
        )
        with conn.cursor() as cursor:
            cursor.executemany(
                """INSERT INTO chatbot.products
                    (tenant_id,project_id,snapshot_id,slug,name,price,pack,description,embedding)
                    VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s::vector)""",
                [
                    (
                        *key,
                        p["slug"],
                        p["name"],
                        p["price"] or None,
                        p["pack"],
                        p["description"],
                        v,
                    )
                    for p, v in zip(products, encoded, strict=True)
                ],
            )
            if cursor.rowcount != len(products):
                raise ValueError("Incomplete insert")
        conn.execute(
            """UPDATE chatbot.sync_runs SET status='published',finished_at=clock_timestamp(),
                       page_count=%s, fetched_count=%s, skipped_count=%s
                       WHERE run_id=%s""",
            (*(counts or (None, None, None)), run_id),
        )
        conn.execute(
            """UPDATE chatbot.projects SET active_snapshot=%s
                       WHERE tenant_id=%s AND project_id=%s""",
            (run_id, scope.tenant_id, scope.project_id),
        )


def active(conn, scope: Scope):
    return conn.execute(
        """SELECT snapshot_id,synced_at,embedding_model,dimensions,product_count
                       FROM chatbot.snapshots WHERE tenant_id=%s AND project_id=%s""",
        (scope.tenant_id, scope.project_id),
    ).fetchone()


class Index:
    def __init__(self, conn, snapshot):
        self.conn = conn
        self.snapshot = snapshot
        self.synced_at = snapshot["synced_at"].isoformat()
        records = conn.execute(
            """SELECT slug,name,coalesce(price::text,'') AS price,pack,description
            FROM chatbot.products WHERE snapshot_id=%s""",
            (snapshot["snapshot_id"],),
        )
        self.products = {p["slug"]: p for p in records}
        if len(self.products) != snapshot["product_count"]:
            raise ValueError("Incomplete snapshot")

    def rank(self, vector):
        encoded = vector_text(vector, self.snapshot["dimensions"])
        rows = self.conn.execute(
            """SELECT slug, 1 - (embedding <=> %s::vector) AS score
            FROM chatbot.products WHERE snapshot_id=%s ORDER BY score DESC, slug""",
            (encoded, self.snapshot["snapshot_id"]),
        )
        return [(self.products[row["slug"]], row["score"]) for row in rows]
