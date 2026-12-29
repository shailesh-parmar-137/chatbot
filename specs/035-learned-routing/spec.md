# 035 — Learned question routing

[Plan and operator steps](plan.md) · [Tests](tasks.md) · [Roadmap](../002-chatbot-platform/roadmap.md)

When no fixed rule answers a Winkies question, the service compares its embedding with reviewed example phrases and sends it to one of four answer paths. New phrasings are taught by adding examples. They do not need a code change, a retrain or a restart.

- The four paths are `catalog` (all products), `where_to_buy` (platforms and listing), `currency` (price currency) and `website` (site link). A fifth label, `none`, marks phrases that must not be routed.
- A path runs only when the best match reaches 0.45 similarity and leads the next label by 0.05. Otherwise the normal unavailable reply and suggestion buttons remain.
- A routed path reuses the same verified answer builder as its fixed rule. It skips only the trigger words. Scope, size, digit and field guards still apply. Model text is never shown.
- Privacy, action, blocked and read-only requests are never routed. Example phrases that fail the privacy check are rejected.
- A routed answer is logged as kind `routed` with its label. The log keeps no extra visitor data.
- Learning needs human approval. The service never adds a phrase on its own. Facts never come from chats. Only a question-to-path label is learned.
