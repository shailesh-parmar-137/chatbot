from app import golden


def test_the_golden_file_is_well_formed_and_has_no_duplicates():
    rows = list(golden.cases())
    assert len(rows) >= 20
    questions = [row[1] for row in rows]
    assert len(questions) == len(set(questions))
    assert all(
        row[2] in {"answered", "unavailable", "clarify", "conflict", "conversation"}
        for row in rows
    )


def test_check_reports_only_real_differences():
    reply = {"status": "answered", "wording": "buy_links", "answer": "Open it below."}
    assert golden.check("answered", "buy_links", "", reply) == []
    assert golden.check("answered", "*", "", reply) == []
    assert golden.check("answered", "buy_links", "http", reply) == []
    assert golden.check("unavailable", "buy_links", "", reply)
    assert golden.check("answered", "currency", "", reply)
    assert golden.check("answered", "*", "below", reply)
    # Words that must never reach a customer are caught on every line.
    leaked = {"status": "answered", "wording": None, "answer": "Catalog matches\n• x"}
    assert golden.check("answered", "*", "", leaked)
