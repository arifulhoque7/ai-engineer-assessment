"""Local OCR layer.

Default backend: Tesseract with ``lang="ben+eng"`` (Bangla + English).
Optional backend: Surya OCR (better on complex/dense Bangla script), enabled
lazily behind the ``OCR_BACKEND=surya`` env var or ``backend="surya"`` argument.

Inputs accepted:
    * Images (PNG/JPG/TIFF/...) -> single "page".
    * PDFs -> rasterized to one image per page via pdf2image (poppler-utils).

Output: a list of ``PageText`` objects (one per page) with the extracted text.

No commercial OCR API is used. Everything runs on the local machine.
"""

from __future__ import annotations

import io
import logging
import os
import shutil
import subprocess
from dataclasses import dataclass
from typing import Callable, List, Optional

logger = logging.getLogger("ocr")

# Rasterization DPI for PDF pages. 300 is a good accuracy/speed trade-off for OCR.
PDF_DPI = int(os.getenv("OCR_PDF_DPI", "300"))

# Tesseract language string. ben+eng lets a single page mix Bangla and English.
TESSERACT_LANG = os.getenv("OCR_TESSERACT_LANG", "ben+eng")


@dataclass
class PageText:
    """OCR result for a single page (1-indexed)."""

    page: int
    text: str
    backend: str


class OcrError(RuntimeError):
    """Raised when OCR cannot run (missing binary, missing language data, etc.)."""


# --------------------------------------------------------------------------- #
# Dependency / install checks
# --------------------------------------------------------------------------- #
_INSTALL_HELP = (
    "\n\nINSTALL INSTRUCTIONS:\n"
    "  macOS : brew install tesseract tesseract-lang poppler\n"
    "  Debian/Ubuntu:\n"
    "          sudo apt-get update && \\\n"
    "          sudo apt-get install -y tesseract-ocr tesseract-ocr-ben poppler-utils\n"
    "  Docker: use the provided Dockerfile (installs all of the above).\n"
    "\nVerify with:  tesseract --version  &&  tesseract --list-langs\n"
    "The 'ben' traineddata must appear in the list of installed languages.\n"
)


def _require_tesseract_binary() -> None:
    """Ensure the tesseract binary is on PATH, else raise a clear error."""
    import pytesseract

    # Respect an explicit override if the user set one.
    cmd = pytesseract.pytesseract.tesseract_cmd
    if shutil.which(cmd) is None and shutil.which("tesseract") is None:
        raise OcrError(
            "The 'tesseract' binary was not found on PATH. "
            "pytesseract is only a wrapper; the native engine must be installed."
            + _INSTALL_HELP
        )


def _require_tesseract_lang(lang: str) -> None:
    """Ensure each requested language (e.g. ben, eng) has installed traineddata."""
    import pytesseract

    try:
        available = set(pytesseract.get_languages(config=""))
    except Exception as exc:  # pragma: no cover - depends on local install
        raise OcrError(
            "Could not query installed Tesseract languages. "
            "Is tesseract installed correctly?" + _INSTALL_HELP
        ) from exc

    requested = [code for code in lang.split("+") if code]
    missing = [code for code in requested if code not in available]
    if missing:
        raise OcrError(
            f"Tesseract is missing language data for: {', '.join(missing)}. "
            f"Installed languages: {sorted(available)}. "
            "Bangla support requires the 'ben' traineddata." + _INSTALL_HELP
        )


def _require_poppler() -> None:
    """pdf2image needs poppler (pdftoppm/pdfinfo) for PDF rasterization."""
    if shutil.which("pdftoppm") is None and shutil.which("pdfinfo") is None:
        raise OcrError(
            "poppler-utils (pdftoppm) was not found; it is required to rasterize "
            "PDF pages. Image files (PNG/JPG) do not need it." + _INSTALL_HELP
        )


def tesseract_diagnostics() -> dict:
    """Return a small dict describing the local tesseract install (for /health)."""
    info = {"binary": shutil.which("tesseract"), "version": None, "languages": []}
    if info["binary"]:
        try:
            import pytesseract

            info["version"] = str(pytesseract.get_tesseract_version())
            info["languages"] = sorted(pytesseract.get_languages(config=""))
        except Exception as exc:  # pragma: no cover
            info["error"] = str(exc)
    return info


