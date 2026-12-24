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
