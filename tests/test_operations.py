"""Operator checks use controlled local model doubles. No external calls."""

import json
from dataclasses import replace
from datetime import UTC, datetime
from unittest.mock import Mock

import pytest

from app import quality, status
from app.access import Profile
from app.privacy import BlockedContent
from app.projects import load_project
from app.providers import ModelUnavailable

PROJECT = load_project()
RUNS = dict(last_success=None, last_attempt=None, last_reindex=None)


@pytest.fixture
def provider():
    model = Mock(identity="local-search", answer_identity="local-answer")
    model.embed.side_effect = lambda texts: [[1, 0] for _ in texts]
    model.select.return_value = 0
    return model


def test_18_outcomes_localized_and_no_raw_values(provider):
    report = quality.evaluate(PROJECT, provider)
    assert report["total"] == report["passed"] == len(report["cases"]) == 18
    assert provider.select.call_count == 3
    for language in quality.LANGUAGES:
        for kind in quality.QUESTIONS:
            item = report["cases"][f"{language}.{kind}"]
            assert item == {
                "passed": True,
                "outcome": "source_rejected" if kind == "source_mismatch" else kind,
            }
    assert not any(
        marker in json.dumps(report)
        for marker in [
            "Vanilla",
            "25.00",
            "local-search",
            "local-answer",
            "Light vanilla",
        ]
    )


def test_wrong_expected_price_identifies_exact_case(provider):
    cases = list(quality.CASES)
    cases[1] = replace(cases[1], expected_price="999.00")
    result = quality.evaluate(PROJECT, provider, cases)
    assert result["passed"] == 17
    assert result["cases"]["hi.fact"] == {"passed": False, "outcome": "fact_mismatch"}


@pytest.mark.parametrize(
    "fault,reason",
    [
        ("no_citation", "missing_citation"),
        ("stale", "wrong_source"),
        ("invented", "fact_mismatch"),
        ("wrong_product", "wrong_source"),
    ],
)
def test_incorrect_claim_cannot_pass(fault, reason, provider, monkeypatch):
    real = quality.answer

    def damaged(*args, **kwargs):
        result = real(*args, **kwargs)
        if fault == "no_citation":
            result["citations"] = []
        elif fault == "stale":
            result["citations"][0]["synced_at"] = "yesterday"
        elif fault == "wrong_product":
            result["sources"][0]["slug"] = "other"
        else:
            result["answer"] += " Private marker 0000000000"
        return result

    monkeypatch.setattr(quality, "answer", damaged)
    report = quality.evaluate(PROJECT, provider, quality.CASES[:1])
    assert report["passed"] == 0
    assert report["cases"]["en.fact"]["outcome"] == reason
    assert "marker" not in json.dumps(report)


def test_source_guard_must_reject_a_corrupted_reference(provider, monkeypatch):
    monkeypatch.setattr(quality, "verify_citations", lambda *_: None)
    result = quality.evaluate(PROJECT, provider)
    assert result["passed"] == 15
    assert result["cases"]["hi.source_mismatch"]["outcome"] == "source_accepted"


def test_compare_outage_is_distinct_from_missing_evidence(provider):
    before = quality.evaluate(PROJECT, provider)
    provider.answer_identity = "second-local-answer"
    provider.select.side_effect = ModelUnavailable("private-marker")
    after = quality.evaluate(PROJECT, provider)
    assert after["cases"]["en.no_evidence"] == {
        "passed": True,
        "outcome": "no_evidence",
    }
    assert after["cases"]["en.fact"] == {
        "passed": False,
        "outcome": "temporary_failure",
    }
    assert "private-marker" not in json.dumps(after)
    assert quality.compare(after, before) == {
        "models_changed": True,
        "changes": {f"{lang}.fact": "regression" for lang in quality.LANGUAGES},
    }
    assert quality.compare(before, after)["changes"]["hi.fact"] == "fixed"


@pytest.mark.parametrize(
    "key", ["project_id", "profile_id", "fixture_snapshot", "suite_id"]
)
def test_incompatible_baseline_does_not_leak_values(provider, key):
    report = quality.evaluate(PROJECT, provider)
    old = report | {key: "other-private-marker"}
    assert quality.compare(report, old) == {"warning": key + "_mismatch"}


