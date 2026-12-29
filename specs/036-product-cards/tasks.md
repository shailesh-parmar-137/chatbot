# Verification

- [x] Keep real Blinkit, Zepto and Instamart links. Drop http, lookalike hosts, user info, other ports, other paths, unknown platforms and script URLs.
- [x] Accept only an https storage-host picture, including names with brackets. Ignore junk metadata keys and the hidden QC comment.
- [x] Cap at four cards, respect allowed fields, skip nutrition, gap and page answers, survive a database without the table.
- [x] "Where can I buy" names one product, uses the kept product after a follow-up, and says so when no link exists.
- [x] Widget re-checks cards, removes a failed picture, drops unsafe cards and shows a card with no buttons.
- [x] Closing keeps the chat, drops an unanswered question, and New chat clears everything.
- [x] A listing offers the next slice, the slice matches it, the last page has no button, out-of-range and wide ranges are refused, and Hinglish gets Hinglish text.
- [x] Staging media refresh: 16 products, 16 pictures, 14 with links.

Run `TEST_LOCAL_POSTGRES=1 .venv/bin/python -m pytest tests/test_media.py tests/test_sync.py` and `node tests/widget.test.mjs`. Not checked in a real browser: a picture blocked by the content policy and a blocked pop-up. Open the customer site once and try one product with three links, one with only Blinkit and one with none.

[Specification](spec.md) · [Operator steps](plan.md)
