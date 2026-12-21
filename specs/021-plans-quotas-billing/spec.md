# 021 — SaaS plans, quotas aur billing

**M18** · Future · pilot mein disabled · Draft for review · 2026-12-20

Future tenant owner apni included usage, remaining allowance aur proposed plan change ka impact samajh sake. Usage calculation customer-facing figures se reconcile ho.

[Master spec](../002-chatbot-platform/spec.md) · [Module index](../002-chatbot-platform/modules.md) · [Quality checklist](checklists/requirements.md) · [Plan](plan.md) · [Tasks](tasks.md)

| Boundary | Decision |
|---|---|
| Related modules | M01 tenant, M10 usage, M16 roles, M17 aggregate reports |
| Master requirements | FR-001, FR-003, FR-010, FR-011 |
| Scope ke bahar | Real payment collection, bank details, invoicing provider integration, automatic charging, pricing commitments aur pilot mein limits. |

## User Scenarios & Testing

### User Story 1 — Allowance check karna (P1)

Mock plan mein 10 answers included hain aur customer ko 8 successful answers mile hain.

**Expected outcome** — Owner ko 8 used, 2 remaining aur reset time dikhe.

### User Story 2 — Limit enforce karna (P1)

Available units zero hain aur visitor naya sawal bhejta hai.

**Expected outcome** — Clear usage limit message mile. Request charge ya unapproved overage na bane.

### User Story 3 — Plan change preview (P2)

Owner next period ka proposed plan dekhta hai aur cancel karta hai.

**Expected outcome** — Current plan unchanged rahe. Koi subscription ya payment action na ho.

### Edge Cases

- Period boundary par same request dono periods mein count na ho.
- Last available unit par simultaneous requests mein allowance negative na ho. Service failure pe reserved unit release ho.

## Requirements

### Functional Requirements

- **FR-001** — Count unique answered requests only. Duplicate, error, clarification aur no-evidence responses exclude hon.
- **FR-002** — Usage tenant aur active period tak scoped ho. Disabled mode pilot access ko restrict na kare.
- **FR-003** — Limit cross hone par automatic purchase na ho. Final unit sirf ek eligible answer ko mile.
- **FR-004** — Owner-only preview effective date, unit, limit aur expected change dikhaye. Mock statement totals reconcile hon.

### Key Entities

**Plan** allowed features aur quota define karta hai. **Subscription** tenant, effective period aur active plan ka relation hai. **Usage entry** ek eligible request ka reference hai. **Statement** period aur usage summary hai.

## Success Criteria

### Measurable Outcomes

| ID | Acceptance check | Rule |
|---|---|---|
| SC-001 | Ek success ke saath ek duplicate aur teeno excluded statuses se total 1 unit bane. | FR-001 |
| SC-002 | Do test tenants ke balances independent hon. New period mein ek new answer sirf usi period mein count ho. | FR-002 |
| SC-003 | Ek remaining unit aur do simultaneous requests mein maximum ek unit consume ho. Zero real charges hon. | FR-003 |
| SC-004 | Cancelled preview par zero changes hon. 8 eligible events ka statement 8 units dikhaye. Visitor statement access denied ho. | FR-004 |

## Assumptions

Commercial module default off hai. Tests mock plan par chalenge. Proposed unit ek successfully answered unique request hai. Real prices, billing period, tax treatment aur entitlement rules future owner decisions hain.

Is proposal ko synthetic examples ke saath review karein. Activation, extra permissions aur data retention ke liye separate approval chahiye.
