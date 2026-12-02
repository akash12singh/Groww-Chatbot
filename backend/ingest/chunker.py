"""P2 — Chunking.

Splits each `CleanDocument` into attribute-level chunks with the metadata the
rest of the pipeline depends on (architecture §5.2):

    id, text, source_url, page_title, scheme, scheme_type,
    attribute, section, fetched_at

Attribute-level chunking — rather than fixed-size windows — is deliberate:
this corpus is a set of fund facts, so one chunk per attribute keeps retrieval
near-exact and makes the citation target unambiguous.

Outputs:
    data/chunks/chunks.jsonl
    data/chunks/version.json   (stable corpus fingerprint)
"""

import hashlib
import json
import re
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path

from ingest.extract import Block, CleanDocument
from ingest.registry import ALLOWLIST, BY_SLUG

CHUNK_DIR = Path("data/chunks")
MAX_TOKENS = 400

# `implementation.md` suggests 15 tokens, which assumed prose blocks. The P1
# extractor emits deliberately concise fact blocks ("No lock-in period." is 3
# tokens), so a 15-token floor would discard the highest-value chunks.
MIN_TOKENS = 3

OVERLAP_SENTENCES = 1

ATTRIBUTE_RULES: list[tuple[str, re.Pattern]] = [
    ("expense_ratio", re.compile(r"expense ratio", re.I)),
    ("exit_load",     re.compile(r"exit load", re.I)),
    ("min_sip",       re.compile(r"(minimum sip|min\.? sip|minimum investment|minimum lump)", re.I)),
    ("lock_in",       re.compile(r"(lock[- ]?in|lock in period)", re.I)),
    ("riskometer",    re.compile(r"(riskometer|risk level|very high risk|high risk)", re.I)),
    ("benchmark",     re.compile(r"benchmark", re.I)),
    ("statement",     re.compile(r"(capital[- ]?gain(s)? statement|account statement|download statement)", re.I)),
    ("nav",           re.compile(r"\bnav\b|net asset value", re.I)),
    ("aum",           re.compile(r"\baum\b|assets under management", re.I)),
    ("fund_details",  re.compile(r"(fund size|category|plan|launch|fund manager)", re.I)),
]


@dataclass
class Chunk:
    id: str
    text: str
    source_url: str
    page_title: str
    scheme: str
    scheme_type: str
    attribute: str
    section: str
    fetched_at: str

    def metadata(self) -> dict:
        return {k: v for k, v in asdict(self).items() if k not in {"id", "text"}}


def classify_attribute(heading: str, text: str) -> str:
    haystack = f"{heading} {text[:400]}"
    for name, pattern in ATTRIBUTE_RULES:
        if pattern.search(haystack):
            return name
    return "general"


def approx_tokens(text: str) -> int:
    return len(text.split())  # good enough for this corpus


def split_long(text: str) -> list[str]:
    if approx_tokens(text) <= MAX_TOKENS:
        return [text]

    sentences = re.split(r"(?<=[.!?])\s+", text)
    out: list[str] = []
    buf: list[str] = []
    for sentence in sentences:
        buf.append(sentence)
        if approx_tokens(" ".join(buf)) >= MAX_TOKENS:
            out.append(" ".join(buf))
            buf = buf[-OVERLAP_SENTENCES:] if OVERLAP_SENTENCES else []
    if buf:
        out.append(" ".join(buf))
    return [piece.strip() for piece in out if piece.strip()]


def chunk_document(doc: CleanDocument, fetched_at: str) -> list[Chunk]:
    page = BY_SLUG[doc.slug]
    chunks: list[Chunk] = []
    counter: dict[str, int] = {}

    for block in doc.blocks:
        text = block.text.strip()
        if approx_tokens(text) < MIN_TOKENS:
            continue

        attribute = classify_attribute(block.heading, text)
        for piece in split_long(text):
            index = counter.get(attribute, 0)
            counter[attribute] = index + 1
            chunks.append(
                Chunk(
                    id=f"{page.scheme}::{attribute}::{index}",
                    text=piece,
                    source_url=page.url,
                    page_title=page.title,
                    scheme=page.scheme,
                    scheme_type=page.scheme_type,
                    attribute=attribute,
                    section=block.heading,
                    fetched_at=fetched_at,
                )
            )
    return chunks


def build_all() -> list[Chunk]:
    CHUNK_DIR.mkdir(parents=True, exist_ok=True)
    manifest = json.loads(Path("data/manifest.json").read_text(encoding="utf-8"))
    all_chunks: list[Chunk] = []

    for page in ALLOWLIST:
        raw = json.loads(
            (Path("data/extracted") / f"{page.slug}.json").read_text(encoding="utf-8")
        )
        doc = CleanDocument(
            slug=raw["slug"],
            url=raw["url"],
            title=raw["title"],
            blocks=[Block(**b) for b in raw["blocks"]],  # dataclasses don't auto-coerce dicts
        )
        fetched_at = manifest["fetched"][page.slug]
        chunks = chunk_document(doc, fetched_at)
        all_chunks.extend(chunks)
        print(f"[chunk] {page.slug}: {len(chunks)} chunks")

    with open(CHUNK_DIR / "chunks.jsonl", "w", encoding="utf-8") as handle:
        for chunk in all_chunks:
            handle.write(json.dumps(asdict(chunk), ensure_ascii=False) + "\n")

    # Stable corpus fingerprint; stored in Chroma metadata in P3.
    digest = hashlib.sha256(
        "".join(c.id + c.text for c in all_chunks).encode("utf-8")
    ).hexdigest()[:12]

    (CHUNK_DIR / "version.json").write_text(
        json.dumps(
            {
                "corpus_version": digest,
                "chunks": len(all_chunks),
                "built_at": datetime.now(timezone.utc).isoformat(),
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    print(f"[chunk] total={len(all_chunks)} version={digest}")
    return all_chunks


if __name__ == "__main__":
    build_all()
