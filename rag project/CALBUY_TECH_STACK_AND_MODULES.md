# CALBUY Procurement AI — Detailed Tech Stack & Module Architecture

**Document Type:** Technical Architecture & Module Reference  
**Project:** CALBUY Procurement AI (`Calbuy_Procurement_Ai`)  
**Scope:** Full-Stack Web Platform, 12-Agent LangGraph AI Engine, CAD/BOM Extraction Subsystem, Real-Time WebSockets, & Production Deployment Infrastructure  

---

## 1. Executive Architectural Overview

**CALBUY Procurement AI** is an enterprise, multi-tenant **Source-to-Pay (S2P)** and engineering procurement intelligence platform built for manufacturing, structural steel fabrication, EPC, and industrial OEM teams.

The system connects engineering intake (Tekla Structures reports, CAD/PDF drawings, and spreadsheets) directly to parametric **7-Element Should-Cost Modeling**, live regional **Market Intelligence**, **Automated RFQ & Supplier Bidding**, **Multi-Criteria Comparison & AI Negotiation**, **Tiered Purchase Order Approvals**, and downstream **Fulfillment & 3-Way Matching**.

> **Deployment Scope Note:** The codebase contains the complete Source-to-Pay suite (`contracts`, `shipments`, `grn`, `invoices`, `inventory` are present in `backend/apps/`, `config/urls.py`, and `frontend/src/App.jsx`, with earlier snapshots also archived in `_removed_modules/`). Several analytics and AI agent modules (`analytics/reports.py`, `anomaly_agent.py`, `forecast_agent.py`, `supplier_agent.py`) explicitly note a **Source-to-PO** operational boundary where procurement ends at Purchase Order release when post-PO fulfillment is handled by an external ERP.

### High-Level System Topology

```text
+-------------------------------------------------------------------------+
|                           CLIENT LAYER (Browser)                        |
|  React 19 SPA (/CalBuyAI/) • Vite 8 • Tailwind CSS v4 • Recharts        |
|  TanStack Query v5 • Zustand • Axios (JWT Auto-Refresh) • WebSockets    |
+------------------------------------+------------------------------------+
                                     | HTTPS (443) / WSS
                                     v
+-------------------------------------------------------------------------+
|                        REVERSE PROXY (Nginx + TLS)                      |
|  /CalBuyAI/ -> frontend/dist/   |   /api/ & /ws/ -> 127.0.0.1:8000      |
+------------------------------------+------------------------------------+
                                     |
                                     v
+-------------------------------------------------------------------------+
|                    APPLICATION SERVER (Daphne ASGI)                     |
|  HTTP: Django 4.2 + DRF + SimpleJWT + drf-spectacular (OpenAPI)         |
|  WS:   Django Channels + JWTAuthMiddleware (?token=<jwt>)               |
+--------------+---------------------+---------------------+--------------+
               |                     |                     |
               v                     v                     v
+--------------------+  +------------------------+  +---------------------+
|   ASYNC WORKERS    |  |   AI & RAG PIPELINE    |  |   DATA & STORAGE    |
|  Celery 5.3 + Beat |  | LangGraph StateGraphs  |  | PostgreSQL (Prod)   |
|  Redis 5 Broker &  |  | OpenAI / Anthropic /   |  | SQLite (Local Dev)  |
|  Channel Layer &   |  | Groq / Gemini / Ollama |  | ChromaDB Vector DB  |
|  Idempotency Locks |  | MiniLM-L6-v2 Embeddings|  | AWS S3 / Local Media|
+--------------------+  +------------------------+  +---------------------+
```

---

## 2. Detailed Technology Stack

### 2.1 Frontend Stack (`frontend/`)

