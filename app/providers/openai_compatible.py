"""Any OpenAI-compatible API: OpenAI, Gemini, Groq, OpenRouter, vLLM, a remote Ollama /v1.

A thin adapter under the Ollama class. The prompts, examples and every check on the
model's reply are reused unchanged. Only the transport differs: requests are translated
to /chat/completions and /embeddings, and replies are returned in the Ollama shape. A
failure of any kind raises ModelUnavailable, so the bot falls back to authored text.

The API key is read from CHATBOT_API_KEY when a request is made. It is never stored,
logged, put in an identity string or sent anywhere except the Authorization header.
"""

import hashlib
import os
import time
from array import array
from collections import OrderedDict, deque
from threading import Lock
from urllib.parse import urlsplit

import httpx

from app.projects import Models
from app.providers import ModelUnavailable
from app.providers.ollama import Ollama

EMBED_BATCH = 64
_sent = deque()  # (time, texts) of recent bulk embedding calls
LOCAL_HOSTS = {"127.0.0.1", "localhost", "::1"}


# Live questions repeat a lot. Remember the vector of a single short text so the same
# question costs no API call. Kept in memory only, keyed by a hash (never the raw text),
# stored as float32 to stay small, and dropped when the service restarts.
CACHE_SIZE = 2000
CACHE_CHARS = 300
_cache = OrderedDict()
_cache_lock = Lock()


