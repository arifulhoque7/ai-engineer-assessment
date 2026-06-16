# AI Engineer – Technical Assessment

Monorepo holding all four assessment deliverables. Each lives in its own folder and ships its own README, setup guide, and (where required) Docker/config files. Deadline: **21 June 2026**.

| # | Project | Folder | Stack (chosen) |
|---|---------|--------|----------------|
| 1 | AI Agent Workflow Automation (n8n + HITL) | [`assessment-1-n8n-social`](./assessment-1-n8n-social) | n8n workflow JSON + Node/Express image-compositor (sharp + SVG) + mock FB/IG endpoints, Gemini LLM, Slack human-in-the-loop |
| 2 | IoT Sensor Data Trend Prediction | [`assessment-2-iot-forecast`](./assessment-2-iot-forecast) | Python, pandas, scikit-learn / LSTM (Keras), statsmodels, matplotlib — Jupyter notebook + modular scripts |
| 3 | Local OCR & Dynamic RAG System | [`assessment-3-ocr-rag`](./assessment-3-ocr-rag) | FastAPI, Tesseract (`ben`+`eng`) / Surya OCR, `bge-m3` multilingual embeddings, ChromaDB hybrid search, Docker Compose |
| 4 | Full-Stack Service Marketplace | [`assessment-4-marketplace`](./assessment-4-marketplace) | Backend: Express + Prisma + JWT RBAC. Frontend: Next.js (React). DB: Postgres/SQLite. Stripe test-mode checkout |

## LLM / API decision
- **Primary LLM:** Google **Gemini** (free tier — `gemini-2.0-flash` / `text-embedding-004`).
- **Fallback:** OpenAI (set `OPENAI_API_KEY` to switch).
- All keys live in per-project `.env` files; `.env.example` templates are committed, real keys are git-ignored.

## What's code vs. what you run
I (the engineer) wrote all code, configs, n8n JSON, schemas, and docs. You must supply API keys and **record the demo videos** — each project README lists the exact click-path to demo.

## Repo layout
```
.
├── assessment-1-n8n-social/     # n8n + HITL social automation
├── assessment-2-iot-forecast/   # IoT ML time-series pipeline
├── assessment-3-ocr-rag/        # Local OCR + multilingual RAG
├── assessment-4-marketplace/    # Full-stack multi-vendor marketplace
└── README.md                    # this file
```

## Status
Build in progress — see each folder's `PLAN.md` for scope and `README.md` for run instructions.
