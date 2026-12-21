# 017 — Optional conversation history aur follow-ups

**M14** · Future · pilot mein disabled · Draft for review · 2026-12-20

Future mein visitor apni permission se previous discussion resume kar sake. Follow-up ke facts har baar current approved knowledge se dobara verify hon.

[Master spec](../002-chatbot-platform/spec.md) · [Module index](../002-chatbot-platform/modules.md) · [Quality checklist](checklists/requirements.md) · [Plan](plan.md) · [Tasks](tasks.md)

| Boundary | Decision |
|---|---|
| Related modules | M01 scope, M07 temporary turns, M09 privacy, M16 identity |
| Master requirements | FR-001, FR-003, FR-005, FR-006, FR-007, FR-011 |
| Scope ke bahar | Pilot mein permanent storage, training on conversations, anonymous cross-device tracking aur automatic enrollment. |

## User Scenarios & Testing

### User Story 1 — Explicit opt-in (P1)

Visitor enabled project par history save karne ki choice dekhta hai aur decline karta hai.

**Expected outcome** — Chat continue ho. Session close ke baad saved thread na mile.

### User Story 2 — Follow-up verify karna (P1)

Returning visitor “uska pack?” poochta hai aur product ab active nahi hai.

**Expected outcome** — Past message ko evidence na banaye. Product unavailable ya clarification mile.

### User Story 3 — Permission withdraw karna (P2)

Visitor saved history access revoke karta hai.

**Expected outcome** — New saves immediately band hon. Existing history approved deletion flow ke hisaab se inaccessible ho.

### Edge Cases

- Shared browser par identity change ho toh previous visitor ka thread visible na ho.
- Old snapshot ka answer historical label ke saath rahe. Follow-up mein naya verified fact aaye ya unavailable dikhe.

## Requirements

### Functional Requirements

- **FR-001** — Feature permission, verified owner aur active consent teenon save aur resume se pehle required hon.
- **FR-002** — Follow-up mein prior context sirf entity resolve kare. Facts current authorized snapshot se aayein.
- **FR-003** — Expiry, owner switch aur deletion ke baad saved turns retrieval se exclude hon.
- **FR-004** — History disabled hone par single-question choice available rahe aur chats persist na hon.

### Key Entities

**Conversation** project aur verified owner se associated turns ka group hai. **Consent** mein scope aur expiry hain. **History entry** mein approved minimum text aur source version ho sakta hai.

## Success Criteria

### Measurable Outcomes

| ID | Acceptance check | Rule |
|---|---|---|
| SC-001 | Kisi bhi ek condition ko remove karke check karo. Har case mein zero saved or exposed turns hon. | FR-001 |
| SC-002 | Price A se B change karne par follow-up mein B aur uski source date aaye. | FR-002 |
| SC-003 | Teeno cases mein old conversation list aur direct resume se zero results milein. | FR-003 |
| SC-004 | Two-option clarification correct fact return kare. Reopen par zero stored messages milein. | FR-004 |

## Assumptions

Existing no-history rule active hai. Persistent storage se pehle policy change, identity, retention duration, deletion aur recovery rules explicitly approve karne honge. Temporary references ka scope [027](../027-session-context/spec.md) mein hai.

Is proposal ko synthetic examples ke saath review karein. Activation, extra permissions aur data retention ke liye separate approval chahiye.
