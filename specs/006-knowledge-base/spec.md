# 006 — Knowledge base aur snapshot lifecycle

**M03** · Core · Local pilot implemented · 2026-12-21

Knowledge operator refresh kar sake bina visitor ko adhoora ya stale mixed answer dikhaye. Har published fact ko uske original approved record tak trace kiya ja sake.

[Master spec](../002-chatbot-platform/spec.md) · [Module index](../002-chatbot-platform/modules.md) · [Quality checklist](checklists/requirements.md)

| Boundary | Decision |
|---|---|
| Related modules | M02 import, M04 retrieval, M06 embedding identity, M10 operations |
| Master requirements | FR-001, FR-003, FR-004, FR-005, FR-008 |
| Scope ke bahar | Business records edit karna, automatic rollback, permanent chat memory aur cross-project index sharing. |

## User Scenarios & Testing

### User Story 1 — Complete copy publish karna (P1)

Operator teen approved records import karta hai. Ek description lambi hai.

**Expected outcome** — Description ke har searchable part mein same record ka reference rahe. Count teen products ka rahe.

### User Story 2 — Broken refresh handle karna (P1)

Copy A active hai. Copy B mein zero records ya missing search vectors hain.

**Expected outcome** — B reject ho. A ki date aur results pehle jaise rahein.

### User Story 3 — Removed records hatana (P2)

Next valid copy mein product X removed hai aur Y ki price updated hai.

**Expected outcome** — Naye questions mein X absent ho aur Y ka naya fact dikhe.

### Edge Cases

- Pehle import ke failure par setup unavailable dikhe, empty catalog ka misleading message nahi.
- Do refresh overlap hon toh purana run naye successful run ko overwrite na kare.

## Requirements

### Functional Requirements

- **FR-001** — Cleanup formatting hata sake par amount, unit, negation aur source location preserve kare.
- **FR-002** — Har indexed part ke paas project, source record, version aur compatible embedding identity ho.
- **FR-003** — Publication sirf complete aur verified copy ki ek baar ho.
- **FR-004** — Duplicate identity, corrupt data ya partial search index last usable copy ko replace na kare.
- **FR-005** — Active version corrupt ho toh operator ko recovery guidance mile aur affected search ruk jaye.

### Key Entities

**Record** project aur source ke andar unique hai. **Passage** record ka source-linked hissa hai. **Snapshot** records, search identity, version, publication time aur counts ko ek saath rakhta hai.

## Success Criteria

### Measurable Outcomes

| ID | Acceptance check | Rule |
|---|---|---|
| SC-001 | Formatted “not available”, “50 g” aur “₹12.50” fixtures mein teenon meanings unchanged rahein. | FR-001 |
| SC-002 | Ten passages ke fixture mein 10 valid source references hon. Ek missing ho toh publish reject ho. | FR-002 |
| SC-003 | Refresh ke dauran aur baad mein sampled answers sirf A ya sirf B se hon. Zero mixed answers hon. | FR-003 |
| SC-004 | Teen invalid runs ke baad active version, record count aur source date same rahein. | FR-004 |
| SC-005 | Corrupt active copy ke saath zero guessed answers aur zero live source reads hon. | FR-005 |

## Assumptions

[Architecture decision](../003-core-architecture/spec.md) ke mutabik chatbot ke local PostgreSQL database mein pgvector embeddings ko project, snapshot, source passage aur search model ki identity ke saath store karenge. Nayi copy ke saare records aur embeddings validate hone ke baad hi woh active hogi.

Pilot mein last successful snapshot local rahega. Older copies chat ke liye searchable nahi hongi. Long-term archival policy future decision hai.

[Project rules](../../.specify/memory/constitution.md) apply honge. Local test results [tasks.md](tasks.md) mein hain.
