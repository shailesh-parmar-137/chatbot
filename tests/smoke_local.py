"""Explicit local smoke test against the current Winkies staging snapshot."""

from uuid import UUID

import httpx


def check_citations(result):
    citations = result["citations"]
    assert bool(citations) == (result["status"] in {"answered", "clarify"})
    for source, citation in zip(result["sources"], citations, strict=True):
        assert citation["project_id"] == "winkies"
        assert citation["name"] == source["name"]
        assert citation["slug"] == source["slug"]
        assert citation["synced_at"] == result["synced_at"]
        assert citation["snapshot_id"] == result["snapshot_id"]
        assert "name" in citation["fields"]
        assert not set(result["missing_fields"]).intersection(citation["fields"])


cases = [
    ("Novo Vanilla ki price kya hai?", "answered"),
    ("नोवो वनीला की कीमत क्या है?", "answered"),
    ("Novo Vnailla price", "answered"),
    ("Novo Vanila price", "answered"),
    ("Show Swiss rolls", "answered"),
    ("Novo ki price?", "clarify"),
    ("Mango cheesecake price", "unavailable"),
    ("Update Novo Vanilla price", "unavailable"),
    ("Tell me about English Tea Cake", "answered"),
    ("Novo Vanilla ki price aur pack kya hai?", "answered"),
    ("Double Caramel Swiss Roll price and pack", "answered"),
    ("Show Strawberry Swiss rolls", "answered"),
    ("Novo ke flavours dikhao", "answered"),
    ("Double Caramel Swiss Roll 228 g price", "answered"),
    ("Double Caramel Swiss Roll 200 g price", "unavailable"),
    ("Is Veg Fruit Slice Cake eggless?", "unavailable"),
    ("Add Novo Vanilla to cart", "unavailable"),
    ("Novo Vanilla ka pack?", "answered"),
]
with httpx.Client(
    base_url="http://127.0.0.1:8010", timeout=150, trust_env=False
) as client:
    health = client.get("/health").raise_for_status().json()
    assert health["catalog_status"] == "verified"
    assert health["passage_count"] >= health["product_count"] > 0
    snapshot = None
    reference = None
    for i, (q, expected) in enumerate(cases):
        result = (
            client.post("/v1/chat", json={"project_id": "winkies", "question": q})
            .raise_for_status()
            .json()
        )
        print(q, result["status"], result["answer"][:180], flush=True)
        assert result["status"] == expected, result
        check_citations(result)
        if q.startswith("Show") or "flavours" in q:
            family = "novo" if "flavours" in q else "swiss roll"
            assert all(family in s["name"].lower() for s in result["sources"])
            assert all(
                set(c["fields"]) <= {"name", "pack"} for c in result["citations"]
            )
            if "Strawberry" in q:
                assert len(result["sources"]) == 1
                assert "Strawberry" in result["sources"][0]["label"]
            else:
                assert len(result["sources"]) >= 2
        if "228 g" in q:
            assert "228GM" in result["answer"]
            assert "exact price for this pack is unconfirmed" in result["answer"]
            assert result["citations"][0]["fields"] == ["name", "price", "pack"]
        if "ka pack?" in q:
            assert result["missing_fields"] == []
            assert result["citations"][0]["fields"] == ["name", "pack"]
        if "price aur pack" in q or "price and pack" in q:
            assert set(result["citations"][0]["fields"]) | set(
                result["missing_fields"]
            ) == {"name", "price", "pack"}
        snapshot = snapshot or UUID(result["snapshot_id"])
        assert UUID(result["snapshot_id"]) == snapshot
        assert result["synced_at"] == health["synced_at"]
        if expected == "answered":
            assert result["sources"]
        if expected == "clarify":
            assert len(result["sources"]) > 1
            assert "₹" not in result["answer"]
            for source in result["sources"]:
                follow_up = (
                    client.post(
                        "/v1/chat",
                        json={
                            "project_id": "winkies",
                            "question": q,
                            "choice": {
                                "slug": source["slug"],
                                "token": source["token"],
                                "snapshot_id": result["snapshot_id"],
                            },
                        },
                    )
                    .raise_for_status()
                    .json()
                )
                assert follow_up["status"] == "answered"
                assert follow_up["language"] == result["language"] == "hinglish"
                assert "price" in follow_up["citations"][0]["fields"]
                check_citations(follow_up)
                assert [s["slug"] for s in follow_up["sources"]] == [source["slug"]]
                assert UUID(follow_up["snapshot_id"]) == snapshot
                print("Choice verified", source["name"], flush=True)
        if i < 4:  # Original, Hindi and two spelling variants.
            reference = reference or result["sources"]
            assert result["sources"] == reference and len(reference) == 1

    verified_price = None
    for language, label in [
        ("en", "Starting price"),
        ("hi", "शुरुआती कीमत"),
        ("hinglish", "Shuruaati price"),
    ]:
        result = (
            client.post(
                "/v1/chat",
                json={
                    "project_id": "winkies",
                    "language": language,
                    "question": "Novo Vanilla price?",
                },
            )
            .raise_for_status()
            .json()
        )
        check_citations(result)
        assert result["language"] == language and label in result["answer"]
        assert (
            result["sources"] == reference and UUID(result["snapshot_id"]) == snapshot
        )
        price = result["answer"].split(label + " · ")[1]
        verified_price = verified_price or price
        assert verified_price == price and price.startswith("₹")
        print("Language verified", language, flush=True)
