import hmac
import os
from contextlib import asynccontextmanager
from html import escape
from pathlib import Path
from string import Template
from threading import Event, Lock, Thread
from typing import Literal
from urllib.parse import urlsplit
from uuid import UUID

import httpx
import psycopg
from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, Response
from pydantic import BaseModel, ConfigDict, Field
from starlette.concurrency import run_in_threadpool
from starlette.middleware.trustedhost import TrustedHostMiddleware

from app import envfile, media, ratelimit, share
from app.access import Profile, Unavailable, current_profile
from app.chat import ExpiredChoice, ask, introduction
from app.choices import choice_token
from app.conversation import Conversations
from app.database import session
from app.intent import load as load_intent
from app.privacy import action_only
from app.providers.openai_compatible import OpenAICompatible
from app.rag.query import HINGLISH
from app.rag.site import permitted
from app.review import record as record_review
from app.store import Index, active
from app.warm import warm

WIDGET = Path(__file__).resolve().parents[1] / "widget"
LANGUAGES = {"en": "English", "hi": "Hindi", "hinglish": "Hinglish"}
DENIED = "Catalog unavailable"


def keep_wording_ready(stop):
    """Refill generated wording after startup and after every new snapshot."""
    done = None
    while not stop.is_set():
        try:
            project = current_profile().project
            with session(project.scope) as conn:
                current = active(conn, project.scope)
            marker = current and (current["snapshot_id"], project.models.chat)
            if marker and marker != done and warm(project, stop=stop.is_set, pause=1.0):
                done = marker
        except Exception:  # noqa: BLE001 - a warm-up problem must never stop chat
            pass
        stop.wait(60)


@asynccontextmanager
async def lifespan(app):
    try:
        app.state.classifier = load_intent()
    except (ValueError, OSError):
        app.state.classifier = None
    stop = Event()
    # A paid remote API is not called in the background unless CHATBOT_WARMUP=1.
    envfile.load()
    OpenAICompatible.patient = False
    remote = os.environ.get("CHATBOT_PROVIDER", "ollama") != "ollama"
    flag = os.environ.get("CHATBOT_WARMUP")
    if (flag == "1") if remote else (flag != "0"):
        Thread(target=keep_wording_ready, args=(stop,), daemon=True).start()
    yield
    stop.set()


envfile.load()
app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifespan)
threads = Conversations()
app.add_middleware(
    TrustedHostMiddleware,
    allowed_hosts=[
        "127.0.0.1",
        "localhost",
        *(urlsplit(item).netloc for item in share.origins()),
    ],
)
lock = Lock()


def allowed(request: Request, profile: Profile):
    shared = share.origins()
    origins = [*profile.project.origins, *shared]
    host = request.headers.get("host", "")
    # A tunnel forwards to localhost and names the public host in x-forwarded-host.
    forwarded = request.headers.get("x-forwarded-host", "").lower()
    service = f"https://{forwarded or host}"
    # The site (Next.js) may proxy the panel through its own tunnel. It talks to the local
    # service, but the scheme it reports is the tunnel's, so judge it by the local address.
    proxied = (
        bool(shared)
        and host.endswith(":8010")
        and forwarded in {"localhost:3001", "127.0.0.1:3001"}
    )
    tunnel = service in shared or proxied
    if proxied:
        service = f"http://{host}"
    if service not in shared:
        if not proxied:
            service = f"{request.url.scheme}://{host}"
        if not host.endswith(":8010") or service not in profile.project.origins:
            return False
    if any(value not in origins for value in request.headers.getlist("origin")):
        return False
    if request.url.path == "/v1/chat" and "sec-fetch-site" in request.headers:
        if tunnel:
            # The tunnel rewrites Origin to its local target, so the browser's own
            # same-origin marker is what proves the call came from the panel.
            # The site can also proxy the panel, so its own local origins count too.
            local = ("localhost", "127.0.0.1")
            tunneled = {service}
            tunneled |= {f"http://{h}:{port}" for h in local for port in (8010, 3001)}
            if (
                request.headers["sec-fetch-site"] != "same-origin"
                or request.headers.get("origin") not in tunneled
            ):
                return False
        elif request.headers.get("origin") != service:
            return False
    embedded = request.headers.get("sec-fetch-dest") in {
        "frame",
        "iframe",
        "object",
        "embed",
    }
    if embedded and request.url.path != "/panel":
        return False
    if request.url.path == "/panel":
        referrers = request.headers.getlist("referer")
        if not referrers:
            return not embedded
        if len(referrers) != 1:
            return False
        try:
            parent = urlsplit(referrers[0])
        except ValueError:
            return False
        return f"{parent.scheme}://{parent.netloc}" in origins
    return True