class OpenAICompatible(Ollama):
    # Tests inject httpx.MockTransport here. Production leaves it None.
    transport = None
    last_error = ""
    patient = True  # False in the live service: never sleep through a rate limit
    spike_wait = 1
    backoff = 20  # seconds between retries after a 429 (embeddings only)

    def __init__(self, models: Models):
        approved = Models.model_validate(vars(models))
        if approved.provider != "openai_compatible" or not approved.base_url:
            raise ValueError("Not an OpenAI-compatible setting")
        self.chat = approved.chat
        self.model = approved.embedding
        self.base = approved.base_url.rstrip("/")
        self.embed_base = (approved.embedding_base_url or approved.base_url).rstrip("/")
        self._versions = {}

    @property
    def host(self):
        return urlsplit(self.base).netloc

    @property
    def embed_host(self):
        return urlsplit(self.embed_base).netloc

    def _post(self, path, body, retries=0, spikes=2, embedding=False):
        self.last_error = ""
        headers = {"Content-Type": "application/json"}
        base = self.embed_base if embedding else self.base
        key = os.environ.get("CHATBOT_API_KEY", "")
        if embedding and self.embed_base != self.base:
            # A separate embedding endpoint has its own key. Never send one vendor's key to another.
            key = os.environ.get("CHATBOT_EMBEDDING_API_KEY", "")
        if key:
            headers["Authorization"] = "Bearer " + key
        elif urlsplit(base).hostname not in LOCAL_HOSTS:
            raise ModelUnavailable
        try:
            with httpx.Client(
                transport=self.transport,
                timeout=60 if self.patient else 20,
                trust_env=False,
                follow_redirects=False,
            ) as client:
                response = client.post(base + path, json=body, headers=headers)
            if response.status_code == 400:
                self.last_error = "HTTP 400: " + response.text[:1200]
                return None
            if response.status_code >= 400:
                self.last_error = (
                    f"HTTP {response.status_code}: " + response.text[:1200]
                )
            if response.status_code == 429 and retries and self.patient:
                # Rate limited. Offline work (sync, training) waits; the live service never does.
                time.sleep(self.backoff)
                return self._post(path, body, retries - 1, spikes, embedding)
            if response.status_code in {500, 502, 503, 504} and spikes:
                # A short demand spike on the provider's side. Try again quickly.
                time.sleep(self.spike_wait)
                return self._post(path, body, retries, spikes - 1, embedding)
            response.raise_for_status()
            data = response.json()
        except (httpx.HTTPError, ValueError, RecursionError) as error:
            self.last_error = self.last_error or type(error).__name__
            # Only the kind of failure, never the question, so a busy reply can be explained.
            print("provider unavailable:", self.last_error[:80], flush=True)
            raise ModelUnavailable from None
        if not isinstance(data, dict) or "error" in data:
            print("provider unavailable: error body", flush=True)
            raise ModelUnavailable
        return data

    def local_model(self, name):
        # An API has no local digest to pin. The model name is the version.
        return "api"

    @property
    def identity(self):
        return f"openai_compatible/embedding/{self.model}@{self.embed_host}"

    @property
    def answer_identity(self):
        return f"openai_compatible/answer/{self.chat}@{self.host}"

    def _infer(self, path, payload):
        if path == "embed":
            return self._embed(payload)
        return self._chat(payload)

    def _cache_key(self, text):
        # Case, spacing and trailing punctuation never change what a question means here.
        plain = " ".join(text.casefold().split()).strip(" .?!।")
        raw = "\0".join((self.embed_base, self.model, plain))
        return hashlib.sha256(raw.encode("utf-8")).digest()

    def _embed(self, payload):
        texts = payload["input"]
        single = len(texts) == 1 and len(texts[0]) <= CACHE_CHARS
        if single:
            key = self._cache_key(texts[0])
            with _cache_lock:
                hit = _cache.get(key)
                if hit is not None:
                    _cache.move_to_end(key)
                    return {"model": self.model, "embeddings": [list(hit)]}
        data = self._embed_remote(texts)
        if single and len(data["embeddings"]) == 1:
            with _cache_lock:
                _cache[key] = array("f", data["embeddings"][0])
                while len(_cache) > CACHE_SIZE:
                    _cache.popitem(last=False)
        return data

    def _pace(self, count):
        """Bulk work (sync, training) stays under the provider's per-minute limit.

        The free tier counts every text in a batch, so a sliding one-minute window is kept.
        The live service never waits here.
        """
        per_minute = max(int(os.environ.get("CHATBOT_EMBED_PER_MINUTE", "80") or 0), 0)
        if not self.patient or not per_minute:
            return
        count = min(count, per_minute)
        while True:
            now = time.monotonic()
            while _sent and now - _sent[0][0] >= 60:
                _sent.popleft()
            if sum(n for _, n in _sent) + count <= per_minute:
                _sent.append((now, count))
                return
            time.sleep(max(60 - (now - _sent[0][0]), 0.5))

    def _embed_remote(self, texts):
        vectors = []
        for start in range(0, len(texts), EMBED_BATCH):
            batch = texts[start : start + EMBED_BATCH]
            self._pace(len(batch))
            data = self._post(
                "/embeddings",
                {"model": self.model, "input": batch},
                retries=10,
                embedding=True,
            )
            rows = data.get("data") if data else None
            if not isinstance(rows, list) or len(rows) != len(batch):
                raise ModelUnavailable
            try:
                # Some providers omit "index". Their rows are already in input order.
                ordered = sorted(rows, key=lambda row: row.get("index", 0))
                vectors.extend(row["embedding"] for row in ordered)
            except (KeyError, TypeError):
                raise ModelUnavailable from None
        return {"model": self.model, "embeddings": vectors}

    def _chat(self, payload):
        options = payload.get("options", {})
        body = {
            "model": payload["model"],
            "messages": payload["messages"],
            "temperature": options.get("temperature", 0),
            "max_tokens": options.get("num_predict", 200),
        }
        schema = payload.get("format")
        data = None
        if schema:
            data = self._post(
                "/chat/completions",
                body
                | {
                    "response_format": {
                        "type": "json_schema",
                        "json_schema": {
                            "name": "reply",
                            "strict": True,
                            "schema": schema,
                        },
                    }
                },
            )
            if data is None:
                # Some providers reject json_schema. Ask for plain JSON instead.
                body["messages"] = [
                    *payload["messages"],
                    {"role": "system", "content": "Reply with one JSON object only."},
                ]
                data = self._post(
                    "/chat/completions",
                    body | {"response_format": {"type": "json_object"}},
                )
        else:
            data = self._post("/chat/completions", body)
        if data is None:
            raise ModelUnavailable
        try:
            choice = data["choices"][0]
            content = choice["message"]["content"]
            finished = choice.get("finish_reason") == "stop"
        except (KeyError, IndexError, TypeError):
            raise ModelUnavailable from None
        if not isinstance(content, str):
            raise ModelUnavailable
        # "length" means a cut-off reply. The shared checks reject done != True.
        return {
            "model": payload["model"],
            "message": {"content": content},
            "done": finished,
        }
