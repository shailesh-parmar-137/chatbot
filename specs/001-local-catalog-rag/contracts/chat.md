# Local HTTP contract

POST /v1/chat accepts JSON with project_id "winkies", question (1 to 400 characters) and optional language (auto, en, hi or hinglish). Unknown fields are invalid. No API receives a source URL or provider from the browser.

A 200 response has status (answered, clarify or unavailable), answer, sources (name and slug pairs), and synced_at (UTC timestamp). 404 indicates an unknown project. 422 indicates invalid input. 503 indicates an unavailable index or local inference service. GET /health is diagnostic only. GET /widget.js loads the panel. GET / opens the local demo.
