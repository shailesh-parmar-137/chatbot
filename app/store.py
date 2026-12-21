"""Project-scoped publication and exact cosine search over pgvector."""

import json
import math
import re
from datetime import UTC, datetime
from typing import TYPE_CHECKING
from uuid import uuid4

from app.database import session
from app.knowledge.passages import Passage, excerpt, split
from app.knowledge.sections import Section
from app.privacy import BlockedContent, require_public
from app.projects import Scope

if TYPE_CHECKING:
    from app.connectors import Counts


class InvalidSnapshot(ValueError):
    """Active records or their passage index failed verification."""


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
        require_public(
            product["name"], product["slug"], product["pack"], product["description"]
        )


def validate(products, vectors, identity, *, legacy=False):
    validate_products(products)
    parts = [part for product in products for part in split(product, legacy=legacy)]
    if (
        not isinstance(identity, str)
        or not identity.strip()
        or len(parts) != len(vectors)
    ):
        raise ValueError("Missing or incompatible snapshot")
    return [
        (part, vector_text(vector, len(vectors[0])))
        for part, vector in zip(parts, vectors, strict=True)
    ]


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
    base_snapshot=None,
    sections=(),
    legacy=False,
    counts: "Counts | None" = None,
):
    if counts is not None and counts.accepted != len(products):
        raise ValueError("Catalog count mismatch")
    encoded = validate(products, vectors, identity, legacy=legacy)
    first_vectors = {part.slug: v for part, v in encoded if part.ordinal == 0}
    key = (scope.tenant_id, scope.project_id, run_id)
    with session(scope, importer=True) as conn:
        # Serialize concurrent publishers. An older run must never supersede a newer one.
        project = conn.execute(
            """SELECT active_snapshot,profile->'allowed_fields' AS allowed_fields
                 FROM chatbot.projects WHERE tenant_id=%s AND project_id=%s FOR UPDATE""",
            key[:2],
        ).fetchone()
        if not project:
            raise ValueError("Project unavailable")
        # The operator may have restricted fields while embeddings were running.
        if project["allowed_fields"] is not None:
            hidden = {"price", "pack", "description"}.difference(
                project["allowed_fields"]
            )
            if any(product[key] for product in products for key in hidden):
                raise BlockedContent
        run = conn.execute(
            """SELECT started_at,source FROM chatbot.sync_runs
                       WHERE run_id=%s AND status='running'""",
            (run_id,),
        ).fetchone()
        if not run or legacy != (run["source"] == "legacy"):
            raise ValueError("Inactive or mismatched run")
        if (run["source"] == "reindex") != (base_snapshot is not None):
            raise ValueError("Invalid reindex source")
        if base_snapshot is not None:
            if project["active_snapshot"] != base_snapshot["snapshot_id"]:
                raise ValueError("Catalog changed during reindex")
            synced_at = base_snapshot["synced_at"]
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
                        first_vectors[p["slug"]],
                    )
                    for p in products
                ],
            )
            if cursor.rowcount != len(products):
                raise ValueError("Incomplete insert")
            cursor.executemany(
                """INSERT INTO chatbot.passages
                   (tenant_id,project_id,snapshot_id,slug,ordinal,start_offset,end_offset,embedding)
                   VALUES (%s,%s,%s,%s,%s,%s,%s,%s::vector)""",
                [
                    (*key, part.slug, part.ordinal, part.start, part.end, v)
                    for part, v in encoded
                ],
            )
            if cursor.rowcount != len(encoded):
                raise ValueError("Incomplete passage index")
        if sections:
            if (
                project["allowed_fields"] is not None
                and "description" not in project["allowed_fields"]
            ):
                raise BlockedContent
            with conn.cursor() as cursor:
                cursor.executemany(
                    """INSERT INTO chatbot.sections
                       (tenant_id,project_id,snapshot_id,ordinal,slug,title,body,embedding)
                       VALUES (%s,%s,%s,%s,%s,%s,%s,%s::vector)""",
                    [
                        (
                            *key,
                            n,
                            page.slug,
                            page.title,
                            page.body,
                            vector_text(vector, len(vectors[0])),
                        )
                        for n, (page, vector) in enumerate(sections)
                    ],
                )
                if cursor.rowcount != len(sections):
                    raise ValueError("Incomplete page index")
        rows = conn.execute(
            """SELECT slug, ordinal, start_offset, end_offset FROM chatbot.passages
               WHERE (tenant_id,project_id,snapshot_id)=(%s,%s,%s)""",
            key,
        )
        saved = {
            Passage(row["slug"], row["ordinal"], row["start_offset"], row["end_offset"])
            for row in rows
        }
        if saved != {part for part, _ in encoded}:
            raise ValueError("Passage source mismatch")
        conn.execute(
            """INSERT INTO chatbot.snapshot_checks
               (tenant_id,project_id,snapshot_id,passage_count,checksum)
               VALUES (%s,%s,%s,%s,chatbot.snapshot_checksum(%s,%s,%s))""",
            (*key, len(encoded), *key),
        )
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
    row = conn.execute(
        """SELECT s.tenant_id,s.project_id,s.snapshot_id,s.synced_at,s.embedding_model,s.dimensions,s.product_count,
                  c.passage_count,c.published_at,
                  ARRAY(SELECT DISTINCT slug FROM chatbot.sections sec
                        WHERE (sec.tenant_id,sec.project_id,sec.snapshot_id) =
                              (s.tenant_id,s.project_id,s.snapshot_id) ORDER BY slug) AS page_slugs,
                  c.checksum=chatbot.snapshot_checksum(s.tenant_id,s.project_id,s.snapshot_id)
                  AND c.passage_count=(SELECT count(*) FROM chatbot.passages a
                      WHERE (a.tenant_id,a.project_id,a.snapshot_id) =
                            (s.tenant_id,s.project_id,s.snapshot_id)) AS verified
           FROM chatbot.projects p
           JOIN chatbot.snapshots s ON (p.tenant_id,p.project_id,p.active_snapshot)
                                     = (s.tenant_id,s.project_id,s.snapshot_id)
           LEFT JOIN chatbot.snapshot_checks c ON (c.tenant_id,c.project_id,c.snapshot_id)
                                              = (s.tenant_id,s.project_id,s.snapshot_id)
           WHERE p.tenant_id=%s AND p.project_id=%s""",
        (scope.tenant_id, scope.project_id),
    ).fetchone()
    if row and not row.pop("verified"):
        raise InvalidSnapshot("Active catalog failed integrity checks")
    return row


