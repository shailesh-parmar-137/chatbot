# 003 — Implementation tasks

- [x] T001 Load and validate server-owned project settings and pass explicit scope through database operations.
- [x] T002 Separate manual synchronization, staging connector and publication.
- [x] T003 Isolate local model selection and separate retrieval from verified responses.
- [x] T004 Preserve the HTTP, widget and offline snapshot entry points.
- [x] T005 Verify offline, private PostgreSQL and local model scenarios. Document limits.

## Verification — 2026-12-21

44 Python tests including isolated PostgreSQL transactions passed. Two widget logic tests passed with simulated DOM. Seven HTTP questions passed using the 16-record local snapshot and Ollama. Model switching was checked with simulated responses. Only Llama 3.2 and EmbeddingGemma were exercised locally. No staging refresh or production access was used.