# --------------------------------------------------------------------------- #
# Rasterization
# --------------------------------------------------------------------------- #
def _load_pages(data: bytes, filename: str):
    """Return a list of PIL.Image, one per page.

    PDFs are rasterized with pdf2image; everything else is treated as a single
    image. Imports are lazy so the module imports cleanly without the heavy deps.
    """
    from PIL import Image  # lazy

    is_pdf = filename.lower().endswith(".pdf") or data[:5] == b"%PDF-"
    if is_pdf:
        _require_poppler()
        from pdf2image import convert_from_bytes  # lazy

        logger.info("Rasterizing PDF at %d DPI ...", PDF_DPI)
        return convert_from_bytes(data, dpi=PDF_DPI)

    image = Image.open(io.BytesIO(data))
    # Normalize to RGB so Tesseract/Surya get a consistent mode.
    if image.mode not in ("RGB", "L"):
        image = image.convert("RGB")
    return [image]


# --------------------------------------------------------------------------- #
# Backends
# --------------------------------------------------------------------------- #
def _ocr_tesseract(images, log: Callable[[str], None]) -> List[PageText]:
    import pytesseract  # lazy

    _require_tesseract_binary()
    _require_tesseract_lang(TESSERACT_LANG)

    pages: List[PageText] = []
    for idx, image in enumerate(images, start=1):
        log(f"[ocr] Tesseract page {idx}/{len(images)} (lang={TESSERACT_LANG}) ...")
        text = pytesseract.image_to_string(image, lang=TESSERACT_LANG)
        pages.append(PageText(page=idx, text=text.strip(), backend="tesseract"))
    return pages


def _ocr_surya(images, log: Callable[[str], None]) -> List[PageText]:
    """Optional Surya OCR path.

    Surya (https://github.com/VikParuchuri/surya) tends to outperform Tesseract
    on complex / low-quality Bangla script, at the cost of a large torch model
    download and slower CPU inference. Imported lazily so it is never required
    unless explicitly enabled (OCR_BACKEND=surya).
    """
    try:
        # API surface differs across Surya versions; import lazily and adapt.
        from surya.ocr import run_ocr  # type: ignore
        from surya.model.detection.model import (  # type: ignore
            load_model as load_det_model,
            load_processor as load_det_processor,
        )
        from surya.model.recognition.model import load_model as load_rec_model  # type: ignore
        from surya.model.recognition.processor import (  # type: ignore
            load_processor as load_rec_processor,
        )
    except Exception as exc:  # pragma: no cover - optional dependency
        raise OcrError(
            "Surya OCR backend requested but not installed. "
            "Install with:  pip install surya-ocr\n"
            "Then set OCR_BACKEND=surya. Surya gives stronger Bangla accuracy "
            "but needs a large model download and more RAM/CPU."
        ) from exc

    log("[ocr] Loading Surya detection + recognition models (first run is slow) ...")
    det_model, det_proc = load_det_model(), load_det_processor()
    rec_model, rec_proc = load_rec_model(), load_rec_processor()

    pages: List[PageText] = []
    langs = [["bn", "en"]]
    for idx, image in enumerate(images, start=1):
        log(f"[ocr] Surya page {idx}/{len(images)} ...")
        predictions = run_ocr(
            [image], langs, det_model, det_proc, rec_model, rec_proc
        )
        lines = [line.text for line in predictions[0].text_lines]
        pages.append(PageText(page=idx, text="\n".join(lines).strip(), backend="surya"))
    return pages


# --------------------------------------------------------------------------- #
# Public API
# --------------------------------------------------------------------------- #
def ocr_document(
    data: bytes,
    filename: str,
    backend: Optional[str] = None,
    log: Optional[Callable[[str], None]] = None,
) -> List[PageText]:
    """Run OCR over a document (image bytes or PDF bytes).

    Parameters
    ----------
    data : raw file bytes (image or PDF).
    filename : original filename, used to detect PDFs by extension.
    backend : "tesseract" (default) or "surya". Falls back to the OCR_BACKEND
              env var, then "tesseract".
    log : optional callback that receives human-readable progress strings.
          Defaults to logging at INFO level.

    Returns
    -------
    list[PageText] — one entry per page.
    """
    log = log or (lambda msg: logger.info(msg))
    backend = (backend or os.getenv("OCR_BACKEND") or "tesseract").lower()

    log(f"[ocr] Loading pages from '{filename}' ...")
    images = _load_pages(data, filename)
    log(f"[ocr] Got {len(images)} page(s); running backend='{backend}'.")

    if backend == "surya":
        return _ocr_surya(images, log)
    return _ocr_tesseract(images, log)