| Layer | Technology / Package | Version | Purpose in CALBUY |
| :--- | :--- | :--- | :--- |
| **UI Framework** | React & React DOM | `^19.2.6` | Component-driven SPA with lazy-loaded route code-splitting (`React.lazy` + `Suspense`) |
| **Build Tool** | Vite (`@vitejs/plugin-react`) | `^8.0.12` | Fast HMR dev server, proxy for `/api` & `/ws/`, manual Rollup vendor chunking (`vendor-react`, `vendor-charts`, `vendor-icons`) |
| **Styling** | Tailwind CSS + `@tailwindcss/vite` + PostCSS + Autoprefixer | `^4.3.0` | Utility-first design system with CSS custom property theming (Light/Dark modes) |
| **Routing** | React Router DOM | `^7.17.0` | Client-side routing mounted at `/CalBuyAI/` basename, public vendor portal & guarded routes |
| **Server State** | TanStack React Query | `^5.101.0` | API caching, background refetching, stale-time management, and mutation invalidation |
| **Client State** | Zustand (`persist` middleware) | `^5.0.14` | Persisted JWT tokens, authenticated user context, and Light/Dark theme state |
| **HTTP Client** | Axios | `^1.17.0` | Centralized `apiClient` (`/CalBuyAI/api/v1`) with Bearer token injection and 401 refresh-token retry interceptor |
| **Forms & Validation** | React Hook Form + Zod + `@hookform/resolvers` | `^7.78.0` / `^4.4.3` | Schema-validated procurement, RFQ, BOM, and master-data forms |
| **Data Visualization** | Recharts | `^3.8.1` | Spend trends, savings cards, market price charts, and executive analytics |
| **UI Primitives & Icons** | Lucide React + Radix UI Slot | `^1.17.0` / `^1.3.3` | Consistent iconography and composable UI primitives |
| **Date Utilities** | Day.js | `^1.11.21` | Lightweight date formatting, SLA countdowns, and period filtering |
| **E2E Testing** | Cypress | `^15.18.1` | End-to-end browser workflow verification |

### 2.2 Backend & Real-Time API Stack (`backend/`)

| Layer | Technology / Package | Version / Spec | Purpose in CALBUY |
| :--- | :--- | :--- | :--- |
| **Language** | Python | `3.11+` / `3.14` | Core backend runtime |
| **Web Framework** | Django | `>=4.2.11,<5.0` | ORM, migrations, admin, multi-tenant middleware, signals |
| **REST API** | Django REST Framework (DRF) | `>=3.15.1` | Versioned REST endpoints (`/api/v1/...` and `/api/...`), pagination, throttling (`30/min` anon, `300/min` user) |
| **Authentication** | `djangorestframework-simplejwt` | `>=5.3.1` | Stateless JWT access (1 day) & refresh (7 days) tokens with rotation blacklist (`token_blacklist`) |
| **API Docs** | `drf-spectacular` | `>=0.27.2` | Auto-generated OpenAPI 3 schema (`/api/schema/`), Swagger UI (`/api/docs/`), and ReDoc (`/api/redoc/`) |
| **ASGI & WebSockets** | Daphne + Django Channels + `channels-redis` | `>=4.2.2` / `>=4.3.2` | Serves HTTP and WebSockets (`/ws/agent-jobs/...`, `/ws/notifications/...`) with JWT query-param auth |
| **Filtering & CORS** | `django-filter` + `django-cors-headers` | `>=23.5` / `>=4.3.1` | Dynamic queryset filtering and strict origin control in production |
| **Static Assets** | WhiteNoise | `>=6.6.0` | Static file serving support alongside Nginx |

### 2.3 Asynchronous Workers, Messaging & Caching

| Component | Technology | Version / Spec | Purpose in CALBUY |
| :--- | :--- | :--- | :--- |
| **Task Queue** | Celery | `>=5.3.6` | Background execution of AI agents, email dispatches, market refreshes, and contract/RFQ tasks (`acks_late=True`, `reject_on_worker_lost=True`) |
| **Scheduler** | `django-celery-beat` | `>=2.9.0` | Database-backed periodic tasks (escalation SLA advancement, scheduled market price refreshes) |
| **Broker / Cache / PubSub** | Redis | `>=5.0.3` | Triple duty: Celery broker/result backend (`redis://.../0`), Channels WebSocket layer, and atomic `cache.add` idempotency locks |

### 2.4 Database, Vector Store & File Storage

