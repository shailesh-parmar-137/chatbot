import app.learn as learn


def test_only_clean_short_questions_are_learnable():
    assert learn.usable("100 se sasta kya hai")
    assert not learn.usable("call me on 9876543210")
    assert not learn.usable("a|b")
    assert not learn.usable("x" * 200)


def test_only_approved_rows_with_valid_labels_are_used(tmp_path, monkeypatch):
    path = tmp_path / "candidates.tsv"
    path.write_text(
        "count\tlanguage\tquestion\tsuggested\tconfidence\tok\n"
        "2\ten\tcheapest cake please\tcheapest\t0.7\ty\n"
        "1\ten\tshow cupcakes\tother\t0.4\tbrowse\n"
        "1\ten\tdelivery time\tother\t0.6\t\n"
        "1\ten\tfree gift\tother\t0.6\tmaybe\n"
        "1\ten\tmy phone is 9876543210\tother\t0.6\ty\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(learn, "CANDIDATES", path)
    assert dict(learn.approved()) == {
        ("cheapest", "en"): ["cheapest cake please"],
        ("browse", "en"): ["show cupcakes"],
    }
