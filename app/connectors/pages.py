"""Read only known storefront CMS fields. Never follow links or import form data."""

import re
from collections import Counter
from html.parser import HTMLParser

from app.connectors.synnnc import _data, clean
from app.knowledge.sections import PAGES, Section
from app.privacy import unsafe_text

CMS = "https://api.winkies.synnnc.com/api/v1/cms-management/cms-pages-slug"


# Only these retail names are read from the site's "also available on" row.
PLATFORMS = {"blinkit": "Blinkit", "zepto": "Zepto", "instamart": "Instamart"}
IGNORE_TAGS = {"script", "style", "template", "iframe", "form", "noscript"}
BLOCK_TAGS = {"p", "li", "div", "h1", "h2", "h3", "h4", "h5", "h6"}


class Blocks(HTMLParser):
    """Preserve paragraphs, list items and headings, stripping media and markup."""

    def __init__(self):
        super().__init__()
        self.rows = []
        self.parts = []
        self.hidden = 0
        self.heading = False

    def flush(self):
        text = " ".join("".join(self.parts).split())
        if text:
            self.rows.append((self.heading, text))
        self.parts = []
        self.heading = False

    def handle_starttag(self, tag, attrs):
        if tag in IGNORE_TAGS:
            self.hidden += 1
        elif not self.hidden:
            if tag in BLOCK_TAGS:
                self.flush()
                self.heading = tag.startswith("h")
            elif tag == "br":
                self.parts.append(" ")

    def handle_endtag(self, tag):
        if tag in IGNORE_TAGS:
            self.hidden = max(0, self.hidden - 1)
        elif not self.hidden and tag in BLOCK_TAGS:
            self.flush()

    def handle_data(self, data):
        if not self.hidden:
            self.parts.append(data)


def rich(slug, html):
    parser = Blocks()
    parser.feed(html or "")
    parser.close()
    parser.flush()
    title = PAGES[slug]
    answer = []
    for heading, text in parser.rows:
        if slug == "faqs":
            if heading or text.endswith("?"):
                if answer:
                    yield title, " ".join(answer)
                title = "" if heading else text
                answer = []
            elif title.endswith("?"):
                answer.append(text)
        elif heading or (len(text) < 140 and re.match(r"^\d+\.\s*\D", text)):
            title = text
        else:
            yield title, text
    if answer:
        yield title, " ".join(answer)


def fields(slug, item):
    kind, data = item["component"], item["data"]
    if kind == "RichContent":
        yield from rich(slug, data.get("content"))
    elif kind in {"AboutHero", "AboutWinkies", "IntroducingSection", "BlogDetail"}:
        title = clean(data.get("title") or data.get("main_title")) or PAGES[slug]
        for key in ("description", "info_text"):
            if data.get(key):
                yield title, clean(data[key])
    elif kind == "Timeline":
        for milestone in data["milestones"]:
            yield (
                f"{milestone['year']} · {clean(milestone['title'])}",
                clean(milestone["description"]),
            )
    elif kind == "StatisticSection":
        for stat in data["stats"]:
            yield "Statistics", f"{stat['number']} {clean(stat['label'])}"
    elif kind == "ContactForm":
        yield PAGES[slug], clean(data["title"])
        subjects = [
            clean(data[key])
            for key in sorted(data)
            if re.fullmatch(r"subject_r\d", key)
        ]
        if subjects:
            yield (
                "Contact · How can we help?",
                "You can write to us about: " + "; ".join(subjects) + ".",
            )
    elif kind == "ContactInfo":
        for detail in data.get("contact_details") or ():
            label, value = clean(detail.get("label")), clean(detail.get("value"))
            note = clean(detail.get("description"))
            if label and value:
                yield (
                    "Contact · " + label,
                    value
                    + ((" " if value.endswith(":") else ". ") + note if note else ""),
                )
    elif kind == "AvailableOn":
        names = PLATFORMS.keys() & {
            key
            for image in data.get("image") or ()
            for key in PLATFORMS
            if key in (image.get("title") or "").lower()
        }
        if names:
            yield (
                "Also available on",
                (
                    "Winkies is also available on "
                    + ", ".join(PLATFORMS[key] for key in PLATFORMS if key in names)
                    + "."
                ),
            )
    elif kind == "Campaign":
        for entry in data["campaigns"]:
            yield clean(entry["title"]), clean(entry["description"])
    elif kind == "BlogList":
        yield "Blogs", " • ".join(clean(entry["title"]) for entry in data["BlogList"])


def collect_pages(client, *, report=None):
    pages = []
    for slug in PAGES:
        counts = Counter()
        page = _data(client.get(CMS, params={"slug": slug, "lang": "en"}))
        if (
            page.get("slug") != slug
            or page.get("status") != "active"
            or page.get("deleted_at")
        ):
            raise ValueError("Page identity or visibility changed")
        for item in page["en"]:
            if item.get("status", "active") != "active" or item.get("deleted_at"):
                counts["inactive"] += 1
                continue
            found = False
            for title, body in fields(slug, item):
                found = True
                if not title.strip() or not body.strip():
                    counts["empty"] += 1
                elif re.search(
                    r"lorem ipsum|pellentesque|suspendisse blandit",
                    title + " " + body,
                    re.I,
                ):
                    counts["placeholder"] += 1
                elif unsafe_text(title + " " + body):
                    counts["blocked"] += 1
                else:
                    counts["usable"] += 1
                    pages.append(
                        Section(
                            slug=slug,
                            title=title.replace(r"\n", " ").strip(),
                            body=body,
                        )
                    )
            if not found:
                counts["no_supported_text"] += 1
        if not counts:
            counts["empty_page"] += 1
        if report is not None:
            report.append(
                slug + " " + " ".join(f"{k}={v}" for k, v in sorted(counts.items()))
            )
    if not {"about-us", "faqs"} <= {page.slug for page in pages}:
        raise ValueError("Missing public site content")
    return pages
