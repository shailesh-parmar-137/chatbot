# Local HTTP contract

The service listens on loopback port 8010. The deployment selects the tenant and project. The widget confirms its public project ID and sends the profile revision from the panel. Browser embedding uses the approved origin list, the frame's referrer and Content Security Policy. Browser chat requests come from the service's own frame. Local command-line requests can omit Origin and revision. These checks assume a trusted local machine. Production authentication is outside this pilot.

`POST /v1/chat` accepts JSON with project_id "winkies", question (1 to 400 characters), optional positive integer revision and optional language (auto, en, hi or hinglish). Explicit languages must be enabled. Unknown fields are invalid. No API receives a source URL or provider from the browser.

A 200 response includes the resolved `language` (en, hi or hinglish). Explicit preferences take priority. Auto detection falls back to the first enabled language when necessary. A snapshot response has status (answered, clarify, conflict, conversation or unavailable), answer, sources (name and slug, with an optional display label for choices), snapshot_id (UUID), and synced_at (UTC source timestamp). Each source slug resolves within that snapshot. A version change during retrieval aborts the request.

Each response also includes `citations` and `missing_fields`. Each source has one citation in the same order. Its `source` uses the approved project name and staging label. The citation includes `project_id`, `name`, `slug`, `snapshot_id`, `synced_at` and the supported `fields`. Display the source date in UTC. The widget shows this source note only when the operator sets `CHATBOT_SHOW_SOURCES=1` (staging checks). Customers do not see it by default, but the widget still checks every source and rejects a mismatch. No client-provided citation or URL is accepted.

A multi-field request with partial evidence returns `answered`, lists the gaps in `missing_fields` and cites only verified fields. A list or clarification cites the names and any displayed packs. Conflict and unavailable responses have empty sources and citations. A reference mismatch during final verification suppresses the response with HTTP 503.

### Verified wording and public pages

The original `answer` remains available. For a single verified response the panel can display optional plain text `reply`. It displays the underlying product fields or milestone in the expandable source. Clients can ignore the new fields. Keep using the original labels for options, conflicts, partial results and explicit pack price caveats.

