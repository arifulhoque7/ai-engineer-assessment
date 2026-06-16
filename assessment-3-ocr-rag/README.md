# Assessment 3 — Local OCR & Multilingual (Bangla/English) RAG

A **fully local** pipeline. No commercial OCR API is used anywhere.

```
upload (image/PDF) → Tesseract OCR (ben+eng) → paragraph/token-aware chunking
   → bge-m3 embeddings → ChromaDB (vector + metadata) → hybrid retrieval
   → pluggable answer generation (Gemini → Ollama → extractive)
```

| Module          | Role                                                            |
|-----------------|-----------------------------------------------------------------|
| `app/ocr.py`    | Tesseract `ben+eng`; PDF→image via pdf2image; optional Surya.   |
| `app/chunk.py`  | Paragraph + token-aware chunking (~512 tok, 64 overlap), bilingual. |
| `app/embed.py`  | `BAAI/bge-m3` via sentence-transformers (lazy singleton).       |
| `app/store.py`  | ChromaDB persistent client + hybrid `where`+vector query.       |
| `app/rag.py`    | Retrieve → prompt → generate (Gemini/Ollama/extractive).        |
| `app/main.py`   | FastAPI: `/ingest`, `/search`, `/docs`, `/health`.              |

---

## Run

### Option A — Docker (recommended)

The image installs `tesseract-ocr`, `tesseract-ocr-ben`, `poppler-utils`, and a
Bangla font for you.

```bash
cd assessment-3-ocr-rag

# Optional: enable Gemini answer generation
export GEMINI_API_KEY=...          # leave unset to use the extractive fallback

docker compose up --build          # app on http://localhost:49800

# Optional local LLM instead of Gemini:
#   docker compose --profile ollama up --build
#   docker compose exec ollama ollama pull llama3.1
```

### Option B — Local (Python 3.11)

You **must** install the native OCR dependencies first (the Python `pytesseract`
package is only a wrapper):

```bash
# macOS
brew install tesseract tesseract-lang poppler

# Debian/Ubuntu
sudo apt-get update && sudo apt-get install -y \
    tesseract-ocr tesseract-ocr-ben tesseract-ocr-eng poppler-utils

# verify Bangla data is present:
tesseract --list-langs        # must list 'ben' and 'eng'
```

Then:

```bash
cd assessment-3-ocr-rag
python3.11 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt          # bge-m3/torch are large (first run downloads the model)

python samples/make_sample.py            # generates samples/sample_invoice.png
uvicorn app.main:app --reload            # http://localhost:49800
```

### What you must install / supply

- **Required:** `tesseract` binary + **`ben`** traineddata + `poppler-utils`
  (handled automatically in Docker). Missing pieces produce a clear error with
  install instructions.
- **Optional:** `GEMINI_API_KEY` for Gemini answers. Without it, the system uses
  a local Ollama server if reachable, otherwise an extractive answer
  (concatenated top chunks). The API is fully functional offline either way.
- **Optional:** Surya OCR — `pip install surya-ocr` then set `OCR_BACKEND=surya`.

---

## Example requests

### Ingest (with metadata)

```bash
curl -s -X POST http://localhost:49800/ingest \
  -F "file=@samples/sample_invoice.png" \
  -F "date=2026-06-16" \
  -F "doc_type=invoice" \
  -F "language=mixed" | jq
```

Returns `doc_id`, page count, `chunk_count`, an extracted-text preview, and the
processing `logs` (also streamed to stdout so a demo shows local processing).

### Search (hybrid retrieval with a metadata filter)

```bash
curl -s -X POST http://localhost:49800/search \
  -H "Content-Type: application/json" \
  -d '{
        "query": "মোট পরিমাণ কত?",
        "top_k": 3,
        "doc_type": "invoice",
        "language": "mixed",
        "date_from": "2026-01-01",
        "date_to": "2026-12-31"
      }' | jq
```

Returns `{answer, generator, sources[], logs}`. Each source includes the chunk
text, metadata, and cosine `score`.

### List documents

```bash
curl -s http://localhost:49800/docs | jq          # GET /docs (also /documents)
```

> Note: interactive Swagger UI is served at **`/swagger`** because `/docs` is
> used for the document-listing endpoint required by the spec.

---

## Must-Explain

### (a) OCR model choice, trade-offs, Bangla accuracy — Tesseract `ben` vs Surya

