# 007 — RAG search aur evidence retrieval

**M04** · Core · Local pilot implemented · 2026-12-21

Visitor alag wording mein pooche tab bhi relevant record mile. Sirf similar naam hone se kisi doosre product ka fact return na ho.

[Master spec](../002-chatbot-platform/spec.md) · [Module index](../002-chatbot-platform/modules.md) · [Quality checklist](checklists/requirements.md)

| Boundary | Decision |
|---|---|
| Related modules | M01 scope, M03 snapshot, M05 answer, M06 embeddings, M11 catalog |
| Master requirements | FR-001, FR-004, FR-005, FR-006, FR-007, FR-008, FR-011 |
| Scope ke bahar | Final answer likhna, internet search, cross-project retrieval aur unsupported products suggest karna. |

## User Scenarios & Testing

### User Story 1 — Equivalent names samajhna (P1)

Ek approved alias, original name aur Hindi transliteration se same pack poocha jata hai.

**Expected outcome** — Teenon requests same eligible record ko identify karein.

### User Story 2 — Nearby result reject karna (P1)

Catalog mein vanilla hai, customer mango variant poochta hai.

**Expected outcome** — Weak ya unrelated candidate answer model tak na jaye.

### User Story 3 — Ambiguous product narrow karna (P2)

Do sizes ke liye same product name aur alag prices hain.

**Expected outcome** — Size ke distinct choices milein. Selected size ka hi evidence return ho.

### Edge Cases

- Exact product ke record mein fact missing ho toh similar product se missing field fill na ho.
- Same name ki do records mein conflicting fact ho toh ambiguity ya conflict signal mile.

## Requirements

### Functional Requirements

- **FR-001** — Ranking se pehle approved project, active snapshot aur enabled sources ki eligibility enforce ho.
- **FR-002** — Exact identity aur approved aliases ko respect kare. Variant aur requested field preserve hon.
- **FR-003** — Evidence absent, ambiguous aur conflicting situations distinct outcomes dein.
- **FR-004** — Search model incompatible ya index unreadable ho toh technical unavailability return ho.

### Key Entities

**Query** mein language, requested fact aur identifying terms hain. **Candidate** eligible record hai. **Evidence set** mein matching passages, source identity aur selection ka reason hai.

## Success Criteria

### Measurable Outcomes

| ID | Acceptance check | Rule |
|---|---|---|
| SC-001 | Same title ke disabled, old aur foreign records ki 3 fixtures mein zero ineligible matches hon. | FR-001 |
| SC-002 | Original, alias aur transliterated query har baar expected record aur field tak pahunchti ho. | FR-002 |
| SC-003 | Unknown flavor, two sizes aur inconsistent prices ko respectively no match, choose aur conflict mile. | FR-003 |
| SC-004 | Dono failures mein zero answer generation aur zero direct business lookups hon. | FR-004 |

## Assumptions

[Architecture decision](../003-core-architecture/spec.md) ke mutabik pgvector search sirf chatbot ke local PostgreSQL database mein hogi. Sirf authorized project ke active snapshot aur compatible search model ki embeddings eligible hongi. Search unavailable ho toh Laravel database, staging API ya cloud se fallback answer nahi liya jayega.

Har domain apne aliases aur allowed fields define karega. Similarity cutoff evaluation set se decide hoga. Koi universal threshold assume nahi kiya gaya.

[Project rules](../../.specify/memory/constitution.md) apply honge. Local test results [tasks.md](tasks.md) mein hain.
