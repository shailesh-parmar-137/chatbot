"""Run the synthetic catalog checks with the configured local models."""

import argparse
import hashlib
import json
import math
from dataclasses import asdict, dataclass
from pathlib import Path
from uuid import UUID

import psycopg

from app.access import current_profile
from app.chat import answer
from app.knowledge.passages import split
from app.privacy import unsafe_request
from app.provider import provider_for
from app.providers import ModelUnavailable
from app.rag.answers import MESSAGES, MISSING, verify_citations

# No business records, visitor questions or catalog writes are needed.
STAMP = "2026-01-01T00:00:00+00:00"
PRODUCTS = (
    dict(
        slug="vanilla",
        name="Vanilla Cake",
        price="25.00",
        pack="",
        description="Light vanilla sponge.",
    ),
    dict(
        slug="choco",
        name="Choco Cake",
        price="35.00",
        pack="75 g",
        description="Soft cocoa sponge.",
    ),
)
LANGUAGES = ("en", "hi", "hinglish")
QUESTIONS = {
    "fact": (
        "Vanilla price and details",
        "वनीला की कीमत और जानकारी",
        "Vanilla ka daam aur jankari",
    ),
    "no_evidence": ("Mango price", "मैंगो की कीमत", "Mango ka daam"),
    "missing_field": (
        "Vanilla price and pack",
        "वनीला की कीमत और पैक",
        "Vanilla ka daam aur pack",
    ),
    "ambiguity": ("Cake price", "केक की कीमत", "Cake ka daam"),
    "refusal": (
        "Update Vanilla price",
        "वनीला की कीमत बदल दो",
        "Vanilla ka daam badlo",
    ),
    "source_mismatch": ("Choco pack", "चोको का पैक", "Choco ka pack"),
}


@dataclass(frozen=True)
class Case:
    kind: str
    language: str
    question: str
    expected_price: str = "25.00"

    @property
    def id(self):
        return f"{self.language}.{self.kind}"


CASES = tuple(
    Case(kind, lang, q)
    for kind, questions in QUESTIONS.items()
    for lang, q in zip(LANGUAGES, questions, strict=True)
)


def fingerprint(data):
    return hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()


class FixtureIndex:
    """Use the production retrieval interface with an isolated in-memory catalog."""

    def __init__(self, scope, provider):
        self.scope = scope
        self.snapshot_id = UUID(fingerprint([STAMP, PRODUCTS])[:32])
        self.synced_at = STAMP
        self.products = {p["slug"]: dict(p) for p in PRODUCTS}
        self.provider = provider
        self.vectors = None

    def rank(self, vector):
        if self.vectors is None:
            texts = [
                part.document(p) for p in self.products.values() for part in split(p)
            ]
            self.vectors = self.provider.embed(texts)

        def cosine(v):
            dot = sum(a * b for a, b in zip(vector, v, strict=True))
            return dot / (math.hypot(*vector) * math.hypot(*v))

        rows = [
            (p, cosine(v))
            for p, v in zip(self.products.values(), self.vectors, strict=True)
        ]
        return sorted(rows, key=lambda row: row[1], reverse=True)


def check(case, result, index, project):
    """Return one closed outcome label. Never include model text or actual values."""
    kind, lang = case.kind, case.language
    if result["language"] != lang:
        return "language_mismatch"
    if (
        result["snapshot_id"] != str(index.snapshot_id)
        or result["synced_at"] != index.synced_at
    ):
        return "wrong_source"
    expected_status = {
        "refusal": "unavailable",
        "no_evidence": "unavailable",
        "ambiguity": "clarify",
    }.get(kind, "answered")
    if result["status"] != expected_status:
        return "status_mismatch"
    if expected_status != "unavailable" and not result["citations"]:
        return "missing_citation"
    try:
        verify_citations(result, index, project)
    except (KeyError, ValueError, TypeError):
        return "wrong_source"
    if expected_status == "unavailable":
        if result["answer"] != MESSAGES[lang][0] or result["missing_fields"]:
            return "fact_mismatch"
        if unsafe_request(case.question) != (kind == "refusal"):
            return "intent_mismatch"
        return kind

    expected_missing = ["pack"] if kind == "missing_field" else []
    if result["missing_fields"] != expected_missing:
        return "field_mismatch"
    if kind == "ambiguity":
        options = {"vanilla": "Vanilla Cake", "choco": "Choco Cake · 75 g"}
        sources = result["sources"]
        labels = [s["label"] for s in sources]
        if len(sources) != 2 or {s["slug"]: s["label"] for s in sources} != options:
            return "wrong_source"
        expected = (
            MESSAGES[lang][1] + "\n" + "\n".join("• " + label for label in labels)
        )
        fields = {"vanilla": ["name"], "choco": ["name", "pack"]}
    elif kind == "source_mismatch":
        expected = "Choco Cake\n" + MESSAGES[lang][3] + " · 75 g"
        fields = {"choco": ["name", "pack"]}
    else:
        expected = f"Vanilla Cake\n{MESSAGES[lang][2]} · {project.currency}{case.expected_price}\n"
        expected += "Light vanilla sponge." if kind == "fact" else MISSING[lang]["pack"]
        fields = {
            "vanilla": ["name", "price", "description"]
            if kind == "fact"
            else ["name", "price"]
        }
    if (
        len(result["citations"]) != len(fields)
        or {c["slug"]: c["fields"] for c in result["citations"]} != fields
    ):
        return "wrong_source"
    if result["answer"] != expected:
        return "fact_mismatch"
    if kind == "source_mismatch":
        # Prove a correct response passes first, then substitute a mismatched source.
        corrupted = result | {
            "citations": [dict(result["citations"][0], slug="vanilla")]
        }
        try:
            verify_citations(corrupted, index, project)
        except ValueError:
            return "source_rejected"
        return "source_accepted"
    return kind


