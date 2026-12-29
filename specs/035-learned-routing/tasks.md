# Verification

- [x] Validate labels, languages, duplicates and unsafe phrases. Build only new phrases. Ignore the cache after a model change.
- [x] Route only above the similarity and margin limits. Never route privacy, action, blocked or read-only requests.
- [x] Forced handlers keep scope, size, digit and field guards. Log kind `routed`.
- [x] `suggest` keeps unanswered questions. `apply` takes only approved rows and restores the file on failure.

Run `TEST_LOCAL_POSTGRES=1 .venv/bin/python -m pytest tests/test_route.py tests/test_categories.py`.

[Specification](spec.md) · [Operator steps](plan.md)
