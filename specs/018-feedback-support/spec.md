# 018 — Feedback aur human support handoff

**M15** · Future · pilot mein disabled · Draft for review · 2026-12-20

Visitor answer ko helpful ya unhelpful mark kar sake. Agar knowledge mein jawab nahi milta toh woh approved support route choose kar sake.

[Master spec](../002-chatbot-platform/spec.md) · [Module index](../002-chatbot-platform/modules.md) · [Quality checklist](checklists/requirements.md) · [Plan](plan.md) · [Tasks](tasks.md)

| Boundary | Decision |
|---|---|
| Related modules | M05 outcome, M08 widget, M09 consent, M16 roles, M17 reporting |
| Master requirements | FR-001, FR-003, FR-005, FR-010, FR-011 |
| Scope ke bahar | Automatic email, hidden transcript sharing, unapproved contact collection, order changes aur model retraining. |

## User Scenarios & Testing

### User Story 1 — Answer rate karna (P1)

Visitor same answer ka helpful rating baad mein unhelpful kar deta hai.

**Expected outcome** — Ek hi effective rating rahe. Answer fact aur source change na ho.

### User Story 2 — Sharing decision lena (P1)

Visitor support option kholta hai, destination aur selected content review karke cancel karta hai.

**Expected outcome** — Koi message ya contact detail transfer na ho.

### User Story 3 — Simulated transfer verify karna (P2)

Visitor allowed mock destination ko chosen text share karne ki confirmation deta hai.

**Expected outcome** — Sirf selected information send ho aur acknowledgement ke baad hi success dikhe.

### Edge Cases

- Support unavailable ho toh success claim na dikhe. Retry se duplicate request na bane.
- User handoff cancel kare toh selected information discard ho.

## Requirements

### Functional Requirements

- **FR-001** — Har active answer reference ka ek effective rating ho. Feedback fact source na bane.
- **FR-002** — Disabled project ya unapproved destination ke liye support transfer unavailable ho.
- **FR-003** — Explicit confirmation se pehle destination aur exact shared information display ho.
- **FR-004** — Failed acknowledgement aur duplicate retries ko handle kare.

### Key Entities

**Feedback** project, answer reference aur rating rakhta hai. **Handoff request** mein destination, visitor-selected information, consent aur delivery state define hote hain.

## Success Criteria

### Measurable Outcomes

| ID | Acceptance check | Rule |
|---|---|---|
| SC-001 | Double click aur rating change ke baad count 1 ho. Catalog answer unchanged rahe. | FR-001 |
| SC-002 | Dono scenarios mein zero deliveries aur zero visitor contact collection ho. | FR-002 |
| SC-003 | Cancel case mein zero sends. Accepted mock case mein unselected message aur hidden fields absent hon. | FR-003 |
| SC-004 | Mock timeout mein success label absent ho. Repeat request se maximum ek support case bane. | FR-004 |

## Assumptions

Pilot mein feedback storage aur external handoff dono off hain. Future mein destination, retention aur sharing permissions alag approve hongi. Review sirf simulated destination par ho.

Is proposal ko synthetic examples ke saath review karein. Activation, extra permissions aur data retention ke liye separate approval chahiye.
