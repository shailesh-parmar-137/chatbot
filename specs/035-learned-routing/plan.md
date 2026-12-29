# Routing data and operator steps

`training/routes.tsv` holds `label`, `language`, `phrase` (English, Hinglish, Hindi). `storage/route-v1.json` holds the cached example vectors. It is rebuilt only for new phrases and is ignored when the embedding model changes. Vectors are centred on their mean before comparison.

```bash
.venv/bin/python -m app.route check     # validate labels, languages, duplicates, privacy
.venv/bin/python -m app.route build     # embed new phrases only
.venv/bin/python -m app.route suggest   # list unanswered questions from the review log
.venv/bin/python -m app.route apply     # add rows approved in the candidates file
```

`suggest` re-asks the most frequent logged questions with the current code and keeps only those still unanswered or already routed. It writes `storage/review/route-candidates.tsv` with a suggested label and similarity. An operator fills the `ok` column with `y` or the correct label and runs `apply`. Rows with an empty `ok` are skipped. A failed rebuild restores `routes.tsv`.

Not included: automatic approval, an approval screen in the widget or admin, and routing for other fixed rules.
