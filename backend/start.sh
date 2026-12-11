#!/usr/bin/env bash
# Render native Python start step (no Docker).
set -euo pipefail

cd "$(dirname "$0")"

# Keep using the model cache and index that build.sh produced. Override only
# when the platform supplies explicit paths.
export HF_HOME="${HF_HOME:-$PWD/.hf-cache}"
export SENTENCE_TRANSFORMERS_HOME="${SENTENCE_TRANSFORMERS_HOME:-$PWD/.hf-cache}"
export TOKENIZERS_PARALLELISM=false

# Use the model committed to the repo, overriding any dashboard value. This
# keeps startup working when huggingface.co is unreachable.
LOCAL_MODEL="$PWD/models/all-MiniLM-L6-v2"
if [ -f "$LOCAL_MODEL/config.json" ]; then
  export EMBEDDING_MODEL="$LOCAL_MODEL"
  export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1
fi

CHROMA_DIR="${CHROMA_DIR:-$PWD/data/chroma}"
if [ ! -f "$CHROMA_DIR/chroma.sqlite3" ]; then
  echo "[start] Chroma index missing at $CHROMA_DIR; rebuilding from chunks"
  python -m ingest.store
fi

exec python -m uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-8000}"
