# Phase 011 tasks

- [x] T001 Add a standalone host example that uses the public script only.
- [x] T002 Restrict panel messaging and keep host focus and styles independent.
- [x] T003 Support accessible mobile interaction, visible pending state and explicit retry.
- [x] T004 Check both allowed origins, denied embedding, request counts and stale responses.
- [x] T005 Document integration and local verification.

## Verification

- SC-001. Chrome received identical answers and citations on ports 8010 and 3001. An unapproved third loopback origin received HTTP 403 with no catalog content. The launcher stayed hidden.
- SC-002. Keyboard navigation reached the launcher, input and source. Escape returned visible focus to the launcher. Mobile touch selected a variant and expanded its source. Checked horizontal overflow at 1200 × 800 and emulated 360 × 700. The example page kept its button style.
- SC-003. A pending double submission made one request. An explicit retry sent one additional request with the same body. Insufficient evidence offered no retry.
- SC-004. Chrome rendered markup in answer and citation fields as text. DOM tests verified that closing aborts the request and a delayed response cannot change the reopened conversation.

222 Python tests, 15 widget tests and the opt-in Chrome suite passed. Local HTTP checks covered eleven questions, two product selections and three language overrides. The 16-product snapshot was unchanged. Only the chatbot repository and local example were used. No business APIs were contacted.
