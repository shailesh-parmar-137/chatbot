"""Exercise the Dec 21 reviewed staging snapshot via the local API only."""

import httpx


def main():
    with httpx.Client(
        base_url="http://127.0.0.1:8010", timeout=150, trust_env=False
    ) as client:

        def ask(question, prior=None):
            data = {"project_id": "winkies", "question": question}
            if prior:
                data["context"] = prior["context"]
            response = client.post("/v1/chat", json=data).raise_for_status().json()
            assert not any(key.startswith("_") for key in response)
            return response

        first = ask("Winkies Tutti Frutti Slice Cake")
        label = ask("isme nutritional kitne hai", first)
        assert (
            label["sources"] == first["sources"]
            and label["wording"] == "nutrition_label"
        )
        assert all(
            part in label["reply"]
            for part in ("100 g", "395.79 kcal", "Protein 4.99 g", "ek aur product")
        )
        for prior in [
            label,
            ask("35 g mein calories?", label),
            ask("isme fiber kitna hai?", label),
        ]:
            if prior is not label:
                assert (
                    prior["status"] == "unavailable"
                    and prior["context"] == label["context"]
                )
            price = ask("ye product kitne prize kya hai gandu", prior)
            assert price["sources"] == label["sources"] and "₹60.00" in price["reply"]
        products = ask("Show products")
        verified = set()
        for product in products["sources"]:
            r = ask(product["name"] + " nutrition label")
            assert r.get("wording") == "nutrition_label", product["slug"]
            (citation,) = r["citations"]
            assert (
                citation["slug"] == product["slug"]
                and citation["selection"] == "product_label"
            )
            assert (
                citation["snapshot_id"] == label["snapshot_id"]
                and "100 g" in r["reply"]
            )
            verified.add(citation["section_ids"][0])
        assert len(verified) == len(products["sources"]) == 16
        print(
            "Tutti Frutti follow-ups and 16 product label references verified",
            label["snapshot_id"],
        )


if __name__ == "__main__":
    main()
