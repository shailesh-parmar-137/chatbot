"""Public, searchable page sections. Kept separate from product identities."""

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.privacy import require_public

PAGES = {
    "home": "Home",
    "about-us": "About Us",
    "faqs": "FAQs",
    "privacy-policy": "Privacy Policy",
    "term-and-conditions": "Terms and Conditions",
    "shipping-policy": "Shipping Policy",
    "refund-policy": "Refund Policy",
    "csr": "Corporate Social Responsibility",
    "contact": "Contact",
    "blogs": "Blogs",
    "new-blogs": "Blog",
    "campaign": "Campaigns",
}


class Section(BaseModel):
    model_config = ConfigDict(
        extra="forbid", frozen=True, strict=True, hide_input_in_errors=True
    )
    slug: str = Field(pattern=r"^(products/)?[a-zA-Z0-9_-]{1,200}$")
    title: str = Field(min_length=1, max_length=300)
    body: str = Field(min_length=1, max_length=4000)

    @model_validator(mode="after")
    def public(self):
        if self.slug not in PAGES and not self.slug.startswith("products/"):
            raise ValueError("Unapproved page")
        require_public(self.slug, self.title, self.body)
        return self

    def document(self):
        return f"{PAGES.get(self.slug, 'Product')} {self.title}\n{self.body}"


def coverage(sections, allowed_fields):
    """Count verified records. A missing row cannot explain a prior import decision."""
    from collections import Counter

    counts = Counter(s.slug for s in sections)
    for slug in PAGES:
        if "description" not in allowed_fields:
            yield f"{slug} disabled"
        elif counts[slug]:
            yield f"{slug} sections={counts[slug]}"
        else:
            yield f"{slug} no_saved_text"
    if "description" in allowed_fields:
        yield f"Product sections={sum(count for slug, count in counts.items() if slug.startswith('products/'))}"
