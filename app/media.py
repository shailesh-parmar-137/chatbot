"""Product image and quick-commerce links for chat cards.

Links come only from the product's own public metadata (the same keys the customer site
reads) and are checked against a fixed list of platforms. They are shown, never fetched.
Media sits in its own small table, so refreshing it needs no new embeddings.
"""

import re
from urllib.parse import urlsplit

import httpx

from app.connectors import synnnc
from app.database import session
from app.projects import WINKIES

IMAGE_HOST = "api.winkies.synnnc.com"
IMAGE_PATH = re.compile(r"/storage/(?:[0-9a-zA-Z/._()-]|%[0-9a-fA-F]{2}){1,300}")
# platform: (label, exact hosts, required path prefix)
PLATFORMS = {
    "blinkit": ("Blinkit", {"blinkit.com", "www.blinkit.com"}, "/prn/"),
    "zepto": ("Zepto", {"zepto.com", "www.zepto.com"}, "/pn/"),
    "instamart": ("Swiggy Instamart", {"swiggy.com", "www.swiggy.com"}, "/instamart/"),
}
ORDER = tuple(PLATFORMS)


def platform_of(meta_key):
    key = (meta_key or "").strip().lower()
    if not key.startswith("qc_"):
        return None
    if "blinkit" in key:
        return "blinkit"
    if "zepto" in key:
        return "zepto"
    if "swiggy" in key or "instamart" in key:
        return "instamart"
    return None


def clean_link(platform, value):
    """An https product link on the platform's own host, or None."""
    if platform not in PLATFORMS or not isinstance(value, str):
        return None
    value = value.strip()
    if not 12 <= len(value) <= 500 or any(c.isspace() or ord(c) < 32 for c in value):
        return None
    try:
        parts = urlsplit(value)
        port = parts.port
    except ValueError:
        return None
    _, hosts, prefix = PLATFORMS[platform]
    if (
        parts.scheme != "https"
        or (parts.hostname or "").lower() not in hosts
        or port not in (None, 443)
        or parts.username
        or parts.password
        or not parts.path.startswith(prefix)
    ):
        return None
    return value


def clean_image(images):
    """The thumbnail (else the full picture) on the staging storage host, over https."""
    for image in images if isinstance(images, list) else ():
        if not isinstance(image, dict):
            continue
        for key in ("thumbnail", "url"):
            value = image.get(key)
            if not isinstance(value, str):
                continue
            parts = urlsplit(value.strip().replace("http://", "https://", 1))
            if (
                parts.scheme == "https"
                and parts.hostname == IMAGE_HOST
                and not parts.port
                and not parts.query
                and not parts.fragment
                and IMAGE_PATH.fullmatch(parts.path)
            ):
                return parts.geturl()
    return ""


def from_details(details):
    """{'image': str, 'links': [{'platform', 'label', 'url'}]} from one product's details."""
    found = {}
    for item in details.get("model_meta") or []:
        if not isinstance(item, dict):
            continue
        platform = platform_of(item.get("meta_key"))
        url = clean_link(platform, item.get("meta_value"))
        if url and platform not in found:
            found[platform] = url
    return {
        "image": clean_image(details.get("images")),
        "links": [
            {"platform": p, "label": PLATFORMS[p][0], "url": found[p]}
            for p in ORDER
            if p in found
        ],
    }


def collect(transport=None):
    """Read-only GETs against the approved staging API. Returns {slug: media}."""
    with httpx.Client(
        base_url=synnnc.BASE,
        timeout=20,
        trust_env=False,
        follow_redirects=False,
        transport=transport,
    ) as client:
        rows, _ = synnnc._listing(client)
        return {
            row["slug"]: from_details(
                synnnc._data(
                    client.get("get-product-details", params={"slug": row["slug"]})
                )
            )
            for row in rows
        }


def refresh(scope=WINKIES, transport=None):
    """Replace the saved media of the project. No embedding is involved."""
    import json

    items = collect(transport)
    with session(scope, importer=True) as conn:
        conn.execute(
            "DELETE FROM chatbot.product_media WHERE tenant_id=%s AND project_id=%s",
            (scope.tenant_id, scope.project_id),
        )
        for slug, media in items.items():
            conn.execute(
                """INSERT INTO chatbot.product_media
                   (tenant_id, project_id, slug, image, links)
                   VALUES (%s, %s, %s, %s, %s::jsonb)""",
                (
                    scope.tenant_id,
                    scope.project_id,
                    slug,
                    media["image"],
                    json.dumps(media["links"]),
                ),
            )
    return items


def load(conn, slugs):
    """{slug: media}. Unknown slugs, or a database without the table, give nothing."""
    slugs = list(slugs)
    if not slugs:
        return {}
    try:
        # A savepoint keeps the request's row-level scope if the table is missing.
        with conn.transaction():
            rows = conn.execute(
                "SELECT slug, image, links FROM chatbot.product_media WHERE slug = ANY(%s)",
                (slugs,),
            ).fetchall()
    except Exception:
        return {}
    out = {}
    for row in rows:
        # Saved values are checked again, so a bad row can never reach the widget.
        links = [
            link
            for link in row["links"] or []
            if isinstance(link, dict)
            and clean_link(link.get("platform"), link.get("url"))
        ]
        out[row["slug"]] = {
            "image": clean_image([{"url": row["image"]}]) if row["image"] else "",
            "links": [
                {
                    "platform": link["platform"],
                    "label": PLATFORMS[link["platform"]][0],
                    "url": link["url"],
                }
                for link in links
            ],
        }
    return out


def cards(result, index, project, conn):
    """Up to LIST_LIMIT cards for the products an answer is already built from."""
    # Per-card facts (for example a nutrient value) are internal. Only cards carry them out.
    notes = result.pop("card_notes", None) or {}
    if (
        result.get("status") != "answered"
        or result.get("wording") in NO_CARDS
        or not result.get("sources")
    ):
        return []
    slugs = []
    for source in result["sources"]:
        slug = source.get("slug") if isinstance(source, dict) else None
        if slug not in index.products or source.get("page"):
            return []
        slugs.append(slug)
    media = load(conn, slugs)
    show_price = "price" in project.allowed_fields
    show_pack = "pack" in project.allowed_fields
    out = []
    for slug in dict.fromkeys(slugs):
        product = index.products[slug]
        card = {"slug": slug, "name": product["name"]}
        if show_price and product["price"]:
            card["price"] = project.currency + product["price"]
        if show_pack and product["pack"]:
            card["pack"] = product["pack"]
        if isinstance(notes.get(slug), str) and len(notes[slug]) <= 60:
            card["note"] = notes[slug]
        entry = media.get(slug, {})
        if entry.get("image"):
            card["image"] = entry["image"]
        card["links"] = entry.get("links", [])
        out.append(card)
    return out[:CARD_LIMIT]


CARD_LIMIT = 4
# Answers whose subject is a label, a gap or a page, not a product to look at.
NO_CARDS = {
    "nutrition_label",
    "missing_nutrition",
    "missing_ingredients",
    "missing_shelf_life",
    "source_excerpt",
    "policy_list",
    "currency",
    "website_link",
    "products_link",
    "product_count",
    "category_list",
}
