"""ChromaDB persistent store with hybrid (vector + metadata) retrieval.

Collection
----------
Name: ``documents`` (override with CHROMA_COLLECTION).
Each record = one chunk:
    * id        : f"{doc_id}:{chunk_index}"
    * document  : the chunk text
    * embedding : 1024-dim bge-m3 vector (cosine space)
    * metadata  : see SCHEMA below.

Metadata schema (SCHEMA.md mirrors this)
----------------------------------------
    doc_id      str   stable per-document UUID
    filename    str   original uploaded filename
    date        str   ISO date "YYYY-MM-DD" (document date, user-supplied)
    doc_type    str   user-supplied category, e.g. "invoice", "letter", "report"
    language    str   "ben" | "eng" | "mixed"  (user-supplied or auto)
    page        int   1-indexed source page
    chunk_index int   position of chunk within the document
    token_count int   approximate tokens in the chunk

Hybrid query
------------
``query()`` first applies a Chroma ``where`` metadata filter (an exact / range
PRE-filter over the structured fields) and then runs approximate-nearest-neighbor
(ANN) vector search *within the surviving subset*. This is the "manual filter +
semantic score" composition required by the assessment: filters narrow the
candidate set deterministically; similarity ranks what remains.
"""

from __future__ import annotations

import logging
import os
import re
from typing import Any, Dict, List, Optional

logger = logging.getLogger("store")

_DATE_RE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})$")


def _date_to_int(date: Optional[str]) -> int:
    """Convert ISO 'YYYY-MM-DD' -> int YYYYMMDD for numeric range filtering.

    Chroma's $gte/$lte operators require numeric operands, so date ranges are
    expressed against this integer field. Returns 0 when unparseable/empty.
    """
    if not date:
        return 0
    m = _DATE_RE.match(date.strip())
    if not m:
        return 0
    return int(m.group(1)) * 10000 + int(m.group(2)) * 100 + int(m.group(3))

CHROMA_DIR = os.getenv("CHROMA_DIR", os.path.join(os.getcwd(), "chroma_data"))
COLLECTION_NAME = os.getenv("CHROMA_COLLECTION", "documents")

_client = None
_collection = None


def _get_collection():
    """Return the persistent Chroma collection, creating client/collection lazily."""
    global _client, _collection
    if _collection is None:
        import chromadb  # lazy
        from chromadb.config import Settings  # lazy

        logger.info("Opening ChromaDB persistent client at %s", CHROMA_DIR)
        _client = chromadb.PersistentClient(
            path=CHROMA_DIR,
            settings=Settings(anonymized_telemetry=False, allow_reset=True),
        )
        _collection = _client.get_or_create_collection(
            name=COLLECTION_NAME,
            # Cosine space pairs with the normalized bge-m3 embeddings.
            metadata={"hnsw:space": "cosine"},
        )
    return _collection


def add_chunks(
    doc_id: str,
    filename: str,
    chunks: List[Any],
    embeddings: List[List[float]],
    *,
    date: Optional[str] = None,
    doc_type: Optional[str] = None,
    language: Optional[str] = None,
) -> int:
    """Insert chunks + embeddings + metadata. Returns number stored.

    `chunks` are duck-typed objects with `.index`, `.text`, `.page`,
    `.token_count` (the `Chunk` dataclass from app.chunk).
    """
    col = _get_collection()
    ids, docs, metas = [], [], []
    for ch in chunks:
        ids.append(f"{doc_id}:{ch.index}")
        docs.append(ch.text)
        metas.append(
            {
                "doc_id": doc_id,
                "filename": filename,
                "date": date or "",
                "date_int": _date_to_int(date),  # numeric mirror for range filters
                "doc_type": doc_type or "",
                "language": language or "",
                "page": int(ch.page),
                "chunk_index": int(ch.index),
                "token_count": int(ch.token_count),
            }
        )
    if not ids:
        return 0
    col.add(ids=ids, documents=docs, embeddings=embeddings, metadatas=metas)
    logger.info("Stored %d chunks for doc_id=%s", len(ids), doc_id)
    return len(ids)


def _build_where(
    doc_type: Optional[str],
    language: Optional[str],
    date: Optional[str],
    date_from: Optional[str],
    date_to: Optional[str],
    doc_id: Optional[str],
) -> Optional[Dict[str, Any]]:
    """Compose a Chroma `where` filter from optional manual filters.

    Multiple filters are AND-ed. Date supports either an exact match (`date`) or
    a lexical range (`date_from`/`date_to`) — ISO dates sort lexically, so $gte/$lte
    on the string works as a real date range.
    """
    clauses: List[Dict[str, Any]] = []
    if doc_id:
        clauses.append({"doc_id": {"$eq": doc_id}})
    if doc_type:
        clauses.append({"doc_type": {"$eq": doc_type}})
    if language:
        clauses.append({"language": {"$eq": language}})
    if date:
        clauses.append({"date": {"$eq": date}})
    # Date ranges use the numeric `date_int` mirror because Chroma requires
    # numeric operands for $gte/$lte.
    if date_from:
        clauses.append({"date_int": {"$gte": _date_to_int(date_from)}})
    if date_to:
        clauses.append({"date_int": {"$lte": _date_to_int(date_to)}})

    if not clauses:
        return None
    if len(clauses) == 1:
        return clauses[0]
    return {"$and": clauses}


def query(
    query_embedding: List[float],
    top_k: int = 5,
    *,
    doc_type: Optional[str] = None,
    language: Optional[str] = None,
    date: Optional[str] = None,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    doc_id: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """Hybrid retrieval: metadata `where` PRE-filter + vector ANN ranking.

    Returns a list of dicts: {id, text, metadata, distance, score}.
    `score` is cosine similarity in [0,1] (1 - distance), higher = more similar.
    """
    col = _get_collection()
    where = _build_where(doc_type, language, date, date_from, date_to, doc_id)

    res = col.query(
        query_embeddings=[query_embedding],
        n_results=top_k,
        where=where,
        include=["documents", "metadatas", "distances"],
    )

    out: List[Dict[str, Any]] = []
    ids = (res.get("ids") or [[]])[0]
    docs = (res.get("documents") or [[]])[0]
    metas = (res.get("metadatas") or [[]])[0]
    dists = (res.get("distances") or [[]])[0]
    for i in range(len(ids)):
        dist = dists[i] if i < len(dists) else None
        out.append(
            {
                "id": ids[i],
                "text": docs[i] if i < len(docs) else "",
                "metadata": metas[i] if i < len(metas) else {},
                "distance": dist,
                "score": (1.0 - dist) if dist is not None else None,
            }
        )
    return out


def list_docs() -> List[Dict[str, Any]]:
    """Aggregate stored chunks into a per-document summary."""
    col = _get_collection()
    res = col.get(include=["metadatas"])
    metas = res.get("metadatas") or []

    docs: Dict[str, Dict[str, Any]] = {}
    for m in metas:
        did = m.get("doc_id")
        if did not in docs:
            docs[did] = {
                "doc_id": did,
                "filename": m.get("filename"),
                "date": m.get("date"),
                "doc_type": m.get("doc_type"),
                "language": m.get("language"),
                "chunk_count": 0,
                "pages": set(),
            }
        docs[did]["chunk_count"] += 1
        docs[did]["pages"].add(m.get("page"))

    out = []
    for d in docs.values():
        d["pages"] = sorted(p for p in d["pages"] if p is not None)
        out.append(d)
    return out


def count() -> int:
    return _get_collection().count()
