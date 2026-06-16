# ChromaDB Collection & Metadata Schema

## Collection

| Property        | Value                                              |
|-----------------|----------------------------------------------------|
| Client          | `chromadb.PersistentClient(path=$CHROMA_DIR)`      |
| Default path    | `./chroma_data` (`/data/chroma` in Docker)         |
| Collection name | `documents` (override with `$CHROMA_COLLECTION`)   |
| Distance space  | `cosine` (`hnsw:space=cosine`)                     |
| Embedding model | `BAAI/bge-m3`, **1024-dim**, normalized vectors    |
| Unit of storage | **one chunk = one record**                         |

Because embeddings are L2-normalized, cosine distance and dot product are
equivalent. The API reports `score = 1 - distance` (cosine similarity in
`[0, 1]`, higher = more similar).

## Record layout

Each record stored via `collection.add(...)`:

| Field       | Source                | Notes                                  |
|-------------|-----------------------|----------------------------------------|
| `id`        | `f"{doc_id}:{chunk_index}"` | Unique per chunk.                |
| `document`  | chunk text            | The OCR'd, chunked text.               |
| `embedding` | bge-m3 vector         | 1024 floats, normalized.               |
| `metadata`  | see below             | Structured fields for filtering.       |

## Metadata schema

| Key           | Type   | Origin            | Description                                                |
|---------------|--------|-------------------|------------------------------------------------------------|
| `doc_id`      | str    | generated (UUID4) | Stable identifier for the whole document.                  |
| `filename`    | str    | upload            | Original uploaded filename.                                |
| `date`        | str    | user form field   | Document date, ISO `YYYY-MM-DD` (used for exact match).     |
| `date_int`    | int    | derived           | `YYYYMMDD` integer mirror of `date`, used for `$gte`/`$lte` range filters (Chroma requires numeric operands for range ops). |
| `doc_type`    | str    | user form field   | Free-text category, e.g. `invoice`, `letter`, `report`.    |
| `language`    | str    | user form field   | `ben` \| `eng` \| `mixed`.                                 |
| `page`        | int    | OCR               | 1-indexed source page the chunk came from.                 |
| `chunk_index` | int    | chunker           | Position of the chunk within the document.                 |
| `token_count` | int    | chunker           | Approximate token count of the chunk.                      |

Empty strings are stored when a user-supplied field is omitted (Chroma metadata
values must be scalars, not `None`).

## Hybrid retrieval — how manual filters compose with vector similarity

`store.query()` performs a **two-stage** retrieval:

1. **Metadata PRE-filter (deterministic).** Optional filters
   (`doc_type`, `language`, `date` / `date_from` / `date_to`, `doc_id`) are
   compiled into a Chroma `where` clause. Multiple filters are AND-ed:

   ```json
   {"$and": [
     {"doc_type": {"$eq": "invoice"}},
     {"language": {"$eq": "ben"}},
     {"date_int": {"$gte": 20260101}},
     {"date_int": {"$lte": 20261231}}
   ]}
   ```

   Date ranges use `$gte` / `$lte` on the numeric `date_int` field
   (`YYYYMMDD`), because Chroma requires numeric operands for range operators.
   This stage removes any chunk whose metadata does not match **before**
   similarity is considered.

2. **Vector ANN ranking (semantic).** Chroma runs approximate-nearest-neighbor
   search with the query embedding, restricted to the chunks that survived the
   `where` pre-filter, and returns the top-`k` by cosine similarity.

So the manual filters define **which subset is eligible**, and the vector score
defines **how that subset is ranked**. A query like *"total amount"* with
`doc_type=invoice, language=ben, date_from=2026-01-01` will only ever return
Bangla invoice chunks from 2026, ranked by semantic closeness to the query —
never a semantically-similar chunk from the wrong document type or period.
