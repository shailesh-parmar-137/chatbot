"""Learn from real chats, with a person in the loop.

  python -m app.learn suggest   misses from the review log -> storage/review/candidates.tsv
  python -m app.learn apply     approved rows -> training examples -> retrain -> promote if not worse

Only the meaning label of a question is learned (price, budget, cheapest, browse...).
Facts never come from chats: answers still read only the saved staging data.
Nothing is learned without an explicit "ok" in the file, private text is dropped,
and a retrained model is promoted only if it is not worse on the dev and test sets.
"""

import argparse
import csv
import re
import shutil
import sys
from collections import Counter, defaultdict
from datetime import UTC, datetime

from app import review
from app.database import STORAGE
from app.intent import ARTIFACT, DATA, LABELS, Classifier, examples
from app.privacy import normalized, unsafe_request
from app.projects import load_project
from app.provider import provider_for
from app.rag.query import parse
from app.train_intent import encode, fit

CANDIDATES = STORAGE / "review" / "candidates.tsv"
BACKUP = STORAGE / "review" / "intents.backup.tsv"
HEADER = ["count", "language", "question", "suggested", "confidence", "ok"]
LEARNABLE = {"no_answer", "unknown", "clarify"}


def usable(question):
    text = " ".join(normalized(question).split())
    return (
        bool(text)
        and "|" not in text
        and "\t" not in text
        and len(text) <= 120
        and not unsafe_request(text)
    )


def suggest():
    rows = [r for r in review.load() if r["kind"] in LEARNABLE]
    if not rows:
        print("Review log mein koi naya miss nahi hai (ya logging off hai).")
        return 0
    groups, shown = review.summarize(rows)
    counts = Counter()
    for kinds in groups.values():
        for k, n in kinds.items():
            counts[k] += n
    questions = [shown[k] for k in counts if usable(shown[k])]
    # Only keep what the current code still cannot answer.
    still = review.recheck(questions)
    questions = [q for q in questions if still.get(q) in LEARNABLE]
    if not questions:
        print("Sab miss ab sahi se answer ho rahe hain. Kuch seekhne ko nahi.")
        return 0
    project = load_project()
    provider = provider_for(project.models)
    model = Classifier.model_validate_json(ARTIFACT.read_bytes())
    vectors = provider.embed(questions)
    CANDIDATES.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    with CANDIDATES.open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f, delimiter="\t")
        writer.writerow(HEADER)
        for q, vector in sorted(
            zip(questions, vectors, strict=True),
            key=lambda item: -counts[review.key(item[0])],
        ):
            label, confidence = model.classify(vector)
            writer.writerow(
                [
                    counts[review.key(q)],
                    parse(q, project, "auto").language,
                    q,
                    label,
                    f"{confidence:.2f}",
                    "",
                ]
            )
    CANDIDATES.chmod(0o600)
    print(f"{len(questions)} sawaal likhe gaye: {CANDIDATES}")
    print(
        "Har row ke 'ok' column mein likho:  y = suggested label sahi hai,  "
        f"ya sahi label ({', '.join(LABELS)}),  khali = chhod do."
    )
    print("Phir chalao: python -m app.learn apply")
    return 0


def approved():
    if not CANDIDATES.is_file():
        raise SystemExit("Pehle chalao: python -m app.learn suggest")
    out = defaultdict(list)
    with CANDIDATES.open(encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f, delimiter="\t"):
            ok = (row.get("ok") or "").strip().casefold()
            label = row["suggested"] if ok in {"y", "yes", "ok"} else ok
            if label in LABELS and usable(row["question"]):
                lang = (
                    row["language"]
                    if row["language"] in {"en", "hi", "hinglish"}
                    else "en"
                )
                out[(label, lang)].append(" ".join(normalized(row["question"]).split()))
    return out


def accuracy(model, rows, provider):
    hits = sum(
        model.classify(v)[0] == row[1]
        for row, v in zip(rows, encode(provider, rows), strict=True)
    )
    return hits, len(rows)


def apply():
    groups = approved()
    if not groups:
        print("Koi row approve nahi hui ('ok' column khali hai). Kuch badla nahi.")
        return 0
    seen = {
        re.sub(r"\s+", " ", t.casefold()).strip(" .?!।")
        for rows in examples(DATA).values()
        for _, _, _, t in rows
    }
    stamp = datetime.now(UTC).strftime("%Y%m%d%H%M")
    lines = []
    for (label, lang), phrases in sorted(groups.items()):
        fresh = []
        for p in phrases:
            k = review.key(p)
            if k not in seen:
                seen.add(k)
                fresh.append(p)
        if fresh:
            lines.append(
                f"train\t{label}\t{lang}\tlearn-{stamp}-{label}-{lang}\t{'|'.join(fresh)}"
            )
    if not lines:
        print("Saare approved sawaal pehle se training mein hain. Kuch naya nahi.")
        return 0
    BACKUP.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(DATA, BACKUP)
    original = DATA.read_text(encoding="utf-8")
    DATA.write_text(
        original.rstrip("\n") + "\n" + "\n".join(lines) + "\n", encoding="utf-8"
    )
    try:
        data = examples(DATA)  # validates schema, privacy, duplicates, label coverage
        project = load_project()
        provider = provider_for(project.models)
        old = Classifier.model_validate_json(ARTIFACT.read_bytes())
        rows = data["train"]
        new = fit(encode(provider, rows), [r[1] for r in rows], provider.identity)
        before = [accuracy(old, data[s], provider) for s in ("dev", "test")]
        after = [accuracy(new, data[s], provider) for s in ("dev", "test")]
    except Exception as error:  # noqa: BLE001 - always restore the training file
        DATA.write_text(original, encoding="utf-8")
        print("Training file wapas kar di. Wajah:", error)
        return 1
    print(
        f"{sum(len(p) for p in groups.values())} naye examples. dev/test (pehle -> baad):"
    )
    for name, b, a in zip(("dev", "test"), before, after, strict=True):
        print(f"  {name}: {b[0]}/{b[1]} -> {a[0]}/{a[1]}")
    if any(a[0] < b[0] for a, b in zip(after, before, strict=True)):
        DATA.write_text(original, encoding="utf-8")
        print(
            "Naya model kharab nikla, isliye promote nahi kiya. Training file wapas kar di."
        )
        return 1
    new = new
    if ARTIFACT.exists():
        shutil.copyfile(ARTIFACT, ARTIFACT.with_suffix(".previous.json"))
    ARTIFACT.write_text(new.model_dump_json(), encoding="utf-8")
    CANDIDATES.unlink(missing_ok=True)
    print(
        "Promote ho gaya. Service restart karo: scripts/start.sh (purana model .previous.json mein hai)."
    )
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("action", choices=("suggest", "apply"))
    args = parser.parse_args(argv)
    return suggest() if args.action == "suggest" else apply()


if __name__ == "__main__":
    sys.exit(main())
