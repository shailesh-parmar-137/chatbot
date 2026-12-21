# 005 — Manual read-only data connectors

**M02** · Core · Local pilot implemented · 2026-12-21

Operator existing staging source ko read karke clean records taiyar kar sake. Business backend ka source code ya database credentials zaroori na hon.

[Master spec](../002-chatbot-platform/spec.md) · [Module index](../002-chatbot-platform/modules.md) · [Quality checklist](checklists/requirements.md)

| Boundary | Decision |
|---|---|
| Related modules | M01 project scope, M03 publication, M09 privacy, M10 status |
| Master requirements | FR-001, FR-002, FR-003, FR-004 |
| Scope ke bahar | Automatic polling, scraping, admin login, customer records, redirects aur business writes. |

## User Scenarios & Testing

### User Story 1 — Catalog collect karna (P1)

Operator do pages ka source import karta hai. Ek record inactive hai.

**Expected outcome** — Active entries ki hi details padhi jaayein. Fetched, skipped aur accepted count operator ko samajh aayein.

### User Story 2 — Wrong destination rokna (P1)

Source response kisi doosre host ka next-page URL ya HTTP redirect deta hai.

**Expected outcome** — Arbitrary URL follow na ho. Redirect par import fail ho aur last copy safe rahe.

### User Story 3 — Field mapping verify karna (P2)

Source mein extra internal notes aur optional pack field missing hai.

**Expected outcome** — Notes discard hon. Pack unknown rahe, zero ya default quantity na bane.

### Edge Cases

- Page 2 par total badle ya repeated page mile toh run incomplete mark ho.
- List aur detail ki identity ya active status mismatch ho toh partial publication rok do.

## Requirements

### Functional Requirements

- **FR-001** — Import manually authorized operator hi start kar sake. Sirf approved staging reads allowed hon.
- **FR-002** — Pagination complete hone aur unique identity verify hone ke baad hi records hand over hon.
- **FR-003** — Normalize karte waqt required fields check hon aur extra fields remove hon.
- **FR-004** — Timeout, invalid certificate, malformed response ya incomplete details par run fail ho.

### Key Entities

**Source approval** host, allowed reads aur project define karta hai. **Import run** mein pages, record identity, field mapping, accepted count aur redacted outcome hote hain.

## Success Criteria

### Measurable Outcomes

| ID | Acceptance check | Rule |
|---|---|---|
| SC-001 | Visitor sync attempt aur background idle period mein zero source calls hon. Manual run mein approved reads hi hon. | FR-001 |
| SC-002 | 5 records, 2 pages, 1 inactive ke fixture mein 4 unique active records milen. | FR-002 |
| SC-003 | Missing identity reject ho. Missing pack accept ho. Synthetic private field output mein zero baar mile. | FR-003 |
| SC-004 | Har failure case mein zero new publications aur ek sanitized operator error ho. | FR-004 |

## Assumptions

Pehla connector [Winkies profile](../002-chatbot-platform/projects/winkies.md) ke Synnnc staging product list aur detail reads tak limited hai. Fixtures mein product count badal sakta hai.

[Project rules](../../.specify/memory/constitution.md) apply honge. Offline aur local database test results [tasks.md](tasks.md) mein hain.
