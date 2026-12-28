from types import SimpleNamespace

from starlette.requests import Request

from app import main, share

SITE = "https://abc-3001.example.test"
SERVICE = "https://abc-8010.example.test"


def request(host, headers=(), path="/v1/chat", scheme="http"):
    raw = [(b"host", host.encode()), *((k.encode(), v.encode()) for k, v in headers)]
    return Request(
        {
            "type": "http",
            "method": "GET",
            "path": path,
            "headers": raw,
            "scheme": scheme,
            "query_string": b"",
            "server": ("x", 80),
        }
    )


profile = SimpleNamespace(
    project=SimpleNamespace(
        origins=[
            "http://127.0.0.1:8010",
            "http://localhost:8010",
            "http://localhost:3001",
        ]
    )
)


def test_sharing_is_off_by_default(monkeypatch):
    monkeypatch.delenv("CHATBOT_SHARE_ORIGINS", raising=False)
    monkeypatch.setattr(share.envfile, "load", lambda: None)
    assert share.origins() == frozenset()
    assert not main.allowed(request("abc-8010.example.test"), profile)


def test_only_plain_https_origins_are_accepted(monkeypatch):
    monkeypatch.setattr(share.envfile, "load", lambda: None)
    monkeypatch.setenv(
        "CHATBOT_SHARE_ORIGINS",
        f"{SITE}/, http://plain.test, https://a.test/path, https://u@a.test, {SERVICE}",
    )
    assert share.origins() == {SITE, SERVICE}


def test_shared_origins_use_the_same_checks(monkeypatch):
    monkeypatch.setattr(share.envfile, "load", lambda: None)
    monkeypatch.setenv("CHATBOT_SHARE_ORIGINS", f"{SITE},{SERVICE}")
    host = "abc-8010.example.test"
    chat = [("origin", SERVICE), ("sec-fetch-site", "same-origin")]
    assert main.allowed(request(host, chat), profile)
    # a different site, or another host that was not listed, is still refused
    assert not main.allowed(request(host, [("origin", "https://evil.test")]), profile)
    assert not main.allowed(request("other.example.test", chat), profile)
    assert not main.allowed(
        request(host, [("origin", SITE), ("sec-fetch-site", "same-origin")]), profile
    )
    panel = [("referer", SITE + "/"), ("sec-fetch-dest", "iframe")]
    assert main.allowed(request(host, panel, "/panel"), profile)
    assert not main.allowed(
        request(
            host,
            [("referer", "https://evil.test/"), ("sec-fetch-dest", "iframe")],
            "/panel",
        ),
        profile,
    )


def test_tunnel_names_the_public_host_in_x_forwarded_host(monkeypatch):
    monkeypatch.setattr(share.envfile, "load", lambda: None)
    monkeypatch.setenv("CHATBOT_SHARE_ORIGINS", f"{SITE},{SERVICE}")
    forwarded = [("x-forwarded-host", "abc-8010.example.test")]
    chat = [("origin", SERVICE), ("sec-fetch-site", "same-origin"), *forwarded]
    assert main.allowed(request("localhost:8010", chat, scheme="https"), profile)
    unlisted = [("x-forwarded-host", "evil.test"), ("origin", "https://evil.test")]
    assert not main.allowed(
        request("localhost:8010", unlisted, scheme="https"), profile
    )


def test_tunnel_rewritten_origin_needs_the_browsers_same_origin_marker(monkeypatch):
    monkeypatch.setattr(share.envfile, "load", lambda: None)
    monkeypatch.setenv("CHATBOT_SHARE_ORIGINS", f"{SITE},{SERVICE}")
    forwarded = ("x-forwarded-host", "abc-8010.example.test")
    rewritten = ("origin", "http://localhost:8010")
    same = ("sec-fetch-site", "same-origin")
    host = "localhost:8010"
    assert main.allowed(
        request(host, [forwarded, rewritten, same], scheme="https"), profile
    )
    cross = ("sec-fetch-site", "cross-site")
    assert not main.allowed(
        request(host, [forwarded, rewritten, cross], scheme="https"), profile
    )


def test_site_proxying_the_panel_through_the_tunnel(monkeypatch):
    monkeypatch.setattr(share.envfile, "load", lambda: None)
    monkeypatch.setenv("CHATBOT_SHARE_ORIGINS", f"{SITE},{SERVICE}")
    forwarded = ("x-forwarded-host", "abc-3001.example.test")
    chat = [
        forwarded,
        ("origin", "http://localhost:3001"),
        ("sec-fetch-site", "same-origin"),
    ]
    assert main.allowed(request("127.0.0.1:8010", chat), profile)
    cross = [
        forwarded,
        ("origin", "http://localhost:3001"),
        ("sec-fetch-site", "cross-site"),
    ]
    assert not main.allowed(request("127.0.0.1:8010", cross), profile)
