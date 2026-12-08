# CAL SmartAssist (CALDIM IntelliSolve AI)
## Detailed Tech Stack, Core Modules & Project Credentials

**Organization:** CALDIM Engineering  
**Primary Milestone:** PSG Alumni Expo 2026 (Coimbatore)  
**Document Date:** December 7, 2026  

---

## 1. Executive Overview

**CAL SmartAssist** is an enterprise AI business consulting and exhibition engagement platform built for CALDIM Engineering. It operates in two synchronized modes:

1. **Mode A — Automatic Product Showcase (Idle / Kiosk):** Full-screen unattended showcase of CALDIM industrial products (`CAL Logistics` 3D Warehouse Twin, `CALems` Enterprise Suite, `CALTIMS`, `CALBUY`, `Cal Cart`, `CALRIMS`), verified capabilities, and interactive facility diagrams.
2. **Mode B — Active AI Consultation:** Multi-turn diagnostic advisor powered by Google Gemini (`google-genai`), grounded in verified CALDIM product blueprints and RAG knowledge chunks, featuring Mermaid workflow diagrams, Recharts cost/ROI comparisons, ReportLab executive proposals, voice dictation/TTS, and Zoho SMTP dispatch.

---

## 2. Detailed Tech Stack

### 2.1 Frontend Stack
| Category | Technology & Version (from `frontend/package.json`) | Purpose |
|---|---|---|
| **UI Framework** | React `^19.3.1`, React DOM `^19.3.1` | Component-based SPA for Kiosk, Consultation Chat, Mobile QR/Upload, and Staff Command Center |
| **Language** | TypeScript `~7.0.2` | End-to-end static typing across API clients, domain models, and UI components |
| **Build Tool** | Vite `^8.3.5`, `@vitejs/plugin-react` `^6.1.2` | Fast HMR dev server and optimized production asset bundling |
| **Styling** | Tailwind CSS `^4.3.4`, `@tailwindcss/postcss` `^4.3.4`, `autoprefixer` `^10.6.2`, `clsx` `^2.1.1`, `tailwind-merge` `^3.7.0` | Utility-first responsive styling and brand design tokens (`brandTokens.ts`) |
| **Animations & Icons** | Framer Motion `^14.9.0`, Lucide React `^1.68.0` | Smooth modal transitions, kiosk showcase animations, and industrial iconography |
| **Data Visualization** | Recharts `^3.10.1`, Mermaid `^12.3.0` | Interactive financial/ROI charts and live architecture/workflow SVG diagrams |
| **Document & QR Rendering** | `pdfjs-dist` `^6.5.438`, `react-markdown` `^10.1.0`, `remark-gfm` `^4.0.1`, `qrcode.react` `^4.2.0` | Client-side PDF previewing (`.mjs` worker), sanitized GFM markdown rendering, and QR code generation |
| **Testing & Linting** | Vitest `^5.1.2`, `@testing-library/react` `^16.3.3`, `jsdom` `^31.0.1`, Playwright `^1.65.2`, `oxlint` `^1.89.0` | Unit/component tests, cross-browser E2E & CSP/voice tests, and fast linting |

### 2.2 Backend Stack
| Category | Technology & Version (from `backend/requirements.txt`) | Purpose |
|---|---|---|
| **Language & Runtime** | Python 3.12 (`python:3.12-slim` in Docker) | Core backend runtime |
| **Web Framework** | Django `>=5.0.0,<6.0.0`, Django REST Framework `>=3.15.0` | Modular domain apps, ORM, migrations, and REST API (`/api/v1/`) |
| **CORS & Static Files** | `django-cors-headers` `>=4.3.0`, `whitenoise` `>=6.6.0` | Cross-origin policy enforcement and static asset serving |
| **WSGI / ASGI Servers** | `gunicorn` `>=22.0.0` (3 workers in Docker), `uvicorn` `>=0.30.0` | Production HTTP serving and async-compatible server runtime |
| **Database & Cache** | PostgreSQL 16 (`postgres:16-alpine`), `psycopg2-binary` `>=2.9.9`, `dj-database-url` `>=2.1.0`, SQLite (local dev), Redis 7 (`redis:7-alpine`, `redis>=5.0.0`) | Transactional persistence, leased queue locking, Django cache, and atomic Lua-based distributed rate limiting |
| **AI & Cloud SDKs** | `google-genai` `>=2.30.0`, `google-auth` `>=2.0.0,<3.0.0`, `requests` `>=2.31.0` | Google Gemini multi-turn consultation, staged generation, and Groq Whisper STT integration |
| **Document Generation & Parsing** | `reportlab` `>=4.1.0`, `openpyxl` `>=3.1.0`, `pypdf` `>=4.0.0`, `python-docx` `>=1.1.0`, `python-pptx` `>=0.6.23`, `qrcode` `>=8.0.0` | Proposal & transcript PDF generation, Excel exports, and visitor/knowledge document text extraction |
| **Audio Processing** | `ffmpeg` (system package in `Dockerfile.backend`) | Server-side voice audio decoding and validation |
| **Configuration & Testing** | `python-dotenv` `>=1.0.0`, `pytest` `>=8.0.0`, `pytest-django` `>=4.8.0` | Environment loading and automated backend test suites |

