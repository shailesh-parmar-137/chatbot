# Phase 013 implementation plan

[Requirements](spec.md) · [Tasks](tasks.md)

## Operator status

Use a local CLI with project-scoped, read-only access to the catalog and run history. Take a consistent view of the active snapshot, last successful source import, latest source attempt and latest local rebuild. Include age and counts. Check local embedding compatibility and exercise both model roles with synthetic input. Give safe next steps for empty, degraded and blocked installations. Keep operator commands and technical failure labels out of visitor responses.

## Quality checks

Run six fixed scenarios in each of the three pilot languages through the existing retrieval, rendering and citation checks. Rank a small synthetic catalog in memory using the approved local embeddings. Exercise the configured answer selector. Verify expected amounts, exact visible claims, source identity, missing fields, variants, refusals and deliberately invalid citations. Keep outages separate from missing evidence.

Support JSON reports and case-by-case baseline comparison. Require matching scope, synthetic catalog identity, fixtures and relevant project settings. Permit model changes and label them. Print only safe case IDs, outcomes, model identifiers and summary metadata. Store no real questions or answers. No automatic import, repair or download.

## Verification

Use offline doubles for faults and regressions, temporary PostgreSQL fixtures for failure history and access isolation, and loopback Ollama and browser smoke checks for the pilot. Do not call the staging or production API.
