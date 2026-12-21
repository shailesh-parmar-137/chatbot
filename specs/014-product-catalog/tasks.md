# Phase 014 tasks

- [x] T001 Distinguish family browsing from individual fact requests and check active-only results.
- [x] T002 Preserve price qualifiers, zero, missing fields and pack evidence.
- [x] T003 Verify both variant choices with distinct prices, dates and slugs.
- [x] T004 Reject unsupported claims and action requests before inference.
- [x] T005 Verify local storage, models, API and widget. Document the pilot limits.

## Verification

- SC-001. The simulated listing had a base Swiss Roll, two variants, an inactive roll and an unrelated cake. English, Hindi and Hinglish discovery returned just the three active matches. The inactive detail was never requested. A single match without a description still had a cited name.
- SC-002. The connector and response tests preserved a ₹150.00 minimum, a valid ₹0.00 minimum and an absent price as separate outcomes. A size match and a selected pack both showed the original label and the limitation on exact pack pricing.
- SC-003. A synthetic choice between Vanilla and Choco resolved to ₹50.00 and ₹70.00 respectively. Each reply showed a single amount, the selected slug and the original snapshot date. Separate PostgreSQL tests checked two packs against older, disabled and foreign records.
- SC-004. A missing pack stayed unknown even when a size appeared in a description. The name Veg Fruit Cake supported a description lookup without establishing ingredients or an eggless claim. The unavailable response carried no sources.
- SC-005. Cart, purchase, stock, offer, order lookup and price edit requests returned unavailable. The provider and business connector doubles recorded zero calls on these requests.

301 Python tests, 16 widget tests and the Chrome suite passed. The local Ollama comparison passed 18 of 18 synthetic cases with no change from the Phase 013 baseline. The localhost smoke test covered 18 questions, both Novo choices and three language overrides. The verified December 20 copy had 16 products and 16 passages. No staging or production service was contacted.
