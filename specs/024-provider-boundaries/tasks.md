# 024 — Work and verification

[Spec](spec.md) · [Plan](plan.md) · [Tasks](tasks.md) · [Roadmap](../002-chatbot-platform/roadmap.md)

- [x] T001 · FR-001 · Specify independent embedding, understanding and constrained answer interfaces in app/provider.py.
- [x] T002 · FR-002 · Check model identity and dimensions on load and during use. Return reindex or retrain guidance.
- [x] T003 · FR-003 · Keep provider selection server-side. Cover unknown models and off-host redirects.
- [x] T004 · FR-004 · Exercise two offline implementations, unavailable service, and rollback to the prior model.

## Evidence (22 December 2026)

- T002 · Search identity aur dimensions use ke time chat, status aur `python -m app.models` mein check hote hain (mismatch par answer nahi). Intent model ab `intent.state()` se `missing`, `invalid`, `dataset_changed` ya `embedding_changed` batata hai. `python -m app.status` aur `app.models` retrain command dikhate hain. Stale classifier conversation turn mein kabhi use nahi hota.
- T004 · [test_provider_boundary.py](../../tests/test_provider_boundary.py): do alag offline implementations par identical sources, citations, amounts aur units. Changed digest par `ReindexRequired` aur zero embed/answer calls. Transport failure par ek hi provider, koi retry ya fallback nahi. Purane model par wapas aane par wahi answers aur wahi snapshot.
- Limit: real Ollama par sirf `llama3.2` installed hai, to do-implementation test fake providers se hua.

## Evidence required

Compare sources, permissions, amounts and units on identical fixtures. Simulate a changed digest and transport failure. Restore the previous local model choice and check the old snapshot.

[Local verification, limitations and repeatable checks](../002-chatbot-platform/results.md)
