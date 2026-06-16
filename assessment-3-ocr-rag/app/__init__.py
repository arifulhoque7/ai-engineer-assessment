"""Local OCR + multilingual (Bangla/English) RAG system.

Fully local pipeline:
    upload -> Tesseract OCR (ben+eng) -> token-aware chunking ->
    bge-m3 embeddings -> ChromaDB (vector + metadata `where`) ->
    hybrid retrieval -> pluggable answer generation.

No commercial OCR API is used.
"""

__version__ = "1.0.0"
