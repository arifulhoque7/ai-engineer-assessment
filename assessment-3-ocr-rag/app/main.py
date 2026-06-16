"""FastAPI app: local OCR + multilingual RAG.

Endpoints
---------
POST /ingest  multipart file + optional form metadata (date, doc_type, language)
              -> OCR -> chunk -> embed -> store. Returns doc_id, chunk count,
              extracted-text preview, and processing logs.
POST /search  JSON {query, optional filters} -> hybrid retrieval + RAG answer
              + sources with scores.
GET  /docs    list stored documents.
GET  /health  tesseract + store diagnostics.

Processing logs are also printed to stdout so a live demo shows that OCR,
embedding, and retrieval all run locally.
"""

from __future__ import annotations

import logging
import sys
import uuid
from typing import List, Optional

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from pydantic import BaseModel

from . import chunk as chunk_mod
from . import embed, ocr, rag, store

logging.basicConfig(
    level=logging.INFO,
    stream=sys.stdout,
    format="%(asctime)s %(levelname)s %(name)s | %(message)s",
)
logger = logging.getLogger("main")

app = FastAPI(
    title="Local OCR + Multilingual RAG",
    version="1.0.0",
    description="Fully local Bangla/English OCR + RAG. No commercial OCR APIs.",
    # Move Swagger UI off /docs so we can expose GET /docs (list documents) as
    # required by the spec. Interactive API docs live at /swagger instead.
    docs_url="/swagger",
)


class LogCollector:
    """Collects log lines for the response while also echoing to stdout."""

    def __init__(self):
        self.lines: List[str] = []

    def __call__(self, msg: str):
        self.lines.append(msg)
        print(msg, flush=True)


# --------------------------------------------------------------------------- #
@app.get("/health")
def health():
    return {
        "status": "ok",
        "tesseract": ocr.tesseract_diagnostics(),
        "embedding_model": embed.MODEL_NAME,
        "stored_chunks": _safe(lambda: store.count()),
    }


def _safe(fn):
    try:
        return fn()
    except Exception as exc:  # pragma: no cover
        return f"unavailable: {exc}"


# --------------------------------------------------------------------------- #
@app.post("/ingest")
async def ingest(
    file: UploadFile = File(...),
    date: Optional[str] = Form(None),
    doc_type: Optional[str] = Form(None),
    language: Optional[str] = Form(None),
    backend: Optional[str] = Form(None),
):
    log = LogCollector()
    data = await file.read()
    if not data:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")

    doc_id = str(uuid.uuid4())
    log(f"[ingest] doc_id={doc_id} filename={file.filename} bytes={len(data)}")

    # 1) OCR
    try:
        pages = ocr.ocr_document(data, file.filename or "upload", backend=backend, log=log)
    except ocr.OcrError as exc:
        raise HTTPException(status_code=422, detail=str(exc))

    full_text = "\n\n".join(p.text for p in pages)
    log(f"[ingest] OCR produced {len(full_text)} chars across {len(pages)} page(s).")

    if not full_text.strip():
        raise HTTPException(
            status_code=422,
            detail="OCR produced no text. Check image quality / language data.",
        )

    # 2) Chunk
    chunks = chunk_mod.chunk_pages(pages)
    log(f"[ingest] Chunked into {len(chunks)} chunk(s) (~512 tokens, overlap 64).")

    # 3) Embed
    log("[ingest] Embedding chunks with bge-m3 ...")
    vectors = embed.embed_texts([c.text for c in chunks])

    # 4) Store
    stored = store.add_chunks(
        doc_id=doc_id,
        filename=file.filename or "upload",
        chunks=chunks,
        embeddings=vectors,
        date=date,
        doc_type=doc_type,
        language=language,
    )
    log(f"[ingest] Stored {stored} chunk(s) in ChromaDB.")

    preview = full_text[:600] + ("…" if len(full_text) > 600 else "")
    return {
        "doc_id": doc_id,
        "filename": file.filename,
        "pages": len(pages),
        "chunk_count": stored,
        "ocr_backend": pages[0].backend if pages else None,
        "metadata": {"date": date, "doc_type": doc_type, "language": language},
        "text_preview": preview,
        "logs": log.lines,
    }


# --------------------------------------------------------------------------- #
class SearchRequest(BaseModel):
    query: str
    top_k: int = 5
    doc_type: Optional[str] = None
    language: Optional[str] = None
    date: Optional[str] = None
    date_from: Optional[str] = None
    date_to: Optional[str] = None
    doc_id: Optional[str] = None


@app.post("/search")
def search(req: SearchRequest):
    if not req.query.strip():
        raise HTTPException(status_code=400, detail="query must not be empty.")
    log = LogCollector()
    log(f"[search] query={req.query!r} filters="
        f"{ {k: v for k, v in req.model_dump().items() if k not in ('query','top_k') and v} }")

    result = rag.answer(
        req.query,
        top_k=req.top_k,
        doc_type=req.doc_type,
        language=req.language,
        date=req.date,
        date_from=req.date_from,
        date_to=req.date_to,
        doc_id=req.doc_id,
        log=log,
    )
    result["logs"] = log.lines
    return result


# --------------------------------------------------------------------------- #
@app.get("/docs")
@app.get("/documents")
def list_documents():
    """List stored documents (aggregated from chunk metadata).

    Served at /docs (per spec) and /documents. Swagger UI was moved to /swagger
    so GET /docs is free for this endpoint.
    """
    return {"documents": store.list_docs()}
