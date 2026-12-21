# 015 — FAQ aur dated policies

**M12** · Synthetic local demo implemented · Winkies pilot mein disabled · 2026-12-21

Visitor approved FAQs aur policies ke baare mein pooch sake. Use applicable version aur date dikhe taaki expired guidance current na lage.

[Master spec](../002-chatbot-platform/spec.md) · [Module index](../002-chatbot-platform/modules.md) · [Quality checklist](checklists/requirements.md)

| Boundary | Decision |
|---|---|
| Related modules | M02 approved sources, M03 versions, M04 retrieval, M05 citations |
| Master requirements | FR-001, FR-003, FR-004, FR-005, FR-006, FR-007, FR-011 |
| Scope ke bahar | Actual refund, cancellation, legal interpretation, public web lookup aur account-specific eligibility. |

## User Scenarios & Testing

### User Story 1 — Approved FAQ dhoondhna (P1)

Visitor FAQ ka exact title use kiye bina delivery rules poochta hai.

**Expected outcome** — Relevant published wording aur source section dikhe. Delivery guarantee na banaye.

### User Story 2 — Policy expiry handle karna (P1)

Ek policy ki validity khatam ho gayi aur replacement approved nahi hai.

**Expected outcome** — Current policy verify nahi hui aisa message aaye. Expired rule answer na bane.

### User Story 3 — Project applicability check karna (P2)

Same question par do sites ki policies alag hain.

**Expected outcome** — Sirf current project aur applicable region ka approved text mile.

### Edge Cases

- Nayi policy future date se effective ho toh aaj ke answer mein use na kare.
- Do conflicting versions ki priority equal ho toh conflict bataye aur dono approved references identify kare.

## Requirements

### Functional Requirements

- **FR-001** — Published aur permitted FAQ hi eligible ho. Disabled module ke results suppress hon.
- **FR-002** — Validity start inclusive aur expiry exclusive project timezone mein apply ho.
- **FR-003** — Priority clear na ho toh competing values merge na kare.
- **FR-004** — Policy answer title, version aur source section ke saath aaye aur action execute na kare.

### Key Entities

**FAQ** question, approved wording aur alternate phrases rakhta hai. **Policy version** mein applicable scope, effective start, expiry, source aur section hain.

## Success Criteria

### Measurable Outcomes

| ID | Acceptance check | Rule |
|---|---|---|
| SC-001 | Draft, disabled aur cross-project entries ke zero results hon. Approved alias expected FAQ tak jaye. | FR-001 |
| SC-002 | Start se pehle, exact start, expiry se pehle aur exact expiry ke 4 checks correct version return karein. | FR-002 |
| SC-003 | Equal priority conflict par zero guessed rule aur configured priority par ek correct version mile. | FR-003 |
| SC-004 | Refund policy query par reference aaye. Refund process request par zero transactions hon. | FR-004 |

## Assumptions

Activation se pehle owner policy source, timezone aur precedence approve karega. Disabled state mein FAQ content aur suggestions unavailable rahenge. Pilot catalog unchanged rahega.

Synthetic demo ka [plan](plan.md) aur [verification](tasks.md) available hai. Real activation, extra permissions aur data retention ke liye separate approval chahiye.
