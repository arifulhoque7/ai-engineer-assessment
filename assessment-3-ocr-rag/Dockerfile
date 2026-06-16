# Fully-local OCR + RAG service. No commercial OCR API.
FROM python:3.11-slim

# System deps:
#   tesseract-ocr      - OCR engine
#   tesseract-ocr-ben  - Bangla traineddata (required for Bangla OCR)
#   tesseract-ocr-eng  - English traineddata
#   poppler-utils      - pdftoppm/pdfinfo for pdf2image PDF rasterization
#   fonts-noto-...      - Bangla font so the sample generator renders real glyphs
RUN apt-get update && apt-get install -y --no-install-recommends \
        tesseract-ocr \
        tesseract-ocr-ben \
        tesseract-ocr-eng \
        poppler-utils \
        fonts-noto-core \
        fonts-beng \
        libgl1 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Install Python deps first for better layer caching.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Persisted Chroma data + downloaded embedding model cache.
ENV CHROMA_DIR=/data/chroma \
    HF_HOME=/data/hf \
    PYTHONUNBUFFERED=1
RUN mkdir -p /data/chroma /data/hf
VOLUME ["/data"]

EXPOSE 49800

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "49800"]
