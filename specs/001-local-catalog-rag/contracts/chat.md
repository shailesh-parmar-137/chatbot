# Local HTTP contract

The service listens on loopback port 8010. The deployment selects the tenant and project. The widget confirms its public project ID and sends the profile revision from the panel. Browser embedding uses the approved origin list, the frame's referrer and Content Security Policy. Browser chat requests come from the service's own frame. Local command-line requests can omit Origin and revision. These checks assume a trusted local machine. Production authentication is outside this pilot.

`POST /v1/chat` accepts JSON with project_id "winkies", question (1 to 400 characters), optional positive integer revision and optional language (auto, en, hi or hinglish). Explicit languages must be enabled. Unknown fields are invalid. No API receives a source URL or provider from the browser.

A 200 response has status (answered, clarify, conflict or unavailable), answer, sources (name and slug, with an optional display label for choices), snapshot_id (UUID), and synced_at (UTC source timestamp). Each source slug resolves within that snapshot. A version change during retrieval aborts the request.

Use the displayed label to distinguish pack variants. To select an option, repeat the original question, project, revision and language and include `choice` with the returned slug and snapshot UUID. The server recomputes eligible results before selecting the record. A mismatched slug returns unavailable. An expired snapshot returns 409. Retry the original question without the choice to load current options.

```json
{
  "project_id": "winkies",
  "question": "Novo cake price",
  "choice": {
    "slug": "example-selected-slug",
    "snapshot_id": "00000000-0000-0000-0000-000000000001"
  }
}
```

The example IDs are placeholders. Conflicting facts for the same product and pack return `conflict` without a guessed value or selectable source. No compatible evidence returns `unavailable`. Technical failures return HTTP 503.

| Code | Meaning |
|---|---|
| 403 | Site or origin denied |
| 404 | Missing, invalid or disabled project, or stale widget revision |
| 409 | Selected catalog version expired |
| 422 | Invalid input or unsupported language |
| 503 | Local database, index or inference unavailable |

`GET /health` reports catalog_status (verified or setup_required), product_count, passage_count, synced_at and published_at. An integrity failure returns 503. The check reads local storage without probing the model or the source.

`GET /widget.js` loads `/panel?project=winkies` when the host page provides the project ID. `GET /` opens the demo. There is no HTTP administration or import route.
