# 014 — Product catalog aur variant selection

**M11** · Winkies pilot · Local pilot implemented · 2026-12-21

Customer approved products discover kar sake aur product ki starting price, pack ya description pooch sake. Pehla example [Winkies staging catalog](../002-chatbot-platform/projects/winkies.md) hai.

[Master spec](../002-chatbot-platform/spec.md) · [Module index](../002-chatbot-platform/modules.md) · [Quality checklist](checklists/requirements.md)

| Boundary | Decision |
|---|---|
| Related modules | M02 connector, M03 snapshot, M04 retrieval, M05 exact facts, M07 language |
| Master requirements | FR-001, FR-002, FR-003, FR-004, FR-005, FR-006, FR-007 |
| Scope ke bahar | Stock confirmation, current offers, order tracking, cart, purchase, product edits aur unsupported nutrition ya allergy claims. |

## User Scenarios & Testing

### User Story 1 — Product choices dikhana (P1)

Customer “Show Swiss rolls” poochta hai aur active aur inactive records dono fixture mein hain.

**Expected outcome** — Sirf relevant active names aur source references dikhein. Inactive record suggestions mein bhi na aaye.

### User Story 2 — Variant ka price poochna (P1)

“Novo ki price?” par Vanilla aur Choco dono available hain. Customer Vanilla chunta hai.

**Expected outcome** — Selected item ki starting price, source slug aur staging date aaye. Choco ka amount mix na ho.

### User Story 3 — Partial information dena (P2)

Customer pack aur price ek saath poochta hai. Sirf starting price present hai.

**Expected outcome** — Verified price mile aur pack ka fact missing bataya jaye.

### Edge Cases

- Agar minimum price hai par particular size ki price nahi hai toh minimum ko exact variant price na bole.
- “Veg” ya similar label se ingredients, allergen ya eggless claim infer na kare.

## Requirements

### Functional Requirements

- **FR-001** — Catalog discovery active project snapshot aur selected product family tak limited ho.
- **FR-002** — Amount, currency aur starting qualifier source se preserve hon.
- **FR-003** — Ambiguous product ko user selection ke bina final price assign na kare.
- **FR-004** — Description verified passage se aaye. Explicit field ke bina size aur ingredients infer na kare.
- **FR-005** — Live stock, order ya update requests read-only guidance tak limited hon.

### Key Entities

**Product** active item ka name, source slug aur description rakhta hai. **Starting price** minimum listed amount hai. **Pack** verified size label hai. **Variant** ek distinguishable option hai.

## Success Criteria

### Measurable Outcomes

| ID | Acceptance check | Rule |
|---|---|---|
| SC-001 | 3 active matches, 1 inactive aur 1 unrelated ke fixture mein exactly 3 distinct results hon. | FR-001 |
| SC-002 | ₹150.00 starting, ₹0.00 valid aur absent price ke cases alag output dein. Missing ko zero na banaye. | FR-002 |
| SC-003 | Vanilla aur Choco ke unique fixture prices mein har option ke liye sahi answer aur source mile. | FR-003 |
| SC-004 | Missing weight aur unsupported eggless claim ke cases mein zero invented facts hon. | FR-004 |
| SC-005 | Teen action requests par zero business calls aur zero success confirmations hon. | FR-005 |

## Assumptions

Product count, slug aur price har refresh mein badal sakte hain. Is spec ki example prices test data hain. Missing price aur valid zero alag cases hain.

[Project rules](../../.specify/memory/constitution.md) apply honge. Local test results [tasks.md](tasks.md) mein hain.
