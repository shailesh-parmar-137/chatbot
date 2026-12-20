import re
from contextlib import asynccontextmanager
from pathlib import Path
from threading import Lock
from typing import Literal

import httpx
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, ConfigDict, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware

from app.chat import answer
from app.provider import Ollama
from app.store import PROJECT, Index, load, root

WIDGET = Path(__file__).resolve().parents[1] / "widget"
LOCAL = r"http://(?:127\.0\.0\.1|localhost)(?::[0-9]+)?"


@asynccontextmanager
async def lifespan(app):
    app.state.index = None
    app.state.version = None
    yield
    if app.state.index is not None:
        app.state.index.close()


app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])
lock = Lock()


@app.middleware("http")
async def local(request: Request, call_next):
    origin = request.headers.get("origin")
    if origin and not re.fullmatch(LOCAL, origin):
        return JSONResponse(
            status_code=403, content={"detail": "Local development only"}
        )
    response = await call_next(request)
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; frame-ancestors 'self' http://localhost:* http://127.0.0.1:*; object-src 'none'; base-uri 'none'"
    )
    response.headers["Cache-Control"] = "no-store"
    return response


class Query(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    project_id: str
    question: str = Field(min_length=1, max_length=400)
    language: Literal["auto", "en", "hi", "hinglish"] = "auto"


@app.get("/health")
def health():
    return {"project_id": PROJECT, "snapshot_present": (root() / "current").is_file()}


@app.post("/v1/chat")
def chat(query: Query):
    if query.project_id != PROJECT:
        raise HTTPException(404, "Unknown project")
    with lock:
        try:
            version = (root() / "current").read_text()
            provider = Ollama()
            key = (version, provider.identity)
            if app.state.version != key:
                fresh = Index(load(provider.identity))
                if app.state.index is not None:
                    app.state.index.close()
                app.state.index = fresh
                app.state.version = key
            return answer(query.question, app.state.index, provider, query.language)
        except (
            httpx.HTTPError,
            ValueError,
            KeyError,
            OSError,
            TypeError,
            RuntimeError,
            IndexError,
        ):
            raise HTTPException(
                503, "Check local Ollama models and run the manual catalog sync."
            ) from None


@app.get("/")
def demo():
    return FileResponse(WIDGET / "index.html")


@app.get("/panel")
def panel():
    return FileResponse(WIDGET / "panel.html")


@app.get("/widget.js")
def widget_script():
    return FileResponse(WIDGET / "widget.js")


@app.get("/panel.js")
def panel_script():
    return FileResponse(WIDGET / "panel.js")


@app.get("/style.css")
def stylesheet():
    return FileResponse(WIDGET / "style.css")