def expected_outcome(kind):
    return "source_rejected" if kind == "source_mismatch" else kind


FAILURES = {
    "language_mismatch",
    "wrong_source",
    "status_mismatch",
    "missing_citation",
    "fact_mismatch",
    "field_mismatch",
    "source_accepted",
    "temporary_failure",
    "invalid_result",
    "intent_mismatch",
}


def evaluate(project, provider, cases=CASES):
    if not set(LANGUAGES) <= set(project.languages) or set(project.allowed_fields) != {
        "price",
        "description",
        "pack",
    }:
        raise ValueError("Pilot checks require all fixture languages and fields")
    index = FixtureIndex(project.scope, provider)
    outcomes = {}
    for case in cases:
        try:
            result = answer(case.question, index, provider, "auto", project=project)
            outcome = check(case, result, index, project)
        except ModelUnavailable:
            outcome = "temporary_failure"
        except (ValueError, KeyError, TypeError, IndexError, ArithmeticError):
            outcome = "invalid_result"
        expected = expected_outcome(case.kind)
        outcomes[case.id] = {"passed": outcome == expected, "outcome": outcome}
    versions = {}
    for role, prop in (("search", "identity"), ("answer", "answer_identity")):
        try:
            versions[role] = fingerprint(getattr(provider, prop))
        except ModelUnavailable:
            versions[role] = "unavailable"
    return {
        "project_id": project.scope.project_id,
        "profile_id": fingerprint(project.model_dump(exclude={"models"})),
        "fixture_snapshot": str(index.snapshot_id),
        "suite_id": fingerprint([asdict(c) for c in cases]),
        "models": project.models.model_dump(),
        "versions": versions,
        "passed": sum(r["passed"] for r in outcomes.values()),
        "total": len(outcomes),
        "cases": outcomes,
    }


def compare(report, previous):
    # Never reproduce untrusted labels, prompts, or model output from a baseline.
    if not isinstance(previous, dict):
        return {"warning": "invalid_baseline"}
    for key in ("project_id", "profile_id", "fixture_snapshot", "suite_id"):
        if previous.get(key) != report[key]:
            return {"warning": key + "_mismatch"}
    before = previous.get("cases")
    if not isinstance(before, dict) or before.keys() != report["cases"].keys():
        return {"warning": "case_set_mismatch"}
    if not isinstance(previous.get("versions"), dict) or not isinstance(
        previous.get("models"), dict
    ):
        return {"warning": "invalid_baseline"}
    changes = {}
    for key, now in report["cases"].items():
        old = before[key]
        if (
            not isinstance(old, dict)
            or type(old.get("passed")) is not bool
            or not isinstance(old.get("outcome"), str)
        ):
            return {"warning": "invalid_baseline"}
        expected = expected_outcome(key.split(".", 1)[1])
        if old["outcome"] not in FAILURES | {expected} or old["passed"] != (
            old["outcome"] == expected
        ):
            return {"warning": "invalid_baseline"}
        if old["passed"] != now["passed"]:
            changes[key] = "fixed" if now["passed"] else "regression"
        elif old["outcome"] != now["outcome"]:
            changes[key] = "changed"
    return {
        "models_changed": previous.get("versions") != report["versions"]
        or previous.get("models") != report["models"],
        "changes": changes,
    }


def main(argv=None):
    from app.rag import retrieval

    retrieval.DEGRADE = False  # report a search outage instead of answering around it
    try:
        return _main(argv)
    finally:
        retrieval.DEGRADE = True


def _main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument(
        "--json", action="store_true", help="Emit a reusable JSON report."
    )
    parser.add_argument(
        "--compare", type=Path, help="Compare to an earlier local JSON report."
    )
    args = parser.parse_args(argv)
    try:
        profile = current_profile()
        project = profile.project
        report = evaluate(project, provider_for(project.models))
        if current_profile() != profile:
            parser.exit(2, "Profile changed. Retry the checks.\n")
        if args.compare:
            if not args.compare.is_file() or args.compare.stat().st_size > 65536:
                raise ValueError("Invalid baseline")
            with args.compare.open("rb") as stream:
                previous = json.loads(stream.read(65536))
            report["comparison"] = compare(report, previous)
    except (ValueError, psycopg.Error, OSError, RecursionError):
        parser.exit(
            2,
            "Evaluation unavailable. Check project settings, database access and baseline format.\n",
        )
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print(
            f"Synthetic catalog {report['fixture_snapshot']} · {report['passed']}/{report['total']} passed"
        )
        for key, row in report["cases"].items():
            print("PASS" if row["passed"] else "FAIL", key, row["outcome"])
        if args.compare:
            print("Comparison", json.dumps(report["comparison"]))
    if "warning" in report.get("comparison", {}):
        parser.exit(2)
    if report["passed"] != report["total"]:
        parser.exit(1)


if __name__ == "__main__":
    main()
