# Agent-Widget — Sina-OS

<div align="center">

_White-label, open-source Agent-as-a-Service chat widget and AI routing engine for supermarkets and PyMEs._

**Backend Engine & Orchestration**

![Python](https://img.shields.io/badge/Python%203.12+-3776AB?style=flat-square&logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=flat-square&logo=fastapi&logoColor=white)
![Pydantic](https://img.shields.io/badge/Pydantic%20v2-E92063?style=flat-square&logo=pydantic&logoColor=white)
![LangGraph](https://img.shields.io/badge/LangGraph-1C3C3C?style=flat-square&logo=langchain&logoColor=white)
![SSE](https://img.shields.io/badge/Streaming-SSE-FF6B35?style=flat-square)
![uv](https://img.shields.io/badge/uv-DE5FE9?style=flat-square&logo=uv&logoColor=white)

**AI, Vision & Data Connectors**

![LiteLLM](https://img.shields.io/badge/LiteLLM-4F46E5?style=flat-square)
![Ollama](https://img.shields.io/badge/Ollama-000000?style=flat-square&logo=ollama&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL%2016-4169E1?style=flat-square&logo=postgresql&logoColor=white)
![pgvector](https://img.shields.io/badge/pgvector-4169E1?style=flat-square&logo=postgresql&logoColor=white)
![SQLAlchemy](https://img.shields.io/badge/SQLAlchemy%202.0-D71F00?style=flat-square&logo=sqlalchemy&logoColor=white)
![MongoDB](https://img.shields.io/badge/MongoDB-47A248?style=flat-square&logo=mongodb&logoColor=white)

**Embeddable Widget Frontend**

![Preact](https://img.shields.io/badge/Preact-673AB8?style=flat-square&logo=preact&logoColor=white)
![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?style=flat-square&logo=typescript&logoColor=white)
![Vite](https://img.shields.io/badge/Vite-646CFF?style=flat-square&logo=vite&logoColor=white)
![Tailwind CSS](https://img.shields.io/badge/Tailwind%20CSS%20v4-06B6D4?style=flat-square&logo=tailwindcss&logoColor=white)

**Infrastructure & Community**

![Podman](https://img.shields.io/badge/Podman-892CA0?style=flat-square&logo=podman&logoColor=white)
![Pytest](https://img.shields.io/badge/Pytest-0A9EDC?style=flat-square&logo=pytest&logoColor=white)
![License MIT](https://img.shields.io/badge/License-MIT-2ea44f?style=flat-square)

</div>

---

## Overview

**Agent-Widget** is a flagship open-source project under **[Sina-OS](https://github.com/Sina-OS)** built to give supermarkets, local retailers, and small-to-medium businesses (**PyMEs**) a production-grade conversational catalog assistant they can self-host or embed in minutes.

Extracted from the original `sina` monolith into its own clean, modular repository, **Agent-Widget** focuses strictly on **B2B Agent-as-a-Service**:

- **Drop-In Embeddable Widget:** Compiles into a lightweight, style-isolated `.js` bundle that any business can embed on its storefront with a single `<script>` tag.
- **Model-Agnostic AI Routing:** Supports zero-API-cost local open-source models via **Ollama** as well as cloud providers (**Gemini**, **OpenAI**, **Anthropic**) via **LiteLLM**.
- **Flexible Inventory Connectors:** Connects to PyME flat files and promotional flyers (**pgvector** semantic search + **VLM** structured extraction), relational databases (**Text-to-SQL**), or existing e-commerce **REST APIs**.
- **Built-In Guardrails & Telemetry:** Includes a 3-stage query moderation layer (active ban check, deterministic regex pre-filter, and dedicated small-model classifier with fail-open resilience) plus per-message token and tool latency metrics.

> Full architectural specifications, security boundaries, and the branch-by-branch roadmap live in **[SPEC.md](SPEC.md)**.

---

## Current Status (`transition-to-Sina`)

| Module | Status | Notes |
| :--- | :--- | :--- |
| **FastAPI SSE Streaming Engine** (`src/agent_widget/api/`) | Extracted | `POST /api/v1/chat` (SSE with abort/pause safety), `GET /api/v1/products`, `GET /api/v1/health`, CORS & `slowapi` rate limiting. |
| **Agent Graph & TOON Tools** (`src/agent_widget/agent/`) | Extracted | Cyclic `agente <-> tools` streaming state graph + TOON compact serialization (~40% token savings). |
| **Catalog Vector Search** (`src/agent_widget/db/` & `embedder/`) | Extracted | `pgvector` cosine similarity + `pg_trgm` ILIKE fallback; Ollama & HuggingFace embedding providers. |
| **Query Moderation Guardrails** (`src/agent_widget/moderacion/`) | Extracted | Regex pre-filter + small-LLM classifier + atomic progressive bans in MongoDB + 57 unit tests. |
| **VLM Structured Catalog Extractor** (`src/agent_widget/vlm/`) | Extracted | JSON-Schema forced VLM output validated via Pydantic (`ProductoFlyer`) for flyer/image catalogs. |
| **Chat Widget UI** (`frontend/`) | Extracted | Decoupled `ChatWidget` component with live token streaming, tool-step indicator, pause, and telemetry. |
| **LiteLLM + LangGraph Upgrade** | Planned | Phase 1 in [SPEC.md](SPEC.md). |
| **Preact Single-File `.js` Bundle (Shadow DOM)** | Planned | Phase 2 in [SPEC.md](SPEC.md). |
| **Multi-Tenant SQL / CSV / API Connectors** | Planned | Phase 3 in [SPEC.md](SPEC.md). |

---

## Repository Structure

```text
agent-widget/
├── frontend/                         # Embeddable chat widget UI (transitioning to Preact single-file bundle)
│   ├── public/                       # Brand assets
│   └── src/
│       ├── components/               # Theme provider, icons, mark
│       ├── features/chat/            # Decoupled ChatWidget component (SSE streaming + pause + telemetry)
│       ├── lib/                      # SSE stream client, CSRF helper, theme utilities
│       └── styles/                   # Tailwind CSS v4 design tokens (light & dark themes)
├── src/agent_widget/
│   ├── main.py                       # FastAPI app: CORS, rate limiting, /health, /products, /chat
│   ├── agent/                        # Orchestration graph, LLMProvider + Ollama, catalog tools
│   ├── api/                          # SSE chat router, stateless HMAC sessions, security headers
│   ├── config/                       # Pydantic settings, DB credentials, TOON prompts & VLM schemas
│   ├── db/                           # SQLAlchemy + pgvector repository, MongoDB bucket chat & ban stores
│   ├── embedder/                     # Pluggable Ollama & HuggingFace embedding providers + backfill CLI
│   ├── moderacion/                   # Pre-filter, small-LLM classifier, progressive ban state machine
│   └── vlm/                          # Structured Vision-Language product extraction for flyers/catalogs
├── tests/                            # Pytest unit test suite covering moderation, bans & classifier mocks
├── compose.yaml                      # Podman / Docker Compose: PostgreSQL 16 (pgvector) + MongoDB 7
├── .env.example                      # Environment configuration template
├── pyproject.toml                    # Python >= 3.12 package & dependencies (uv)
└── SPEC.md                           # Architecture & phased product roadmap
```

---

## Quickstart

### Prerequisites

- **Python 3.12+** with **[uv](https://docs.astral.sh/uv/)**
- **Node.js 20+** and **npm**
- **Podman** (or Docker) for PostgreSQL + `pgvector` and MongoDB (optional in dev: falls back to local SQLite + stateless chat automatically)
- **[Ollama](https://ollama.com)** for local LLM / embedding inference (e.g., `ollama pull qwen3:8b`)

### 1. Install & Run Backend Tests

```bash
# Install Python dependencies
uv sync

# Create local environment configuration
cp .env.example .env

# Run unit test suite
uv run python -m pytest tests/ -q
```

### 2. Start Services & Backend API

```bash
# Optional: start PostgreSQL 16 + pgvector (:5434) and MongoDB (:27019)
podman-compose up -d

# Start the FastAPI server on :8000
uv run uvicorn agent_widget.main:app --reload --port 8000
```

### 3. Run the Widget Frontend Demo

```bash
cd frontend
npm install
npm run dev
```

Open **http://localhost:5173** to test the live streaming widget against `http://localhost:8000`.

---

## Git Workflow & Contributing

All development uses topic branches merged via Pull Request (`main` remains stable and deployable at all times):

- `feat/<slug>` — New roadmap deliverables (e.g., `feat/litellm-router`, `feat/preact-shadow-dom`)
- `fix/<slug>` — Bug fixes in streaming, tool execution, or UI state
- `test/<slug>` / `chore/<slug>` — Test suites, CI/CD, `Containerfile`, dependency maintenance
- `docs/<slug>` — Documentation and integration guides

Before merging into `main`, verify that `uv run python -m pytest tests/ -q` and `npm --prefix frontend run build` succeed without errors.

---

## License

Released under the [MIT License](LICENSE) — built for businesses and communities by **[Sina-OS](https://github.com/Sina-OS)**.
