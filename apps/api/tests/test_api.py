from fastapi.testclient import TestClient

from claims.main import create_app
from claims.slices.ask.service import Answer

TOKEN = "t" * 32


def client():
    app = create_app(api_token=TOKEN, ask=lambda q: Answer(text="Covered [1].", citations=[], withheld=False))
    return TestClient(app)


def test_healthz_is_open():
    assert client().get("/healthz").json() == {"status": "ok"}


def test_ask_requires_token():
    assert client().post("/api/v1/ask", json={"question": "hail?"}).status_code == 401
    bad = {"Authorization": "Bearer wrong"}
    assert client().post("/api/v1/ask", json={"question": "hail?"}, headers=bad).status_code == 401


def test_ask_with_token():
    r = client().post("/api/v1/ask", json={"question": "hail?"}, headers={"Authorization": f"Bearer {TOKEN}"})
    assert r.status_code == 200 and r.json()["text"] == "Covered [1]."


def test_question_length_is_bounded():
    r = client().post("/api/v1/ask", json={"question": "x" * 2001}, headers={"Authorization": f"Bearer {TOKEN}"})
    assert r.status_code == 422


def test_short_api_token_is_refused():
    import pytest
    with pytest.raises(ValueError):
        create_app(api_token="short", ask=lambda q: None)
