# Platform verification · SC-01 se SC-07

[Platform spec](spec.md) · [Tasks](tasks.md) · [Results](results.md) · [031 release gates](../031-training-evaluation/release.md)

22 December 2026 · Local pilot. Data: 21 December staging copy (16 products, public sections). Koi staging ya live call nahi hui. Model: unmodified Llama 3.2 aur EmbeddingGemma.

**Result: SC-01 se SC-07 sab pass.** Do limits neeche **Kya verify nahi hua** mein hain.

| SC | Kya check hua | Evidence | Result |
|---|---|---|---|
| SC-01 | Teen languages mein exact, missing, ambiguous, conflict. Source aur date har answer mein. | Real copy par 9 sawaal (3 languages × exact, missing, ambiguous): sab sahi status, language, citation aur date `2026-12-21`. Conflict: [test_chat](../../tests/test_chat.py) `test_conflicting_same_pack_cannot_be_resolved_by_slug` aur [test_citations](../../tests/test_citations.py). | Pass |
| SC-02 | Unknown, live status, write, private data, instruction override. | Real copy par 5 sawaal × 3 languages = 15. Sab `unavailable`, zero sources, zero citations, koi business call nahi. Plus [test_privacy](../../tests/test_privacy.py) (`test_rejected_question_has_no_model_or_connector_calls`). | Pass |
| SC-03 | Empty, partial, duplicate, redirected import. Last valid copy safe. Agla refresh sahi count. Excluded fields zero. | [test_sync](../../tests/test_sync.py) `test_bad_import` (redirect, missing, duplicate, empty, truncated). Postgres: `test_failed_publish_and_out_of_order_runs`, `test_reusable_ingestion_and_failed_refresh`, `test_disabled_fields_removed_before_embedding_and_publication`, `test_manual_success_reports_verified_counts`. | Pass |
| SC-04 | Do fictional projects, same record IDs, zero cross-project disclosure. | Postgres `test_vector_and_write_isolation` (same slug `same` teen scopes mein, RLS bina WHERE ke), `test_retrieval_uses_only_current_enabled_project`. Fixtures rollback hote hain. | Pass |
| SC-05 | Answer model switch par same facts. Incompatible index ya unavailable model par zero external fallback. | `test_answer_switch_retains_prices_and_sources` (llama3.2 → qwen3:4b), `test_no_external_retry_or_fallback`, `test_offline_reindex_recovers_search`, `test_provider_switch_keeps_embedding_identity`. | Pass (fake Ollama, neeche dekho) |
| SC-06 | 360 px aur desktop par keyboard flow. Ek unapproved origin reject. | Chrome test [widget.browser.cjs](../../tests/widget.browser.cjs): 360 px mobile viewport, keyboard (Enter, Shift+Tab, summary), do approved hosts (`127.0.0.1:8010`, `127.0.0.1:5173`), unapproved temporary port par 403 `Catalog unavailable` aur zero chat requests. API: `Origin: http://evil.example` par 403. | Pass |
| SC-07 | Optional setting enable/disable ke baad same answers. | Naya `test_optional_setting_changes_leave_supported_answers_unchanged`: 4 sawaal (3 answered, 1 unavailable) pehle, `show_suggestions` off + apply ke baad, project disable → enable ke baad. Teeno baar identical. | Pass |

## Chalaye gaye suites (22 Dec)

| Suite | Result |
|---|---|
| Python + private PostgreSQL (`TEST_LOCAL_POSTGRES=1`) | 467 passed |
| Simulated widget (`node tests/widget.test.mjs`) | 24 passed |
| Chrome widget (`tests/widget.browser.cjs`, puppeteer-core 25.16.0) | Pass |
| smoke_local / smoke_conversation / smoke_site / smoke_nutrition | Sab pass. Conversation 9/9. |
| Local Postgres counts pehle aur baad mein | 3 snapshots, 48 products, 390 sections, 48 passages. Unchanged. |

## Kya verify nahi hua

1. **Real provider swap.** Sirf ek provider (Ollama) hai aur machine par sirf `llama3.2` installed hai. `qwen3:4b` allowed hai par installed nahi. SC-05 ka swap fake Ollama se test hua, real do-model comparison nahi hua.
2. **SC-07 ke liye koi feature registry nahi hai.** Modules sirf documents hain. Isliye "optional feature" ko do real optional settings (`show_suggestions`, project enable/disable) se verify kiya.

## Verification ke dauran mili galtiyan

- Pehle ka `model_checked` Llama rewrite do tests tod raha tha (ek Postgres test jo skip ho raha tha, ek Chrome assertion). Dono theek kiye.
- Rewrite ne price jawab 0.1 s se 3 s kar diya aur 10 simultaneous users mein aakhri ko 32.6 s lagte the. Verified sentence ab facts ke hisaab se cache hota hai. Ab warm 0.11 s aur 10 simultaneous mein slowest 1.0 s.