| Component | Technology | Version / Spec | Purpose in CALBUY |
| :--- | :--- | :--- | :--- |
| **Primary RDBMS** | PostgreSQL (`psycopg2-binary`, `dj-database-url`) | `>=2.9.12` | Production multi-tenant relational database configured via `DATABASE_URL` |
| **Dev Database** | SQLite (`db.sqlite3`) | Built-in | Zero-setup local development database (`config/settings/development.py`) |
| **Vector Database (RAG)** | ChromaDB | `>=1.5.9` | Embedded `PersistentClient` (`backend/chroma_db`) or standalone `HttpClient`; stores `procurement_docs` scoped by `org_id` |
| **Embeddings Model** | `sentence-transformers` (`all-MiniLM-L6-v2`) | `>=5.5.1` | Local semantic vector encoding for contracts, quotations, and historical procurement documents |
| **Cloud Media Storage** | AWS S3 (`boto3`, `django-storages`) | `>=1.34.0` | Production storage for uploaded CAD/PDF drawings, vendor compliance docs, quotations, and PO/report PDFs |

### 2.5 AI Orchestration, LLMs & Document Intelligence

| Component | Technology | Version / Spec | Purpose in CALBUY |
| :--- | :--- | :--- | :--- |
| **Agent Framework** | LangGraph + `langchain-core` | `>=0.1.0` | Stateful `StateGraph` workflows for all procurement AI agents with step-by-step `AgentJob` logging |
| **LLM Providers** | `langchain-anthropic`, `langchain-openai`, `openai` | `>=1.4.6` / `>=1.3.2` | Multi-provider routing: Anthropic (`claude-sonnet-4-6`, `claude-haiku-4-5-20251001`, `claude-3-5-sonnet-20241022`), OpenAI (`gpt-4o`, `gpt-4o-mini`), and Groq (`openai/gpt-oss-120b`, `openai/gpt-oss-20b`, `qwen/qwen3.6-27b`) |
| **Local / Alt Extraction** | Google Gemini (`gemini-2.5-flash`) & Ollama (`llama3.2:3b`, `gemma3:4b`) | Standalone subsystem | Used in `Extraction_Agent` for text-first and vision-based engineering drawing BOM extraction |
| **PDF & OCR Engine** | `pdfplumber`, `pypdfium2`, `PyMuPDF` (`fitz`), `pytesseract`, `Pillow` | `>=0.10.11` | Native PDF text/table parsing, page-to-image rendering, and Tesseract OCR fallback for scanned drawings/quotes |
| **Tabular & Report Gen** | `pandas`, `openpyxl`, `reportlab` | `>=2.1.4` / `>=4.5.1` | Excel/CSV BOM & quote ingestion, numerical normalization, and automated PDF generation (POs & Executive Reports) |
| **Live Web Search** | Brave Search API, Tavily API, Serper API, `duckduckgo-search` | REST + `>=6.0.0` | Multi-provider search cascade for live regional commodity pricing and supplier price verification |

### 2.6 Infrastructure, Deployment & Security

