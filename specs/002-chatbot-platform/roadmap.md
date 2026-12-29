# Local conversation roadmap

[Current pilot results and open gaps](results.md)

[Audit and measured baseline](audit.md) · [Modules](modules.md) · [Winkies scope](projects/winkies.md)

The ten proposed work items used provisional numbers 016–025. Existing 016–022 describe different work. The numbers below preserve existing links. A feature number identifies work, not a deployed release. Each row has its own acceptance criteria, technical plan and checklist.

| Proposed order | Feature | Dependencies | Evidence of completion |
|---|---|---|---|
| 016 | **023 Audit and refactor conversation handling** · [spec](../023-conversation-audit/spec.md) · [plan](../023-conversation-audit/plan.md) · [tasks](../023-conversation-audit/tasks.md) | 003–015 and existing CMS | Nine outcomes recorded with expected source behavior. |
| 017 | **024 Independent inference capabilities** · [spec](../024-provider-boundaries/spec.md) · [plan](../024-provider-boundaries/plan.md) · [tasks](../024-provider-boundaries/tasks.md) | 009, 023 | Same evidence and embedding identity, zero reimports. |
| 018 | **025 Understand a question before retrieval** · [spec](../025-query-understanding/spec.md) · [plan](../025-query-understanding/plan.md) · [tasks](../025-query-understanding/tasks.md) | 023, 024, synthetic cases from 030 | At least one held-out phrase per supported intent resolves with no answer text in the training examples. |
| 019 | **026 Budget-aware search and comparisons** · [spec](../026-catalog-comparisons/spec.md) · [plan](../026-catalog-comparisons/plan.md) · [tasks](../026-catalog-comparisons/tasks.md) | 025, 007, 014 | Every eligible result meets the cap, includes its starting price and cites its source. |
| 020 | **027 Temporary follow-up context** · [spec](../027-session-context/spec.md) · [plan](../027-session-context/plan.md) · [tasks](../027-session-context/tasks.md) | 026 and 010, independent of saved history 017 | Correct list, minimum, pack and replacement flavour. Preserve only the relevant cap. |
| 021 | **028 Natural answers grounded in evidence** · [spec](../028-grounded-language/spec.md) · [plan](../028-grounded-language/plan.md) · [tasks](../028-grounded-language/tasks.md) | 025–027, 008 | All numeric fields, units, names and source dates match across languages. |
| 022 | **029 Public website coverage and freshness** · [spec](../029-public-knowledge/spec.md) · [plan](../029-public-knowledge/plan.md) · [tasks](../029-public-knowledge/tasks.md) | 005, 006, 016, 025 | Separate counts for products, packs, FAQ pairs and sections. |
| 023 | **030 Reusable training and evaluation examples** · [spec](../030-conversation-dataset/spec.md) · [plan](../030-conversation-dataset/plan.md) · [tasks](../030-conversation-dataset/tasks.md) | 023 and accepted intent vocabulary in 025 | Every example has a label, language and partition. Zero duplicate normalized inputs across partitions. |
| 024 | **031 Evaluate models and decide on fine-tuning** · [spec](../031-training-evaluation/spec.md) · [plan](../031-training-evaluation/plan.md) · [tasks](../031-training-evaluation/tasks.md) | 024, 025, 030 | Report per-intent counts and accuracy with failures, data split and version. |
| 025 | **032 Reusable storefront integration** · [spec](../032-integration-contract/spec.md) · [plan](../032-integration-contract/plan.md) · [tasks](../032-integration-contract/tasks.md) | 011, 022, 027 and 028 | Single accessible launcher, working chat and citations on both permitted hosts. |
| 026 | **033 Polite conversation within Winkies** · [spec](../033-winkies-dialogue/spec.md) · [plan](../033-winkies-dialogue/plan.md) · [tasks](../033-winkies-dialogue/tasks.md) | 025, 027–029 | Rude and neutral requests use the same cited facts. Unrelated prompts stay within Winkies. |
| 027 | **034 Nutrition and product follow-ups** · [spec](../034-product-nutrition/spec.md) · [plan](../034-product-nutrition/plan.md) · [tasks](../034-product-nutrition/tasks.md) | 027–029, 033 | Product, reviewed label and starting price retain one product identity. |
| 028 | **035 Learned question routing** · [spec](../035-learned-routing/spec.md) · [plan](../035-learned-routing/plan.md) · [tasks](../035-learned-routing/tasks.md) | 025, 030, 033 | Unmatched Winkies questions reach one of four verified answer paths from reviewed examples. A new phrasing needs no code change or restart. |
| 029 | **036 Product cards and shop links** · [spec](../036-product-cards/spec.md) · [plan](../036-product-cards/plan.md) · [tasks](../036-product-cards/tasks.md) | 027, 028, 034 | Each listed product shows picture, price, pack and only its own verified Blinkit, Zepto or Instamart buttons. |

## Kaam ka sequence

1. 023 mein baseline freeze karo aur brittle tests fix karo. 024 mein inference, retrieval aur verification ko alag rakho.
2. 025 aur 030 saath karo. Pehle labels, development examples aur unseen evaluation families decide karo, phir intent classifier fit karo. 031 mein measurements record karo.
3. 026 ke comparisons aur 027 ke temporary context ko same shopping conversation mein verify karo. 017 ka persistent history feature disabled rahega.
4. 028 mein model se wording tabhi release karo jab factual verification pass ho. 029 mein source coverage improve karo. 031 mein baseline dobara compare karke LLM tuning decide karo. 032 mein do local host flows aur baad mein actual framework installs alag verify karo.

## End-to-end acceptance

Fictional catalog mein chocolate options ₹45, ₹80 aur ₹120 ke hain. Strawberry options ₹65 aur ₹110 ke hain. ₹45 ka product 35 g ka hai. Ye amounts sirf test fixture ke hain.

| Turn | Expected state and response |
|---|---|
| Chocolate, ₹100 tak | ₹45 and ₹80 only, both with cited starting prices |
| Inmein sabse sasta | ₹45 from that set, focus its verified slug |
| Uska weight | 35 g from that slug, retain the cap |
| Ab strawberry dikhao | Only the ₹65 option, no prior chocolate focus |
| Close and ask for its weight | No earlier product is assumed |

Repeat after swapping amounts, removing a pack, making a tie and revoking scope. Never rely on the literal example answers. A rating or a passing demonstration cannot stand in for the held-out report.
