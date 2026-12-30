"""Train a small multiclass softmax layer on locally embedded, synthetic inputs."""

import argparse
import json
import math
import shutil
from collections import Counter

from app.chat import introduction
from app.intent import (
    ARTIFACT,
    LABELS,
    Classifier,
    examples,
    fingerprint,
    load,
    softmax,
    unit,
)
from app.projects import load_project
from app.provider import provider_for
from app.rag.query import parse


def fit(vectors, labels, embedding):
    xs = [unit(v) for v in vectors]
    n = len(xs)
    if len(labels) != n or set(labels) != set(LABELS):
        raise ValueError("Invalid training split")
    center = [sum(col) / n for col in zip(*xs, strict=True)]
    xs = [unit([x - m for x, m in zip(v, center, strict=True)]) for v in xs]
    # Batch gradient descent on class-balanced cross entropy. Work in the
    # sample Gram matrix, then collapse to one weight vector per class.
    gram = [[math.sumprod(x, y) for y in xs] for x in xs]
    counts = Counter(labels)
    coef = [[0.0] * n for _ in LABELS]
    for _ in range(160):
        probs = [softmax([math.sumprod(row, c) for c in coef]) for row in gram]
        for k, label in enumerate(LABELS):
            for i, truth in enumerate(labels):
                gradient = (probs[i][k] - int(label == truth)) / counts[truth]
                coef[k][i] = 0.998 * coef[k][i] - 1.5 * gradient
    columns = list(zip(*xs, strict=True))
    weights = {
        k: [math.sumprod(c, col) for col in columns]
        for k, c in zip(LABELS, coef, strict=True)
    }
    return Classifier(
        version=1,
        embedding=embedding,
        fingerprint=fingerprint(),
        center=center,
        weights=weights,
    )


def encode(provider, rows, cache_path=None):
    """Embed the rows in batches. Finished batches are kept on disk, so a rate limit
    in the middle never throws away the calls already made."""
    cache_path = cache_path or ARTIFACT.with_suffix(".embeddings.json")
    key = provider.identity
    try:
        saved = json.loads(cache_path.read_text(encoding="utf-8"))
        saved = saved["vectors"] if saved.get("embedding") == key else {}
    except (OSError, ValueError, KeyError, AttributeError):
        saved = {}
    for i in range(0, len(rows), 16):
        missing = [
            t
            for t in dict.fromkeys(row[3] for row in rows[i : i + 16])
            if t not in saved
        ]
        if not missing:
            continue
        for text, vector in zip(missing, provider.embed(missing), strict=True):
            saved[text] = vector
        cache_path.parent.mkdir(exist_ok=True)
        temp = cache_path.with_suffix(".tmp")
        temp.write_text(
            json.dumps({"embedding": key, "vectors": saved}), encoding="utf-8"
        )
        temp.replace(cache_path)
    return [saved[row[3]] for row in rows]


def rule_label(text, project):
    """Map existing single-turn signals to this experiment's seven labels."""
    if introduction(project, text, "auto"):
        return "identity"
    query = parse(text, project, "auto")
    if query.fields in (("pack",), ("price",)):
        return query.fields[0]
    return "browse" if query.browse else "other"


def report(rows, predictions):
    correct = Counter()
    by_label = Counter()
    failures = []
    for (key, label, lang, _), predicted in zip(rows, predictions, strict=True):
        if predicted == label:
            correct[lang] += 1
            by_label[label] += 1
        else:
            failures.append((key, label, predicted))
    totals = Counter(row[1] for row in rows)
    print({label: f"{by_label[label]}/{totals[label]}" for label in LABELS})
    print(
        f"Passed {sum(correct.values())}/{len(rows)}", dict(correct), "misses", failures
    )


def evaluate(model, rows, provider):
    if provider.identity != model.embedding:
        raise ValueError("Incompatible embedder")
    report(rows, (model.classify(v)[0] for v in encode(provider, rows)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group()
    action.add_argument(
        "--test",
        action="store_true",
        help="Compare reserved intent labels without fitting",
    )
    action.add_argument(
        "--promote",
        action="store_true",
        help="Activate the reviewed candidate on the next service restart",
    )
    args = parser.parse_args()
    data = examples()
    project = load_project()
    provider = provider_for(project.models)
    candidate = ARTIFACT.with_suffix(".candidate.json")
    if args.promote:
        model = Classifier.model_validate_json(candidate.read_bytes())
        if model.fingerprint != fingerprint() or model.embedding != provider.identity:
            parser.error("Rebuild for the current examples and local embedding model")
        if ARTIFACT.exists():
            shutil.copyfile(ARTIFACT, ARTIFACT.with_suffix(".previous.json"))
        candidate.replace(ARTIFACT)
        print("Restart the local service to activate", ARTIFACT)
        return
    if args.test:
        model = load()
        if model is None:
            parser.error("Train first")
        print("Existing single-turn rules")
        report(data["test"], (rule_label(row[3], project) for row in data["test"]))
        print("Active intent model")
        evaluate(model, data["test"], provider)
        return
    rows = data["train"]
    identity = provider.identity
    model = fit(encode(provider, rows), [r[1] for r in rows], identity)
    print("Fit", len(rows), "examples", len(model.center), "features", identity)
    evaluate(model, data["dev"], provider)
    ARTIFACT.parent.mkdir(exist_ok=True)
    temp = ARTIFACT.with_suffix(".tmp")
    temp.write_text(model.model_dump_json(), encoding="utf-8")
    temp.replace(candidate)
    print("Review before promotion", candidate)


if __name__ == "__main__":
    main()
