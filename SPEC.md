# SPEC.md — Agent-Widget (Sina-OS)

## White-Label B2B Agent-as-a-Service Widget & AI Routing Engine

---

## 1. Vision, Purpose & Scope

**Agent-Widget** is an open-source, white-label **Agent-as-a-Service** platform under **Sina-OS** built for supermarkets, pharmacies, hardware stores, and small-to-medium enterprises (**PyMEs**).

Most PyMEs already hold valuable product and price data — whether in an Excel/CSV sheet, weekly promotional flyers, an SQL database, or an e-commerce REST API — yet customers still bounce because searching thousands of SKUs or comparing a shopping list on mobile is tedious. **Agent-Widget** lets any company drop a single `<script>` tag onto its website to give customers an accurate, grounded conversational assistant powered by either local open-source models (**Ollama**) or cloud APIs (**LiteLLM**).

### 1.1 Explicit Non-Goals (Separation of Concerns)

To prevent the architectural sprawl of the original `sina` monolith:
- **Zero fuel or government price scraping** (all CRE/CNE gas station logic and Leaflet maps live exclusively in [`Sina-OS/gasolina`](https://github.com/Sina-OS/gasolina)).
- **Zero store-specific web scrapers inside core** (data enters through clean, standardized ingestion connectors — CSV/Parquet/Flyer VLM, SQL, or REST APIs — never hardcoded store spiders).
- **Zero hallucinated prices:** The LLM never invents prices or inventory; every factual figure must originate from a deterministic tool call over the tenant's data source.

---

## 2. Target System Architecture

```
┌────────────────────────────────────────────────────────────────────────────┐
│                   CLIENT WEBSITE (Supermarket / PyME)                      │
│   <script src="https://cdn.../agent-widget.js" data-widget-key="wk_..." /> │
│                                                                            │
│   ┌────────────────────────────────────────────────────────────────────┐   │
│   │ <sina-agent-widget> (Shadow DOM Isolated · Preact · <25 KB gzip)   │   │
│   │  • Floating launcher + customizable brand colors, logo & greeting  │   │
│   │  • Live SSE token streaming, tool progress indicator & pause/abort │   │
│   └─────────────────────────────────┬──────────────────────────────────┘   │
└─────────────────────────────────────┼──────────────────────────────────────┘
                                      │ HTTPS POST /api/v1/chat (SSE)
                                      ▼
┌────────────────────────────────────────────────────────────────────────────┐
│                        FASTAPI GATEWAY & GUARDRAILS                        │
│  1. Tenant Resolution (`X-Widget-Key` + CORS Origin Allowlist)             │
│  2. IP / Tenant Rate Limiter (`slowapi`)                                   │
│  3. 3-Stage Moderation (`ModeracionStore` ban -> Regex -> Small Classifier)│
└─────────────────────────────────────┬──────────────────────────────────────┘
                                      │ Validated `ContextoConsulta(tenant_id)`
                                      ▼
┌────────────────────────────────────────────────────────────────────────────┐
│                    LANGGRAPH AGENT ORCHESTRATOR                            │
│         Cyclic StateGraph: `agent_node` ◄──► `tool_executor_node`           │
│        Bounded iterations (`LLM_MAX_ITERS`) · TOON compact serialization   │
└──────────────────┬──────────────────────────────────────┬──────────────────┘
                   │                                      │
                   ▼                                      ▼
┌─────────────────────────────────────┐ ┌────────────────────────────────────┐
│       LITELLM MODEL ROUTER          │ │     PLUGGABLE DATA CONNECTORS      │
│  • Local: Ollama (Qwen, Llama, etc.)│ │  1. pgvector Catalog (CSV/Flyers)  │
│  • Cloud: Gemini, OpenAI, Anthropic │ │  2. Read-Only Text-to-SQL Tool     │
│  • Unified streaming & token usage  │ │  3. Declarative REST API Connector │
└─────────────────────────────────────┘ └────────────────────────────────────┘
```

---

## 3. Core Subsystems & Technical Design

### 3.1 Embeddable Frontend Widget (`./frontend/`)

- **Framework & Bundle Target:** **Preact** + **Vite** configured in Library Mode (`build.lib`, outputting `agent-widget.js` IIFE/ESM). Target bundle size is **< 25 KB gzipped** (zero heavy routing or state libraries).
- **CSS Encapsulation via Shadow DOM:** Mounting inside an open Shadow Root (`<sina-agent-widget>`) guarantees that legacy host-page CSS (Bootstrap, WordPress themes, Magento, Shopify) cannot break the widget layout, and widget styles never bleed into the client's storefront.
- **White-Label Initialization Contract:**

```html
<script
  src="https://your-host.example/agent-widget.js"
  data-widget-key="wk_live_abc123"
  data-api-url="https://api.your-host.example/api/v1"
  data-title="Asistente Super del Norte"
  data-accent-color="#0F766E"
  data-position="bottom-right"
  defer
></script>
```

### 3.2 Agent Engine: LangGraph + LiteLLM + TOON (`src/agent_widget/agent/`)

- **LangGraph Orchestration:** Upgrades our lightweight generator graph (`agent/graph.py`) to **LangGraph** (`StateGraph`), preserving live SSE event streaming (`token`, `paso`, `done`, `error`) while unlocking native state checkpointing, structured human-in-the-loop hooks, and multi-tool parallel execution.
- **LiteLLM Unified Routing:** Replaces per-vendor SDKs behind `LLMProvider` so operators switch between local self-hosted inference (`ollama/qwen3:8b`) and cloud APIs (`gemini/gemini-2.5-flash`, `openai/gpt-4o-mini`, `anthropic/claude-sonnet-4-20250514`) solely via `.env` or per-tenant config, with unified token and cost telemetry.
- **TOON Context Compression:** System prompts and tabular tool outputs remain encoded in **TOON** (`python-toon`), cutting prompt token consumption by ~35–45% on multi-item product lists while keeping tool schemas in standard JSON Schema.

### 3.3 Pluggable Tenant Data Connectors

Different businesses store product catalogs at very different levels of technical maturity. **Agent-Widget** supports three connector tiers behind a common `Tool` registry:

1. **Tier A — Flat-File & Flyer Vector Store (`pgvector` + `VLMProvider`):**
   - Designed for PyMEs without an API or SQL replica.
   - Accepts CSV/Excel/JSON uploads (`upsert_productos`) or promotional flyer crops extracted via `VLMProvider` + Pydantic `ProductoFlyer` price sanity validation (`upsert_flyer_productos`).
   - Queries run hybrid semantic similarity (`pgvector` cosine distance) + trigram text fallback (`pg_trgm` ILIKE) with strict `tenant_id` filtering.
2. **Tier B — Read-Only Text-to-SQL Connector:**
   - Designed for supermarkets/ERPs with an existing PostgreSQL/MySQL/SQLite inventory replica.
   - Enforces **defense-in-depth**:
     1. Read-only database user credentials.
     2. SQL AST validation (`sqlglot`) permitting strictly single-statement `SELECT` queries against an allowlisted table/view set.
     3. Automatic `LIMIT` injection (max 50 rows) and hard `statement_timeout` (3,000 ms).
     4. Server-injected `tenant_id` parameter binding where applicable.
3. **Tier C — REST / E-Commerce API Connector:**
   - Declarative HTTP tool adapter mapping search/SKU/availability queries to external JSON endpoints (e.g., VTEX, Shopify Storefront, WooCommerce, custom ERP APIs) with response field projection to avoid flooding the LLM context window.

### 3.4 Multi-Tenancy, Security & Moderation Guardrails

- **Server-Bound Tenant Context:** `ContextoConsulta` (`tenant_id`, `tienda`, `sucursal`) is resolved on the server from `X-Widget-Key` + validated `Origin` header and closed over inside Python tool functions — the LLM cannot query or leak another tenant's data even under prompt injection.
- **3-Stage Moderation Pipeline (`src/agent_widget/moderacion/`):**
  1. **Active Ban Gate:** O(1) MongoDB lookup blocking suspended `user:` or `ip:` identities before invoking any model.
  2. **Deterministic Pre-Filter:** Regex catch for explicit abuse, threats, or illegal requests at zero inference cost.
  3. **Dedicated Small Classifier:** Fast `temperature=0`, `think=False`, JSON-Schema constrained classifier (`relevante` | `irrelevante` | `inapropiado`) with fail-open resilience and atomic `$inc` progressive ban escalation (warning -> 1m -> 3m -> 10m -> 1h -> 1d -> 7d, with 1-hour forgiveness on minor strikes).

---

## 4. Phased Execution Roadmap

Every phase is delivered via clean feature branches and Pull Requests against `main`.

### Phase 0 — Core Extraction & Decoupling (`transition-to-Sina`) ✅
- [x] Extract FastAPI SSE chat server, `agent/` state graph, `embedder/` (`pgvector`), `moderacion/`, and `vlm/` schemas from `sina/` into `src/agent_widget/`.
- [x] Strip all fuel/CRE, Gas LP/CNE, supermarket web spiders, and flyer annotator UI dependencies.
- [x] Refactor `vlm/extraccion.py` and `api/deps.py` to remove cross-module coupling.
- [x] Port and verify the 57-test `pytest` moderation suite (`tests/`).
- [x] Extract decoupled `ChatWidget` frontend scaffold into `./frontend/`, plus `compose.yaml`, `README.md`, and `SPEC.md`.

### Phase 1 — LiteLLM Router & LangGraph Engine (`feat/litellm-langgraph`)
- [ ] Add `litellm` and `langgraph` to `pyproject.toml`.
- [ ] Implement `LiteLLMProvider(LLMProvider)` supporting both `ollama/*` local models and cloud providers (`gemini/*`, `openai/*`, `anthropic/*`) with streaming tool calls and cached-token telemetry.
- [ ] Migrate `agent/agent.py` to a typed `langgraph.graph.StateGraph`, preserving the exact SSE event contract (`token`, `paso`, `done`, `error`) consumed by the frontend.
- [ ] Add unit and integration tests for multi-turn tool calling and streaming cancellation.

### Phase 2 — Preact Single-File Embeddable Widget (`feat/preact-embed-bundle`)
- [ ] Migrate `./frontend/` from React to **Preact** (`preact` + `@preact/preset-vite`).
- [ ] Configure Vite Library Mode (`build.lib`) to compile styles + code into a single self-contained `dist/agent-widget.js` bundle (**< 25 KB gzipped**).
- [ ] Wrap the widget in a `<sina-agent-widget>` Web Component with **Shadow DOM** style isolation, floating launcher button, unread indicator, and `data-*` / JS init white-label theming.
- [ ] Add `examples/storefront-demo.html` demonstrating a one-line `<script>` embed over a sample supermarket page.

### Phase 3 — Multi-Tenant Architecture & Data Connectors (`feat/data-connectors`)
- [ ] Introduce `tenants` configuration model (`tenant_id`, hashed `widget_key`, allowed `cors_origins`, branding config, active connector config).
- [ ] **Flat-File Connector:** Add `POST /api/v1/admin/catalog/import` (CSV / JSON / VLM flyer JSON) scoped by `tenant_id` with automatic `pgvector` embedding generation.
- [ ] **Text-to-SQL Connector:** Implement `sql_tools.py` with `sqlglot` AST validation (`SELECT`-only), schema summary caching, row caps, and read-only connection pooling.
- [ ] **REST API Connector:** Implement `api_tools.py` allowing declarative JSON endpoint binding per tenant with timeout and response trimming.

### Phase 4 — Containerization, CI/CD & Production Hardening (`ci/container-and-release`)
- [ ] Add multi-stage **Podman** `Containerfile` (non-root Python 3.12 slim image + compiled widget asset).
- [ ] Add GitHub Actions workflows:
  - `ci.yml`: `ruff` lint, `pytest`, TypeScript check, Vite library build, and gzipped bundle-size check.
  - `release.yml`: versioned GitHub Release publishing `agent-widget.js` + container image on semver tags.
- [ ] Add OpenAPI integration guide & PyME self-hosting quickstart (1-command `podman-compose up`).

---

## 5. Definition of Done (v1.0 Release)

**Agent-Widget v1.0** is ready for production adoption when:
1. Any third-party HTML page can embed the assistant via a single `<script src=".../agent-widget.js" data-widget-key="...">` tag with zero CSS collisions (Shadow DOM verified) and **< 25 KB gzipped** payload.
2. Operators can switch seamlessly between 100% local inference (**Ollama**) and cloud models (**LiteLLM**) via configuration alone.
3. All three connector types (**pgvector Flat-File/Flyer**, **Read-Only Text-to-SQL**, and **REST API**) are tested, tenant-isolated, and protected against prompt injection and SQL mutation.
4. Automated CI (`pytest` + bundle build + container build) passes on `main` with comprehensive documentation for PyMEs and developers.
