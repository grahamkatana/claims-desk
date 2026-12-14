"""HTTP API. Every route except /healthz needs the bearer token."""
import hmac
from typing import Callable

from fastapi import Depends, FastAPI, Header, HTTPException
from pydantic import BaseModel, Field

from app.features.ask.service import Answer


class AskIn(BaseModel):
    question: str = Field(min_length=1, max_length=2000)


def create_app(api_token: str, ask: Callable[[str], Answer]) -> FastAPI:
    if len(api_token) < 32:
        raise ValueError("CD_API_TOKEN must be at least 32 characters")
    app = FastAPI(title="Claims Desk", docs_url=None, redoc_url=None, openapi_url=None)

    def auth(authorization: str = Header(default="")):
        if not hmac.compare_digest(authorization.encode(), f"Bearer {api_token}".encode()):
            raise HTTPException(401, "unauthorised")

    @app.get("/healthz")
    def healthz():
        return {"status": "ok"}

    @app.post("/api/v1/ask", dependencies=[Depends(auth)])
    def ask_route(body: AskIn):
        return ask(body.question)

    return app


def build() -> FastAPI:
    """Production entry point: uvicorn app.main:build --factory (settings from the environment)."""
    from app.core.azure import Azure
    from app.core.config import Settings
    from app.features.ask.service import answer
    from app.features.retrieval.service import search

    s = Settings()
    az = Azure(s)
    retrieve = lambda q: search(q, az.search, embed=lambda t: az.embed([t])[0], min_score=s.min_score)  # noqa: E731
    return create_app(s.api_token.get_secret_value(), ask=lambda q: answer(q, retrieve, az.chat))
