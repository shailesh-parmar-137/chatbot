# 010 — Conversation, Hindi aur Hinglish

**M07** · Core · Local pilot implemented · 2026-12-21

Visitor apni preferred language mein catalog question pooch sake. Ambiguity ke baad ek option choose karke original question complete kar sake.

[Master spec](../002-chatbot-platform/spec.md) · [Module index](../002-chatbot-platform/modules.md) · [Quality checklist](checklists/requirements.md)

| Boundary | Decision |
|---|---|
| Related modules | M04 entity matching, M05 answers, M08 widget, M14 optional history |
| Master requirements | FR-001, FR-003, FR-006, FR-007 |
| Scope ke bahar | Persistent memory, user profiling, unrelated multi-turn questions aur source text ka unverified translation. |

## User Scenarios & Testing

### User Story 1 — Language preserve karna (P1)

Customer “Vanilla ka daam?”, “वनीला की कीमत?” aur “Vanilla price?” poochta hai.

**Expected outcome** — Har reply ka label appropriate language mein ho. Amount aur product unchanged rahein.

### User Story 2 — Clarification complete karna (P1)

Pehle “Novo ki price?” poocha. Do options mein se Choco select kiya.

**Expected outcome** — Choco ki price aaye. Description dene ya poora sawal repeat karne ki zarurat na pade.

### User Story 3 — Selection cancel karna (P2)

Visitor pending choice ko cancel karke doosra product poochta hai.

**Expected outcome** — Nayi query independent ho aur old choice reuse na ho.

### Edge Cases

- User clarification ke badle naya question pooche toh purana intent apply na ho.
- Snapshot ki date ya project badal jaye toh stale selection ko fresh matching ke liye bheje.

## Requirements

### Functional Requirements

- **FR-001** — Supported explicit language automatic detection se pehle apply ho.
- **FR-002** — Product name, amount, unit aur source meaning language ke saath na badlein.
- **FR-003** — Options ko current question, project aur snapshot tak limit kare.
- **FR-004** — Conversation close ya replacement question ke baad pending context discard kare.

### Key Entities

**Turn** ek sawal aur reply hai. **Pending choice** mein current project, source version, options aur original requested field temporary rehte hain. **Language preference** visitor ki explicit choice ya detected language hai.

## Success Criteria

### Measurable Outcomes

| ID | Acceptance check | Rule |
|---|---|---|
| SC-001 | Teen configured language overrides mein sabhi system prompts selected language mein hon. | FR-001 |
| SC-002 | Ek hi fact ke teen language fixtures mein identical source aur numeric field mile. | FR-002 |
| SC-003 | Do variants dono alag test mein correct price dein. Cross-project aur expired selections reject hon. | FR-003 |
| SC-004 | Close aur reopen, cancel aur new question ke baad zero previous selections aur persistent transcripts hon. | FR-004 |

## Assumptions

English, Hindi aur Roman Hinglish pilot languages hain. Product names aur source excerpt original language mein reh sakte hain. Single-question choice close, cancel ya supersede hone par clear hogi.

[Project rules](../../.specify/memory/constitution.md) apply honge. Local test results [tasks.md](tasks.md) mein hain.
