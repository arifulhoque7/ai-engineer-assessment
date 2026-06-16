# Assessment 3 — Local OCR & Dynamic RAG System

## Goal
Fully local (no commercial OCR API) pipeline: upload Bangla/English scanned PDFs/images → local OCR → chunk + embed → store in vector DB with metadata → hybrid RAG search (semantic + strict manual metadata filters) → natural-language answers.

## Architecture
```
[Upload endpoint /ingest] (FastAPI)
        |
        v
[Local OCR]  Tesseract (lang=ben+eng)  | optional Surya for harder Bangla
        |
        v
[Chunker]  token-aware splitter, ~512 tokens, overlap, paragraph-aware
        |
        v
[Embedder]  bge-m3 (multilingual, local via sentence-transformers)
        |
        v
[ChromaDB]  store chunk text + embedding + metadata {doc_id, date, type, language, page}
        |
        v
[Query endpoint /search]  query embed -> Chroma similarity WITH metadata `where` filter
        |                                  (hybrid: manual filters + vector score)
        v
[Answer]  local LLM (Ollama) OR Gemini for generation over retrieved chunks (pluggable)
```

## Components
- **`app/main.py`** — FastAPI: `POST /ingest` (file upload), `POST /search` (query + filters), `GET /docs`.
- **`app/ocr.py`** — Tesseract wrapper (`ben+eng`), pdf->image via pdf2image, language auto-detect; Surya optional flag.
- **`app/chunk.py`** — multilingual-aware chunking.
- **`app/embed.py`** — bge-m3 loader.
- **`app/store.py`** — ChromaDB collection + metadata schema + hybrid query (`where` + vector).
- **`app/rag.py`** — retrieve + prompt + generate.
- **`docker-compose.yml`** — app + Chroma + (optional) Ollama services.

## Must-Explain (README)
- OCR model choice, trade-offs, baseline accuracy on complex Bangla script (Tesseract `ben` vs Surya).
- Chunking strategy + why `bge-m3` for bilingual context retention.
- How manual metadata filtering composes with vector similarity (Chroma `where` pre-filter then ANN scoring).

## Deliverables
- [ ] FastAPI backend + modules
- [ ] `requirements.txt`, `Dockerfile`, `docker-compose.yml`
- [ ] DB/metadata schema doc
- [ ] sample Bangla doc + README with the 3 explanations + run steps
