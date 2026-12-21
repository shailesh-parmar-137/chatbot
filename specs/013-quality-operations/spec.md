# 013 — Quality checks aur operator status

**M10** · Core · Local pilot implemented · 2026-12-21

Operator samajh sake ki chatbot ke paas kaunsa data hai, last refresh kab hua aur answer kyun unavailable hai. Reviewer model badalne se pehle aur baad mein quality compare kar sake.

[Master spec](../002-chatbot-platform/spec.md) · [Module index](../002-chatbot-platform/modules.md) · [Quality checklist](checklists/requirements.md)

| Boundary | Decision |
|---|---|
| Related modules | M02 sync result, M03 snapshots, M04 retrieval, M05 evidence, M06 availability |
| Master requirements | FR-001, FR-003, FR-004, FR-005, FR-006, FR-008, FR-009 |
| Scope ke bahar | Persistent user analytics, real conversation logs, remote monitoring aur automatic repair. |

## User Scenarios & Testing

### User Story 1 — Health samajhna (P1)

Operator empty installation, ready snapshot aur failed last refresh compare karta hai.

**Expected outcome** — Har state mein usable data, last success aur next safe action clear ho.

### User Story 2 — Regression detect karna (P1)

Reviewer known fixture ki expected price jaan-boojhkar galat set karta hai.

**Expected outcome** — Affected case fail ho. Summary mein exact fact mismatch aur case ID mile.

### User Story 3 — False answer aur outage alag karna (P2)

Ek unknown product query aur ek model outage simulate kiya jata hai.

**Expected outcome** — Pehla no evidence aur doosra temporary failure report ho.

### Edge Cases

- Successful copy available reh sakti hai jab latest sync failed ho. Dono status alag dikhayein.
- Service chalne ko model aur snapshot ready hone ka proof na maana jaye.

## Requirements

### Functional Requirements

- **FR-001** — Operator status last success aur last attempt ko separate rakhe.
- **FR-002** — Evaluation mein supported fact, no match, missing field, ambiguity, refusal aur source mismatch cover hon.
- **FR-003** — Model change compare karte waqt same fixtures aur snapshot identity use ho.
- **FR-004** — Reports mein sirf project-scoped counts aur safe diagnostic labels hon.

### Key Entities

**Status** mein project, snapshot date, active count, last attempt aur model readiness hain. **Evaluation case** synthetic sawal, expected outcome, source aur allowed fact define karta hai.

## Success Criteria

### Measurable Outcomes

| ID | Acceptance check | Rule |
|---|---|---|
| SC-001 | Success A ke baad failed B mein active count aur date A ke hon, failure B ka ho. | FR-001 |
| SC-002 | 6 case types ko 3 supported languages mein test karne par 18 outcomes record hon. Galat fact ya missing citation pass na ho. | FR-002 |
| SC-003 | Same cases ke do runs mein changed outcomes case-wise dikh sakein. Mismatched snapshot par warning mile. | FR-003 |
| SC-004 | Foreign project aur synthetic private marker ke zero mentions hon. Visitor ko operator diagnostics na milen. | FR-004 |

## Assumptions

Tests ka reference synthetic fixture hoga. Operator-only diagnostics aur visitor ke short messages alag honge. First release ke liye zero unsupported facts acceptance target hai.

[Project rules](../../.specify/memory/constitution.md) apply honge. Local test results [tasks.md](tasks.md) mein hain.