class Index:
    def __init__(self, conn, snapshot):
        self.conn = conn
        self.snapshot = snapshot
        self.scope = Scope(
            tenant_id=snapshot["tenant_id"], project_id=snapshot["project_id"]
        )
        self.snapshot_id = snapshot["snapshot_id"]
        self.synced_at = snapshot["synced_at"].isoformat()
        records = conn.execute(
            """SELECT slug,name,coalesce(price::text,'') AS price,pack,description
            FROM chatbot.products WHERE snapshot_id=%s""",
            (snapshot["snapshot_id"],),
        )
        self.products = {p["slug"]: p for p in records}
        if len(self.products) != snapshot["product_count"]:
            raise InvalidSnapshot("Incomplete snapshot")
        # Earlier snapshots may predate public-content checks.
        validate_products(list(self.products.values()))

    def rank(self, vector):
        encoded = vector_text(vector, self.snapshot["dimensions"])
        rows = self.conn.execute(
            """SELECT DISTINCT ON (slug) slug,start_offset,end_offset,
                      1 - (embedding <=> %s::vector) AS score
               FROM chatbot.passages WHERE snapshot_id=%s
               ORDER BY slug, score DESC, ordinal""",
            (encoded, self.snapshot["snapshot_id"]),
        )
        matches = []
        for row in rows:
            product = self.products[row["slug"]]
            text = excerpt(
                product["description"], row["start_offset"], row["end_offset"]
            )
            matches.append((dict(product, description=text), row["score"]))
        if len(matches) != len(self.products):
            raise InvalidSnapshot("Incomplete passage index")
        return sorted(matches, key=lambda match: -match[1])

    def sections(self):
        rows = self.conn.execute(
            """SELECT slug,title,body FROM chatbot.sections
               WHERE snapshot_id=%s ORDER BY ordinal""",
            (self.snapshot_id,),
        )
        return [Section(**row) for row in rows]

    def rank_sections(self, vector, slugs):
        rows = self.conn.execute(
            """SELECT slug,title,body,ordinal,1 - (embedding <=> %s::vector) AS score
               FROM chatbot.sections WHERE snapshot_id=%s AND slug=ANY(%s)
               ORDER BY score DESC,ordinal""",
            (
                vector_text(vector, self.snapshot["dimensions"]),
                self.snapshot_id,
                list(slugs),
            ),
        )
        return [
            (
                Section(slug=r["slug"], title=r["title"], body=r["body"]),
                r["score"],
                r["ordinal"],
            )
            for r in rows
        ]
