"""Try the configured AI provider once. Changes nothing: no sync, no training, no DB write.

python -m app.check_provider
"""

import sys

from app.projects import load_project
from app.provider import provider_for
from app.providers import ModelUnavailable


def list_models():
    """Model names this key can use (chat endpoint). Nothing is sent but the key, as a header."""
    import os

    import httpx

    from app import envfile

    envfile.load()
    base = os.environ.get("CHATBOT_BASE_URL", "").rstrip("/")
    key = os.environ.get("CHATBOT_API_KEY", "")
    if not base or not key:
        print("CHATBOT_BASE_URL aur CHATBOT_API_KEY .env mein set karo.")
        return 1
    try:
        response = httpx.get(
            base + "/models",
            headers={"Authorization": "Bearer " + key},
            timeout=30,
            trust_env=False,
            follow_redirects=False,
        )
        response.raise_for_status()
        names = sorted(m["id"].removeprefix("models/") for m in response.json()["data"])
    except (httpx.HTTPError, ValueError, KeyError, TypeError) as error:
        print("Model list nahi mili:", type(error).__name__)
        return 1
    print("\n".join(names))
    return 0


def main():
    if "--models" in sys.argv[1:]:
        return list_models()
    project = load_project()
    try:
        provider = provider_for(project.models)
    except ValueError as error:
        print("Settings galat hain:", error)
        return 1
    print("Provider:", provider.answer_identity)
    steps = (
        ("Embedding", lambda: len(provider.embed(["Winkies tea cake price"])[0])),
        (
            "Chat",
            lambda: provider.choose_faq(
                "how much is a cake", ["Cake price", "Contact us"]
            ),
        ),
        (
            "Wording",
            lambda: provider.phrase(
                {"name": "Sample Cake", "starting_price": "₹10.00"}, "en"
            ),
        ),
    )
    failed = 0
    for name, run in steps:
        try:
            print(f"  OK   {name}:", run())
        except ModelUnavailable:
            failed += 1
            print(f"  FAIL {name}: provider ne jawab nahi diya")
            reason = getattr(provider, "last_error", "")
            if reason:
                print("       Wajah:", reason)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
