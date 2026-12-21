# 034 — Nutrition and product follow-ups

[Plan and import format](plan.md) · [Tests](tasks.md) · [Roadmap](../002-chatbot-platform/roadmap.md)

A visitor can select a Winkies product and ask about nutrition, a particular nutrient and the starting price without repeating its name. The same rules apply to English, Hindi and Hinglish.

- Use the reviewed staging label for that product and snapshot. Preserve the unit and the per-100 g basis. Include a source and warn if another product has the same image.
- Never infer a per-serving or whole-pack amount, dietary claim or medical recommendation. Never use the customer site's generic table as product evidence.
- If a nutrient or portion cannot be confirmed, explain the gap and retain the same validated product handle for the next question. An unknown variant cannot inherit that label. Multiple matching products require a choice.
- Keep the original privacy, scope, snapshot, field and expiry checks. Conversation history stays off disk.
