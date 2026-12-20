"""The only business API client. Invoked explicitly from the command line."""

import html
import re
from decimal import Decimal

import httpx

from app.provider import Ollama
from app.store import document, publish

BASE = "https://api.winkies.synnnc.com/api/v1/product-management/"


def clean(value):
    if not isinstance(value, str):
        return ""
    return " ".join(html.unescape(re.sub(r"<[^>]*>", " ", value)).split())


def normalize(row, details):
    slug = row["slug"]
    if details.get("slug") != slug or details.get("status") != "active":
        raise ValueError("Detail identity or status changed during import")
    price = str(
        details.get("min_price")
        if details.get("min_price") is not None
        else row.get("min_price") or ""
    )
    if price and not re.fullmatch(r"\d{1,9}(?:\.\d{1,2})?", price):
        raise ValueError("Invalid starting price")
    pack = clean(details.get("weight_pack"))
    for item in details.get("model_meta") or []:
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


def collect(transport=None):
    products = []
    seen = set()
    expected = None
    with httpx.Client(
        base_url=BASE,
        timeout=20,
        trust_env=False,
        follow_redirects=False,
        transport=transport,
    ) as client:

        def read(path, **params):
            return client.get(path, params=params).raise_for_status().json()["data"]

        for page in range(1, 101):
            envelope = read("get-products", limit=50, page=page)
            size, last = envelope["total"], envelope["last_page"]
            expected = expected or (size, last)
            if (
                expected != (size, last)
                or not 1 <= page <= last <= 100
                or envelope["current_page"] != page
                or not envelope["data"]
            ):
                raise ValueError("Incomplete pagination")
            for row in envelope["data"]:
                slug = row["slug"]
                if slug in seen or not re.fullmatch("[a-zA-Z0-9_-]{1,200}", slug):
                    raise ValueError("Duplicate or invalid slug")
                seen.add(slug)
                if row["status"] == "active":
                    products.append(
                        normalize(row, read("get-product-details", slug=slug))
                    )
            if page == last:
                break
    if not products or len(seen) != size:
        raise ValueError("Incomplete catalog")
    return products


def main():
    provider = Ollama()
    products = collect()
    print(f"Read {len(products)} active products from staging.", flush=True)
    vectors = provider.embed([document(p) for p in products])
    publish(products, vectors, provider.identity)
    print("Local index published.")


if __name__ == "__main__":
    main()
