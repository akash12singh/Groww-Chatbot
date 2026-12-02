"""P3 — Vector store.

Persists chunks + embeddings in a local, persistent ChromaDB collection.

Collection metadata records the embedding model, its dimension and the corpus
version, so P4/the app can refuse to serve an index built with a different
model than the one used for queries.
"""

import json
from pathlib import Path

import chromadb
from chromadb.config import Settings as ChromaSettings

from app.config import get_settings

COLLECTION = "mf_faq"
EMBEDDING_DIM = 384  # all-MiniLM-L6-v2


def get_client() -> chromadb.ClientAPI:
    settings = get_settings()
    settings.chroma_dir.mkdir(parents=True, exist_ok=True)
    return chromadb.PersistentClient(
        path=str(settings.chroma_dir),
        settings=ChromaSettings(anonymized_telemetry=False),
    )


def get_collection(create: bool = False):
    client = get_client()
    if create:
        return client.get_or_create_collection(
            COLLECTION,
            metadata={
                "hnsw:space": "cosine",
                "embedding_model": get_settings().embedding_model,
                "dim": EMBEDDING_DIM,
            },
        )
    return client.get_collection(COLLECTION)


def _load_chunks() -> tuple[list[dict], dict]:
    chunks_path = Path("data/chunks/chunks.jsonl")
    version_path = Path("data/chunks/version.json")
    if not chunks_path.exists():
        raise FileNotFoundError(f"{chunks_path} missing — run `python -m ingest.chunker` first")

    chunks = [
        json.loads(line)
        for line in chunks_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    version = json.loads(version_path.read_text(encoding="utf-8"))
    return chunks, version


def _embed_text(chunk: dict) -> str:
    """Contextual text used for the vector only.

    Short fact chunks ("Exit load of 1%...") embed poorly on their own and lose
    to long FAQ chunks that repeat the scheme name. Prefixing the page title and
    section gives every chunk its scheme/attribute context. The stored document
    stays the raw chunk text, so generation still sees clean facts.
    """
    return f"{chunk['page_title']}. {chunk['section']}. {chunk['text']}"


def rebuild() -> int:
    """Idempotent full rebuild: drop -> recreate -> embed -> upsert."""
    settings = get_settings()
    client = get_client()
    try:
        client.delete_collection(COLLECTION)
    except Exception:
        pass  # collection did not exist yet

    collection = get_collection(create=True)

    chunks, version = _load_chunks()
    from ingest.embedder import encode_passages  # imported late: loads torch only when used

    embeddings = encode_passages([_embed_text(c) for c in chunks])

    collection.upsert(
        ids=[c["id"] for c in chunks],
        documents=[c["text"] for c in chunks],
        embeddings=embeddings,
        metadatas=[
            {k: v for k, v in c.items() if k not in {"id", "text"}}
            for c in chunks
        ],
    )

    # NOTE: `hnsw:space` is fixed at creation and omitted here on purpose.
    collection.modify(metadata={
        "embedding_model": settings.embedding_model,
        "dim": EMBEDDING_DIM,
        "corpus_version": version["corpus_version"],
        "built_at": version["built_at"],
    })

    print(f"[embed] upserted {len(chunks)} chunks (corpus_version={version['corpus_version']})")
    return len(chunks)


def stats() -> dict:
    collection = get_collection()
    return {"count": collection.count(), "metadata": collection.metadata}


if __name__ == "__main__":
    rebuild()
    print(stats())
