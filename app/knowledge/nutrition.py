"""Product label transcriptions. Only the per-100 g column is eligible for chat."""

import re
from decimal import Decimal

from app.knowledge.sections import Section

COLUMNS = (
    ("Energy", "kcal"),
    ("Carbohydrate", "g"),
    ("Total sugar", "g"),
    ("Added sugar", "g"),
    ("Protein", "g"),
    ("Total fat", "g"),
    ("Saturated fat", "g"),
    ("Trans fat", "g"),
    ("Sodium", "mg"),
    ("Cholesterol", "mg"),
)
HEADING = "Per 100 g (approx.)"
SUFFIX = " · Nutrition"
SEAL = "\nLabel SHA256 "


def body(values, digest):
    if not re.fullmatch("[a-f0-9]{64}", digest):
        raise ValueError("Invalid label digest")
    lines = [HEADING]
    amounts = {}
    for (label, unit), value in zip(COLUMNS, values, strict=True):
        if value == "-":
            continue
        if not re.fullmatch(r"[0-9]{1,5}(?:\.[0-9]{1,3})?", value):
            raise ValueError("Invalid nutrient")
        amounts[label] = Decimal(value)
        if amounts[label] > {"g": 100, "kcal": 1000, "mg": 99999}[unit]:
            raise ValueError("Invalid quantity")
        lines.append(f"{label} {value} {unit}")
    if "Energy" not in amounts or any(
        amounts.get(part, 0) > amounts.get(total, 0)
        for part, total in (
            ("Added sugar", "Total sugar"),
            ("Total sugar", "Carbohydrate"),
            ("Saturated fat", "Total fat"),
            ("Trans fat", "Total fat"),
        )
    ):
        raise ValueError("Inconsistent transcription")
    # Group fingerprint digits so they cannot look like a visitor's phone number.
    return "\n".join(lines) + SEAL + "_".join(re.findall(".{8}", digest))


def unpack(section):
    text, _, seal = section.body.partition(SEAL)
    digest = seal.replace("_", "")
    lines = text.splitlines()[1:]
    values = [
        next((s.split()[-2] for s in lines if s.startswith(label + " ")), "-")
        for label, _ in COLUMNS
    ]
    if body(values, digest) != section.body:
        raise ValueError("Invalid saved nutrition label")
    return digest, lines


def read_reviews(path):
    reviews = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        slug, digest, *values = line.split()
        if slug in reviews or not re.fullmatch("[a-zA-Z0-9_-]{1,200}", slug):
            raise ValueError("Invalid label identity")
        reviews[slug] = (digest, body(values, digest))
    if not reviews:
        raise ValueError("Empty review")
    return reviews


def reviewed_sections(products, hashes, reviews, previous):
    """A changed image requires a fresh transcription, even if the slug survived."""
    if any(hashes.get(slug) != pair[0] for slug, pair in reviews.items()):
        raise ValueError("Review does not match staging")
    old = {
        (s.slug, s.title): s
        for s in previous
        if s.slug.startswith("products/") and s.title.endswith(SUFFIX)
    }
    for product in products:
        slug = product["slug"]
        if slug not in hashes:
            continue
        key = "products/" + slug, product["name"] + SUFFIX
        if slug in reviews:
            yield Section(slug=key[0], title=key[1], body=reviews[slug][1])
        elif key in old and unpack(old[key])[0] == hashes[slug]:
            yield old[key]
