import pytest

from app.main import site_url


@pytest.mark.parametrize(
    "value,expected",
    [
        ("https://winkies.co.in", "https://winkies.co.in"),
        ("https://winkies.co.in/", "https://winkies.co.in"),
        ("http://localhost:3001", "http://localhost:3001"),
        ("http://winkies.co.in", ""),  # plain http only for this machine
        ("https://winkies.co.in/shop", ""),
        ("https://user:pw@winkies.co.in", ""),
        ("https://winkies.co.in?x=1", ""),
        ("javascript:alert(1)", ""),
        ("", ""),
    ],
)
def test_site_url_accepts_only_a_plain_origin(monkeypatch, value, expected):
    monkeypatch.setenv("CHATBOT_SITE_URL", value)
    assert site_url() == expected


@pytest.mark.parametrize(
    "value,expected",
    [("", "0"), ("0", "0"), ("no", "0"), ("1", "1"), ("true", "1"), ("YES", "1")],
)
def test_the_source_note_is_off_unless_the_operator_turns_it_on(
    monkeypatch, value, expected
):
    from app.main import show_sources

    monkeypatch.setenv("CHATBOT_SHOW_SOURCES", value)
    assert show_sources() == expected
