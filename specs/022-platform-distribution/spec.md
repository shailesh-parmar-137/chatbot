# 022 — WordPress aur doosri websites par distribution

**M19** · Future · pilot mein disabled · Draft for review · 2026-12-20

Integrator future mein ek hi chatbot ko WordPress, custom HTML, PHP ya JavaScript site par laga sake. Site ke codebase se independent update aur rollback possible ho.

[Master spec](../002-chatbot-platform/spec.md) · [Module index](../002-chatbot-platform/modules.md) · [Quality checklist](checklists/requirements.md) · [Plan](plan.md) · [Tasks](tasks.md)

| Boundary | Decision |
|---|---|
| Related modules | M01 projects, M06 models, M08 widget, M09 allowed sites, M10 health |
| Master requirements | FR-001, FR-003, FR-005, FR-008, FR-009, FR-010, FR-011 |
| Scope ke bahar | Current production release, WordPress marketplace publishing, hosting purchase, live data integration aur cloud provider activation. |

## User Scenarios & Testing

### User Story 1 — Do platform par same chatbot (P1)

Integrator permitted WordPress test page aur plain HTML test page par same project configure karta hai.

**Expected outcome** — Dono par same verified fact aur citation mile. Koi backend credential page source mein na ho.

### User Story 2 — Unauthorized installation rokna (P1)

Ek third site public installation identifier copy karti hai.

**Expected outcome** — Koi catalog, branding ya private configuration expose na ho.

### User Story 3 — Upgrade rollback karna (P2)

Trial release ka panel load fail hota hai aur operator previous working release restore karta hai.

**Expected outcome** — Host content unaffected rahe. Original project identity aur source scope ke saath chat recover ho.

### Edge Cases

- Ek page par widget do baar include hone par sirf ek launcher dikhe.
- Host site ki content policy widget block kare toh clear setup diagnostic mile. Existing page usable rahe.

## Requirements

### Functional Requirements

- **FR-001** — Shared widget contract different website stacks par equivalent behaviour de.
- **FR-002** — Sirf approved installation ko scoped project mil sake. Visitor device ka localhost hosted service ke liye assume na ho.
- **FR-003** — Widget fault unrelated site controls ko block na kare aur duplicate inclusion handle kare.
- **FR-004** — Version change aur rollback se project access, source permissions ya model policy na badle.

### Key Entities

**Installation** approved site origin, project, public display settings aur release version associate karti hai. **Compatibility record** host type, verified chat actions aur previous working release identify karta hai.

## Success Criteria

### Measurable Outcomes

| ID | Acceptance check | Rule |
|---|---|---|
| SC-001 | Do permitted sample hosts par question, option selection, source display aur close ke 4 flows complete hon. | FR-001 |
| SC-002 | Wrong origin, disabled installation aur mismatched project se zero project facts milen. Public settings mein zero secrets hon. | FR-002 |
| SC-003 | Duplicate script fixture mein ek launcher ho. Unavailable service par host navigation aur forms usable rahein. | FR-003 |
| SC-004 | Do test releases ke beech rollback karne par same 3 reference questions ke facts aur citations unchanged rahein. | FR-004 |

## Assumptions

Pilot standalone local demo tak limited hai. Future WordPress aur plain-page tests isolated sample sites par honge. Public hosting, access policy aur deployment decision separate review maangte hain.

Is proposal ko synthetic examples ke saath review karein. Activation, extra permissions aur data retention ke liye separate approval chahiye.
