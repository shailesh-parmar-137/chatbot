# Phase 013 tasks

- [x] T001 Separate active copy, successful refresh, last attempt and model status.
- [x] T002 Exercise six synthetic scenarios in three languages.
- [x] T003 Compare model runs and reject incompatible or unsafe baselines.
- [x] T004 Keep operator diagnostics private and verify negative cases.
- [x] T005 Run the local suite and document commands and limits.

## Verification

- SC-001. A successful synthetic import followed by eleven failed attempts retained its active count and source date. A later failed rebuild was shown separately. The operator transaction was read-only and repeatable read.
- SC-002. Llama 3.2 and EmbeddingGemma passed all 18 synthetic cases. An intentionally incorrect price failed only the affected case. Missing citations, unsupported text and a disabled source guard failed their respective tests.
- SC-003. Repeated runs on the same synthetic snapshot had zero outcome changes. Selecting the absent Qwen tag for one process produced three expected temporary failures on cases requiring description selection. The other 15 passed. Mismatched snapshots and inconsistent baselines triggered warnings.
- SC-004. Foreign runs and synthetic private markers were absent from reports. Public operator paths returned 404. Visitor errors omitted operator guidance.

282 Python tests, 16 widget tests and the Chrome suite passed. The local pilot reported 16 verified products and 16 passages, with both models ready. Eleven localhost questions, two choices and three language overrides passed. No staging or production API was contacted. Synthetic results cover the fixed cases only.