### 2.3 Infrastructure & Deployment Stack
| Component | Technology | Purpose |
|---|---|---|
| **Containerization** | Docker & Docker Compose (`docker-compose.yml`) | Multi-container orchestration: `db`, `redis`, `migrate` (one-shot), `backend`, `worker`, `frontend` |
| **Reverse Proxy & Security** | Nginx (`nginx:alpine`, `docker/nginx/nginx.conf`) | Serves built SPA, proxies `/api/` and `/media/`, enforces strict Content-Security-Policy (CSP), `.mjs` MIME type, and `X-Forwarded-For` handling |
| **Background Processing** | Dedicated `worker` container (`python manage.py run_background_worker`) | Executes leased AI turn queue jobs, email retries, transcript reports, and 5-day upload retention cleanup |
| **Backup & Recovery** | `scripts/backup_db.py`, `scripts/restore_db.py`, `scripts/verify_backup.py` | Database backup, integrity verification, and restore automation |

---

## 3. Important Modules & Detailed Explanations

### 3.1 Backend Domain Modules (`backend/apps/`)

#### 1. `apps.core` — Security, Rate Limiting, Middleware & Seeding
- **`permissions.py`**: Implements visitor session authentication (`X-Session-Token` UUID lookup) and multi-tier staff authentication (`StaffSession` SHA-256 hashed tokens via `X-Staff-Token` / `Authorization: Bearer`, Django session auth, and optional `STAFF_API_KEY`). Enforces role-based access (`admin`, `manager`, `sales`).
- **`rate_limit.py`**: Atomic Redis Lua check-and-increment rate limiter that fails closed (`503 rate_limit_unavailable`) in production if Redis is unreachable. Protects staff login, OTP requests, and anonymous session creation.
- **`client_ip.py` & `middleware.py`**: Resolves real client IP respecting `TRUSTED_PROXY_COUNT` (preventing `X-Forwarded-For` spoofing), enforces JSON error responses (`JsonExceptionMiddleware`), and attaches request `CorrelationIdMiddleware` IDs.
- **Management Commands**: `seed_caldim_data.py` (seeds CALDIM product blueprints, demo config, and event defaults) and `ingest_project_knowledge.py` (ingests `PROJECT/` docs into knowledge chunks).

#### 2. `apps.ai` — Staged AI Engine, Grounding & Quota Governance
- **`service.py` & `staged_generation.py`**: Orchestrates multi-turn Gemini consultation using a staged pipeline (intent classification -> discovery/planning -> capability validation -> narrative grounding -> visual/financial enrichment).
- **`intent_service.py`, `intent_planning.py` & `visitor_intent_service.py`**: Classifies visitor business intent, industry domain, and urgency without hallucinating capabilities.
- **`consultation_planning.py` & `recommendation_planning.py`**: Evaluates product fit (*Direct Fit*, *Fit with Customization*, *Partial Fit*, *Planned Capability*, *No Appropriate Fit*) and structures solution roadmaps.
- **`capability_validation.py` & `narrative_grounding.py`**: Ensures every AI claim is strictly grounded in verified product blueprints and published knowledge chunks.
- **`provider_quota.py`**: Manages `AiQuotaReservation` records, token/request admission control, and usage accounting for Gemini API calls.
- **`visualization_orchestrator.py`, `visual_comparison_planning.py` & `financial_adapters.py`**: Generates structured Mermaid workflow/architecture diagrams and Recharts cost/ROI comparison datasets.
- **`turn_contracts.py`, `attachment_selection.py`, `solution_presentation.py`, `queue_metadata_planning.py`, `snapshot_inputs.py`**: Enforces typed turn contracts, selects relevant uploaded attachments for context, and formats presentation payloads.

