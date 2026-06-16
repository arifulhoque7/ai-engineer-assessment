"""Paragraph-aware, token-aware chunking for mixed Bangla + English text.

Strategy
--------
1. Split the page text into paragraphs on blank lines (paragraph boundaries are
   the strongest natural semantic boundary and survive both scripts).
2. Greedily pack whole paragraphs into a chunk until adding the next paragraph
   would exceed the target token budget (~512). Oversized paragraphs are split
   on sentence boundaries (handles the Bangla danda "।" as well as ".?!").
3. Maintain a token overlap (~64) between consecutive chunks so context that
   straddles a boundary is retrievable from either chunk.

Token counting
--------------
We approximate tokens without pulling a tokenizer dependency: Unicode word
characters (covers Bangla + Latin) grouped as tokens, which correlates closely
with subword counts for bge-m3 on both scripts. If `tiktoken` happens to be
installed it is used for a tighter estimate, but it is NOT required.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import List, Optional

DEFAULT_CHUNK_TOKENS = 512
DEFAULT_OVERLAP_TOKENS = 64

# A "token" approximation: runs of word chars (incl. Bangla) OR single non-space chars.
_TOKEN_RE = re.compile(r"\w+|[^\w\s]", re.UNICODE)

# Sentence terminators: Latin .?! and the Bangla danda (U+0964) / double danda.
_SENT_SPLIT_RE = re.compile(r"(?<=[।.?!])\s+")

# Paragraph boundary: one or more blank lines.
_PARA_SPLIT_RE = re.compile(r"\n\s*\n+")

_TIKTOKEN_ENC = None


@dataclass
class Chunk:
    """A single chunk ready for embedding."""

    index: int
    text: str
    token_count: int
    page: int


def _get_tiktoken():
    global _TIKTOKEN_ENC
    if _TIKTOKEN_ENC is None:
        try:
            import tiktoken  # type: ignore

            _TIKTOKEN_ENC = tiktoken.get_encoding("cl100k_base")
        except Exception:
            _TIKTOKEN_ENC = False  # mark as unavailable
    return _TIKTOKEN_ENC or None


def count_tokens(text: str) -> int:
    """Approximate token count, script-agnostic (Bangla + English)."""
    enc = _get_tiktoken()
    if enc is not None:
        return len(enc.encode(text))
    return len(_TOKEN_RE.findall(text))


def _tokens(text: str) -> List[str]:
    return _TOKEN_RE.findall(text)


def _split_paragraphs(text: str) -> List[str]:
    paras = [p.strip() for p in _PARA_SPLIT_RE.split(text)]
    return [p for p in paras if p]


def _split_sentences(paragraph: str) -> List[str]:
    sents = [s.strip() for s in _SENT_SPLIT_RE.split(paragraph)]
    return [s for s in sents if s]


def _hard_split(paragraph: str, max_tokens: int) -> List[str]:
    """Split a too-large paragraph: first by sentence, then by raw token windows."""
    pieces: List[str] = []
    buf: List[str] = []
    buf_tokens = 0

    for sent in _split_sentences(paragraph):
        st = count_tokens(sent)
        if st > max_tokens:
            # Sentence itself too big (rare) -> window over raw tokens.
            if buf:
                pieces.append(" ".join(buf))
                buf, buf_tokens = [], 0
            toks = _tokens(sent)
            for i in range(0, len(toks), max_tokens):
                pieces.append(" ".join(toks[i : i + max_tokens]))
            continue
        if buf_tokens + st > max_tokens and buf:
            pieces.append(" ".join(buf))
            buf, buf_tokens = [], 0
        buf.append(sent)
        buf_tokens += st
    if buf:
        pieces.append(" ".join(buf))
    return pieces


def _overlap_tail(text: str, overlap_tokens: int) -> str:
    """Return the trailing `overlap_tokens` tokens of `text` as a string."""
    if overlap_tokens <= 0:
        return ""
    toks = _tokens(text)
    if not toks:
        return ""
    return " ".join(toks[-overlap_tokens:])


def chunk_text(
    text: str,
    page: int = 1,
    chunk_tokens: int = DEFAULT_CHUNK_TOKENS,
    overlap_tokens: int = DEFAULT_OVERLAP_TOKENS,
    start_index: int = 0,
) -> List[Chunk]:
    """Chunk a single page of text into overlapping, paragraph-aware chunks."""
    units: List[str] = []
    for para in _split_paragraphs(text):
        if count_tokens(para) > chunk_tokens:
            units.extend(_hard_split(para, chunk_tokens))
        else:
            units.append(para)

    chunks: List[Chunk] = []
    buf: List[str] = []
    buf_tokens = 0
    idx = start_index

    def flush(carry_overlap: bool):
        nonlocal buf, buf_tokens, idx
        if not buf:
            return
        body = "\n\n".join(buf)
        chunks.append(
            Chunk(index=idx, text=body, token_count=count_tokens(body), page=page)
        )
        idx += 1
        if carry_overlap and overlap_tokens > 0:
            tail = _overlap_tail(body, overlap_tokens)
            buf = [tail] if tail else []
            buf_tokens = count_tokens(tail) if tail else 0
        else:
            buf, buf_tokens = [], 0

    for unit in units:
        ut = count_tokens(unit)
        if buf_tokens + ut > chunk_tokens and buf:
            flush(carry_overlap=True)
        buf.append(unit)
        buf_tokens += ut

    flush(carry_overlap=False)
    return chunks


def chunk_pages(
    pages: List["object"],
    chunk_tokens: int = DEFAULT_CHUNK_TOKENS,
    overlap_tokens: int = DEFAULT_OVERLAP_TOKENS,
) -> List[Chunk]:
    """Chunk a list of objects exposing `.page` (int) and `.text` (str).

    Designed to consume the `PageText` objects returned by `app.ocr.ocr_document`,
    but only relies on duck-typed `.page` / `.text` attributes.
    """
    out: List[Chunk] = []
    next_index = 0
    for pt in pages:
        page_no = getattr(pt, "page", 1)
        page_text = getattr(pt, "text", "") or ""
        if not page_text.strip():
            continue
        page_chunks = chunk_text(
            page_text,
            page=page_no,
            chunk_tokens=chunk_tokens,
            overlap_tokens=overlap_tokens,
            start_index=next_index,
        )
        out.extend(page_chunks)
        next_index += len(page_chunks)
    return out
