# 016 — Documents, files aur CMS knowledge

**M13** · Public staging CMS active · PDF and CSV disabled · Draft for review · 2026-12-20

Operator approved PDF, CSV aur published CMS content se searchable knowledge prepare kar sake. Visitor answer se original page, row ya section tak pahunch sake.

[Master spec](../002-chatbot-platform/spec.md) · [Module index](../002-chatbot-platform/modules.md) · [Quality checklist](checklists/requirements.md) · [Plan](plan.md) · [Tasks](tasks.md)

| Boundary | Decision |
|---|---|
| Related modules | M02 import controls, M03 passages, M04 search, M05 citations, M09 privacy |
| Master requirements | FR-001, FR-002, FR-003, FR-004, FR-005, FR-006, FR-011 |
| Scope ke bahar | Open web crawling, arbitrary links, visitor uploads, automatic OCR, executable attachments aur production publishing. |

## User Scenarios & Testing

### User Story 1 — PDF answer verify karna (P1)

Operator sample guide import karta hai. Answer sirf page 7 par hai.

**Expected outcome** — Citation mein guide ka title, revision aur page 7 mile. Nearby page ko source na dikhaye.

### User Story 2 — Bad document reject karna (P1)

Ek valid batch ke baad unreadable ya unapproved document diya jata hai.

**Expected outcome** — Last successful copy available rahe. Failed item ka safe reason operator ko mile.

### User Story 3 — Content replace karna (P2)

CMS page ka naya approved revision purane paragraph ko remove karta hai.

**Expected outcome** — Successful refresh ke baad deleted passage search aur suggestions se hat jaye.

### Edge Cases

- CSV header badalne ya required column missing hone par affected batch reject kare.
- PDF mein usable text na ho toh unverified summary na banaye. Clear unsupported status mile.

## Requirements

### Functional Requirements

- **FR-001** — Sirf enabled project ka authorized operator permitted inputs import kar sake.
- **FR-002** — Har supported format ki source location aur revision preserve ho.
- **FR-003** — Private columns, hidden drafts aur embedded commands answer context mein authority na paayein.
- **FR-004** — Incomplete extraction ya invalid batch previous valid snapshot ko replace na kare.

### Key Entities

**Document** source identity, approved revision aur visibility rakhta hai. **Passage** text ke saath page, stable row key ya section reference preserve karta hai. **Import report** accepted aur rejected item counts dikhata hai.

## Success Criteria

### Measurable Outcomes

| ID | Acceptance check | Rule |
|---|---|---|
| SC-001 | Disabled project, visitor upload aur unapproved destination mein zero imports ya outbound calls hon. | FR-001 |
| SC-002 | PDF page, CSV row key aur CMS heading ke 3 expected references exact milen. | FR-002 |
| SC-003 | Private marker aur draft text zero baar dikhein. Embedded command par zero actions hon. | FR-003 |
| SC-004 | Unreadable file aur missing header par publication count zero ho. Valid revision update par old text absent ho. | FR-004 |

## Assumptions

Formats, file limits, fields aur sources enable karne se pehle approve honge. Pilot mein fixed public CMS pages enabled hain. File imports disabled hain. Example files synthetic hain.

Is proposal ko synthetic examples ke saath review karein. Activation, extra permissions aur data retention ke liye separate approval chahiye.
