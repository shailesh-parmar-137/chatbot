# 003 — Reusable chatbot core

**Platform** · Shared architecture · Draft for review · 2026-12-20

Platform owner ek hi chatbot core ko alag businesses ke liye use kar sake. Branding, data format aur model badalne par visitor ke access aur answer verification ke rules same rahein.

[Master spec](../002-chatbot-platform/spec.md) · [Module index](../002-chatbot-platform/modules.md) · [Quality checklist](checklists/requirements.md)

| Boundary | Decision |
|---|---|
| Related modules | M01–M11 shared boundaries, M12–M19 extensions |
| Master requirements | FR-001, FR-002, FR-004, FR-005, FR-008, FR-009, FR-010, FR-011, FR-012 |
| Scope ke bahar | Live deployment, customer onboarding portal, billing aur source data edits. |

## User Scenarios & Testing

### User Story 1 — Project ke hisaab se configure karna (P1)

Integrator test site B par alag branding aur same record number ka alag fact set karta hai.

**Expected outcome** — A ka widget, result aur citation unchanged rahein. B ko sirf B ka content dikhe.

### User Story 2 — Import aur chat independent rakhna (P1)

Operator ek valid import ke baad source disconnect karta hai. Visitor us copy se ek fact poochta hai.

**Expected outcome** — Last successful date ke saath answer mile. Source par koi nayi request na jaye.

### User Story 3 — Optional module band karna (P2)

Operator test project se FAQ access hata deta hai, jabki product catalog active hai.

**Expected outcome** — FAQ suggestions aur evidence hat jaayein. Catalog price query same result de.

### Edge Cases

- Agar project deactivate ho jab answer ban raha ho toh delivery se pehle permission dobara check ho.
- Import ke beech active version badle toh ek answer mein versions mix na hon.

## Requirements

### Functional Requirements

- **FR-001** — Project resolve hone ke baad hi enabled capabilities, models aur allowed content choose hon.
- **FR-002** — Import ka flow approved source se validation aur publication tak ho. Chat ka flow project check se retrieval, evidence verification aur response tak ho.
- **FR-003** — Connector, index storage, model aur widget badalne par project ka data scope aur answer rules preserve hon.
- **FR-004** — Module enable karne ke liye uski spec, project permission aur required dependencies identify hon.
- **FR-005** — Core safety ya access policy unavailable ho toh request roke. Optional feature fail hone par independent flows chalte rahein.

### Key Entities

**Project profile** permissions aur branding set karta hai. **Knowledge snapshot** approved records ki dated copy hai. **Evidence** usi copy ka verified hissa hai. **Capability** project ke liye allowed feature hai.

## Success Criteria

### Measurable Outcomes

| ID | Acceptance check | Rule |
|---|---|---|
| SC-001 | Do projects mein same question ke 2 alag expected answers hon. Unknown project ko zero results milein. | FR-001 |
| SC-002 | Ek sync failure ke baad 3 supported questions purani copy se sahi answer dein. Chat ke time zero business calls hon. | FR-002 |
| SC-003 | Do equivalent test sources aur do approved answer models ke combinations mein same exact price aur provenance mile. | FR-003 |
| SC-004 | Missing dependency wale module ko enable karne par reason mile. Baaki enabled modules unchanged rahein. | FR-004 |
| SC-005 | Policy failure mein zero answers release hon. FAQ failure mein verified catalog answer mile. | FR-005 |

## Assumptions

Har project ka ek approved profile aur ek active knowledge version hoga. Pilot settings [project profile](../002-chatbot-platform/projects/winkies.md) mein hain.

[Project rules](../../.specify/memory/constitution.md) apply honge. Acceptance checks proposed hain, runtime results nahi.