@app.exception_handler(RequestValidationError)
async def invalid_request(request: Request, exc: RequestValidationError):
    # Framework validation details may include values and even private field names.
    return JSONResponse({"detail": "Invalid request"}, status_code=422)


@app.middleware("http")
async def local(request: Request, call_next):
    def reject(code):
        return JSONResponse(
            {"detail": DENIED}, status_code=code, headers={"Cache-Control": "no-store"}
        )

    try:
        profile = await run_in_threadpool(current_profile)
        if not allowed(request, profile):
            return reject(403)
    except Unavailable:
        return reject(404)
    except Exception:
        # A failed permission lookup must never proceed to a handler.
        return reject(503)
    request.state.profile = profile
    try:
        response = await call_next(request)
    except Exception:
        # Keep unexpected request data out of server tracebacks and responses.
        return reject(503)
    ancestors = (
        " ".join([*profile.project.origins, *share.origins()])
        if request.url.path == "/panel"
        else "'none'"
    )
    # Product cards load their picture from the staging storage host, nowhere else.
    images = (
        f"img-src 'self' https://{media.IMAGE_HOST}; "
        if request.url.path == "/panel"
        else ""
    )
    response.headers["Content-Security-Policy"] = (
        f"default-src 'self'; {images}frame-ancestors {ancestors}; object-src 'none'; base-uri 'none'"
    )
    response.headers["Cache-Control"] = "no-store"
    return response


class Choice(BaseModel):
    model_config = ConfigDict(extra="forbid")
    slug: str = Field(pattern=r"^[a-zA-Z0-9_-]{1,200}$")
    snapshot_id: UUID
    token: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")


class Query(BaseModel):
    model_config = ConfigDict(extra="forbid")
    project_id: str | None = None
    choice: Choice | None = None
    context: str | None = Field(default=None, pattern=r"^[a-zA-Z0-9_-]{32}$")
    revision: int | None = Field(default=None, strict=True, gt=0)
    question: str = Field(min_length=1, max_length=400, pattern=r"\S")
    language: Literal["auto", "en", "hi", "hinglish"] = "auto"


@app.get("/health")
def health(request: Request):
    scope = request.state.profile.project.scope
    try:
        with session(scope) as conn:
            snapshot = active(conn, scope)
            if snapshot:
                Index(conn, snapshot)
        return {
            "project_id": scope.project_id,
            "snapshot_present": bool(snapshot),
            "catalog_status": "verified" if snapshot else "setup_required",
            "passage_count": snapshot["passage_count"] if snapshot else 0,
            "published_at": snapshot["published_at"] if snapshot else None,
            "storage": "pgvector",
            "intent_loaded": getattr(request.app.state, "classifier", None) is not None,
            "synced_at": snapshot["synced_at"] if snapshot else None,
            "product_count": snapshot["product_count"] if snapshot else 0,
        }
    except (ValueError, psycopg.Error):
        raise HTTPException(503, "Catalog temporarily unavailable.") from None


