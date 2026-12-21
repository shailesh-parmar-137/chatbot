# 008 — Verified answers aur citations

**M05** · Core · Local pilot implemented · 2026-12-21

Customer ko sirf woh claim mile jo approved evidence se check ho sake. Answer dekhkar use product, source aur data ki date samajh aaye.

[Master spec](../002-chatbot-platform/spec.md) · [Module index](../002-chatbot-platform/modules.md) · [Quality checklist](checklists/requirements.md)

| Boundary | Decision |
|---|---|
| Related modules | M03 source version, M04 evidence, M06 generation, M07 language |
| Master requirements | FR-001, FR-005, FR-006, FR-007, FR-009 |
| Scope ke bahar | Free-form general knowledge, order promises, unsourced recommendations aur external links fetch karna. |

## User Scenarios & Testing

### User Story 1 — Exact fact return karna (P1)

Customer price poochta hai. Source mein starting price ₹150 hai.

**Expected outcome** — Starting qualifier aur amount same rahein. Visitor ko current offer ka impression na mile.

### User Story 2 — Unsupported answer reject karna (P1)

Model retrieved text ke bahar sentence ya invalid excerpt number deta hai.

**Expected outcome** — Unverified sentence display na ho. Safe unavailable response mile.

### User Story 3 — Conflicting sources samjhana (P2)

Do equally valid records same fact ke alag numbers dete hain.

**Expected outcome** — Visitor ko conflict message mile. System randomly value ya average choose na kare.

### Edge Cases

- Ek hi request ke do facts mein se ek missing ho toh verified hissa alag dikhaye aur missing hissa explicitly bataye.
- Citation stale ya wrong project ki ho toh claim ko suppress kare.

## Requirements

### Functional Requirements

- **FR-001** — Har factual sentence ko retrieved record aur uske approved source reference se support hona chahiye.
- **FR-002** — Price, unit, negation aur qualifiers verbatim meaning preserve karein.
- **FR-003** — Evidence missing, insufficient ya unresolved conflict mein answer generation skip kare.
- **FR-004** — Model output ko allowed evidence se verify karke hi release kare.

### Key Entities

**Fact** record ki value, unit aur qualifier hai. **Citation** project-approved display name, record reference aur snapshot date hai. **Outcome** answer, clarification, unavailable ya temporary failure ho sakta hai.

## Success Criteria

### Measurable Outcomes

| ID | Acceptance check | Rule |
|---|---|---|
| SC-001 | 5 sample answers ke sabhi claims ko corresponding record aur version se trace kar sakein. | FR-001 |
| SC-002 | ₹150 se shuru, 50 g aur “contains no added sugar” examples mein koi unsupported conversion ya inference na ho. | FR-002 |
| SC-003 | Teen insufficient-evidence fixtures mein zero generation calls aur zero fabricated citations hon. | FR-003 |
| SC-004 | Invalid selection, unrelated excerpt aur unsupported price teeno reject hon. Valid selection original text dikhaye. | FR-004 |

## Assumptions

Pilot mein factual text original approved excerpt se aayega. Product reference mein slug aur snapshot time rahega. Numeric values ko rewrite karna zaroori nahi hai.

[Project rules](../../.specify/memory/constitution.md) apply honge. Local test results [tasks.md](tasks.md) mein hain.