def test_quality_cli_round_trip_and_incompatible_baseline(
    monkeypatch, capsys, tmp_path, provider
):
    monkeypatch.setattr(quality, "current_profile", lambda: Profile(PROJECT, 1))
    monkeypatch.setattr(quality, "provider_for", lambda _: provider)
    quality.main(["--json"])
    baseline = tmp_path / "reference.json"
    baseline.write_text(capsys.readouterr().out)
    quality.main(["--compare", str(baseline), "--json"])
    report = json.loads(capsys.readouterr().out)
    assert report["comparison"] == {"models_changed": False, "changes": {}}
    report["fixture_snapshot"] = "private-marker"
    baseline.write_text(json.dumps(report))
    with pytest.raises(SystemExit) as error:
        quality.main(["--compare", str(baseline)])
    output = capsys.readouterr().out
    assert "fixture_snapshot_mismatch" in output and "private-marker" not in output
    assert error.value.code == 2
    provider.embed.side_effect = ModelUnavailable("private-marker")
    with pytest.raises(SystemExit) as error:
        quality.main([])
    assert error.value.code == 1 and "temporary_failure" in capsys.readouterr().out


@pytest.mark.parametrize(
    "state,exc",
    [
        ("empty", None),
        ("invalid", status.store.InvalidSnapshot),
        ("blocked_content", BlockedContent),
    ],
)
def test_missing_or_invalid_catalog_is_not_ready(state, exc, monkeypatch, provider):
    monkeypatch.setattr(
        status.store, "active", Mock(return_value=None, side_effect=exc)
    )
    active, snapshot = status.catalog(None, PROJECT.scope, datetime.now(UTC))
    assert active["state"] == state
    report = status.summarize(PROJECT, active, RUNS, status.probe(provider, snapshot))
    assert report["state"] == "blocked" and not report["search_usable"]
    assert report["next_actions"]


def test_readiness_checks_both_model_roles_and_search_compatibility(provider):
    snapshot = {"embedding_model": "other", "dimensions": 2}
    assert status.probe(provider, snapshot)["search"] == "reindex_required"
    provider.embed.assert_not_called()
    snapshot["embedding_model"] = provider.identity
    provider.select.side_effect = ModelUnavailable("private-marker")
    models = status.probe(provider, snapshot)
    assert models == {"search": "ready", "answer": "unavailable"}
    report = status.summarize(PROJECT, {"state": "verified"}, RUNS, models)
    assert report["state"] == "degraded" and report["search_usable"]
    assert "private-marker" not in json.dumps(report)
    snapshot["dimensions"] = 3
    assert status.probe(provider, snapshot)["search"] == "dimension_mismatch"
    provider.embed.side_effect = ModelUnavailable("private-marker")
    assert status.probe(provider, snapshot)["search"] == "unavailable"


def test_unavailable_status_never_includes_raw_diagnostic(monkeypatch, capsys):
    monkeypatch.setattr(
        status, "current_profile", Mock(side_effect=ValueError("private-marker"))
    )
    with pytest.raises(SystemExit) as error:
        status.main([])
    assert error.value.code == 2
    output = capsys.readouterr()
    assert not output.out and "private-marker" not in output.err


def test_report_rejects_inconsistent_baseline_without_echoing_it(provider):
    report = quality.evaluate(PROJECT, provider)
    previous = report | {
        "cases": report["cases"]
        | {"en.fact": {"passed": True, "outcome": "private-marker"}}
    }
    assert quality.compare(report, previous) == {"warning": "invalid_baseline"}


def test_new_source_success_supersedes_an_old_rebuild_failure():
    runs = {
        "last_success": {"started_at": "2026-01-03", "status": "published"},
        "last_attempt": {"started_at": "2026-01-03", "status": "published"},
        "last_reindex": {"started_at": "2026-01-02", "status": "failed"},
    }
    result = status.summarize(
        PROJECT, {"state": "verified"}, runs, {"search": "ready", "answer": "ready"}
    )
    assert result["state"] == "ready"
    assert result["last_reindex"]["status"] == "failed"
