"""Winkies staging adapter. Only fixed, read-only paths are available."""

import hashlib
import html
import re
from decimal import Decimal

import httpx

from app.connectors import CatalogBatch, Counts
from app.knowledge.sections import Section
from app.privacy import require_public
from app.rag.query import pack_key

BASE = "https://api.winkies.synnnc.com/api/v1/product-management/"
PAGE_SIZE = 50
MAX_PAGES = 100


def clean(value):
    if value is None:
        return ""
    if not isinstance(value, str):
        raise ValueError("Invalid text field")
    # Hidden quick-commerce metadata is not storefront copy. Never follow its links.
    value = re.sub(r"<!--\s*QC:.*?-->", " ", value, flags=re.S)
    # Inline formatting can occur inside an amount. Block tags separate words.
    value = re.sub(
        r"</?(?:br|div|p|li|tr|td|ul|ol|h[1-6])\b[^>]*>", " ", value, flags=re.I
    )
    return " ".join(html.unescape(re.sub(r"</?[a-zA-Z][^>]*>", "", value)).split())


def _weight(options):
    for opt in options or []:
        label = opt.get("attribute_name") or opt.get("name") or ""
        if label.strip().lower() not in {"weight", "weights"}:
            continue
        values = (
            opt.get("attribute_values")
            or opt.get("values")
            or [opt.get("value", opt.get("attribute_value"))]
        )
        for value in values:
            if value is None:
                continue
            text = clean(str(value))
            # The customer storefront treats numeric Weight values as grams.
            if re.fullmatch(r"[0-9]+(?:[.][0-9]+)?", text):
                text += "GM"
            key = pack_key(text)
            if isinstance(key, tuple) and key[0] > 0:
                yield text


def _attribute_pack(details):
    # A single product row can certify only one unambiguous size.
    sizes = []
    for variant in details.get("variations") or []:
        if variant.get("status") == "active":
            sizes.extend(_weight(variant.get("attribute_options")))
    # The site displays the selected active variant before the broader
    # attribute list, which may also contain sizes without an active variant.
    if not sizes:
        sizes = list(_weight(details.get("attributes")))
    return sizes[0] if len({pack_key(size) for size in sizes}) == 1 else ""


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
            if (
                item.get("meta_key") or ""
            ).strip().lower() == "weight_pack" and not pack:
                pack = clean(item.get("meta_value"))
    name = clean(details.get("name"))
    if not name:
        raise ValueError("Missing name")
    return {
        "slug": slug,
        "name": name,
        "price": f"{Decimal(price):.2f}" if price else "",
        "description": clean(details.get("description")),
        "pack": pack or _attribute_pack(details),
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


def label_hash(client, details):
    """Only download the public nutrition image on the staging storage host."""
    images = details.get("nutrition_image")
    if (
        not isinstance(images, list)
        or len(images) != 1
        or not isinstance(images[0], dict)
    ):
        return None
    url = images[0].get("url")
    if not isinstance(url, str) or not re.fullmatch(
        r"https?://api\.winkies\.synnnc\.com/storage/[0-9a-fA-F-]{36}/"
        r"(?:[A-Za-z0-9_.() -]|%20)+\.(?i:jpg|png|jpeg|webp)",
        url,
    ):
        return None
    digest = hashlib.sha256()
    with client.stream("GET", url.replace("http://", "https://")) as response:
        response.raise_for_status()
        if response.headers.get("content-type") not in {
            "image/jpeg",
            "image/png",
            "image/webp",
        }:
            return None
        total = 0
        for chunk in response.iter_bytes(65536):
            total += len(chunk)
            if total > 2_000_000:
                raise ValueError("Oversized nutrition label")
            digest.update(chunk)
    return digest.hexdigest() if total else None


def collect(transport=None, *, include_site=False) -> CatalogBatch:
    with httpx.Client(
        base_url=BASE,
        timeout=20,
        trust_env=False,
        follow_redirects=False,
        transport=transport,
    ) as client:
        rows, counts = _listing(client)
        products = []
        sections = []
        hashes = []
        report = []
        for row in rows:
            details = _data(
                client.get("get-product-details", params={"slug": row["slug"]})
            )
            products.append(normalize(row, details))
            if include_site:
                if digest := label_hash(client, details):
                    hashes.append((row["slug"], digest))
                highlights = [
                    clean(item["text"])
                    for item in details.get("usp_contents") or []
                    if item.get("text")
                ]
                categories = [
                    clean(item["name"])
                    for item in details.get("categories") or []
                    if item.get("status") == "active"
                ]
                for label, values in (
                    ("Highlights", highlights),
                    ("Category", categories),
                ):
                    if values:
                        sections.append(
                            Section(
                                slug="products/" + row["slug"],
                                title=products[-1]["name"] + " · " + label,
                                body=", ".join(values),
                            )
                        )
        if include_site:
            from app.connectors.pages import collect_pages

            sections.extend(collect_pages(client, report=report))
    return CatalogBatch(products, counts, tuple(sections), tuple(report), tuple(hashes))