#### 3. `apps.conversations` — Leased Queue Execution & Turn History
- **`queue_service.py`**: Implements durable, leased background job execution (`QUEUE_EXECUTION_MODE='leased'`) with renewable database-time leases (`QUEUE_LEASE_SECONDS=120`), heartbeats, and fenced commits so provider calls run outside long-held DB transactions and never duplicate responses.
- **`models.py`, `turn_history.py`, `views.py`**: Manages `Conversation`, `Message`, queued turn status polling, message regeneration, retry, follow-up decisions, and conversation completion.

#### 4. `apps.consultations` — Diagnostic Consultation State
- **`discovery_planning.py`, `services.py`, `models.py`, `views.py`**: Tracks structured consultation discovery state (problem statement, industry, scale, constraints, selected products) across turns and sessions.

#### 5. `apps.visitors` — Visitor Identity, OTP Continuity & Privacy
- **`models.py` & `views.py`**: Manages `Visitor` profiles across multi-day expo visits (tracking 1 unique visitor across multiple visits/days) and contact upgrades.
- **`otp_views.py`**: Handles 5-day Expo continuity via email OTP (`OTP_EXPIRY_SECONDS=300`, `OTP_RESEND_COOLDOWN_SECONDS=60`, `OTP_MAX_ATTEMPTS=5` in `.env.example` / `3` in local `.env`) with atomic DB attempt claiming and redacted audit logging.
- **`privacy.py` & `privacy_views.py`**: Implements consent capture (`VisitorPrivacyConsentsView`) and GDPR-style erasure/anonymization workflows (`VisitorErasureRequestView`, `DashboardPrivacyRequestsView`).
- **`coordination.py`**: Coordinates visitor state across kiosk and mobile QR handoffs.

#### 6. `apps.sessions_app` — Kiosk & Anonymous Session Lifecycle
- **`models.py` & `views.py`**: Issues and validates `VisitorSession` tokens, supports anonymous browsing (`AnonymousSessionView`), OTP-verified session restoration (`RestoreSessionView`), and clean session termination (`EndSessionView`) for kiosk auto-reset.

#### 7. `apps.expo` — Event Days, Registrations & QR Walk-In Flow
- **`models.py`, `services.py`, `views.py`**: Manages `ExpoEvent`, event days (`AdminEventDayListCreateView`), dynamic registration fields, pre-registration (`VisitorRegistrationListCreateView`), and QR code walk-in handoff (`QrEntryCreateView`, `QrEntryConnectView`, `QrEntryCompleteWalkInView`).

#### 8. `apps.products`, `apps.recommendations` & `apps.diagrams` — Catalog & Visual Artifacts
- **`apps.products`**: Stores and serves verified CALDIM product definitions, modules, and capabilities (`ProductListView`, `ProductDetailView`).
- **`apps.recommendations`**: Persists AI-generated product fit classifications and recommendation rationales linked to consultations.
- **`apps.diagrams`**: Stores generated Mermaid architecture/process diagrams associated with consultation turns.

#### 9. `apps.proposals` — Executive PDF Proposal Generator
- **`models.py` & `views.py`**: Generates branded executive solution roadmap PDFs via ReportLab (`GenerateProposalView`) and serves authenticated downloads (`DownloadProposalPdfView`).

#### 10. `apps.notifications` — Transcript Reports, AI Summaries & Zoho SMTP Dispatch
- **`transcript_service.py`, `report_ai_service.py`, `report_pdf_service.py`**: Compiles post-consultation AI summaries, generates transcript report PDFs, and dispatches consented emails via Zoho SMTP (`smtp.zoho.com:587`) with idempotency keys and retry tracking (`DashboardTranscriptJobsView`, `ResendTranscriptJobView`).

#### 11. `apps.knowledge` — RAG Knowledge Base & Governance
- **`models.py` & `views.py`**: Manages uploaded knowledge documents, chunking, publication status, and retrieval endpoints (`KnowledgeDocumentListView`, `KnowledgeUploadView`, `KnowledgeDocumentDetailView`).

