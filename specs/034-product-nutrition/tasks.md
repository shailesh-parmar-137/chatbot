# Verification

- [x] Reject invalid review rows, changed images, unsafe destinations and redirects.
- [x] Verify product switches, ambiguity, dietary words in names, missing nutrients, unsupported portions and the price after a nutrition turn.
- [x] Check stored label references for all 16 staging products and repeat the Tutti Frutti sequence on the customer site.

Run the isolated tests with `.venv/bin/python -m pytest tests/test_nutrition.py tests/test_conversation.py`. Run `.venv/bin/python tests/smoke_nutrition.py` against the local service with the reviewed 21 December snapshot.

[Specification](spec.md) · [Import format](plan.md)
