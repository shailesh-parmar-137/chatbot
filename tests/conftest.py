import pytest

from app.rag import plans


@pytest.fixture(autouse=True)
def fresh_wording_cache():
    plans.NATURAL.clear()
    yield
    plans.NATURAL.clear()