#### 12. `apps.uploads` — Visitor Document Extraction & 5-Day Retention
- **`extractor.py`**: Extracts text and metadata from visitor-uploaded PDFs (`pypdf`), Word docs (`python-docx`), PowerPoint (`python-pptx`), spreadsheets (`openpyxl`), and images.
- **`lifecycle.py` & `views.py`**: Enforces configurable retention (`UPLOAD_DEFAULT_RETENTION_HOURS=120`, i.e., 5 days) with automated worker cleanup and admin retention controls.

#### 13. `apps.voice` — Opt-In Voice Dictation & TTS
- **`providers.py`, `quota.py`, `views.py`**: Opt-in (`VOICE_ENABLED=false` by default) server-side speech-to-text via Groq (`whisper-large-v3-turbo`) with `ffmpeg` decoding, server-side RMS silence gating (`VOICE_SERVER_SPEECH_RMS=300`), and per-session/daily/monthly STT & TTS quota enforcement.

#### 14. `apps.staff` — Staff Auth, Command Center Analytics & Background Worker
- **`auth_views.py`**: Individual staff login, logout, profile (`StaffMeView`), account management (`StaffAccountListCreateView`), and session revocation (`StaffSessionRevokeView`).
- **`analytics_service.py` & `views.py`**: Powers Command Center KPIs, visitor/lead/conversation drilldowns, API usage & quota limits, email/transcript logs, system diagnostics (`/health/ready/`), and CSV/Excel report exports.
- **`management/commands/run_background_worker.py` & `seed_staff_user.py`**: Standalone worker loop and CLI staff provisioning tool.

#### 15. `apps.demos` — Demo Request Capture
- **`models.py` & `views.py`**: Captures and persists scheduled product demonstration requests from visitors (`DemoRequestView`).

---

### 3.2 Frontend Modules (`frontend/src/`)

| Module / Directory | Key Files | Responsibility |
|---|---|---|
| **Core & API Client** | `App.tsx`, `services/api.ts`, `types/index.ts`, `styles/brandTokens.ts` | Application routing/mode switching (Showcase, Consultation, Mobile QR/Upload, Staff Dashboard), centralized API client with session/staff token headers, and TypeScript contracts |
| **Kiosk Shell & Showcase** | `Navbar.tsx`, `InactivityModal.tsx`, `components/showcase/ProductShowcase.tsx`, `IndustrialFacilityDiagram.tsx` | Full-screen Mode A product showcase, interactive industrial facility map, 60s inactivity detection with countdown, and emergency kiosk reset |
| **Consultation & AI UI** | `ConsultationChat.tsx`, `ChatHistorySidebar.tsx`, `MarkdownRenderer.tsx`, `RecommendationCard.tsx`, `RelevantProductsCard.tsx` | Multi-turn Mode B advisor interface, turn polling, sanitized Markdown rendering, and product fit cards |
| **Interactive Visuals & Modals** | `DiagramViewer.tsx`, `DiagramViewport.tsx`, `MermaidDiagram.tsx`, `CostChartViewer.tsx`, `ProposalModal.tsx`, `ArchitectureModal.tsx`, `ImplementationPlanModal.tsx`, `FilePreviewModal.tsx`, `ImageLightbox.tsx` | Zoomable Mermaid diagrams, Recharts cost/ROI charts, PDF proposal preview/email dispatch, and authenticated document/image lightboxes |
| **Voice & Dictation** | `VoiceComposer.tsx`, `useVoice.ts`, `dictation.ts`, `liveDraft.ts`, `voiceOutput.ts` | Live segmented dictation with client VAD, browser fallback handling, and TTS audio playback |
| **Visitor Onboarding & Mobile** | `RegistrationModal.tsx`, `ReturningVisitorModal.tsx`, `ProgressiveFollowUpModal.tsx`, `EditContextModal.tsx`, `LogoutModal.tsx`, `components/mobile/QrEntryPage.tsx`, `MobileUploadPage.tsx`, `MobileUploadModal.tsx` | First-time registration, 5-day OTP returning-visitor verification, mobile QR walk-in handoff, and phone-to-kiosk file upload |
| **Staff Command Center** | `StaffAuthGate.tsx`, `StaffDashboard.tsx`, `CommandCenterOverview.tsx`, `CommandCenterVisitors.tsx`, `CommandCenterLeads.tsx`, `CommandCenterConversations.tsx`, `CommandCenterApiUsage.tsx`, `CommandCenterEmails.tsx`, `CommandCenterExpoConfig.tsx`, `CommandCenterReports.tsx`, `CommandCenterReportAndDocs.tsx`, `ManageLimitModal.tsx`, `components/admin/KnowledgeAdmin.tsx` | Role-gated staff portal for real-time expo analytics, lead priority management, API quota controls, email/transcript resend, event configuration, Excel/CSV exports, and RAG knowledge management |

