# 004 — Tenant aur project management

**M01** · Core · Local pilot implemented · 2026-12-21

Operator ek client ki sites ko alag workspaces mein rakh sake. Visitor ko hamesha sahi brand aur usi site ke approved facts dikhne chahiye.

[Master spec](../002-chatbot-platform/spec.md) · [Module index](../002-chatbot-platform/modules.md) · [Quality checklist](checklists/requirements.md)

| Boundary | Decision |
|---|---|
| Related modules | M08 widget, M09 permissions, M16 future administration |
| Master requirements | FR-001, FR-003, FR-010, FR-011 |
| Scope ke bahar | Public signup, account payments, active second client aur self-service role changes. |

## User Scenarios & Testing

### User Story 1 — Approved site kholna (P1)

Visitor pehli baar project A ki permitted site par widget kholta hai.

**Expected outcome** — Sirf A ki branding, supported languages aur enabled suggestions load hon.

### User Story 2 — Invalid identity rokna (P1)

Visitor A ki site par public project name B bhejta hai ya naam blank rakhta hai.

**Expected outcome** — Generic denial mile. B exist karta hai ya nahi, iska indication na ho.

### User Story 3 — Profile update karna (P2)

Operator A ka theme badalta hai aur ek module disable karta hai.

**Expected outcome** — Naye session mein updated theme aur features dikhein. B ke settings unaffected rahein.

### Edge Cases

- Ek tenant ki do sites ke same slug ko bhi alag scope mile.
- Project disable hone ke baad khula widget purana answer dobara fetch na kar sake.

## Requirements

### Functional Requirements

- **FR-001** — Tenant aur project dono ki server-approved association har operation mein required ho.
- **FR-002** — Sirf operator valid profile activate kar sake. Incomplete edit pehle se working profile ko replace na kare.
- **FR-003** — Allowed sites aur project permissions dono verify hon. Public ID akela access proof nahi hai.
- **FR-004** — Disabled project ki knowledge, previous suggestions aur saved choices inaccessible rahein.
- **FR-005** — [Shared database](../003-core-architecture/spec.md) mein project ka har record apne tenant aur project ki valid pair se linked ho. Import, retrieval aur cache lookup sirf backend se verified pair use karein. Missing ya mismatched pair par access deny ho.

### Key Entities

**Tenant** client organization hai. **Project** ek site ka workspace hai. **Profile** allowed origins, sources, languages, branding, models aur enabled features ki approved list hai.

## Success Criteria

### Measurable Outcomes

| ID | Acceptance check | Rule |
|---|---|---|
| SC-001 | Same record ID ke saath do tenants aur ek tenant ke do projects test karo. Zero mixed citations hon. | FR-001 |
| SC-002 | Required source permission missing ho toh save reject ho aur previous version unchanged rahe. | FR-002 |
| SC-003 | Wrong host, missing identity aur altered identifier ke 3 attempts mein zero content mile. | FR-003 |
| SC-004 | Disable ke baad open aur fresh widget dono mein koi naya project result na aaye. | FR-004 |
| SC-005 | Same product ID ke saath A/P1, A/P2 aur B/P1 mein teen alag prices rakho. Har query mein sirf apni price aur source mile. Missing scope aur galat tenant-project pair par zero reads aur zero writes hon. | FR-005 |

## Assumptions

Pilot mein sirf ek authorized operator aur ek project hoga. Doosre projects isolation test ke fictional examples hain.

[Project rules](../../.specify/memory/constitution.md) apply honge. Local test results [tasks.md](tasks.md) mein hain.
