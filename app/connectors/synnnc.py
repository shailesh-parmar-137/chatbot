"""Winkies staging adapter. Only fixed, read-only paths are available."""

import html
import re
from decimal import Decimal

import httpx

from app.connectors import CatalogBatch, Counts
from app.privacy import require_public

BASE = "https://api.winkies.synnnc.com/api/v1/product-management/"
PAGE_SIZE = 50
MAX_PAGES = 100


def clean(value):
    if value is None:
        return ""
    if not isinstance(value, str):
        raise ValueError("Invalid text field")
    # Inline formatting can occur inside an amount. Block tags separate words.
    value = re.sub(
        r"</?(?:br|div|p|li|tr|td|ul|ol|h[1-6])\b[^>]*>", " ", value, flags=re.I
    )
    return " ".join(html.unescape(re.sub(r"</?[a-zA-Z][^>]*>", "", value)).split())


def normalize(row, details):
    slug = row["slug"]
    if details.get("slug") != slug or details.get("status") != "active":
        raise ValueError("Detail identity or status changed during import")
    value = details.get("min_price")
    if value is None:
        value = row.get("min_price")
    price = "" if value is None else str(value)
    if price and not re.fullmatch(r"[0-9]{1,9}(?:\.[0-9]{1,2})?", price):
        raise ValueError("Invalid starting price")
    pack = clean(details.get("weight_pack"))
    metadata = details.get("model_meta")
    if metadata is not None:
        if not isinstance(metadata, list) or not all(
            isinstance(item, dict) for item in metadata
        ):
            raise ValueError("Invalid product metadata")
        for item in metadata:
            if item.get("meta_key") == "weight_pack" and not pack:
                pack = clean(item.get("meta_value"))
    name = clean(details.get("name"))
    if not name:
        raise ValueError("Missing name")
    return {
        "slug": slug,
        "name": name,
        "price": f"{Decimal(price):.2f}" if price else "",
        "description": clean(details.get("description")),
        "pack": pack,
    }


def _data(response: httpx.Response) -> dict:
    payload = response.raise_for_status().json()
    if not isinstance(payload, dict) or not isinstance(payload.get("data"), dict):
        raise ValueError("Invalid response envelope")
    return payload["data"]


def _listing(client: httpx.Client) -> tuple[list[dict], Counts]:
    active = []
    seen = set()
    expected = None
    for page in range(1, MAX_PAGES + 1):
        envelope = _data(
            client.get("get-products", params={"limit": PAGE_SIZE, "page": page})
        )
        rows = envelope.get("data")
        total, last, current = (
            envelope.get(k) for k in ("total", "last_page", "current_page")
        )
        if (
            any(type(n) is not int for n in (total, last, current))
            or not page <= last <= MAX_PAGES
            or not last <= total <= last * PAGE_SIZE
            or current != page
            or (expected is not None and expected != (total, last))
            or not isinstance(rows, list)
            or not 1 <= len(rows) <= PAGE_SIZE
            or len(seen) + len(rows) > total
        ):
            raise ValueError("Incomplete pagination")
        expected = total, last
        for row in rows:
            if not isinstance(row, dict) or row.get("status") not in (
                "active",
                "inactive",
            ):
                raise ValueError("Invalid product status")
            slug = row.get("slug")
            if (
                not isinstance(slug, str)
                or not re.fullmatch("[a-zA-Z0-9_-]{1,200}", slug)
                or slug in seen
            ):
                raise ValueError("Duplicate or invalid slug")
            seen.add(slug)
            if row["status"] == "active":
                require_public(slug)
                active.append({"slug": slug, "min_price": row.get("min_price")})
        if page == last:
            if not active or len(seen) != total:
                raise ValueError("Incomplete catalog")
            return active, Counts(page, total, total - len(active))
    raise ValueError("Too many pages")


def collect(transport=None) -> CatalogBatch:
    with httpx.Client(
        base_url=BASE,
        timeout=20,
        trust_env=False,
        follow_redirects=False,
        transport=transport,
    ) as client:
        rows, counts = _listing(client)
        products = []
        for row in rows:
            details = _data(
                client.get("get-product-details", params={"slug": row["slug"]})
            )
            products.append(normalize(row, details))
    return CatalogBatch(products, counts)
