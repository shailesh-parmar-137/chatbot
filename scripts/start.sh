#!/usr/bin/env bash
# Starts Ollama only for the local provider, then private PostgreSQL and the chatbot.
# Safe to run again. It only starts what is not already running and never touches live data.
set -euo pipefail
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd -P)"
cd "$root"
log="$root/storage/chatbot-8010.log"
port=8010
# Local review log is on by default so real chats show where the bot fails (stays on this PC).
# Turn off with: CHATBOT_REVIEW_LOG=0 ./scripts/start.sh
export CHATBOT_REVIEW_LOG="${CHATBOT_REVIEW_LOG:-1}"

# Use the chatbot's .env parser and respect shell overrides.
# Ollama is needed when it answers, or when it only makes the search embeddings (local embedding URL).
need_ollama="$(.venv/bin/python -c 'import os
from app import envfile
envfile.load()
provider = os.environ.get("CHATBOT_PROVIDER", "ollama")
embed = os.environ.get("CHATBOT_EMBEDDING_BASE_URL", "")
local = "127.0.0.1:11434" in embed or "localhost:11434" in embed
print("yes" if provider == "ollama" or local else "no")')"
if [[ "$need_ollama" == "yes" ]]; then
    if ! curl -fsS --max-time 2 http://127.0.0.1:11434/api/tags >/dev/null 2>&1; then
        echo "Starting Ollama..."
        OLLAMA_NO_CLOUD=1 OLLAMA_HOST=127.0.0.1:11434 nohup ollama serve >> "$root/storage/ollama-local.log" 2>&1 &
        for _ in $(seq 1 30); do
            curl -fsS --max-time 2 http://127.0.0.1:11434/api/tags >/dev/null 2>&1 && break
            sleep 1
        done
    fi
    curl -fsS --max-time 2 http://127.0.0.1:11434/api/tags >/dev/null || { echo "Ollama did not start." >&2; exit 1; }
fi

echo "Starting PostgreSQL..."
./scripts/local-postgres.sh start

if curl -fsS --max-time 2 -H "Host: 127.0.0.1:$port" "http://127.0.0.1:$port/health" >/dev/null 2>&1; then
    echo "Chatbot already running on port $port."
else
    echo "Starting chatbot on 127.0.0.1:$port..."
    nohup .venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port "$port" >> "$log" 2>&1 &
    for _ in $(seq 1 30); do
        curl -fsS --max-time 2 -H "Host: 127.0.0.1:$port" "http://127.0.0.1:$port/health" >/dev/null 2>&1 && break
        sleep 1
    done
fi
curl -fsS -H "Host: 127.0.0.1:$port" "http://127.0.0.1:$port/health" >/dev/null || { echo "Chatbot did not start. See $log" >&2; exit 1; }
echo "Ready: http://127.0.0.1:$port  (log: $log)"
