#!/usr/bin/env bash
# Render native Python build step (no Docker).
#
# The deployed filesystem is the build filesystem, so everything created here
# is available at runtime: the Python environment, the embedding model cache,
# and the Chroma index.
set -euo pipefail

cd "$(dirname "$0")"

# The embedding model and Chroma index live inside the service's rootDir so
# they travel with the build snapshot. Do not rely on ~/.cache.
export HF_HOME="$PWD/.hf-cache"
export SENTENCE_TRANSFORMERS_HOME="$PWD/.hf-cache"
export HUGGINGFACE_HUB_CACHE="$PWD/.hf-cache/hub"
export TOKENIZERS_PARALLELISM=false
export PIP_DISABLE_PIP_VERSION_CHECK=1

# A fresh build has no model cache, so offline mode makes the download fail
# with "outgoing traffic has been disabled". Clear any such flag inherited
# from the service environment (the Docker instructions set these).
unset HF_HUB_OFFLINE TRANSFORMERS_OFFLINE HUGGINGFACE_HUB_OFFLINE

# `ingest.store` imports Settings, which requires a key to exist. No Groq call
# is made while building the index, so a placeholder is enough here.
export GROQ_API_KEY="${GROQ_API_KEY:-build-only}"

echo "[build] python: $(python --version)"
echo "[build] installing CPU-only torch (the default wheel pulls CUDA libraries)"
python -m pip install --upgrade pip
python -m pip install --index-url https://download.pytorch.org/whl/cpu "torch==2.15.0"

echo "[build] installing requirements"
python -m pip install -r requirements.txt

# The model is vendored so the build never depends on huggingface.co, which
# Render's build network blocks. Only fall back to a download if it is absent.
LOCAL_MODEL="$PWD/models/all-MiniLM-L6-v2"
if [ -f "$LOCAL_MODEL/config.json" ]; then
  echo "[build] using vendored embedding model: $LOCAL_MODEL"
  export EMBEDDING_MODEL="$LOCAL_MODEL"
  export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1
else
  echo "[build] vendored model missing; downloading into .hf-cache"
  if ! python -c "from ingest.embedder import get_model; get_model()"; then
    echo "[build] huggingface.co unreachable; retrying via mirror"
    export HF_ENDPOINT=https://hf-mirror.com
    python -c "from ingest.embedder import get_model; get_model()"
  fi
fi

echo "[build] building Chroma index from the committed chunk artifact"
python -m ingest.store

echo "[build] done"
