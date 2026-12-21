# Phase 007 tasks

- [x] T001 Normalize language, aliases, pack units and conservative spelling corrections.
- [x] T002 Enforce exact identity, field eligibility, ambiguity and conflict rules.
- [x] T003 Validate snapshot-bound follow-up choices in the API and widget.
- [x] T004 Verify isolation, unavailable search and absence of fallback calls.
- [x] T005 Run local regressions and document contracts and limitations.

## Local verification

- SC-001. A rollback-only PostgreSQL fixture isolated foreign, superseded and disabled records with the same name.
- SC-002. English, approved aliases, Hindi transliteration and limited spelling corrections reached the intended record. The saved profile threshold of 0.20 was retained for this pilot.
- SC-003. Unknown variants and missing fields returned unavailable. Synthetic 50 g and 100 g options preserved the price request. Conflicting prices produced no guessed amount. The widget simulation covered stale choices.
- SC-004. Model mismatch and unreadable-index tests returned HTTP 503 with no generation or source requests.

130 Python tests and three simulated widget tests passed. The local smoke test ran nine questions and followed both Novo choices. A separate check exercised 228 g, an unknown 200 g variant and missing pack data. The saved 16-product snapshot stayed unchanged. No staging or production calls were made.
