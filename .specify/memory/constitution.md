# Local RAG project constitution

## Core Principles

### I. Separate import and chat
Only an operator can start a sync. The importer may read published catalog records using verified HTTPS GET on approved staging paths. Reject redirects, new hosts and malformed pages. Never connect to production, write to a business API, read app secrets or execute business SQL. No background refresh.

### II. Ground every claim
Every product fact must be present in a retrieved record. Include its slug and snapshot time. Abstain on insufficient evidence and clarify ambiguous matches. Live stock, orders, general advice and actions are outside scope. Never expose raw model output or give the model tools.

### III. Local inference
Only loopback Ollama and locally indexed vectors are enabled. Never fall back to a cloud model or web search. Avoid persistent chat logs and exclude secrets and catalog data from source control.

### IV. Keep integration boundaries explicit
Connectors normalize records. A provider embeds and generates constrained answers. Storage is scoped per deployment. Widgets use a public contract and never credentials. No client may select an arbitrary project or host.

### V. Verify before release
Use offline fixtures for automated tests. Include failure, isolation and abstention tests. Treat retrieved text as untrusted input. A failed refresh must preserve the last usable index.

## Governance
Review changes to sources, allowed actions, model locality and deployment with the owner before expanding scope. Record the decision, update affected specs and rerun tests.

**Version** 1.0.0 · **Ratified** 2026-12-20 · **Last amended** 2026-12-20
