"""P5 — Groq generation.

The model sees numbered context blocks and may only return one of their ids.
It never sees or returns a URL; citation resolution happens from metadata.
"""

import json
import re
from dataclasses import dataclass

from groq import Groq
from tenacity import retry, stop_after_attempt, wait_exponential

from app.config import get_settings
from app.query.prompts import SYSTEM, USER
from app.query.retriever import RetrievedChunk


@dataclass
class Generation:
    answer: str
    block_id: str
    confidence: float
    repaired: bool = False


_client: Groq | None = None


def client() -> Groq:
    global _client
    if _client is None:
        settings = get_settings()
        _client = Groq(
            api_key=settings.groq_api_key,
            timeout=settings.request_timeout_s,
            max_retries=0,  # tenacity owns retries here
        )
    return _client


def build_context(chunks: list[RetrievedChunk]) -> str:
    lines: list[str] = []
    for chunk in chunks:
        lines.append(
            f"[{chunk.id}] (scheme={chunk.scheme}, attribute={chunk.attribute})\n"
            f"{chunk.text}"
        )
    return "\n\n".join(lines)


def _parse_json(content: str) -> dict:
    text = (content or "").strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    data = json.loads(text)
    if not isinstance(data, dict):
        raise ValueError("model response is not a JSON object")
    return data


@retry(stop=stop_after_attempt(2), wait=wait_exponential(min=1, max=4))
def _call(messages: list[dict]) -> dict:
    settings = get_settings()
    response = client().chat.completions.create(
        model=settings.groq_model,
        messages=messages,
        temperature=0.1,
        max_tokens=220,
        response_format={"type": "json_object"},
    )
    return _parse_json(response.choices[0].message.content or "")


def generate(
    question: str,
    chunks: list[RetrievedChunk],
    *,
    stricter: bool = False,
) -> Generation:
    system = SYSTEM.format(context=build_context(chunks))
    if stricter:
        system += "\n8. Your previous answer broke a rule. Answer in ONE sentence."

    data = _call([
        {"role": "system", "content": system},
        {"role": "user", "content": USER.format(question=question)},
    ])

    try:
        confidence = float(data.get("confidence", 0.0))
    except (TypeError, ValueError):
        confidence = 0.0

    return Generation(
        answer=str(data.get("answer") or "").strip(),
        block_id=str(data.get("block_id") or "").strip(),
        confidence=confidence,
        repaired=stricter,
    )
