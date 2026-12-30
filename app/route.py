"""Learned routing for questions the fixed rules did not recognise.

A question that nothing else could answer is compared, by meaning, with labelled example
phrases (training/routes.tsv). If it is clearly close to one kind of question (catalog listing,
where to buy, currency, website), that kind's handler answers it. The handler reads only the
saved staging data, so a routed answer is exactly as verified as any other. Only the label of
a question is learned, never a fact.

Teaching it costs one embedding per phrase and no retraining:

  python -m app.route build      embed the phrases that are not embedded yet
  python -m app.route suggest    unanswered or routed chats -> storage/review/route-candidates.tsv
  python -m app.route apply      approved rows -> routes.tsv -> build

Nothing is added without an explicit "ok" in the candidates file. Private text is dropped.
"""

import argparse
import csv
import json
import math
import re
import sys
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path

from app import review
from app.database import STORAGE
from app.privacy import normalized, unsafe_request

DATA = Path(__file__).resolve().parents[1] / "training" / "routes.tsv"
ARTIFACT = STORAGE / "route-v1.json"
CANDIDATES = STORAGE / "review" / "route-candidates.tsv"
HANDLERS = ("catalog", "where_to_buy", "currency", "website")
# "readonly": asks the bot to change, delete or break something. It only reads, so it says so.
LABELS = (*HANDLERS, "readonly", "none")
LANGUAGES = {"en", "hi", "hinglish"}
# Close enough to an example, and clearly closer to it than to any other kind of question.
# Vectors are centered first (the shared direction of all examples is removed), which is what
# makes "price of X" and "list everything" separable. Checked on held-out phrasings.
MIN_SIMILARITY = 0.45
MIN_MARGIN = 0.05
LOOK_AT = 60  # most frequent first; each is asked again with the current code
HEADER = ["count", "question", "suggested", "similarity", "ok"]


def key(text):
    return re.sub(r"\s+", " ", normalized(text).casefold()).strip(" .?!।")


def usable(text, strict=True):
    """strict=False is only for examples of requests the bot must refuse, which are never shown."""
    plain = " ".join(normalized(text).split())
    return (
        bool(plain)
        and len(plain) <= 120
        and "\t" not in plain
        and (not strict or not unsafe_request(plain))
    )


def phrases(path=None):
    """Validated (label, language, phrase) rows. A bad file is an error, never silently skipped."""
    out, seen = [], set()
    with (path or DATA).open(encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f, delimiter="\t")
        if reader.fieldnames != ["label", "language", "phrase"]:
            raise ValueError("Invalid route schema")
        for row in reader:
            label, lang, text = row["label"], row["language"], row["phrase"]
            if (
                label not in LABELS
                or lang not in LANGUAGES
                or not usable(text or "", strict=label != "readonly")
            ):
                raise ValueError(f"Bad route example: {text!r}")
            if key(text) in seen:
                raise ValueError(f"Duplicate route example: {text!r}")
            seen.add(key(text))
            out.append((label, lang, " ".join(normalized(text).split())))
    return out


def unit(vector):
    norm = math.hypot(*vector)
    if not 0 < norm < math.inf:
        raise ValueError("Invalid embedding")
    return [x / norm for x in vector]


def centered(vector, center):
    return unit([x - c for x, c in zip(unit(vector), center, strict=True)])


class Router:
    def __init__(self, rows):
        """rows: (label, text, unit vector) as embedded. Centering is derived from them."""
        dim = len(rows[0][2])
        self.center = [sum(row[2][i] for row in rows) / len(rows) for i in range(dim)]
        self.items = [
            (label, text, centered(v, self.center)) for label, text, v in rows
        ]

    def pick(self, vector):
        """(label, similarity), or ("none", similarity) when no kind is clearly closest."""
        probe = centered(vector, self.center)
        best = {}
        for label, _, saved in self.items:
            sim = math.sumprod(probe, saved)
            if sim > best.get(label, -1):
                best[label] = sim
        ranked = sorted(best.items(), key=lambda item: -item[1])
        label, top = ranked[0]
        second = ranked[1][1] if len(ranked) > 1 else 0.0
        if label == "none" or top < MIN_SIMILARITY or top - second < MIN_MARGIN:
            return "none", top
        return label, top


