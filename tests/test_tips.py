from types import SimpleNamespace

from app import tips

INDEX = SimpleNamespace(
    products={
        "a": {"name": "Winkies Choco Swiss Roll", "price": "100.00"},
        "b": {"name": "Winkies Classic Slice", "price": "30.00"},
        "c": {"name": "Winkies Novo Vanilla", "price": ""},
    }
)
PROJECT = SimpleNamespace(
    suggestions=["Show Swiss rolls", "When was Winkies launched?"]
)


def test_price_question_gets_price_follow_ups_with_real_names():
    out = tips.make("sabse sasta kya hai", INDEX, PROJECT)
    assert out[:2] == ["cheapest cake", "cake under 100"]
    assert "Winkies Classic Slice price" in out and len(out) == 4


def test_nutrition_and_pack_follow_ups():
    assert all("nutrition" in t for t in tips.make("protein?", INDEX, PROJECT)[:2])
    assert tips.make("kitna weight", INDEX, PROJECT)[0].endswith("pack size")


def test_other_questions_fall_back_to_project_examples_without_repeats():
    assert tips.make("blah", INDEX, PROJECT) == PROJECT.suggestions
    assert len(set(tips.make("price", INDEX, PROJECT))) == len(
        tips.make("price", INDEX, PROJECT)
    )
