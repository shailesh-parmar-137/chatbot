# 019 — Project onboarding, roles aur audit

**M16** · Future · pilot mein disabled · Draft for review · 2026-12-20

Client owner future mein apne projects manage kar sake. Team member ko sirf uski assigned responsibility ka access mile aur important changes review kiye ja sakein.

[Master spec](../002-chatbot-platform/spec.md) · [Module index](../002-chatbot-platform/modules.md) · [Quality checklist](checklists/requirements.md) · [Plan](plan.md) · [Tasks](tasks.md)

| Boundary | Decision |
|---|---|
| Related modules | M01 project lifecycle, M02 manual sync, M09 boundaries, M10 diagnostics |
| Master requirements | FR-001, FR-002, FR-003, FR-010, FR-011 |
| Scope ke bahar | Pilot mein self-service registration, centralized admin console, business admin access aur production credentials. |

## User Scenarios & Testing

### User Story 1 — New project onboard karna (P1)

Owner ek naya draft project banata hai jiski allowed site aur source approval missing hain.

**Expected outcome** — Project draft mein rahe. Visitor ko knowledge access tab tak na mile jab tak required settings approved na hon.

### User Story 2 — Limited operator access (P1)

Assigned operator project A ke liye approved sync start karna chahta hai aur B ke roles change karne ki koshish karta hai.

**Expected outcome** — A ki authorized operation allow ho. B ki request deny ho.

### User Story 3 — Review activity (P2)

Reviewer project ka recent change record kholta hai.

**Expected outcome** — Allowed project ka timestamp, action aur outcome dikhe. Private chat ya token visible na ho.

### Edge Cases

- Last active owner ko remove karne se pehle authorized replacement required ho.
- Access revoke hone ke baad previously open session se naya privileged action reject ho.

## Requirements

### Functional Requirements

- **FR-001** — Owner project activate aur members assign kar sake. Incomplete profile draft rahe.
- **FR-002** — Operator approved refresh kar sake. Reviewer sirf authorized status aur audit summary dekh sake.
- **FR-003** — Role revocation next protected action par apply ho. Last owner protection enforce ho.
- **FR-004** — Privileged action ka minimal project-scoped audit record ho.

### Key Entities

**Membership** tenant, project, role aur active status associate karti hai. **Audit event** authorized actor reference, project, action category, time aur outcome rakhta hai.

## Success Criteria

### Measurable Outcomes

| ID | Acceptance check | Rule |
|---|---|---|
| SC-001 | Incomplete aur complete test profile mein sirf approved complete profile activate ho. | FR-001 |
| SC-002 | Operator role edit, reviewer refresh aur visitor admin access ke teeno attempts deny hon. | FR-002 |
| SC-003 | Open session ka revoked action aur last-owner removal bina replacement ke fail hon. | FR-003 |
| SC-004 | Allowed aur denied actions ke 2 distinct outcomes milen. Private markers aur other-project events zero hon. | FR-004 |

## Assumptions

Proposed roles owner, operator aur reviewer hain. Identity verification, audit retention aur role grants activation se pehle approve honge. Abhi dashboard disabled hai.

Is proposal ko synthetic examples ke saath review karein. Activation, extra permissions aur data retention ke liye separate approval chahiye.
