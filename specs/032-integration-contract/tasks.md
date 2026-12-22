# 032 — Work and verification

[Spec](spec.md) · [Plan](plan.md) · [Tasks](tasks.md) · [Roadmap](../002-chatbot-platform/roadmap.md)

- [x] T001 · FR-001 · Verify script and iframe contract, keyboard focus, bottom navigation and close reset.
- [x] T002 · FR-002 · Validate frame source, exact origin, profile revision and server-side project binding.
- [x] T003 · FR-003 · Test additive response fields, stale choice, outage and version rollback.
- [x] T004 · FR-004 · Document one installation recipe per platform and test sample hosts before claiming support.

## Evidence (22 December 2026)

- T003 · `tests/widget.test.mjs` mein 4 naye "032" tests: additive fields, purani service bina optional fields, outage (503) retry aur recovery, stale choice (409). Purane widget ko current service par asli Next.js site par desktop aur 360 px par chalaya. Details [install.md](install.md) mein.
- T004 · [install.md](install.md): HTML aur Next.js tested hain (sirf local). WordPress aur Laravel ke recipes draft hain aur support claim nahi kiya gaya, kyunki fixtures nahi hain.

## Evidence required

Run desktop and mobile tests with allowed and denied parents, duplicate scripts, navigation, focus return and a slow answer. Verify a disabled flag removes the launcher. Roll back the widget independently of data.

[Local verification, limitations and repeatable checks](../002-chatbot-platform/results.md)