| Component | Technology | Purpose in CALBUY |
| :--- | :--- | :--- |
| **Reverse Proxy** | Nginx (HTTP/2 + Let's Encrypt TLS 1.2/1.3) | Serves built React SPA at `/CalBuyAI/`, proxies `/api/` and `/ws/` (24h WebSocket timeout) to Daphne, serves `/static/` & `/media/` |
| **Process Manager** | `systemd` (`calbuy_daphne.service`) | Runs Daphne ASGI (`127.0.0.1:8000`, `--proxy-headers`) under `www-data` with automatic restart |
| **Deployment Script** | `deploy.sh` | Pulls `main`, builds React bundle, installs pip deps, runs production migrations & `collectstatic`, restarts Daphne & Nginx |
| **Config & Secrets** | `python-decouple` | Strict `.env` management (`SECRET_KEY` required at startup; no production fallback) |
| **Security Auditing** | `pip-audit` | Dependency vulnerability scanning against `requirements.txt` |

---

## 3. Important Modules & Detailed Explanations

### 3.1 AI Engine, Governance & Real-Time Execution

#### 1. `apps.ai_engine` — Multi-Agent LangGraph Engine & Enterprise Governance
The intelligence core of CALBUY. Rather than unguarded LLM calls, every AI action runs through a governed runtime layer (`runtime.py`, `base.py`, `policy.py`, `guardrails.py`, `escalation.py`):
- **Multi-Provider LLM Registry (`base.py`, `providers/`):** Dynamically resolves tenant-configured models (`AITuningConfig`) across Anthropic Claude, OpenAI GPT, and Groq-hosted models, with thread-safe, tenant-keyed caching.
- **Runtime Circuit Breakers (`runtime.py`):** Tracks every `AgentRun` in the database (tokens, USD cost, latency, schema repair flag) and enforces per-tenant `daily_call_cap` and `monthly_usd_cap` limits so one tenant cannot exhaust another's quota.
- **Enterprise Guardrails (`guardrails.py`):** Regex-based PII redaction (emails, Indian/US phone numbers, PAN, Aadhaar, SSN, Credit Cards, GSTIN) before messages leave the boundary, plus prompt-injection detection (`defend_injection`) and Pydantic schema validation/repair.
- **SLA-Backed Escalation Engine (`escalation.py`, `escalation_models.py`, `escalation_tasks.py`):** When an agent hits low confidence, a cost threshold breach, BOM ambiguity, or rank tie, `raise_escalation()` routes an escalation token with a 24-hour SLA clock to the appropriate role (`finance_reviewer`, `procurement_manager`, `executive`, or `org_admin`) via dashboard notification and email portal link.

**The 12 Specialized LangGraph Agents (`apps/ai_engine/agents/`):**

| Agent File | StateGraph Responsibility |
| :--- | :--- |
| `bom_agent.py` | Classifies BOM line items using the **Kraljic Matrix** (strategic, leverage, bottleneck, non-critical) to guide sourcing strategy. |
| `rfq_agent.py` | Maps BOM material categories to qualified suppliers via `apps.vendors.matching` and auto-generates RFQ drafts and vendor invitations. |
| `should_cost_agent.py` | Computes parametric manufacturing & raw-material should-cost breakdowns using live regional commodity feeds and `MaterialCostMaster`, outputting target prices and negotiation floors. |
| `document_agent.py` | Extracts structured line items, taxes, freight, and payment terms from uploaded PDF/image quotations via `pdfplumber` + Tesseract OCR fallback, then audits anomalies against Knowledge RAG. |
| `negotiation_agent.py` | Drafts multi-round counter-offer communications anchored in should-cost targets, live commodity benchmarks, and organization discount guardrails (`AgentPolicy`). |
| `award_agent.py` | Evaluates finalized `ComparisonMatrix` scores and generates optimal single-source or split-sourcing award recommendations. |
| `contract_agent.py` | Parses supplier contract PDFs, identifies legal/commercial risk clauses (`ContractRisk`), and computes an overall compliance score. |
| `supplier_agent.py` | Computes sourcing-behavior vendor scorecards (`VendorPerformance`) mirrored directly from `ProcurementAnalytics.get_vendor_performance` so agent scores and UI metrics always match. |
| `anomaly_agent.py` | Scans committed Purchase Orders (`PurchaseOrder` / `POItem`) for unit-price deviations against `CommodityPrice` benchmarks and logs `SpendAnomaly` alerts. |
| `forecast_agent.py` | Projects future material demand (`MaterialForecast`) from historical PO volumes and active BOM requirements. |
| `executive_agent.py` | Aggregates organization-wide KPIs from `ProcurementAnalytics`, synthesizes executive commentary via LLM, and compiles downloadable PDF briefings (`ExecutiveReport`) using ReportLab. |
| `discovery_agent.py` | *Deprecated* — retained as a stub and removed from active workflows. |

#### 2. `apps.agent_jobs` — Asynchronous Job Tracking & WebSocket Streaming
Manages the `AgentJob` lifecycle (`pending` -> `running` -> `completed` / `failed`). As LangGraph nodes call `job.log_step(...)`, updates are persisted and broadcast over Redis Channels to `AgentJobConsumer` (`consumers.py`). On WebSocket connect, the consumer validates tenant ownership (`job.organization_id == user.organization_id`) and replays historical progress logs before streaming live steps.

#### 3. `apps.knowledge` — Tenant-Isolated RAG Vector Store
Implements `KnowledgeService` backed by **ChromaDB** and **`all-MiniLM-L6-v2`** sentence embeddings. Contracts, historical quotations, and BOM specs are embedded into the `procurement_docs` collection with mandatory `org_id` metadata, enforcing strict `where={"org_id": str(org_id)}` filtering on every semantic search to prevent cross-tenant data leakage.

---

### 3.2 Engineering Intake, BOM & Parametric Costing

#### 4. `apps.bom` — Engineering BOM Ingestion, Tekla Parser & 7-Element Cost Sheet
Handles engineering-to-procurement translation:
- **Deterministic Tekla Structures Parser (`tekla_parser.py`):** Zero-LLM, regex-driven parser supporting multi-page Tekla *Material List* reports (Profile, Grade, Qty, Length, Area, Weight across structural sections like `W`, `WT`, `HSS`, `L`, `C`, plates `PL`/`BPL`, grating `GRTG`, `PIPE`, `ROD`) and 3-section *Bolt Lists* (Shop, Field, Total bolts).
- **Hybrid Drawing & File Extractor (`extractor_service.py`):** Combines `pdfplumber` text/table extraction, `pypdfium2` + `pytesseract` OCR for scanned blueprints, and LLM structured extraction with configurable confidence thresholds (`bom.min_row_confidence`).
- **Shape Taxonomy & Normalization (`shape_taxonomy.py`, `normalization.py`):** Classifies parts by procurement basis (`LENGTH`, `AREA`, `WEIGHT`, `COUNT`), converts fractional imperial/metric dimensions, and resolves canonical Units of Measure.
- **7-Element Part Cost Sheet Builder (`cost_sheet_builder.py`):** Builds transparent `CostSheet` models using the canonical formula:  
  `Total Part Cost = Material + Processing + Tooling (amortized) + Surface Treatment + Packing + Transportation + Supplier Margin`  
  Every `CostSheetElement` records its `calc_basis` and `inputs` so buyers can audit and negotiate specific cost drivers instead of lump-sum quotes.
- **MRP & Revisions (`services.py`, `revisions.py`):** Generates Material Requirements Planning explosions, BOM approval workflows, and revision diffs.

#### 5. `Extraction_Agent` — Standalone CAD / Drawing Extraction Pipeline
A dedicated Django + React subsystem (`Extraction_Agent/`) designed for specialized engineering drawing extraction. Uses a two-tier pipeline: PyMuPDF text-first extraction (`MIN_TEXT_LENGTH = 100`) followed by rendered-page vision extraction, configurable to run either against **Google Gemini (`gemini-2.5-flash`)** or fully local **Ollama (`llama3.2:3b` text / `gemma3:4b` vision)** for air-gapped or zero-API-cost deployments.

#### 6. `apps.materials` — Material Master, Category Tree & UOM Registry
Maintains the organization's standardized `Material` catalog, hierarchical `MaterialCategory` taxonomy, `UnitOfMeasure` conversion definitions, and steel/alloy grade mappings (`grade_mapping.py` in `ai_engine`).

#### 7. `apps.market_intelligence` — Live Regional Commodity & Price Discovery
Replaces static/simulated pricing with live, provenance-tracked market intelligence (`price_provider.py`, `benchmark_provider.py`, `site_fetcher.py`, `reconciliation.py`):
- **Region-Aware Queries:** Reads `RegionProfile` so Indian organizations query INR/MT mill benchmarks while US/EU tenants query their local indices and currencies.
- **Multi-Provider Search Cascade:** Queries Brave Search -> Tavily -> Serper -> DuckDuckGo fallback (plus direct index site fetching configured in settings) with automatic circuit breakers on rate limits.
- **Provenance & Caching:** Caches observed prices for a 12-hour TTL (`PRICE_TTL`) and tags every price explicitly as `OBSERVED` (with source URL), `ESTIMATED`, or `FALLBACK` so unverified numbers never masquerade as live market rates.

---

### 3.3 Sourcing, Bidding, Comparison & Purchase Order Execution

#### 8. `apps.vendors` — Supplier Directory, Capability Matching & Scorecards
Manages vendor profiles, plant locations (lat/lon for freight distance), compliance documents, and `VendorPerformance` ratings. Its `matching.py` module resolves approved suppliers for a given BOM's material categories and is shared identically by both the UI and `rfq_agent`.

#### 9. `apps.rfq` — RFQ Packaging, Vendor Discovery & Tokenized Portal Dispatch
Turns approved BOM/MRP lines into structured Requests for Quotation (`RFQ`, `RFQItem`, `RFQVendorInvitation`). Supports multi-step RFQ approval, automated email invitations with tokenized URLs (`/portal/rfq/:token`) so external vendors can submit bids without full internal accounts, and idempotent Celery email dispatch.

#### 10. `apps.quotations` — Quote Ingestion, AI Extraction & Normalization
Handles supplier bids submitted via the Vendor Portal, buyer PDF/Excel upload, or inbound email webhook. Stores `Quotation`, `QuotationItem`, and `AIExtractionLog` audit records capturing raw text, extracted JSON, and confidence scores.

#### 11. `apps.comparison` — Commercial Comparison Matrix & Multi-Round Negotiation
Builds side-by-side vendor evaluations (`CommercialComparison`, `ComparisonMatrix`) via `regenerate_for_rfq()`:
- Computes Haversine geographic distance between vendor and delivery plant to factor logistics/freight into Total Landed Cost.
- Applies normalized, organization-configured scoring weights (`scoring_weights_used`) across price, delivery, quality, and payment terms.
- Detects close ties (`rank_ambiguities`) so near-equal Rank 1 bids are escalated rather than auto-awarded.
- Tracks multi-round `NegotiationRecord` history, target discounts, and AI-drafted counter-offers.

#### 12. `apps.purchase_orders` — Tiered PO Approval Matrix, Generation & Dispatch
Converts awarded comparisons into formal `PurchaseOrder` and `POItem` records:
- **Deterministic 4-Tier Approval Matrix (`approval.py`):** Evaluates PO total value against `AgentPolicy` thresholds (`auto_approve_limit`, `manager_approval_limit`, `finance_approval_limit`, `director_approval_limit`) and enforces role authorization (`buyer` -> `procurement_manager` -> `finance_reviewer` -> `executive` / `org_admin`).
- **PDF & Dispatch:** Renders printable PO PDFs and enforces idempotent `send-to-vendor` email delivery.

---

### 3.4 Fulfillment & Post-PO Modules

*(Retained in `backend/apps/` and `frontend/src/App.jsx`; excluded in Source-to-PO-only deployments.)*

| Module | Core Responsibility |
| :--- | :--- |
| **`apps.contracts`** | Manages master supplier contracts, validity windows, renewal alerts (`tasks.py`), and AI-extracted `ContractRisk` clauses. |
| **`apps.shipments`** | Tracks inbound supplier dispatches, carrier milestones, and freight cost allocation (`logistics_costing.py`). |
| **`apps.grn`** | Records Goods Receipt Notes (`GRN`), received vs. accepted vs. rejected quantities, and quality inspection results (`signals.py`). |
| **`apps.invoices`** | Houses `ThreeWayMatchEngine` (`services.py`), automatically reconciling **PO ↔ GRN ↔ Supplier Invoice** at both header and line-item levels within configurable organization tolerance (`three_way_tolerance_pct`, default 1%). |
| **`apps.inventory`** | Tracks real-time warehouse stock balances, stock issue/receipt transactions, reservations, and low-stock reorder alerts. |

---

### 3.5 Platform Core, Security, Notifications & Analytics

| Module | Core Responsibility |
| :--- | :--- |
| **`apps.authentication`** | Custom email-based `User` model supporting **10 RBAC roles** (`super_admin`, `org_admin`, `procurement_manager`, `buyer`, `inventory_manager`, `technical_reviewer`, `finance_reviewer`, `quality_inspector`, `executive`, `vendor`), JWT login/refresh/blacklist logout, and `OrganizationMiddleware` which binds `request.organization_id` on every authenticated request. |
| **`apps.organizations`** | Multi-tenant root (`Organization`, `Plant`, `Warehouse`), `ProcurementPolicy` thresholds, and `RegionProfile` (`region.py`) governing currency, unit systems, and regional market sources. |
| **`apps.core`** | Cross-cutting reliability & security primitives: `idempotency.py` (`claim_send` / `send_once` backed by Redis `cache.add` with 300s lock TTL to prevent duplicate RFQ/PO/Negotiation emails), shared `logistics_costing.py`, and `JWTAuthMiddleware` (`ws_middleware.py`) authenticating WebSockets via `?token=<jwt>`. |
| **`apps.notifications`** | Real-time WebSocket alerts (`NotificationConsumer`), `AntiSpamEmailBackend`, and `email_intake.py` providing HMAC-SHA256 verified **SendGrid & Mailgun inbound email webhooks** that automatically ingest emailed supplier quotation attachments. |
| **`apps.audit`** | Immutable `AuditEvent` ledger (`AuditService.record`) capturing organization, actor, entity type/ID, action, `from_state -> to_state`, reason, and JSON metadata for compliance audits. |
| **`apps.analytics`** | `ProcurementAnalytics` engine (`reports.py`) ensuring consistent `MTD` / `QTD` / `YTD` / `All` period cuts across committed vs. released PO spend, negotiated savings, vendor performance scorecards, and AI decision audit logs. |

---

### 3.6 Frontend Application Architecture (`frontend/src/`)

- **`api/` (18 domain API modules + `client.js`):** Clean separation of REST calls (`bom.js`, `costSheets.js`, `rfq.js`, `quotations.js`, `comparison.js`, `purchaseOrders.js`, `market.js`, `ai.js`, etc.) sharing a single Axios instance with automatic JWT refresh and logout on token expiry.
- **`store/` (`authStore.js`, `uiStore.js`):** Persisted authentication credentials, user role/organization metadata, and Light/Dark theme switcher.
- **`context/` (`WebSocketContext.jsx`, `ConfirmContext.jsx`):** Global WebSocket lifecycle management for live notifications and AI agent job progress streaming, plus standardized confirmation modals for irreversible actions (`ConfirmIrreversible.jsx`).
- **`components/`:**
  - *AI & Decision Support:* `AICommandCenter.jsx`, `CopilotSidepanel.jsx`, `AIAgentFlowchart.jsx`, `AISuggestionsPanel.jsx`, `AIProcurementReport.jsx`.
  - *Sourcing & Comparison:* `ComparisonMatrix.jsx`, `NegotiationPanel.jsx`, `NegotiationDrafts.jsx`, `RankExplanation.jsx`, `AwardDialog.jsx`, `ScoreBar.jsx`.
  - *Executive Dashboard:* `KpiStatCard.jsx`, `SpendTrendChart.jsx`, `ProcurementPipeline.jsx`, `LiveRfqList.jsx`, and tabbed views (`MarketTab`, `SavingsTab`, `SpendTab`, `VendorsTab`).
  - *Security & Navigation:* `ProtectedRoute.jsx`, `RoleGuard.jsx`, `PlantSwitcher.jsx`, `CommandPalette.jsx`, `GoogleMapPicker.jsx`.
- **`pages/`:** Feature-organized lazy-loaded pages spanning Login, Executive Dashboard, AI Decision Audit Log, Organization/Plant/Warehouse Setup, Material Catalog, Vendor Management & External Vendor Portal (`/portal/rfq/:token`), Drawing Sourcing Wizard & 7-Element Cost Sheets, RFQs, Quotations, Comparison & Escalation Portal, Contracts, Purchase Orders + Printable Preview, Shipments, GRN, Invoices, Inventory, and AI Behaviour Settings.
