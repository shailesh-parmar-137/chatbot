"""Local supervised classifier over frozen embeddings. No catalog answers here."""

import csv
import hashlib
import math
from functools import lru_cache
from pathlib import Path

from pydantic import BaseModel, ConfigDict, model_validator

from app.database import STORAGE
from app.privacy import normalized, unsafe_request

DATA = Path(__file__).resolve().parents[1] / "training" / "intents.tsv"
ARTIFACT = STORAGE / "intent-v1.json"
LABELS = ("identity", "pack", "price", "budget", "cheapest", "browse", "other")


def examples(path=DATA):
    splits = {"train": [], "dev": [], "test": []}
    seen, groups = set(), set()
    with path.open(encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f, delimiter="\t")
        if reader.fieldnames != ["split", "label", "language", "family", "phrases"]:
            raise ValueError("Invalid examples schema")
        for row in reader:
            if None in row or not all(row.values()):
                raise ValueError("Incomplete example")
            split, label, lang, family = (
                row[k] for k in ("split", "label", "language", "family")
            )
            if (
                split not in splits
                or label not in LABELS
                or lang not in {"en", "hi", "hinglish"}
                or not family
                or family in groups
            ):
                raise ValueError("Bad example group")
            groups.add(family)
            for n, text in enumerate(row["phrases"].split("|")):
                key = normalized(text).casefold().strip(" .?!।")
                if not key or key in seen or unsafe_request(text):
                    raise ValueError("Invalid, duplicate or private example")
                seen.add(key)
                splits[split].append((f"{family}-{n}", label, lang, text))
    if any({r[1] for r in rows} != set(LABELS) for rows in splits.values()):
        raise ValueError("Incomplete label coverage")
    return splits


def softmax(logits):
    m = max(logits)
    values = [math.exp(x - m) for x in logits]
    total = sum(values)
    return [x / total for x in values]


def unit(vector):
    norm = math.hypot(*vector)
    if not 0 < norm < math.inf:
        raise ValueError("Invalid intent embedding")
    return [x / norm for x in vector]


class Classifier(BaseModel):
    model_config = ConfigDict(
        extra="forbid", allow_inf_nan=False, frozen=True, hide_input_in_errors=True
    )
    version: int
    embedding: str
    fingerprint: str
    center: list[float]
    weights: dict[str, list[float]]

    @model_validator(mode="after")
    def validate_weights(self):
        if (
            self.version != 1
            or not self.center
            or set(self.weights) != set(LABELS)
            or any(len(w) != len(self.center) for w in self.weights.values())
        ):
            raise ValueError("Incompatible intent model")
        return self

    def classify(self, vector):
        features = unit([x - m for x, m in zip(unit(vector), self.center, strict=True)])
        scores = softmax([math.sumprod(features, self.weights[k]) for k in LABELS])
        ranked = sorted(zip(scores, LABELS, strict=True), reverse=True)
        confidence, label = ranked[0]
        if confidence < 0.50 or confidence - ranked[1][0] < 0.16:
            label = "other"
        return label, confidence


def fingerprint():
    return hashlib.sha256(DATA.read_bytes()).hexdigest()


def state(identity):
    """Why the local intent model is or is not usable with this embedder."""
    if not ARTIFACT.is_file():
        return "missing"
    try:
        model = Classifier.model_validate_json(ARTIFACT.read_bytes())
    except (ValueError, OSError):
        return "invalid"
    if model.fingerprint != fingerprint():
        return "dataset_changed"
    return "ready" if model.embedding == identity else "embedding_changed"


@lru_cache(maxsize=1)
def load():
    if not ARTIFACT.is_file():
        return None
    model = Classifier.model_validate_json(ARTIFACT.read_bytes())
    if model.fingerprint != fingerprint():
        raise ValueError("Rebuild the intent model after dataset changes")
    return model
