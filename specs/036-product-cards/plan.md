# Data and operator steps

Pictures and links live in `chatbot.product_media` (migration `008_product_media.sql`), apart from the snapshot, so refreshing them needs no embeddings. Apply the migration once to an existing local database, after a backup:

```bash
/usr/lib/postgresql/18/bin/pg_dump -h "$PWD/storage/postgres18" -p 55432 -U "$(id -un)" -Fc -f storage/backup.dump chatbot_db
./scripts/local-postgres.sh psql -f migrations/008_product_media.sql
```

A new database gets it from `scripts/local-postgres.sh setup`.

```bash
.venv/bin/python -m app.sync --media   # staging GETs only, no embeddings
```

An ordinary `python -m app.sync` refreshes the media after publishing. If that step fails, the catalog stays published and the command says to run `--media`. A database without the table still answers, with cards that have no picture or buttons.

`app/media.py` holds the platform list (Blinkit, Zepto, Swiggy Instamart) with exact hosts and product paths. Add a platform there and in `SHOPS` in `widget/panel.js`. The chat adds `cards` once, at the end of `_ask`, from the answer's final sources, so every answer path gets them.