@app.post("/v1/chat")
def chat(request: Request, query: Query):
    profile = request.state.profile
    project = profile.project
    if query.project_id != project.scope.project_id or query.revision not in (
        None,
        profile.revision,
    ):
        raise HTTPException(404, DENIED)
    if query.language != "auto" and query.language not in project.languages:
        raise HTTPException(422, "Unsupported language")
    wait = ratelimit.retry_after(ratelimit.visitor_id(request))
    if wait:
        raise HTTPException(
            429,
            "Too many questions. Please wait a little and ask again.",
            headers={"Retry-After": str(wait)},
        )
    question = query.question.strip()
    if query.choice:
        expected = choice_token(
            profile,
            question,
            query.language,
            query.choice.snapshot_id,
            query.choice.slug,
        )
        if not hmac.compare_digest(query.choice.token or "", expected):
            raise HTTPException(409, "Choice expired. Ask again for current options.")
    with lock:
        try:
            # RLS can hide a snapshot while an answer is being prepared.
            # Treat revocation as a denial even when retrieval itself failed.
            try:
                options = {}
                classifier = getattr(request.app.state, "classifier", None)
                if classifier:
                    options["classifier"] = classifier
                if query.context:
                    prior = threads.get(query.context, profile)
                    if query.choice and (
                        not classifier
                        or not prior
                        or query.choice.slug not in prior.slugs
                    ):
                        raise ExpiredChoice("Expired context")
                    # A plain question with an old handle (server restarted, timed out)
                    # is simply answered as a new question.
                    if prior and classifier:
                        options["previous"] = prior
                if query.choice:
                    options.update(
                        selected_slug=query.choice.slug,
                        selected_snapshot=query.choice.snapshot_id,
                    )
                result = (
                    None
                    if query.choice
                    else introduction(project, question, query.language)
                )
                if result is None:
                    result = ask(project, question, query.language, **options)
                keep_context = result.pop("_keep_context", False)
                if classifier:
                    threads.remember(profile, result)
                else:
                    result.pop("_budget", None)
                # A missing answer is independent of whether the visitor's
                # question can be displayed. Don't echo raw input in the API.
                if result.get("status") in {
                    "unavailable",
                    "conflict",
                    "introduction",
                    "conversation",
                }:
                    result["show_question"] = (
                        permitted(question) or action_only(question)
                    ) and result.get("show_question", True)
                if query.context and (
                    keep_context
                    or (
                        result.get("status") == "conversation"
                        and result.get("wording")
                        in {
                            "thanks",
                            "welcome",
                            "feedback",
                            "wellbeing",
                            "boundary",
                            "offtopic",
                        }
                    )
                ):
                    # Reuse the validated reference without extending its lifetime.
                    result["context"] = query.context
                record_review(project.scope.project_id, question, result)
                if len(result["sources"]) > 1:
                    for source in result["sources"]:
                        source["token"] = choice_token(
                            profile,
                            question,
                            query.language,
                            result["snapshot_id"],
                            source["slug"],
                        )
                return result
            finally:
                if current_profile() != profile:
                    raise Unavailable
        except ExpiredChoice:
            raise HTTPException(
                409, "Catalog changed. Ask again for current choices."
            ) from None
        except Unavailable:
            raise HTTPException(404, DENIED) from None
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
            raise HTTPException(503, "Catalog temporarily unavailable.") from None


def site_url() -> str:
    """The public website, used only to build links to its own pages. Empty = no links."""
    envfile.load()
    value = os.environ.get("CHATBOT_SITE_URL", "").strip().rstrip("/")
    parts = urlsplit(value)
    local = parts.hostname in {"127.0.0.1", "localhost"}
    ok = (
        parts.scheme in ({"http", "https"} if local else {"https"})
        and parts.hostname
        and not (parts.username or parts.password or parts.path or parts.query)
        and not parts.fragment
    )
    return escape(value) if ok else ""


def show_sources() -> str:
    """ "1" only when the operator asks for the source note under each answer (staging checks)."""
    envfile.load()
    on = os.environ.get("CHATBOT_SHOW_SOURCES", "").strip().lower() in {
        "1",
        "true",
        "yes",
    }
    return "1" if on else "0"


def page(filename: str, profile: Profile):
    project = profile.project
    suggestions = project.suggestions if project.show_suggestions else []
    template = Template((WIDGET / filename).read_text(encoding="utf-8"))
    return HTMLResponse(
        template.substitute(
            name=escape(project.name),
            initial=escape(project.name[0]),
            greeting=escape(project.greeting),
            languages=", ".join(LANGUAGES[key] for key in project.languages),
            language_options="".join(
                f'<option value="{key}">{"हिन्दी" if key == "hi" else LANGUAGES[key]}</option>'
                for key in dict.fromkeys(project.languages)
            ),
            hinglish_words=" ".join(sorted(HINGLISH)),
            suggestions="".join(
                f"<button>{escape(item)}</button>" for item in suggestions
            ),
            example=f'<div class="example">Try asking <strong>“{escape(suggestions[0])}”</strong></div>'
            if suggestions
            else "",
            project_id=project.scope.project_id,
            revision=profile.revision,
            site_url=site_url(),
            show_sources=show_sources(),
        )
    )


@app.get("/")
def demo(request: Request):
    return page("index.html", request.state.profile)


@app.get("/panel")
def panel(request: Request):
    profile = request.state.profile
    if request.query_params.getlist("project") != [profile.project.scope.project_id]:
        raise HTTPException(404, DENIED)
    return page("panel.html", profile)


@app.get("/widget.js")
def widget_script():
    return FileResponse(WIDGET / "widget.js")


@app.get("/logo.png")
def logo():
    return FileResponse(WIDGET / "logo.png", media_type="image/png")


@app.get("/panel.js")
def panel_script():
    return FileResponse(WIDGET / "panel.js")


@app.get("/style.css")
def stylesheet(request: Request):
    css = Template((WIDGET / "style.css").read_text(encoding="utf-8"))
    return Response(
        css.substitute(theme=request.state.profile.project.theme), media_type="text/css"
    )
