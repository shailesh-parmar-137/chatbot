"""Ask the running bot every question in training/golden.tsv and print only the failures.

Each line: question <TAB> status <TAB> wording (* = any) <TAB> text that must NOT appear (optional).
When a visitor finds a wrong answer, fix it once and add one line here. After that, nobody
has to look at that question again: this command checks it, and every other one, in seconds.

    .venv/bin/python -m app.golden            # all lines, needs the service on port 8010
    .venv/bin/python -m app.golden --url http://127.0.0.1:8010
"""

import argparse
import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

FILE = Path(__file__).resolve().parent.parent / "training" / "golden.tsv"
# Words that must never reach a customer, whatever the question was.
NEVER = (
    "Catalog matches",
    "Catalog mein ye mile",
    "Traceback",
    "Internal Server Error",
)


def cases(path=FILE):
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip() or line.startswith("#"):
            continue
        cells = line.split("\t")
        if len(cells) < 3:
            raise ValueError(
                f"{path.name} line {number}: need question, status, wording"
            )
        yield number, cells[0], cells[1], cells[2], (cells[3] if len(cells) > 3 else "")


def ask(url, question):
    body = json.dumps({"project_id": "winkies", "question": question}).encode()
    request = urllib.request.Request(
        url + "/v1/chat", body, {"Content-Type": "application/json"}
    )
    for _ in range(6):
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                return json.load(response)
        except urllib.error.HTTPError as error:
            if error.code != 429:
                return {"status": f"http {error.code}", "wording": None, "answer": ""}
            # The service limits questions per minute: wait as it asks, then ask again.
            time.sleep(min(int(error.headers.get("Retry-After", "10")), 30) + 1)
    return {"status": "http 429", "wording": None, "answer": ""}


def check(expected_status, expected_wording, forbidden, reply):
    problems = []
    if reply.get("status") != expected_status:
        problems.append(f"status {reply.get('status')} (wanted {expected_status})")
    if expected_wording != "*" and reply.get("wording") != (
        None if expected_wording == "-" else expected_wording
    ):
        problems.append(f"wording {reply.get('wording')} (wanted {expected_wording})")
    text = reply.get("answer") or ""
    for word in (*NEVER, *([forbidden] if forbidden else [])):
        if word and word in text:
            problems.append(f"answer contains '{word}'")
    return problems


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--url", default="http://127.0.0.1:8010")
    args = parser.parse_args()
    total = failed = 0
    for number, question, status, wording, forbidden in cases():
        total += 1
        problems = check(status, wording, forbidden, ask(args.url, question))
        if problems:
            failed += 1
            print(f"line {number}: {question!r}\n    " + "; ".join(problems))
    print(f"{total - failed}/{total} questions are answered as expected")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
