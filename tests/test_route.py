import csv

import pytest

from app import route


def vec(*parts):
    """Tiny 4-d vectors: one axis per kind of question plus a shared offset."""
    return [1.0 + p for p in parts]


class Fake:
    identity = "fake/embedding"

    def __init__(self, table):
        self.table = table
        self.calls = []

    def embed(self, texts):
        self.calls.append(list(texts))
        return [self.table[t] for t in texts]


TABLE = {
    "list everything": vec(2, 0, 0, 0),
    "show all items": vec(1.9, 0.1, 0, 0),
    "where to get it": vec(0, 2, 0, 0),
    "which app has it": vec(0.1, 1.9, 0, 0),
    "what is the price": vec(0, 0, 2, 0),
    "who are you": vec(0, 0, 0, 2),
}


@pytest.fixture
def files(tmp_path, monkeypatch):
    data = tmp_path / "routes.tsv"
    data.write_text(
        "label\tlanguage\tphrase\n"
        "catalog\ten\tlist everything\n"
        "where_to_buy\ten\twhere to get it\n"
        "none\ten\twhat is the price\n"
        "none\ten\twho are you\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(route, "DATA", data)
    monkeypatch.setattr(route, "ARTIFACT", tmp_path / "route.json")
    monkeypatch.setattr(route, "CANDIDATES", tmp_path / "candidates.tsv")
    route._loaded.cache_clear()
    return data


def test_shipped_examples_are_valid_and_cover_every_kind():
    rows = route.phrases(route.DATA)
    counts = {}
    for label, _, _ in rows:
        counts[label] = counts.get(label, 0) + 1
    assert set(counts) == set(route.LABELS)
    assert all(n >= 10 for n in counts.values())


@pytest.mark.parametrize(
    "line",
    [
        "banana\ten\tsomething",
        "catalog\tfr\tliste",
        "catalog\ten\tmy email is a@b.co and password is x",
        "catalog\ten\t",
    ],
)
def test_bad_examples_are_rejected(files, line):
    files.write_text(files.read_text() + line + "\n", encoding="utf-8")
    with pytest.raises(ValueError):
        route.phrases()


def test_duplicates_are_rejected(files):
    files.write_text(
        files.read_text() + "catalog\ten\tList everything?\n", encoding="utf-8"
    )
    with pytest.raises(ValueError):
        route.phrases()


def test_build_is_incremental_and_routing_needs_the_same_embedder(files):
    provider = Fake(TABLE)
    assert route.build(provider) == (4, 4)
    assert route.build(provider) == (0, 4)
    assert len(provider.calls) == 1
    router = route.load(provider.identity)
    assert router.pick(TABLE["show all items"])[0] == "catalog"
    assert router.pick(TABLE["which app has it"])[0] == "where_to_buy"
    assert route.load("another/embedding") is None


def test_unclear_or_negative_questions_are_not_routed(files):
    provider = Fake(TABLE | {"both": vec(1, 1, 0, 0), "blank": vec(0, 0, 0, 0.01)})
    route.build(provider)
    router = route.load(provider.identity)
    assert router.pick(TABLE["what is the price"])[0] == "none"
    assert router.pick(vec(1, 1, 0, 0))[0] == "none"  # equally close to two kinds


def test_route_returns_none_without_a_saved_model(files):
    assert route.route("anything", Fake(TABLE)) is None


def test_suggest_and_apply_teach_a_new_phrase_after_approval(files, monkeypatch):
    from types import SimpleNamespace

    table = TABLE | {"sab kuch dikhao": vec(1.8, 0.2, 0, 0)}
    provider = Fake(table)
    route.build(provider)
    rows = [
        {"kind": "no_answer", "question": "sab kuch dikhao"},
        {"kind": "routed", "question": "sab kuch dikhao"},
        {"kind": "no_answer", "question": "list everything"},  # already known
    ]
    monkeypatch.setattr(route.review, "load", lambda: rows)
    monkeypatch.setattr(
        route.review, "recheck", lambda qs: {q: "no_answer" for q in qs}
    )
    assert route.suggest(provider, None) == 0
    with route.CANDIDATES.open(encoding="utf-8", newline="") as f:
        found = list(csv.DictReader(f, delimiter="\t"))
    assert [r["question"] for r in found] == ["sab kuch dikhao"]
    assert found[0]["count"] == "2" and found[0]["suggested"] == "catalog"
    # nothing is learned until someone writes "ok"
    assert route.apply(provider, SimpleNamespace(languages=["en"], aliases={})) == 0
    assert "sab kuch dikhao" not in route.DATA.read_text(encoding="utf-8")
    text = route.CANDIDATES.read_text(encoding="utf-8").replace("\t\n", "\ty\n")
    route.CANDIDATES.write_text(text, encoding="utf-8")
    from app.projects import load_project

    assert route.apply(provider, load_project()) == 0
    assert "sab kuch dikhao" in route.DATA.read_text(encoding="utf-8")
    assert not route.CANDIDATES.exists()
    assert route.load(provider.identity).pick(table["sab kuch dikhao"])[0] == "catalog"
