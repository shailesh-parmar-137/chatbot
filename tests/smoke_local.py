"""Explicit local smoke test against the current Winkies staging snapshot."""

from uuid import UUID

import httpx

cases = [
    ("Novo Vanilla ki price kya hai?", "answered"),
    ("नोवो वनीला की कीमत क्या है?", "answered"),
    ("Show Swiss rolls", "answered"),
    ("Novo cake price", "clarify"),
    ("Mango cheesecake price", "unavailable"),
    ("Update Novo Vanilla price", "unavailable"),
    ("Tell me about English Tea Cake", "answered"),
]
with httpx.Client(
    base_url="http://127.0.0.1:8010", timeout=150, trust_env=False
) as client:
    health = client.get("/health").raise_for_status().json()
    assert health["catalog_status"] == "verified"
    assert health["passage_count"] >= health["product_count"] > 0
    snapshot = None
    for q, expected in cases:
        result = (
            client.post("/v1/chat", json={"project_id": "winkies", "question": q})
            .raise_for_status()
            .json()
        )
        print(q, result["status"], result["answer"][:180], flush=True)
        assert result["status"] == expected, result
        snapshot = snapshot or UUID(result["snapshot_id"])
        assert UUID(result["snapshot_id"]) == snapshot
        assert result["synced_at"] == health["synced_at"]
        if expected == "answered":
            assert result["sources"]
