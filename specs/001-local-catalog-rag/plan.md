# Implementation Plan — Local catalog assistant

## Technical Context
Python 3.12, uv, FastAPI, HTTPX, embedded Chroma, Ollama and a browser-native widget. Small catalog, CPU-compatible, single local operator. Separate service under rag-chatbot. No parent environment files.

## Constitution Check
- I and V — app/sync.py alone owns the pinned GET routes. Build a fresh local index and atomically replace the active pointer only on success.
- II — app/chat.py ranks vectors and checks product terms. Resolve exact values from records. For descriptions constrain the provider to evidence selection and validate its output.
- III — app/provider.py pins loopback and local model names. No web tools. Disable telemetry and remote embedding functions.
- IV — app/main.py serves the contract and widget. Single deployment per project with isolated storage and a fixed server-side project identity.

## Delivery sequence
1. Check the staging envelope and import contract. Write failed-sync and filtering tests.
2. Implement normalization and snapshot creation. Validate offline retrieval with deterministic provider doubles.
3. Add the local provider, field validation, language handling, source citations and abstention paths.
4. Exercise the API and widget with the actual local models. Document limitations and how to refresh.

## Edge cases
Unverified TLS, unexpected redirects, duplicate slugs, missing model, changed embedding identity, index corruption, invalid model selection, absent product facts and prompt injection all fail closed. A refresh can be retried manually.
