# 011 — Embeddable chat widget

**M08** · Core · Local pilot implemented · 2026-12-21

Integrator bina host application ke backend ko change kiye local page par chat laga sake. Visitor narrow screen aur keyboard par bhi answer aur source padh sake.

[Master spec](../002-chatbot-platform/spec.md) · [Module index](../002-chatbot-platform/modules.md) · [Quality checklist](checklists/requirements.md)

| Boundary | Decision |
|---|---|
| Related modules | M01 project profile, M05 citations, M07 language, M09 origin controls |
| Master requirements | FR-001, FR-003, FR-006, FR-007, FR-010, FR-011 |
| Scope ke bahar | Existing sites mein installation, live hosting, admin controls, browser mein private credentials aur persistent chats. |

## User Scenarios & Testing

### User Story 1 — Keyboard se question poochna (P1)

Visitor launcher se panel kholta hai, question submit karta hai aur Escape dabata hai.

**Expected outcome** — Input focus, visible waiting indicator, readable answer aur close par launcher focus mile.

### User Story 2 — Retry karna (P1)

Request fail hoti hai aur user retry select karta hai.

**Expected outcome** — Same question ek baar resend ho. Error ko “product nahi mila” na bataya jaye.

### User Story 3 — Dusri local website par embed karna (P2)

Integrator permitted page par wahi project embed karta hai.

**Expected outcome** — Same branding, fact aur source mile. Page ke existing buttons aur text style affected na hon.

### Edge Cases

- Slow response par repeated click duplicate question na bheje.
- Chat close karte waqt late response next conversation mein render na ho.

## Requirements

### Functional Requirements

- **FR-001** — Approved origins hi panel aur project content access karein. Client ko private key ki zarurat na ho.
- **FR-002** — Keyboard, touch aur narrow viewport mein input, options, citations aur close control accessible hon.
- **FR-003** — Pending, insufficient evidence aur service failure alag dikhaye. Retry explicit user action ho.
- **FR-004** — Source text plain safe content ke roop mein render ho aur closed session ka response discard ho.

### Key Entities

**Widget settings** public brand, permitted origin aur enabled prompts hain. **Panel states** closed, ready, waiting, result, choice, unavailable aur retry hain.

## Success Criteria

### Measurable Outcomes

| ID | Acceptance check | Rule |
|---|---|---|
| SC-001 | Do allowed local origins par verified answer aaye. Third unapproved origin ko zero catalog content mile. | FR-001 |
| SC-002 | 360 px width aur desktop par full flow bina horizontal scrolling complete ho. Keyboard focus visible ho. | FR-002 |
| SC-003 | Double-submit se ek request bane. Ek retry par exactly ek additional request bane. | FR-003 |
| SC-004 | Markup sample inert rahe. Panel close karke reopen karne par previous delayed response absent ho. | FR-004 |

## Assumptions

Local pilot mein standalone page aur second permitted local origin use honge. Remote distribution ke liye M19 alag hai.

[Project rules](../../.specify/memory/constitution.md) apply honge. Local test results [tasks.md](tasks.md) mein hain.
