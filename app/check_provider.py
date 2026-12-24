"""Try the configured AI provider once. Changes nothing: no sync, no training, no DB write.

python -m app.check_provider
"""

import sys

from app.projects import load_project
from app.provider import provider_for
from app.providers import ModelUnavailable


def main():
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
