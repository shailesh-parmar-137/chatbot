# Tasks — Local catalog assistant

## Setup
- [x] T001 Initialize Spec Kit with Codex and record the constitution in .specify/memory/constitution.md
- [x] T002 Define the service dependencies in pyproject.toml and exclude local artifacts in .gitignore

## US1 — Import
- [x] T003 [US1] Test pagination, redirects, filtering and partial failures in tests/test_sync.py
- [x] T004 [US1] Implement staging GET connector and manual sync in app/sync.py
- [x] T005 [US1] Build and atomically publish a local index in app/store.py

## US2 — Grounded answers
- [x] T006 [US2] Test safe answers, ambiguity, unknowns and invalid evidence in tests/test_chat.py
- [x] T007 [US2] Implement local model adapter in app/provider.py
- [x] T008 [US2] Retrieve and validate source-backed responses in app/chat.py

## US3 — Integration
- [x] T009 [US3] Verify API contract and project isolation in tests/test_api.py
- [x] T010 [US3] Implement HTTP service in app/main.py and embeddable UI in widget/
- [x] T011 [US3] Document local operation and verify end to end per quickstart.md

T003–T005 precede T006–T008. Test each journey independently before the full smoke test.

## Verification record
- The staging snapshot contained 16 active products. Seven real local API questions exercised prices, missing data, refusal, disambiguation, listing and model-selected descriptions.
- Widget integration logic was exercised with DOM doubles. Visual browser review, narrow viewport and second-origin embedding remain unverified because the browser host was unavailable.
