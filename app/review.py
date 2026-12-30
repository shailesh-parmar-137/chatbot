"""Opt-in local review of questions the bot could not fully answer.

Off by default. Enable with CHATBOT_REVIEW_LOG=1. Only unanswered, ambiguous or
data-gap results are saved, never answers, replies, context handles or visitor
identifiers. A question is saved only if the normal privacy filter allows it.
The file stays on this machine (storage/ is not in Git). Nothing is sent anywhere.
"""

import argparse
import csv
import json
import os
import re
import sys
from collections import Counter, defaultdict
from datetime import UTC, datetime, timedelta
from pathlib import Path

from app.database import STORAGE
from app.privacy import normalized
from app.rag.site import permitted

LIMIT = 5000
MAX_CHARS = 200
# Data gaps and capability limits are expected. "no_answer" is the one to investigate.
KINDS = {
    "boundary": "Gaali ya gandi baat. Bot ne shaant boundary reply di",
    "offtopic": "Sawal Winkies ke baare mein nahi tha. Bot ne shaant reply di",
    "routed": "Router ne seekha hua handler chuna. Sahi ho to route suggest/apply se pakka karo",
    "no_answer": "Kuch nahi mila. Classifier, wording ya data check karo",
    "clarify": "Product ambiguous tha. Naam ya family theek karo",
    "unknown": "Catalog/pages mein jaankari nahi hai",
    "missing_ingredients": "Ingredient/allergen data nahi hai",
    "missing_shelf_life": "Expiry/shelf-life data nahi hai",
    "unsupported": "Sales/popularity data nahi hai",
    "health": "Healthy/diet sawaal, bot claim nahi karta",
    "imagegen": "Image banane ko kaha gaya, bot sirf saved pictures dikhata hai",
    "action": "Order, offer ya contact maanga gaya",
    "readonly": "Data badalne/delete karne ko kaha gaya",
    "private": "Admin/login/secret details maangi gayi",
    "conflict": "Data mein conflict hai",
}


def path():
    return Path(
        os.environ.get("CHATBOT_REVIEW_PATH") or STORAGE / "review" / "misses.jsonl"
    )


def enabled():
    return os.environ.get("CHATBOT_REVIEW_LOG") == "1"


def kind(result):
    status, wording = result.get("status"), result.get("wording")
    if result.get("routed") and status == "answered":
        return "routed"
    if status == "clarify":
        return "clarify"
    if status == "conflict":
        return "conflict"
    if status == "unavailable":
        if wording in KINDS:
            return wording
        if wording in {None, "which"}:
            return "no_answer"
    return None


def clean(question):
    return " ".join(normalized(question).split())[:MAX_CHARS]


def record(project_id, question, result):
    """Never raises. Returns True when a line was written."""
    try:
        label = kind(result)
        text = clean(question)
        if not enabled() or not label or not text or not permitted(question):
            return False
        line = {
            "ts": datetime.now(UTC).isoformat(timespec="seconds"),
            "project": project_id,
            "kind": label,
            "language": result.get("language"),
            "missing": result.get("missing_fields") or [],
            "question": text,
        }
        if result.get("routed"):
            line["route"] = result["routed"]
        target = path()
        target.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        with target.open("a", encoding="utf-8") as f:
            f.write(json.dumps(line, ensure_ascii=False) + "\n")
        target.chmod(0o600)
        trim(target)
        return True
    except (OSError, ValueError):
        return False


def trim(target):
    lines = target.read_text(encoding="utf-8").splitlines()
    if len(lines) > LIMIT:
        target.write_text("\n".join(lines[-LIMIT:]) + "\n", encoding="utf-8")


def load(days=None):
    target = path()
    if not target.is_file():
        return []
    cutoff = datetime.now(UTC) - timedelta(days=days) if days else None
    rows = []
    for text in target.read_text(encoding="utf-8").splitlines():
        try:
            row = json.loads(text)
            if cutoff and datetime.fromisoformat(row["ts"]) < cutoff:
                continue
            rows.append(row)
        except (ValueError, KeyError):
            continue
    return rows


def key(question):
    return re.sub(r"\s+", " ", question.casefold()).strip(" .?!।")


def summarize(rows):
    """Group by kind, then by repeated question. Most frequent first."""
    groups = defaultdict(Counter)
    shown = {}
    for row in rows:
        k = key(row["question"])
        groups[row["kind"]][k] += 1
        shown.setdefault(k, row["question"])
    return groups, shown


def recheck(questions):
    """Ask again with the current code to see which misses are already fixed."""
    from app.access import current_profile
    from app.chat import ask
    from app.intent import load as load_intent

    project = current_profile().project
    classifier = load_intent()
    out = {}
    for q in questions:
        try:
            result = ask(project, q, "auto", classifier=classifier)
            out[q] = kind(result) or "answered"
        except Exception:  # noqa: BLE001 - a review tool must keep going
            out[q] = "error"
    return out


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--days", type=int, help="Sirf pichhle N din")
    parser.add_argument(
        "--top", type=int, default=10, help="Har group mein kitne sawaal"
    )
    parser.add_argument(
        "--recheck", action="store_true", help="Abhi ke code se dobara pucho"
    )
    parser.add_argument("--export", metavar="TSV", help="Label karne ke liye TSV banao")
    parser.add_argument("--clear", action="store_true", help="Saved log delete karo")
    args = parser.parse_args(argv)
    if args.clear:
        path().unlink(missing_ok=True)
        print("Review log delete ho gaya.")
        return 0
    rows = load(args.days)
    if not rows:
        state = "ON" if enabled() else "OFF (CHATBOT_REVIEW_LOG=1 se on karo)"
        print(
            f"Abhi koi missed sawaal saved nahi hai. Logging: {state}. File: {path()}"
        )
        return 0
    groups, shown = summarize(rows)
    total = len(rows)
    print(f"{total} missed sawaal, {len(shown)} alag. File: {path()}\n")
    checks = {}
    if args.recheck:
        top = {k for kinds in groups.values() for k, _ in kinds.most_common(args.top)}
        checks = recheck([shown[k] for k in top])
    order = [
        "no_answer",
        "clarify",
        *[k for k in KINDS if k not in {"no_answer", "clarify"}],
    ]
    for label in order:
        counter = groups.get(label)
        if not counter:
            continue
        print(f"## {label} ({sum(counter.values())}) - {KINDS[label]}")
        for k, n in counter.most_common(args.top):
            extra = f"  -> ab: {checks.get(shown[k], '?')}" if args.recheck else ""
            print(f"  {n:>3}x  {shown[k]}{extra}")
        print()
    if args.export:
        with open(args.export, "w", encoding="utf-8", newline="") as f:
            writer = csv.writer(f, delimiter="\t")
            writer.writerow(["question", "count", "kind", "label"])
            for label, counter in groups.items():
                for k, n in counter.most_common():
                    writer.writerow([shown[k], n, label, ""])
        print(
            f"Label ke liye TSV: {args.export} (label column khud bharo. Training apne aap nahi hoti.)"
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
