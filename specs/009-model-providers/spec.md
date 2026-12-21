# 009 — Local models aur provider selection

**M06** · Core · Local pilot implemented · 2026-12-21

Operator search aur answer ke liye models independent choose kar sake. Model unavailable hone par chatbot silently doosri service par data na bheje.

[Master spec](../002-chatbot-platform/spec.md) · [Module index](../002-chatbot-platform/modules.md) · [Quality checklist](checklists/requirements.md)

| Boundary | Decision |
|---|---|
| Related modules | M03 index metadata, M04 search, M05 generation, M10 readiness |
| Master requirements | FR-003, FR-005, FR-008, FR-009, FR-010 |
| Scope ke bahar | Cloud requests, visitor-supplied endpoints, automatic downloads, model training aur fine-tuning. |

## User Scenarios & Testing

### User Story 1 — Answer model change karna (P1)

Operator existing snapshot ke saath compatible local answer model B choose karta hai.

**Expected outcome** — Data reimport ki zarurat na ho. Exact price aur source identity same rahein.

### User Story 2 — Embedding model change karna (P1)

Search model ka version badalta hai par stored vectors old version ke hain.

**Expected outcome** — Affected search ruk jaye aur operator ko local index dobara banane ka clear message mile.

### User Story 3 — Offline failure handle karna (P2)

Answer model required hai lekin machine par installed nahi hai.

**Expected outcome** — Temporary failure dikhe. User message kisi external endpoint par na jaye.

### Edge Cases

- Same model name par version badle toh search compatibility dobara verify ho.
- Answer model fail ho par independently verified numeric answer bina generation available ho toh woh dikh sakta hai.

## Requirements

### Functional Requirements

- **FR-001** — Approved local models apni allowed role mein hi use hon. Visitor override reject ho.
- **FR-002** — Compatible answer-only switch par stored knowledge reuse ho.
- **FR-003** — Search model aur snapshot identity match hona mandatory ho.
- **FR-004** — Timeout, malformed result ya missing model par safe local failure mile.

### Key Entities

**Search model** text ka searchable representation banata hai. **Answer model** approved evidence mein se answer select karta hai. **Model identity** mein provider, role, model name aur exact version shamil hain.

## Success Criteria

### Measurable Outcomes

| ID | Acceptance check | Rule |
|---|---|---|
| SC-001 | Unlisted provider, cloud tag aur visitor-supplied destination ke 3 attempts mein zero inference requests hon. | FR-001 |
| SC-002 | Do approved local answer models ke beech switch par zero source refresh aur unchanged verified amount ho. | FR-002 |
| SC-003 | Changed version block ho. Compatible rebuilt copy ke baad same fixture se search resume ho. | FR-003 |
| SC-004 | Har case mein zero external calls, automatic installs ya unverified answers hon. | FR-004 |

## Assumptions

Pilot mein local Ollama use hoga. EmbeddingGemma aur Llama 3.2 current examples hain. Additional local models compatibility review ke baad choose ho sakte hain.

[Project rules](../../.specify/memory/constitution.md) apply honge. Local test results [tasks.md](tasks.md) mein hain.