When present, `wording` identifies the source of the wording. `catalog_fields` uses a localized sentence with the cited product fields. `model_checked` is a local-model rewrite of that sentence for a single product price or pack answer. The model sees only the verified name, starting price and pack, never the visitor question. The service shows it only if the exact name, price and pack each appear once, no other number, currency, availability, delivery, offer or dietary wording appears, it says "starting" for prices and its script matches the language. Otherwise `catalog_fields` is used. `answer` is unchanged. `grounded_summary` is a local-model summary of one saved product description (two sentences, English). The model sees only the product name and the saved description sentences without price, offer or delivery wording. The service shows it only if every number appears in the source, every word of four or more letters appears in the saved text or the product name (or is a neutral connector), it adds no negation, price, URL or availability wording, and it has at most three sentences. Hindi and Hinglish replies label it as an English description. Otherwise `source_excerpt` is used. `answer` keeps the cited saved sentence. `missing_ingredients` (status `unavailable`, `missing_fields` includes `ingredients`) states that the saved catalog has no ingredient or allergen list for the named or previously discussed product; when it follows a price or pack answer it is appended to that reply instead. `missing_shelf_life` (status `unavailable`, `missing_fields` includes `shelf_life`) says the saved data has no expiry, best-before or shelf-life details and points to the pack. `unsupported` (status `unavailable`) answers questions about sales, popularity or best sellers, which the catalog does not hold. `source_excerpt` can also come from the saved contact page (`selection: contact_details`: email, phone, registered office, contact topics, and the retail names in the site's "also available on" row) or from a meaning-and-word search over every saved public page (`selection: open_site_search`). Both show saved text verbatim. A local model may only choose between real sections and never writes the text. Topics with no saved page (delivery, returns, refunds, offers) are never answered from a nearby section. `category_list` counts and names the product categories from the saved product category sections (with the number of products in each). Nothing else is used. `brand_milestone` uses a checked year from a launch heading. `profile` is approved introduction copy. `source_excerpt` preserves original source text and may include a localized introduction. No unchecked model text is displayed.

A website citation includes zero-based `section_ids` scoped to the cited snapshot, plus `selection` of `section_search` or `model_confirmed`. The latter indicates that the local model's choice from at most four FAQ titles agreed with the section checks. It does not certify the content itself. A disagreement produces no answer. A malformed model response is a service error.

A nutrition answer uses `wording=nutrition_label` and a product slug with fields `name` and `nutrition`. Its `product_label` citation points to one reviewed section in the snapshot. The full table is in `answer`. Display `reply` for a specific nutrient. Both include the shared-label warning where applicable. For an unsupported portion or missing nutrient, `missing_nutrition` may return the same validated context with no citations and an unavailable status.

### Optional conversation fields

A direct introduction has status `introduction`, language and approved wording, empty sources, citations and missing fields, and no snapshot identity. The optional boolean `show_question` allows the widget to show an already submitted question when evidence is absent. Never echo input from the server.

For Winkies, a source-free social turn has status `conversation`. Its authored `wording` is `welcome`, `wellbeing`, `thanks`, `feedback`, `complaint` or `bye`. A redirect, blocked request or missing product can return `unavailable` with wording `scope`, `blocked` or `which`. These replies include no sources or citations. A courtesy or feedback response may return the same validated context without renewing its expiry.

For a catalog response with evidence the service may include a 32-character opaque `context` string. Send it with the next question or choice from this widget. Discard it after cancellation, "New chat", changed language, an answer without context or HTTP 409. Never store it across visits. Each handle expires after ten minutes and can be evicted sooner on restart or cache pressure. A valid handle is checked against the project, profile revision and snapshot. Handles give temporary access to prior product IDs and a budget within this local process. They do not authenticate users.

Budget lists cite each displayed starting price. Minimum comparison includes all equal minima. A cap can survive a question about the selected weight and a switch to another flavour. Account, offer and availability requests remain outside the catalog.

### Product cards

An answered reply whose sources are all saved catalog products may include `cards`, at most four. A card has `slug` (one of the sources), `name`, optional `price` (with the currency, only when the project allows price), optional `pack`, optional `image` and `links`. `image` is an https picture on the approved staging storage host. Each link has `platform` (`blinkit`, `zepto` or `instamart`), `label` and an https `url` on that platform's own domain. The service checks both before saving and again before replying. Links are shown, never fetched. A product with no link has an empty `links` list. Replies about nutrition labels, missing data, pages, counts and the currency carry no cards. A question such as "where can I buy Choco Swiss Roll" returns `wording=buy_links` with that product's card. The text names the platforms and never contains a URL, so a client without card support still reads a complete answer. The widget shows the first line of a long list plus the cards, and keeps the full `answer` for copy and history.

A catalog listing can add `more` with a short `label` and the exact `question` to send for the next four products. The widget shows one button and sends that question as an ordinary request.

### Catalog discovery and pricing

An explicit list request returns `answered` with matching names and any approved pack labels, including when only one record matches. Only multi-product results offer selection tokens. An ambiguous price request returns `clarify` without an amount. For a product with no evidence for any requested field, `unavailable` can include field-specific messages and `missing_fields`. An unknown product has no field-level evidence.

All prices are catalog minimums. An explicit size must match the structured pack field. When a size or a selected option identifies a pack for a price answer, its label is cited and the answer explains that the exact pack price is unconfirmed. Use the complete answer text for single results. A catalog match does not establish live availability or dietary suitability.

### Privacy and permissions

Use synthetic input for testing. A question reaches the local service. Detected sensitive requests, changes, order lookups and instruction overrides return `unavailable` with empty sources and citations. The widget displays visitor text when evidence exists or the server explicitly permits it. The local intent classifier can embed the full allowed question on loopback. The selector receives a prompt built from the verified product name and filtered catalog sentences. No visitor text is forwarded to a business endpoint.

Invalid request bodies return HTTP 422 with a fixed message instead of field values. Unavailable access checks deny the request. The service rechecks the approved profile before releasing a chat response. Health checks include validation of saved public fields. Do not log request bodies, query strings or private diagnostics.

### Completing a choice

When `sources` contains multiple products, each includes a display label and an opaque `token`. Repeat the original question, project, revision and **requested** language. If the request used `auto`, keep `auto`. Copy the selected source slug and token plus the response snapshot ID into `choice`. For example, with the previous request in `original`, the JSON response in `result` and a selected index in `i`, build the next request as follows.

```js
const {slug, token} = result.sources[i];
const next = {...original, context: result.context, choice: {slug, token, snapshot_id: result.snapshot_id}};
```

Older clients must now return the token. Missing or mismatched tokens and obsolete snapshots return 409. Repeat the original request without `choice` for fresh options. The server checks the selected project and revision, verifies the option against the original request, then recomputes eligibility on the active catalog. A slug outside the eligible set cannot return a product.

The pilot uses a process-local signing key. Restarting the service invalidates existing options. Tokens carry no transcript and do not provide authentication or one-time redemption. The widget retires old buttons on selection, cancellation, language change, a replacement question or close. Closing clears the draft and conversation, resets the preference and ignores pending responses. No transcript is saved.

Conflicting facts for the same product and pack return `conflict` without a guessed value or selectable source. No compatible evidence returns `unavailable`. Technical failures return HTTP 503.

| Code | Meaning |
|---|---|
| 403 | Site or origin denied |
| 404 | Missing, invalid or disabled project, or stale widget revision |
| 409 | Expired context or expired, unsigned or mismatched choice |
| 422 | Invalid input or unsupported language |
| 503 | Local database, index or inference unavailable |

Model selection belongs to the operator. Provider, model and destination fields in a chat body return 422 before inference. Search version mismatch returns 503 and requires a local index rebuild. A missing model, timeout or malformed inference result returns 503 without raw output. Chat and health errors use a short availability message. Operator recovery instructions, model readiness, import history and synthetic evaluations are available only through the local CLI. A valid selection of -1 means insufficient evidence and returns `unavailable`. Price and pack queries can succeed with only the search model installed.

`GET /health` reports catalog_status (verified or setup_required), product_count, passage_count, synced_at, published_at and intent_loaded. The last field indicates a local classifier file was loaded at startup. An integrity failure returns 503. The check reads local storage without probing the model or the source.

`GET /widget.js` loads `/panel?project=winkies` when the host page provides the project ID. `GET /` opens the demo. There is no HTTP administration or import route.

### Local widget embedding

Add a deferred script with `data-project-id` once per page. The loader uses the script origin for the frame. Set `data-open="true"` to open immediately. A closed launcher preserves host focus. The iframe provides the parent origin as its referrer. The service checks the approved origin and limits frame ancestors through Content Security Policy. Embedded documents other than the panel are denied.

The frame stays hidden until the panel sends a resize message to its parent origin. The loader accepts only a boolean open state from its own iframe and the expected service origin. Product data and chat messages stay inside the panel. A 403 or 404 during chat clears the conversation and requires reload. A temporary failure offers an explicit retry of the same request. The widget never automatically resends.
