# Phase 009 tasks

- [x] T001 Validate approved roles and resolve local model versions.
- [x] T002 Check search compatibility and reject unsafe inference results.
- [x] T003 Add read-only model inspection and an explicit offline rebuild.
- [x] T004 Verify model switches, failure handling and atomic publication.
- [x] T005 Document local operation and run the verification suite.

## Verification

- SC-001. Unapproved providers, cloud tags, swapped roles and visitor destinations were rejected before inference.
- SC-002. Simulated Llama and Qwen selections against one PostgreSQL fixture preserved the exact price, snapshot and citations. Both selected the verified excerpt. No additional import ran.
- SC-003. A changed embedding digest blocked search before inference. A local rebuild restored the same answer with the original source date. A repeat rebuild did nothing. Failed embedding and concurrent publication preserved the active copy.
- SC-004. Missing tags, remote tags, redirects, timeouts, tag changes, incomplete responses and malformed outputs failed safely. A valid abstention remained distinct from a technical failure.

205 Python tests and three simulated widget tests passed. The local preview passed eleven questions and two product choices with EmbeddingGemma and Llama 3.2. Qwen was absent on this machine. Selecting it for a separate process preserved the verified price and blocked description selection. No model was downloaded.

Migration 005 was applied only to the private chatbot database. Rebuild tests used synthetic records in rollback transactions. The existing 16-product snapshot remained unchanged. No staging or production request was made.
