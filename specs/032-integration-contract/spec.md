# 032 — Reusable storefront integration

[Spec](spec.md) · [Plan](plan.md) · [Tasks](tasks.md) · [Roadmap](../002-chatbot-platform/roadmap.md)

**Scope** · M01, M08, M09, M19 · Local pilot · See [tasks](tasks.md) for actual progress.

A developer embeds the same assistant in Next.js and a plain HTML page, then can adapt it to WordPress or Laravel.

**Dependencies** · 011, 022, 027 and 028

**Limits** · Local loopback hosts only. No published plugin, remote host, merchant credentials, admin installs or changes to production. The [master rules](../002-chatbot-platform/spec.md) apply. Use approved local data, no external inference, no business writes and no saved visitor messages.

## User scenarios and acceptance criteria

| Priority | Requirement | Scenario | Observable pass condition |
|---|---|---|---|
| P1 | FR-001 | Open the launcher on different pages and mobile. | SC-001 · Single accessible launcher, working chat and citations on both permitted hosts. |
| P1 | FR-002 | A parent site tries to send a different origin or model. | SC-002 · Zero cross-origin replies and zero client model overrides. |
| P1 | FR-003 | An upgrade changes response or session shape. | SC-003 · Old clients remain usable or show a safe reload notice. |
| P2 | FR-004 | A WordPress or Laravel developer integrates locally. | SC-004 · No business API keys or private endpoints embedded in HTML. |

## Access and failure

An unknown project or revoked profile cannot use this feature. When disabled, retain the existing allowed behavior. Missing evidence cannot become a claim. Exercise both the allowed and denied paths in isolation.