---

## 4. Project Credentials & Environment Configuration

> **Security Note:** Live secrets are stored locally in `.env` and `backend/.env` (excluded from Git via `.gitignore`). Production deployments must replace all development/placeholder secrets using `.env.example` and `.env.production.example`.

### 4.1 Staff & Admin Portal Accounts
- **Login Endpoint:** `POST /api/v1/staff/auth/login/` (UI: Staff Command Center gate)
- **Seeded Local Admin Account (verified in `backend/db.sqlite3`):**
  - **Username:** `caldim_admin`
  - **Email:** `support@caldimengg.in`
  - **Role / Privileges:** Django Superuser (`is_superuser=True`, `is_staff=True`)
  - **Provisioning / Password Reset Command:**
    ```bash
    cd backend
    .\venv\Scripts\python.exe manage.py seed_staff_user --username caldim_admin --password "<NEW_STRONG_PASSWORD>" --role admin --email support@caldimengg.in
    ```
  - **Supported Staff Roles:** `admin`, `manager`, `sales`
- **Legacy Service Key (`STAFF_API_KEY`):** Disabled/empty by default (`""`). Must remain empty unless required for controlled service-to-service automation.

### 4.2 External Service Credentials (from `.env` / `backend/.env`)
| Service | Configuration Key(s) | Configured Value / Status |
|---|---|---|
| **Zoho SMTP (Email & OTP)** | `EMAIL_HOST` / `EMAIL_PORT` / `EMAIL_USE_TLS` | `smtp.zoho.com` / `587` / `True` |
| **Zoho SMTP Account** | `EMAIL_HOST_USER` / `DEFAULT_FROM_EMAIL` | `support@caldimengg.in` / `CAL SmartAssist <support@caldimengg.in>` |
| **Zoho SMTP Password** | `EMAIL_HOST_PASSWORD` | Set in `.env` & `backend/.env` (masked: `gVKW****kkc` — rotate for production) |
| **Google Gemini AI** | `GEMINI_MODEL` | `gemini-3.5-flash-lite` (local `.env`) / `gemini-2.5-flash` (`.env.example`) |
| **Google Gemini API Key** | `GEMINI_API_KEY` | Set in `.env` & `backend/.env` (masked: `AQ.Ab8RN6...BN_g` / `...FmoA`) |
| **Groq Speech-to-Text** | `GROQ_STT_MODEL` | `whisper-large-v3-turbo` (`VOICE_ENABLED=false` by default) |
| **Groq API Key** | `GROQ_API_KEY` | Set in `backend/.env` (masked: `gsk_XjQx...MySr`) |

### 4.3 Database, Cache & Django Core Credentials
| Component | Configuration Key(s) | Local Dev Value | Docker / Production Default (`.env.example` / `docker-compose.yml`) |
|---|---|---|---|
| **Django Core** | `DJANGO_ENV`, `DEBUG`, `SECRET_KEY` | `development`, `DEBUG=True`, `caldim-intellisolve-ai-production-grade-secret-key-2026-december` | `production`, `DEBUG=False`, 50-char cryptographic random `SECRET_KEY` required |
| **PostgreSQL** | `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, `DATABASE_URL` | Falls back to SQLite (`backend/db.sqlite3`) when `DATABASE_URL` is commented out | `caldim_db`, `caldim_user`, `caldim_secret` (`postgres://caldim_user:caldim_secret@db:5432/caldim_db` — override password in production) |
| **Redis** | `REDIS_URL` | Optional in local dev | `redis://redis:6379/0` (mandatory in production; app fails closed if unreachable) |
| **OTP & Kiosk** | `OTP_PROVIDER`, `OTP_EXPIRY_SECONDS`, `SHOWCASE_INACTIVITY_PROMPT_SECONDS` | `mock` (local `.env`), `300s`, `60s` | `smtp` (`.env.example`), `300s`, `60s` (`EXPO_EVENT_NAME=PSG Alumni Expo 2026`) |
