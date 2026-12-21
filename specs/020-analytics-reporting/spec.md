# 020 — Usage aur quality analytics

**M17** · Future · pilot mein disabled · Draft for review · 2026-12-20

Project reviewer samajh sake ki kitne sawal answered, ambiguous ya unavailable rahe aur response ka time kaisa tha. Raw chat padhe bina quality issues identify ho sakein.

[Master spec](../002-chatbot-platform/spec.md) · [Module index](../002-chatbot-platform/modules.md) · [Quality checklist](checklists/requirements.md) · [Plan](plan.md) · [Tasks](tasks.md)

| Boundary | Decision |
|---|---|
| Related modules | M01 isolation, M10 evaluation, M15 feedback, M16 permissions |
| Master requirements | FR-001, FR-003, FR-006, FR-011 |
| Scope ke bahar | Individual tracking, transcript export, external analytics trackers, user profiling aur automated billing. |

## User Scenarios & Testing

### User Story 1 — Outcome summary padhna (P1)

Reviewer ke fixture mein 10 distinct requests hain. 6 answered, 2 clarification, 1 no evidence aur 1 service error hai.

**Expected outcome** — Total 10 aur answer share 60% dikhe. Service errors evidence failures se alag rahen.

### User Story 2 — Project boundary test karna (P1)

Reviewer A ki report mein filter change karke B ke numbers maangta hai.

**Expected outcome** — B ke counts, names aur time ranges expose na hon.

### User Story 3 — Slow answers samajhna (P2)

Operator time window badalta hai aur successful replies ki median latency compare karta hai.

**Expected outcome** — Sirf selected window ki eligible durations count hon. Failed attempts alag dikhayein.

### Edge Cases

- Zero completed requests mein percentage ko unavailable dikhaye, misleading 0% ya 100% nahi.
- Partially collected interval ko incomplete label kare. Missing data ko actual zero na maane.

## Requirements

### Functional Requirements

- **FR-001** — Unique submitted question ko ek terminal outcome mein count kare. Same submission retry double count na ho.
- **FR-002** — Answer share answered divided by total terminal requests ho. Ratings ko factual accuracy na maana jaye.
- **FR-003** — Reports allowed project aur selected period tak scoped hon. Raw question, account data aur messages collect na hon.
- **FR-004** — Successful answer latency aur reporting completeness explicitly dikhaye.

### Key Entities

**Aggregate** project, time window, outcome category aur count rakhta hai. **Latency** submit se final response tak ka elapsed time hai. **Rating coverage** rated answers ka share hai.

## Success Criteria

### Measurable Outcomes

| ID | Acceptance check | Rule |
|---|---|---|
| SC-001 | 10 unique requests aur 2 duplicate events ka total 10 hi ho. Four outcome counts ka sum 10 ho. | FR-001 |
| SC-002 | 6 out of 10 par 60% aur empty period par unavailable aaye. Missing ratings ko negative na gine. | FR-002 |
| SC-003 | Two-project fixture mein zero foreign counts aur zero raw text markers hon. Disabled state mein zero events hon. | FR-003 |
| SC-004 | 1, 3, 8 second sample mein median 3 seconds ho. Partial interval clearly marked ho. | FR-004 |

## Assumptions

Pilot mein analytics disabled hain. Future reporting window aur retention owner approve karega. Reference examples synthetic totals use karte hain.

Is proposal ko synthetic examples ke saath review karein. Activation, extra permissions aur data retention ke liye separate approval chahiye.
