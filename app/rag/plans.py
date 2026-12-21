"""Build optional conversational replies from checked, language-independent facts."""

from dataclasses import dataclass

from app.rag.answers import PACK_PRICE_NOTE

# Wording is authored. Product, amount and unit always come from the current row.
PRODUCT = {
    "en": (
        "The starting price for {name} is {price}.",
        "{name} comes in a {pack} pack.",
    ),
    "hi": ("{name} की शुरुआती कीमत {price} है।", "{name} का पैक {pack} का है।"),
    "hinglish": (
        "{name} ki shuruaati price {price} hai.",
        "{name} ka pack {pack} ka hai.",
    ),
}
BOTH = {
    "en": "{name} has a listed pack size of {pack} and a starting price of {price}.",
    "hi": "{name} का पैक {pack} का है और शुरुआती कीमत {price} है।",
    "hinglish": "{name} ka pack {pack} ka hai aur shuruaati price {price} hai.",
}
LAUNCH = {
    "en": "The {name} brand launched in {year}.",
    "hi": "{name} ब्रांड {year} में लॉन्च हुआ था।",
    "hinglish": "{name} brand {year} mein launch hua tha.",
}


@dataclass(frozen=True)
class ProductPlan:
    slug: str
    language: str
    fields: frozenset[str]

    def sentence(self, index, project):
        if index.scope != project.scope or self.language not in project.languages:
            raise ValueError("Invalid reply scope")
        record = index.products[self.slug]
        if not self.fields <= set(project.allowed_fields) or not all(
            record[f] for f in self.fields
        ):
            raise ValueError("Unsupported fact")
        if self.fields == {"price", "pack"}:
            template = BOTH[self.language]
        elif self.fields in ({"price"}, {"pack"}):
            template = PRODUCT[self.language][int("pack" in self.fields)]
        else:
            raise ValueError("Unsupported reply fields")
        wording = template.format(
            name=record["name"],
            pack=record["pack"],
            price=project.currency + record["price"],
        )
        if self.fields == {"pack", "price"}:
            wording += " " + PACK_PRICE_NOTE[self.language]
        return wording


def catalog_reply(result, index, project):
    """After citation verification, preserve the existing API breakdown in answer."""
    if (
        result["status"] != "answered"
        or len(result["sources"]) != 1
        or result["missing_fields"]
    ):
        return
    citation = result["citations"][0]
    fields = frozenset(citation["fields"]) - {"name"}
    if "description" in fields:
        result["wording"] = "source_excerpt"
    elif (
        fields
        and "label" not in result["sources"][0]
        and PACK_PRICE_NOTE[result["language"]] not in result["answer"]
    ):
        plan = ProductPlan(citation["slug"], result["language"], fields)
        result["reply"] = plan.sentence(index, project)
        result["wording"] = "catalog_fields"
