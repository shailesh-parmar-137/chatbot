# Platform delivery plan

[Master requirements](spec.md) · [Modules](modules.md) · [Audit](audit.md) · [Tasks](tasks.md)

Use 003–014 for isolation, manual import, snapshot retrieval, local inference, widget and catalog contracts. The 015 demo and 016 public CMS subset have different source and validity rules. 017–022 stay optional. Implement the [conversation roadmap](roadmap.md) against the existing local service and review it using the same staged snapshot and synthetic fixtures.

Validate data access and stale versions before quality comparisons. Keep actual deployment, persistent visitor storage and cloud providers outside the local run. Roll back by restoring the previous local implementation and compatible model settings. No production change is required.