def read():
    if not ARTIFACT.is_file():
        return None
    try:
        data = json.loads(ARTIFACT.read_text(encoding="utf-8"))
        rows = [(r["label"], r["text"], unit(r["vector"])) for r in data["items"]]
        return data["embedding"], rows
    except (ValueError, KeyError, TypeError, OSError):
        return None


@lru_cache(maxsize=1)
def _loaded(stamp):
    saved = read()
    return (saved[0], Router(saved[1])) if saved and saved[1] else None


def load(identity):
    """The saved examples, only when they were embedded by the embedder in use now."""
    stamp = ARTIFACT.stat().st_mtime_ns if ARTIFACT.is_file() else 0
    loaded = _loaded(stamp)
    return loaded[1] if loaded and loaded[0] == identity else None


def build(provider):
    """Embed phrases that have no vector yet. Existing vectors are kept, so it is incremental."""
    wanted = phrases()
    saved = read()
    have = {}
    if saved and saved[0] == provider.identity:
        have = {key(text): vector for _, text, vector in saved[1]}
    missing = [text for _, _, text in wanted if key(text) not in have]
    for start in range(0, len(missing), 16):
        chunk = missing[start : start + 16]
        for text, vector in zip(chunk, provider.embed(chunk), strict=True):
            have[key(text)] = unit(vector)
    items = [
        {
            "label": label,
            "text": text,
            "vector": [round(x, 6) for x in have[key(text)]],
        }
        for label, _, text in wanted
    ]
    ARTIFACT.parent.mkdir(parents=True, exist_ok=True)
    temp = ARTIFACT.with_suffix(".tmp")
    temp.write_text(
        json.dumps({"embedding": provider.identity, "items": items}), encoding="utf-8"
    )
    temp.replace(ARTIFACT)
    _loaded.cache_clear()
    return len(missing), len(items)


# "... hai na", "... right?", "... isn't it": the visitor states a claim and asks to be told
# yes. That is never a request for a list, a shop or a link, so no handler may take it.
CONFIRM = re.compile(
    r"\b(?:hai|hain|ho|hota|hote|tha|the)\s+na\s*[?!.]*$"
    r"|\bsahi\s+(?:hai|hain|na|hai\s+na)\b|\bgalat\s+(?:hai|hain|na)\b"
    r"|\b(?:right|correct|true|isn'?t\s+it|is\s+that\s+(?:so|right|correct)|is\s+this\s+(?:right|correct|true))\s*[?!.]*$"
    r"|\btrue\s+or\s+false\b|\bagree\b",
    re.I,
)


def route(question, provider):
    """(label, similarity) for a question, or None when routing is not available."""
    router = load(provider.identity)
    if not router:
        return None
    label, similarity = router.pick(provider.embed([question])[0])
    if label in HANDLERS and CONFIRM.search(normalized(question)):
        return "none", similarity
    return label, similarity


def refuses(question, provider):
    """True when the question is, by meaning, a request to change or delete data."""
    try:
        picked = route(question, provider)
    except Exception:  # provider down: the fixed rules already ran, never block on this
        return False
    return bool(picked and picked[0] == "readonly")


def handler(label, question, index, project, provider, language):
    from app.rag.categories import (
        all_products,
        currency_answer,
        website_link,
        where_to_buy,
    )

    if label == "catalog":
        return all_products(question, index, project, provider, language, force=True)
    if label == "where_to_buy":
        return where_to_buy(question, index, project, language, force=True)
    if label == "currency":
        return currency_answer(question, index, project, language, force=True)
    if label == "website":
        return website_link(question, index, project, language, force=True)
    return None