**Default: Tesseract 5 with `lang="ben+eng"`.** Chosen because it is fully
local, trivially installable (`apt`/`brew`/Docker), CPU-only, fast, and its LSTM
engine handles a single page that mixes Bangla and English well. On the bundled
generated sample it recovered **both scripts essentially verbatim** (clean,
high-DPI synthetic text — see verification below).

**Trade-offs / where Tesseract struggles:** complex Bangla script is hard
because of dense conjunct clusters (যুক্তাক্ষর), reordered vowel signs, and the
matra (top line). On **real-world scanned/low-quality Bangla** Tesseract's
accuracy drops noticeably — community/literature benchmarks typically put
Tesseract `ben` in the rough **~70–85% character-accuracy** band on clean print
and **lower (frequently 50–70%)** on noisy scans, photographed pages, or
decorative fonts, with conjuncts being the main failure mode. It is sensitive to
skew, low DPI, and background noise (we rasterize PDFs at 300 DPI to mitigate
this).

**Optional: Surya OCR (`OCR_BACKEND=surya`).** Surya is a modern
transformer-based detection+recognition stack with strong multilingual coverage
that **generally outperforms Tesseract on complex/degraded Bangla** (better
conjunct handling and layout/line detection), commonly reported in the
**~90%+** range on harder Bangla pages. The cost: a large model download,
higher RAM, and much slower CPU inference (GPU strongly preferred). It is
therefore wired in **lazily behind a flag** so the default path stays light and
dependency-free; enable it for difficult documents.

*Summary:* Tesseract = fast, light, "good enough" default; Surya = heavier but
higher accuracy on hard Bangla. The backend is pluggable per request.

### (b) Chunking strategy + why bge-m3 for bilingual context

**Chunking (`app/chunk.py`):** paragraph-aware **and** token-aware.
1. Split on blank lines into paragraphs — the strongest natural semantic
   boundary, and one that survives both scripts.
2. Greedily pack whole paragraphs up to **~512 tokens**; paragraphs that are too
   large are split on sentence boundaries, handling the **Bangla danda `।`** as
   well as `.?!`.
3. Keep a **~64-token overlap** between consecutive chunks so a fact that
   straddles a boundary remains retrievable from either side.

Token counting is script-agnostic (Unicode word runs, with `tiktoken` used as a
tighter estimate if present but never required), so Bangla and English are
budgeted consistently. 512/64 is the standard RAG sweet spot: large enough to
keep a coherent idea (and its surrounding context) in one chunk, small enough
for precise retrieval and to stay well under bge-m3's 8192-token limit.

**Why `BAAI/bge-m3`:** it is multilingual (100+ languages incl. Bangla &
English) and—crucially—embeds **all languages into a single shared vector
space**. That means a Bangla query can retrieve a relevant English chunk and
vice-versa, which is exactly the cross-lingual behavior a bilingual document
corpus needs. It produces 1024-dim dense vectors, runs locally via
sentence-transformers (no API), and is near state-of-the-art on multilingual
retrieval benchmarks (MIRACL etc.). Embeddings are L2-normalized so cosine
similarity reduces to a dot product.

### (c) How manual metadata filtering composes with vector similarity

Retrieval is a **two-stage** operation in `store.query()` (full detail in
`SCHEMA.md`):

1. **Manual metadata PRE-filter (deterministic).** The user's optional filters
   (`doc_type`, `language`, exact `date` or a `date_from`/`date_to` range,
   `doc_id`) are compiled into a Chroma `where` clause, AND-ed together. ISO
   dates sort lexically, so `$gte`/`$lte` on the string is a real date range.
   This **removes ineligible chunks before any similarity is computed**.
2. **Vector ANN ranking (semantic).** Chroma then runs approximate
   nearest-neighbor search with the bge-m3 query embedding, **restricted to the
   surviving subset**, and returns the top-`k` by cosine score.

So manual filters decide **which chunks are eligible**; the vector score decides
**how they rank**. The combination guarantees that, e.g., a query filtered to
`doc_type=invoice, language=ben, 2026` can never return a semantically-similar
chunk from the wrong type, language, or period — it returns only matching chunks,
ordered by meaning.

---

## Verification performed

- `tesseract 5.5.2` with `ben` + `eng` installed; `poppler` present.
- Generated `samples/sample_invoice.png` (real Bangla glyphs via system font).
- **Real OCR** on the sample recovered both Bangla and English text correctly.
- Chunking produced valid bilingual chunks from the OCR output.
- All `app/*.py` modules parse (AST) and import cleanly (model loads are lazy).
