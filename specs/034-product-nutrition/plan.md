# Import and retrieval

The manual staging importer reads the single public nutrition image referenced by an active product. Only HTTPS requests to the fixed staging storage host are allowed. Redirects are disabled. The importer computes a SHA-256 digest over at most 2 MB. The widget never requests that image.

## New or changed images

An operator checks just the per-100 g column of the staging image. Prepare a local, whitespace-separated review file without a header. Each row follows this order.

```text
slug sha256 energy_kcal carbohydrate_g total_sugar_g added_sugar_g protein_g total_fat_g saturated_fat_g trans_fat_g sodium_mg cholesterol_mg
```

Use the 64-character lowercase digest of the reviewed image. Enter quantities in the specified units. Use a dash for missing or conflicting values. A dash and a printed zero are different. Energy is required. Skip percentage limits, RDA columns and serving calculations. Keep the review file outside Git.

```bash
.venv/bin/python -m app.sync --nutrition-review /path/to/review.txt
```

The importer checks the digest against fresh staging bytes and validates the numeric transcription. It stores a reviewed section in the local PostgreSQL snapshot. The importer cannot detect a transcription error that passes numeric validation. Chat does not read the review file. An ordinary sync reuses a previous section only for the same product slug, name and image digest. A changed or missing image drops the previous section. A mismatched submitted review fails publication. A fresh database needs a new review or a verified local backup.

## Chat

A named product uses catalog retrieval. A follow-up uses the prior verified product ID. The service looks up the exact product section, checks the normalized nutrient rows and cites its ordinal. It never converts serving sizes. The reply can show one nutrient while the expandable source contains the full reviewed table. A direct price or weight follow-up reads the corresponding field from the same snapshot. A missing nutrition reply can keep the previous handle without renewing it. Unrelated topics still clear it.

[Specification](spec.md) · [Verification](tasks.md)
