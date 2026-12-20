# chatbot

Reusable local RAG chatbot. Winkies is the first staging catalog.

[Open local preview](http://127.0.0.1:8010/) · [Chatbot master spec](specs/002-chatbot-platform/spec.md) · [All 20 specifications](specs/002-chatbot-platform/modules.md) · [Prototype spec](specs/001-local-catalog-rag/spec.md) · [API contract](specs/001-local-catalog-rag/contracts/chat.md) · [Project rules](.specify/memory/constitution.md)

## Pehli baar ka setup

Clone ke baad `cd chatbot` karo. Winkies workspace mein folder ka naam `rag-chatbot` hai. Python 3.12, uv aur Ollama chahiye. Agar preview already chal raha hai toh dobara server start karne ki zarurat nahi hai.

Terminal 1 mein local server chalao. Agar Ollama pehle se service ki tarah chal raha hai, us service ko local-only configure karo. Ek hi port par do servers start nahi ho sakte.

```bash
OLLAMA_NO_CLOUD=1 OLLAMA_HOST=127.0.0.1:11434 ollama serve
```

Terminal 2 mein isi folder se dependencies install karo. Models pehle se hain toh pull skip karo. Packages aur missing models download karne ke liye internet chahiye.

```bash
uv sync --locked
ollama list
ollama pull embeddinggemma
ollama pull llama3.2
```

## Manual import

Sirf jab naya staging data chahiye tab ye command chalao. Pehle se local snapshot hai toh app chalane ke liye sync repeat mat karo.

```bash
.venv/bin/python -m app.sync
```

Importer sirf Synnnc staging host par paginated product list aur active product details GET karta hai. Redirects aur response mein aaye URLs follow nahi karta. Business API ko kuch write nahi karta. Local snapshots `storage/winkies/<version>/snapshot.json` mein rehte hain. Sirf complete import par `current` pointer update hota hai. Purane snapshots local disk par rehte hain. App kisi doosre project ki .env read nahi karta.

## Chat chalao

```bash
.venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8010 --no-access-log
```

Open http://127.0.0.1:8010/ and try these questions.

- Novo Vanilla ki price kya hai?
- नोवो वनीला की कीमत क्या है?
- Show Swiss rolls
- Tell me about English Tea Cake
- Novo cake price
- Mango cheesecake price

Chat ke time server sirf loopback Ollama aur local snapshot use karta hai. Har chat request independent hai. Product ka naam question mein include karo. Snapshot price current offer ya stock ki guarantee nahi hai.

## Code ka flow

1. `app/sync.py` normalizes the staging product responses. Only name, slug, starting price, pack and plain description survive.
2. `app/provider.py` embeds each record with local EmbeddingGemma. `app/store.py` stores vectors with model digest and UTC time. Chat builds an in-memory Chroma collection from this snapshot. A changed digest requires another sync.
3. `app/chat.py` recognizes supported fields and product terms, then ranks by vector similarity. The 0.20 cutoff is an initial heuristic. Name matching deliberately rejects unfamiliar wording. Multiple plausible names are shown as choices.
4. Starting prices and packs come directly from records. For a description, Llama 3.2 selects a sentence from retrieved text. The server checks the index and displays only that source sentence. Descriptions retain the original language. Hindi and Hinglish support covers common phrases and product aliases. No general chat, live stock, order lookup, database writes or on-demand business API calls.
5. `app/main.py` serves the widget and /v1/chat. /health reports whether a snapshot pointer exists. A 503 can mean a missing snapshot, an Ollama problem or an incompatible embedding digest.

## Reuse on another local site

Add this tag to a local HTTP page on localhost or 127.0.0.1 that permits scripts and frames from the preview origin. Use a deferred script or place it at the end of body.

```html
<script defer src="http://127.0.0.1:8010/widget.js" data-project-id="winkies"></script>
```

The frame isolates styles and sends requests to its own origin. No Laravel source, user token or browser API key is needed. This is a local preview for one catalog. No edits were made to existing sites. Do not put a loopback URL on a public site. Public WordPress or Next.js deployment needs an approved HTTPS service, access controls and a reviewed origin policy.

The current adapter uses Ollama. Set CHAT_MODEL=qwen3:4b when starting the API to use that installed local model instead of llama3.2. For a different provider implement the Provider protocol and wire it into sync and chat. For another project add a connector, isolated storage, a server-owned project identity, product vocabulary and branding. A project ID alone grants no access to other catalogs.

## Verify

```bash
.venv/bin/python -m pytest -q
.venv/bin/ruff check app tests
node tests/widget.test.mjs
.specify/scripts/bash/check-prerequisites.sh --require-spec --require-tasks --include-tasks --json
```

Tests use synthetic fixtures, temporary storage and a simulated DOM. With the local service running, the separate smoke test checks seven cases against the current Winkies snapshot without triggering a sync.

```bash
.venv/bin/python tests/smoke_local.py
```

For browser checks open the demo and a second local host page with the script. Verify the launcher, Escape key, narrow viewport, product choices and retry button. Script tests cannot confirm visual layout.

## Spec Kit

Open this folder as a separate workspace to discover the Codex skills installed in `.agents/skills`. The constitution lives under `.specify/memory`. The platform draft lives in [002](specs/002-chatbot-platform/spec.md). Use the [feature template](specs/002-chatbot-platform/feature-template.md) for new capabilities. The [Winkies profile](specs/002-chatbot-platform/projects/winkies.md) captures pilot settings. The original prototype remains under `specs/001-local-catalog-rag`.
