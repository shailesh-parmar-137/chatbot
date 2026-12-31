from app import ratelimit


def test_one_visitor_is_limited_and_others_are_not(monkeypatch):
    monkeypatch.setenv("CHATBOT_RATE_PER_MINUTE", "3")
    monkeypatch.setenv("CHATBOT_RATE_GLOBAL", "0")
    ratelimit.reset()
    assert [ratelimit.retry_after("a", now=n) for n in (0, 1, 2)] == [0, 0, 0]
    wait = ratelimit.retry_after("a", now=3)
    assert 1 <= wait <= 60
    assert ratelimit.retry_after("b", now=3) == 0  # another visitor is unaffected
    assert ratelimit.retry_after("a", now=61) == 0  # the window slides


def test_everyone_together_is_limited_to_protect_the_ai_quota(monkeypatch):
    monkeypatch.setenv("CHATBOT_RATE_PER_MINUTE", "0")
    monkeypatch.setenv("CHATBOT_RATE_GLOBAL", "4")
    ratelimit.reset()
    assert all(ratelimit.retry_after(f"v{n}", now=n) == 0 for n in range(4))
    assert ratelimit.retry_after("v9", now=5) > 0


def test_zero_turns_a_limit_off(monkeypatch):
    monkeypatch.setenv("CHATBOT_RATE_PER_MINUTE", "0")
    monkeypatch.setenv("CHATBOT_RATE_GLOBAL", "0")
    ratelimit.reset()
    assert all(ratelimit.retry_after("a", now=n) == 0 for n in range(500))


def test_visitor_is_the_first_forwarded_address():
    class Request:
        headers = {"x-forwarded-for": "203.0.113.7, 10.0.0.1"}
        client = type("C", (), {"host": "127.0.0.1"})()

    assert ratelimit.visitor_id(Request()) == "203.0.113.7"
    Request.headers = {}
    assert ratelimit.visitor_id(Request()) == "127.0.0.1"


def test_model_budget_keeps_room_for_the_calls_that_decide_the_answer(monkeypatch):
    monkeypatch.setenv("CHATBOT_MODEL_PER_MINUTE", "5")
    ratelimit.reset()
    assert [ratelimit.model_slot(reserve=3, now=n) for n in (0, 1, 2)] == [
        True,
        True,
        False,
    ]
    assert all(
        ratelimit.model_slot(now=n) for n in (3, 4, 5)
    )  # essential calls still pass
    assert not ratelimit.model_slot(now=6)
    assert ratelimit.model_slot(now=61)  # the minute has moved on
