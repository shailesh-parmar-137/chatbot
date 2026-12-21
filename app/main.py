import re
from pathlib import Path
from threading import Lock
from typing import Literal

import httpx
import psycopg
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, ConfigDict, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware

from app.chat import ask
from app.database import session
from app.projects import PILOT
from app.store import active

WIDGET = Path(__file__).resolve().parents[1] / "widget"
LOCAL = r"http://(?:127\.0\.0\.1|localhost)(?::[0-9]+)?"


app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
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
    try:
        with session(PILOT.scope) as conn:
            snapshot = active(conn, PILOT.scope)
        return {
            "project_id": PILOT.scope.project_id,
            "snapshot_present": bool(snapshot),
            "storage": "pgvector",
            "synced_at": snapshot["synced_at"] if snapshot else None,
            "product_count": snapshot["product_count"] if snapshot else 0,
        }
    except (ValueError, psycopg.Error):
        raise HTTPException(503, "Local catalog database unavailable.") from None


@app.post("/v1/chat")
def chat(query: Query):
    if query.project_id != PILOT.scope.project_id:
        raise HTTPException(404, "Unknown project")
    with lock:
        try:
            return ask(PILOT, query.question, query.language)
        except (
            psycopg.Error,
            httpx.HTTPError,
            ValueError,
            KeyError,
            OSError,
            TypeError,
            RuntimeError,
            IndexError,
        ):
            raise HTTPException(
                503, "Check local PostgreSQL, catalog snapshot and Ollama models."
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
