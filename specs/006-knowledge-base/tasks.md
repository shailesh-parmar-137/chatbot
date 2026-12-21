# Phase 006 tasks

- [x] T001 Preserve amounts, units, negation and source ranges during chunking.
- [x] T002 Migrate old snapshots and enforce per-project passage access.
- [x] T003 Publish complete, verified passage vectors atomically.
- [x] T004 Rank passages per product and block invalid active snapshots.
- [x] T005 Verify refresh, isolation, recovery and operator guidance.

## Local verification

- SC-001. Offline formatting and boundary tests preserved negation, units, amounts and Unicode source ranges.
- SC-002. Three synthetic products produced ten linked passages. Nine vectors failed publication.
- SC-003. A read during embedding returned the old name, price and version. The next read after publication returned the new set. An in-flight version change aborted the answer.
- SC-004. Missing vectors, empty input and duplicate slugs left the previous version and timestamps unchanged.
- SC-005. Synthetic price, vector, passage, integrity record and model identity changes blocked retrieval before inference or source access.

The private migration ran twice. All 105 Python tests and 3 widget tests passed. Seven localhost smoke questions used the same 16-product snapshot and source timestamp. No external catalog reads were made.