def suggest(provider, project):
    rows = [r for r in review.load() if r["kind"] in {"routed", "no_answer", "unknown"}]
    counts, shown = Counter(), {}
    for row in rows:
        k = key(row["question"])
        counts[k] += 1
        shown.setdefault(k, row["question"])
    known = {key(text) for _, _, text in phrases()}
    questions = [
        shown[k] for k, _ in counts.most_common() if k not in known and usable(shown[k])
    ][:LOOK_AT]
    # Only what the current code still cannot answer (or answered through the router).
    still = review.recheck(questions)
    questions = [
        q for q in questions if still.get(q) in {"no_answer", "unknown", "routed"}
    ]
    if not questions:
        print("Seekhne ke liye koi naya sawaal nahi hai.")
        return 0
    router = load(provider.identity)
    if not router:
        raise SystemExit("Pehle chalao: python -m app.route build")
    CANDIDATES.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    with CANDIDATES.open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f, delimiter="\t")
        writer.writerow(HEADER)
        vectors = provider.embed(questions)
        for question, vector in sorted(
            zip(questions, vectors, strict=True), key=lambda p: -counts[key(p[0])]
        ):
            label, sim = router.pick(vector)
            writer.writerow([counts[key(question)], question, label, f"{sim:.2f}", ""])
    CANDIDATES.chmod(0o600)
    print(f"{len(questions)} sawaal likhe gaye: {CANDIDATES}")
    print(
        "'ok' column: y = suggested label sahi hai, ya sahi label "
        f"({', '.join(LABELS)}), khali = chhod do. Phir: python -m app.route apply"
    )
    return 0


def approved():
    if not CANDIDATES.is_file():
        raise SystemExit("Pehle chalao: python -m app.route suggest")
    out = defaultdict(list)
    with CANDIDATES.open(encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f, delimiter="\t"):
            ok = (row.get("ok") or "").strip().casefold()
            label = row["suggested"] if ok in {"y", "yes", "ok"} else ok
            if label in LABELS and usable(row["question"]):
                out[label].append(" ".join(normalized(row["question"]).split()))
    return out


def apply(provider, project):
    from app.rag.query import parse

    groups = approved()
    if not any(groups.values()):
        print("Koi row approve nahi hui ('ok' column khali hai). Kuch badla nahi.")
        return 0
    known = {key(text) for _, _, text in phrases()}
    original = DATA.read_text(encoding="utf-8")
    lines = []
    for label, texts in groups.items():
        for text in texts:
            if key(text) not in known:
                known.add(key(text))
                lang = parse(text, project, "auto").language
                lines.append(f"{label}\t{lang}\t{text}")
    if not lines:
        print("Saare approved sawaal pehle se maujood hain.")
        return 0
    DATA.write_text(
        original.rstrip("\n") + "\n" + "\n".join(lines) + "\n", encoding="utf-8"
    )
    try:
        added, total = build(provider)
    except Exception as error:  # noqa: BLE001 - restore the file on any failure
        DATA.write_text(original, encoding="utf-8")
        print("routes.tsv wapas kar di. Wajah:", error)
        return 1
    CANDIDATES.unlink(missing_ok=True)
    print(
        f"{len(lines)} naye examples jude ({added} embed hue, total {total}). Restart ki zarurat nahi."
    )
    return 0


def main(argv=None):
    from app.projects import load_project
    from app.provider import provider_for

    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("action", choices=("build", "suggest", "apply", "check"))
    args = parser.parse_args(argv)
    if args.action == "check":
        print(
            len(phrases()),
            "examples OK",
            dict(Counter(label for label, _, _ in phrases())),
        )
        return 0
    project = load_project()
    provider = provider_for(project.models)
    if args.action == "build":
        added, total = build(provider)
        print(f"{added} naye embed hue, total {total}: {ARTIFACT}")
        return 0
    return (
        suggest(provider, project)
        if args.action == "suggest"
        else apply(provider, project)
    )


if __name__ == "__main__":
    sys.exit(main())
