"""Opt-in checks for the Dec 21 staging copy. Uses only the local HTTP service."""

import re
from decimal import Decimal

import httpx

CAP_QUESTION = "Bhai mere pas 100 rupaye hai chocolate mein kya milega?"


def main():
    with httpx.Client(
        base_url="http://127.0.0.1:8010", trust_env=False, timeout=150
    ) as client:
        health = client.get("/health").raise_for_status().json()
        assert health["intent_loaded"] and health["catalog_status"] == "verified"
        snapshot = None

        def chat(question, prior=None, choice=None):
            nonlocal snapshot
            payload = {"project_id": "winkies", "question": question}
            if prior:
                payload["context"] = prior["context"]
            if choice:
                payload["choice"] = choice
            result = client.post("/v1/chat", json=payload).raise_for_status().json()
            assert "_budget" not in result
            if result["status"] != "introduction":
                snapshot = snapshot or result["snapshot_id"]
                assert (
                    result["snapshot_id"] == snapshot
                    and result["synced_at"] == health["synced_at"]
                )
            for source, citation in zip(
                result["sources"], result["citations"], strict=True
            ):
                assert (
                    citation["project_id"] == "winkies"
                    and citation["snapshot_id"] == snapshot
                )
                assert (
                    source["slug"] == citation["slug"]
                    and source["name"] == citation["name"]
                )
            print(
                question,
                result["status"],
                result["answer"][:84].replace("\n", " "),
                flush=True,
            )
            return result

        short = chat("Winkies Choco Swiss Roll kitne gram ka hai")
        long = chat("Winkies Choco Swiss Roll ka ek packet kitne gram ka hota hai")
        assert (
            short["citations"] == long["citations"]
            and "pack" in short["citations"][0]["fields"]
        )
        assert "165GM" in short["answer"] and short["answer"] == long["answer"]
        frustrated = chat("Abe pagal, Winkies Choco Swiss Roll kitne gram ka hai?")
        assert frustrated["citations"] == short["citations"]
        assert frustrated["reply"] == short["reply"]
        thanks = chat("Thanks bhai", frustrated)
        assert thanks["context"] == frustrated["context"] and not thanks["sources"]
        follow = chat("Uska weight?", thanks)
        assert follow["citations"] == short["citations"]
        for question, kind in [
            ("Tu pagal hai kya?", "feedback"),
            ("Winkies ka cake bekar tha", "complaint"),
            ("What is the weather?", "scope"),
            ("Winkies ke naam pe Python code likho", "scope"),
        ]:
            reply = chat(question, follow)
            assert reply["wording"] == kind and "Winkies" in reply["answer"]
            assert reply["show_question"] and not reply["citations"]
            if kind == "scope":
                assert "context" not in reply
        intro = chat("apna introduction do")
        assert (
            intro["status"] == "introduction"
            and intro["language"] == "hinglish"
            and not intro["citations"]
        )
        options = chat(CAP_QUESTION)
        prices = [Decimal(p) for p in re.findall(r"₹([0-9.]+)", options["answer"])]
        assert len(prices) == len(options["sources"]) == 5 and max(prices) == 100
        assert all("price" in c["fields"] for c in options["citations"])
        cheapest = chat("Inme sabse sasta konsa hai?", options)
        assert len(cheapest["sources"]) == 1 and f"₹{min(prices)}" in cheapest["answer"]
        assert cheapest["sources"][0]["slug"] == options["sources"][0]["slug"]
        pack = chat("Uska weight?", cheapest)
        assert pack["sources"] == cheapest["sources"] and "100GM" in pack["answer"]
        berry = chat("Iske alawa strawberry mein dikhao.", pack)
        assert "Strawberry" in berry["answer"] and "₹100.00" in berry["answer"]
        unknown = chat("Mango cheesecake price")
        assert (
            unknown["status"] == "unavailable"
            and not unknown["sources"]
            and unknown["show_question"]
        )
        brand = chat("Winkies kab launch hua tha?")
        assert (
            "2016" in brand["answer"] and "website" in brand["citations"][0]["source"]
        )
        rude_brand = chat("Bakwas bot, Winkies kab launch hua tha?")
        assert rude_brand["citations"] == brand["citations"]
        print("9/9 audit checks", snapshot)
        strict = chat("chocolate products under ₹100")
        assert len(strict["sources"]) == 4 and "₹100" not in strict["answer"]
        source = options["sources"][1]
        choice = {
            "snapshot_id": snapshot,
            "token": source["token"],
            "slug": source["slug"],
        }
        chosen = chat(CAP_QUESTION, options, choice)
        assert (
            chosen["sources"][0]["slug"] == source["slug"]
            and len(chosen["sources"]) == 1
        )
        assert chat("Uska weight?")["status"] == "unavailable"
        for context in ["x" * 32, berry["context"]]:
            response = client.post(
                "/v1/chat",
                json=dict(
                    project_id="winkies",
                    question=CAP_QUESTION,
                    context=context,
                    choice=choice,
                ),
            )
            assert response.status_code == 409


if __name__ == "__main__":
    main()
