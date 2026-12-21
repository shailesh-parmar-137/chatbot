# 033 — Polite conversation within Winkies

[Plan](plan.md) · [Tasks](tasks.md) · [Roadmap](../002-chatbot-platform/roadmap.md)

A visitor can ask about Winkies in English, Hindi or Hinglish, even when they are frustrated. The assistant stays calm and addresses the question. No live access, business actions, ticket creation or new training data.

| Visitor input | Expected behavior |
|---|---|
| A greeting, thanks or direct question about the assistant | Respond briefly using approved wording. Show no invented citation. |
| An insult or frustration without a question | Acknowledge the frustration and invite a Winkies question. Never repeat the insult in the reply. |
| Criticism of a product | Acknowledge the experience and ask what went wrong. Make no promise about compensation or follow-up. |
| A rude question about a product or a public page | Keep the product, pack, budget and evidence checks. A supported question has the same source as the neutral version. |
| A non-Winkies request, even with the brand name added | Give no external facts. Redirect to Winkies. A mixed request may need to be asked again on its own. |
| Unsafe content, a private identifier or an action | Block the original request before processing tone. Hide sensitive input. |
| A price or weight without a product | Ask for a name or flavour when there is no active reference. |

Recognition is limited to supported phrases. The assistant can still ask for clarification or decline when wording or evidence is insufficient. Follow the [pilot rules](../002-chatbot-platform/spec.md).
