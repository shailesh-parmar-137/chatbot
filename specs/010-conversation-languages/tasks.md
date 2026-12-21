# Phase 010 tasks

- [x] T001 Resolve explicit and automatic languages consistently and preserve evidence.
- [x] T002 Bind each offered selection to its request and approved source version.
- [x] T003 Localize panel controls and handle choice cancellation, replacement and close.
- [x] T004 Verify language, selection, invalidation and delayed responses.
- [x] T005 Update operator instructions and the public HTTP contract.

## Verification

- SC-001. Explicit English, Hindi and Hinglish settings took priority for answers, clarification, unavailable and conflicting evidence. The panel tests also covered waiting, failure, retry and access denial.
- SC-002. Three language fixtures kept identical citations, names, prices and units. Localhost returned the same Novo Vanilla starting price and product in each language.
- SC-003. Both Novo variants resolved to their own price. Tests rejected changes to question, language, slug, project, tenant, revision or snapshot. A valid option expired when the catalog changed.
- SC-004. Selection, cancel, replacement, language change and close retired the previous controls. Close cleared the draft and messages. A delayed denial from a previous request did not affect a reopened chat.

214 Python tests and 12 widget tests passed. Local HTTP checks covered eleven questions, two product selections and three language overrides. Headless Chrome verified the panel at 1152 × 800 and an emulated 360 × 700 viewport. The 16-product snapshot was unchanged. No staging or production API was contacted.
