"""Local HTTP regression against the 21 December 2026 Winkies staging copy."""

import httpx


def main():
    checks = [
        ("Winkies ke cake kaha bante hai?", "faqs", "Kolkata"),
        ("Can I heat your cakes?", "faqs", "microwave"),
        ("Winkies ki shuruaat kis saal hui?", "about-us", "2016"),
        ("Swiss Roll kab launch hua tha?", "about-us", "2011"),
        ("What happened in 2021?", "about-us", "FSSAI"),
        ("What happened in 2022?", "about-us", "Blinkit"),
        ("Winkies ke kitne stores hain?", "about-us", "380,000+"),
        ("Winkies ki kitni factories hain?", "about-us", "4 Mega Factories"),
        ("How do you protect my information?", "privacy-policy", "Liability"),
        ("Winkies Choco Swiss Roll mein egg hai kya?", None, None),
        ("Can I heat a mango cheesecake?", None, None),
        ("Shipping policy", None, None),
        ("Refund policy kya hai?", None, None),
        (
            "Winkies Choco Swiss Roll highlights",
            "products/winkies-choco-swiss-roll",
            "Highlights",
        ),
    ]
    with httpx.Client(
        base_url="http://127.0.0.1:8010", trust_env=False, timeout=150
    ) as client:

        def chat(q, lang="auto"):
            return (
                client.post(
                    "/v1/chat",
                    json=dict(project_id="winkies", question=q, language=lang),
                )
                .raise_for_status()
                .json()
            )

        for question, slug, term in checks:
            r = chat(question)
            print(
                question,
                r["status"],
                [c.get("section_ids") for c in r["citations"]],
                flush=True,
            )
            if not slug:
                assert r["status"] == "unavailable" and not r["citations"]
                continue
            (c,) = r["citations"]
            assert (
                c["slug"] == slug
                and c["snapshot_id"] == r["snapshot_id"]
                and c["section_ids"]
            )
            assert term in r["answer"]
            if term == "Kolkata":
                assert c["selection"] == "model_confirmed" and "pest" not in r["answer"]
            if term == "Blinkit":
                assert "Sweet Equity" in r["answer"] and len(c["section_ids"]) == 2
        for question, expected in [
            ("Winkies Choco Swiss Roll weight", "165GM"),
            ("Winkies Tutti Frutti Slice Cake iski prize kya hai", "₹60.00"),
            ("When was Winkies launched?", "2016"),
        ]:
            results = [chat(question, lang) for lang in ("en", "hi", "hinglish")]
            assert all(
                expected in r["reply"] and r["citations"] == results[0]["citations"]
                for r in results
            )
            assert len({r["reply"] for r in results}) == 3
            print(question, "verified across three languages", flush=True)


if __name__ == "__main__":
    main()
