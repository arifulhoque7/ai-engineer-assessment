"""Retrieval-augmented generation over the ChromaDB store.

Flow: embed query -> hybrid retrieve (vector + metadata `where`) -> build a
grounded prompt -> generate an answer with a pluggable backend.

Generation backends (auto-selected, in priority order):
    1. Gemini       — used if GEMINI_API_KEY is set (google-generativeai).
    2. Ollama       — used if a local Ollama server is reachable (OLLAMA_HOST).
    3. Extractive   — always-available fallback: returns the concatenated top
                      chunks. Guarantees the API works fully offline.

Every response includes the source chunks and their similarity scores so the
caller can show provenance regardless of which generator ran.
"""

from __future__ import annotations

import logging
import os
from typing import Any, Dict, List, Optional

from . import embed, store

logger = logging.getLogger("rag")

GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-1.5-flash")
OLLAMA_HOST = os.getenv("OLLAMA_HOST", "http://localhost:11434")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "llama3.1")

SYSTEM_INSTRUCTION = (
    "You are a careful assistant answering questions over OCR'd Bangla/English "
    "documents. Answer ONLY from the provided context. If the answer is not in "
    "the context, say you don't know. Reply in the same language as the question."
)


def _build_prompt(query: str, sources: List[Dict[str, Any]]) -> str:
    blocks = []
    for i, s in enumerate(sources, start=1):
        meta = s.get("metadata", {})
        tag = f"[{i}] (file={meta.get('filename')}, page={meta.get('page')}, score={s.get('score')})"
        blocks.append(f"{tag}\n{s.get('text','')}")
    context = "\n\n".join(blocks) if blocks else "(no matching context)"
    return (
        f"{SYSTEM_INSTRUCTION}\n\n"
        f"CONTEXT:\n{context}\n\n"
        f"QUESTION: {query}\n\n"
        f"ANSWER (cite source numbers like [1], [2] where relevant):"
    )


def _generate_gemini(prompt: str) -> Optional[str]:
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        return None
    try:
        import google.generativeai as genai  # lazy

        genai.configure(api_key=api_key)
        model = genai.GenerativeModel(GEMINI_MODEL)
        resp = model.generate_content(prompt)
        return (resp.text or "").strip()
    except Exception as exc:  # pragma: no cover - network dependent
        logger.warning("Gemini generation failed (%s); falling back.", exc)
        return None


def _generate_ollama(prompt: str) -> Optional[str]:
    try:
        import json
        import urllib.request

        req = urllib.request.Request(
            f"{OLLAMA_HOST}/api/generate",
            data=json.dumps(
                {"model": OLLAMA_MODEL, "prompt": prompt, "stream": False}
            ).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=120) as r:
            data = json.loads(r.read().decode("utf-8"))
        return (data.get("response") or "").strip()
    except Exception as exc:  # pragma: no cover - depends on local Ollama
        logger.info("Ollama not available (%s); falling back.", exc)
        return None


def _generate_extractive(query: str, sources: List[Dict[str, Any]]) -> str:
    if not sources:
        return "No matching content was found for this query under the given filters."
    parts = ["(extractive answer — no LLM backend configured; showing top matches)"]
    for i, s in enumerate(sources, start=1):
        meta = s.get("metadata", {})
        parts.append(
            f"\n[{i}] file={meta.get('filename')} page={meta.get('page')} "
            f"score={s.get('score')}\n{s.get('text','')}"
        )
    return "\n".join(parts)


def answer(
    query: str,
    top_k: int = 5,
    *,
    doc_type: Optional[str] = None,
    language: Optional[str] = None,
    date: Optional[str] = None,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    doc_id: Optional[str] = None,
    log=None,
) -> Dict[str, Any]:
    """Run the full RAG query. Returns {answer, generator, sources}."""
    log = log or (lambda m: logger.info(m))

    log("[rag] Embedding query with bge-m3 ...")
    q_emb = embed.embed_query(query)

    log("[rag] Hybrid retrieval (metadata where-filter + vector ANN) ...")
    sources = store.query(
        q_emb,
        top_k=top_k,
        doc_type=doc_type,
        language=language,
        date=date,
        date_from=date_from,
        date_to=date_to,
        doc_id=doc_id,
    )
    log(f"[rag] Retrieved {len(sources)} chunk(s).")

    prompt = _build_prompt(query, sources)

    text = _generate_gemini(prompt)
    generator = "gemini"
    if text is None:
        text = _generate_ollama(prompt)
        generator = "ollama"
    if text is None:
        text = _generate_extractive(query, sources)
        generator = "extractive"

    log(f"[rag] Answer generated via '{generator}'.")
    return {"answer": text, "generator": generator, "sources": sources}
