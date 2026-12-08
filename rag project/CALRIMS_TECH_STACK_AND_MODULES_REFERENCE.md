# CALRIMS — AI-Powered Recruitment Information Management System — Tech Stack & Modules Reference Guide

**Version:** 1.0  
**Scope:** Full-Stack Architecture, Technology Stack, and Module-by-Module Functional & Technical Reference  
**Scale Snapshot (Verified from Codebase):** 37 SQLAlchemy/PostgreSQL Models · 18 FastAPI Route Modules (154 Endpoints) · 40 Next.js Frontend Pages (+ 3 Next.js API Routes) · Multi-Tenant SaaS + AI Pipeline + Sandboxed Docker Coding Engine

---

## 1. Executive Architecture Overview

**CALRIMS** (CALDIM Recruitment Information Management System) is a multi-tenant, AI-native **Recruitment Information & Execution SaaS** built for talent acquisition teams, HR operations, and technical hiring organizations. It unifies the end-to-end hiring lifecycle—from multi-tenant organization onboarding, job requisitions, LinkedIn publishing, and automated IMAP/portal resume ingestion to AI resume screening, multi-session/multi-round AI interviews, sandboxed Docker coding assessments, client-side ML proctoring, composite candidate ranking, Puppeteer-rendered offer letters, and digital onboarding with ID card generation.

### Architectural Pattern
- **Frontend:** Server-rendered and interactive **Next.js 16** (App Router, TypeScript, `basePath: '/calrims'`, `standalone` output) using **React 18**, **Tailwind CSS v4**, **Radix UI / Shadcn UI**, **MUI**, **SWR**, **Monaco Editor**, and **TensorFlow.js BlazeFace**.
- **Backend:** Modular **FastAPI** REST & WebSocket API (`backend/app/main.py`) backed by **SQLAlchemy 2.0**, **Alembic**, and **PostgreSQL** (hosted on **Supabase** with 16 SQL migrations in `supabase/migrations/`), supported by **Redis 7** for rate limiting, idempotency replay, job status, and cross-worker WebSocket Pub/Sub, plus a dedicated **IMAP/Background Worker** (`IMAP_WORKER=true`).
- **Security & Multi-Tenancy:** Every request passes through a pure-ASGI middleware stack and layered authorization pipeline:
  1. `ProxyHeadersMiddleware` (strict `TRUSTED_PROXY_HOST` validation for reverse-proxy IP & `X-Forwarded-Proto` handling)
  2. `SecurityHeadersMiddleware` & `PerformanceLoggingMiddleware` (hardened CSP, HSTS, X-Frame-Options, slow-route monitoring >500 ms)
  3. `TenantResolutionMiddleware` (multi-tier resolution via Host subdomain → `X-Tenant-Slug` → `X-Tenant-ID` → JWT `app_metadata` → `default` fallback; injects `TenantContext` into `request.state`, `ContextVar`, and PostgreSQL `app.current_tenant_id` GUC for **Row-Level Security**)
  4. `StandardizedAPIRoute` & Exception Handlers (uniform `{success, data, error}` response envelope and PII-safe error redaction)
  5. **Dual-Domain JWT Auth & RBAC (`auth.py`):** Isolated secrets for staff (`JWT_SECRET`, cookie/Bearer + CSRF validation + Redis/DB `RevokedToken` JTI blocklist + `password_changed_at` check) vs. candidate interview sessions (`INTERVIEW_JWT_SECRET`, single-session `active_session_jti` enforcement, duration & expiry guards), paired with `validate_hr_ownership` & `validate_tenant_ownership`
  6. **Field-Level Encryption (`encryption.py`):** Transparent **Fernet / MultiFernet** (`EncryptedText` SQLAlchemy `TypeDecorator`) encrypting PII (phones, notes, resume text, Q&A transcripts, IMAP passwords, reference coding solutions) at rest, plus deterministic phone hashing for duplicate checks
- **AI & Execution Layer:** Multi-provider **AIClient** (`backend/app/services/ai_client.py`) supporting **Groq** (LLMs + **Whisper `whisper-large-v3`** audio transcription) and **OpenRouter** with automatic failover, `tenacity` exponential retries, `nh3` HTML sanitization, and graceful `AI_DISABLED` rule-based fallbacks; paired with an isolated **Docker-out-of-Docker (DooD)** coding sandbox (`backend/app/execution/`) enforcing network isolation, read-only rootfs, tmpfs workspaces, CPU/PID/RAM caps, and server-authoritative timers.

---

## 2. Detailed Technology Stack

### 2.1 Frontend Stack (`frontend/package.json`)

| Layer | Technology / Package | Version | Purpose |
| :--- | :--- | :--- | :--- |
| **Core Framework** | Next.js (`next`), React, React DOM, TypeScript | `^16.2.4` / `18.3.1` / `^5` | App Router SSR/CSR hybrid under `/calrims` basePath (`standalone` output) |
| **Data Fetching & State** | `swr`, React Context (`auth-context.tsx`), `jose` | `^2.4.1` / `^6.2.3` | Cached API fetching/revalidation, Edge middleware JWT verification (`proxy.ts`) |
| **CSS & Styling** | Tailwind CSS, `@tailwindcss/postcss`, `tw-animate-css`, `tailwindcss-animate` | `^4.0.0` / `1.3.3` / `^1.0.7` | Utility-first styling, glassmorphism UI, light/dark theme variables |
| **UI Component Kits** | Radix UI (`@radix-ui/react-*`, `radix-ui`), MUI (`@mui/material`, `@mui/x-date-pickers`), `lightswind`, `cmdk`, `vaul`, `sonner` | `^1.4.3` / `^9.0.0` / `^9.0.4` / `^3.1.21` / `1.0.4` / `^1.1.2` / `^1.7.4` | Shadcn/Radix enterprise primitives, MUI calendar heatmap/pickers, drawers, toasts |
| **Styling Utilities** | `class-variance-authority`, `clsx`, `tailwind-merge` | `^0.7.1` / `^2.1.1` / `^3.3.1` | Variant-driven component composition & class merging |
| **Motion & Icons** | `framer-motion`, `lucide-react`, `react-spinners`, `next-themes`, `embla-carousel-react`, `react-resizable-panels` | `^11.11.17` / `^0.454.0` / `^0.17.0` / `^0.4.6` / `8.5.1` / `^2.1.7` | Page transitions, `animate-ui` micro-interactions, split panes, theme switching |
| **Forms & Validation** | `react-hook-form`, `@hookform/resolvers`, `zod`, `input-otp` | `^7.60.0` / `^3.10.0` / `3.25.76` / `1.4.1` | Type-safe form validation, OTP verification inputs |
| **Code Editor & IDE** | `@monaco-editor/react` (self-hosted via `copy-monaco.js`) | `^4.7.0` | In-browser candidate coding IDE & HR coding problem/solution editor |
| **Client ML Proctoring & Media** | `@tensorflow/tfjs-core`, `@tensorflow/tfjs-backend-webgl`, `@tensorflow/tfjs-backend-cpu`, `@tensorflow-models/blazeface`, `react-webcam` | `^4.22.0` / `^0.1.0` / `^7.2.0` | Real-time webcam face/multi-face/gaze detection (`public/models/blazeface`), onboarding photo capture |
| **Charts & Date Utils** | `recharts`, `date-fns`, `dayjs`, `react-day-picker` | `2.15.4` / `4.1.0` / `^1.11.20` / `9.8.0` | Radar/funnel/trend analytics charts and date formatting |
| **Server PDF & Sanitization** | `puppeteer`, `isomorphic-dompurify` | `^24.40.0` / `^3.14.0` | Headless Chromium HTML-to-PDF rendering (`/api/generate-pdf`) for offer letters & ID cards |
| **Spreadsheet & Archive I/O** | `xlsx`, `jszip`, `file-saver` | `^0.18.5` / `^3.10.1` / `^2.0.5` | Excel report/coding-bank import & export, batch file handling |
| **Testing & Telemetry** | `cypress`, `eslint`, `@vercel/analytics` | `^15.18.1` / `^8.57.1` | 22 end-to-end Cypress specs (`cypress/e2e/`) with fake media stream flags |

### 2.2 Backend Stack (`backend/requirements.txt`)

| Layer | Technology / Package | Version | Purpose |
| :--- | :--- | :--- | :--- |
| **Runtime & Server** | Python `3.11`, FastAPI, Starlette, Uvicorn, Gunicorn, `python-multipart` | `0.128.0` / `0.50.0` / `0.42.0` / `25.1.0` / `0.0.22` | Async REST/WebSocket API, multi-worker ASGI (`UvicornWorker`), multipart uploads |
| **Database & ORM** | PostgreSQL (Supabase), SQLAlchemy, Alembic, `psycopg2-binary`, `greenlet` | `2.0.46` / `1.18.4` / `2.9.11` / `3.3.1` | Relational schema (**37 models**), PgBouncer-aware pooling, RLS session GUCs |
| **Auth & Cryptography** | `python-jose`, `passlib`, `bcrypt`, `cryptography` (Fernet/MultiFernet), `nh3` | `3.5.0` / `1.7.4` / `4.2.0` / `46.0.4` / `>=0.2.14` | Dual JWT auth, SHA-256 pre-hashed bcrypt, AES-128-CBC+HMAC PII encryption, HTML sanitization |
| **Validation & Config** | `pydantic`, `pydantic-settings`, `environs`, `python-dotenv`, `jsonschema` | `2.12.5` / `2.12.0` / `14.5.0` / `1.2.1` / `4.26.0` | Strict schema validation, env hierarchy (`.env.production`/`.env.local`/`.env`), JSON import checks |
| **Rate Limiting & Cache** | `slowapi`, `limits`, `redis` | `0.1.9` / `5.8.0` / `5.2.1` | Per-IP rate limiting, Redis-backed JTI blocklists, idempotency replay, job queue, Pub/Sub |
| **AI & Resilience** | `groq`, `httpx`, `tenacity`, `aiohttp` | `>=0.9.0` / `0.28.1` / `9.1.2` / `3.13.3` | Groq LLM & Whisper STT client, OpenRouter async REST client, exponential retry/failover |
| **Document Parsing & PDF** | `pypdf`, `python-docx`, `pillow`, `xhtml2pdf`, `reportlab`, `Jinja2` | `6.6.2` / `1.2.0` / `12.1.0` / `0.2.16` / `4.4.10` / `3.1.6` | Resume extraction (with scanned PDF detection), Sandboxed Jinja2 templates, fallback PDF engine |
| **Spreadsheets & Data** | `openpyxl`, `xlrd`, `pandas`, `numpy`, `orjson` | `3.1.5` / `2.0.2` / `2.3.3` / `2.4.2` / `3.11.8` | Multi-sheet coding bank `.xlsx` import/export, fast `ORJSONResponse` serialization |
| **Storage, Sandbox & Realtime** | `supabase`, `docker`, `websockets`, `aiofiles` | `2.13.0` / `>=7.0.0` / `15.0.1` / `25.1.0` | Supabase Cloud Storage buckets + local disk proxy, DooD container executor, WebSockets |
| **Email & Observability** | `smtplib` / `imaplib` (stdlib), `requests`, `email-validator`, `sentry-sdk`, `pytz` | `2.32.5` / `2.3.0` / `2.5.1` / `2025.2` | Multi-provider SMTP/Resend/Brevo, Gmail IMAP ingestion, Sentry error tracking, IST normalization |

### 2.3 AI, Proctoring & Sandboxed Execution Stack

- **Central AI Gateway (`backend/app/services/ai_client.py`):** Unified `AIClient` supporting **Groq** (`openai/gpt-oss-120b` primary, `qwen/qwen3.8-27b` & `openai/gpt-oss-20b` fallbacks) and **OpenRouter** (`meta-llama/llama-3.3-70b-instruct` via `httpx`), with cross-provider failover, `tenacity` retries, deadline-bound `asyncio.wait_for`, `nh3` output sanitization, and deterministic rule-based fallbacks when `AI_DISABLED`.
- **AI Functions (`ai_service.py` & `interview_process/`):** Resume extraction & validation (`parse_resume_with_ai`, `validate_resume_document`), JD extraction (`extract_job_details`), skill matching across **29 industry/technical `SKILL_CATEGORIES`**, intro analysis, adaptive follow-up question generation, batch aptitude/behavioral generation, multi-dimensional answer evaluation (`evaluate_detailed_answer`), final report synthesis (`generate_interview_report`), and **Groq Whisper (`whisper-large-v3`)** transcription (`transcribe_audio`).
- **Anti-Cheat Proctoring & Liveness Stack (`InterviewSession.tsx` + `interviews.py`):** Client-side **TensorFlow.js BlazeFace** face-count/bounding-box/gaze checks, canvas pixel brightness monitoring, tab/window/fullscreen/clipboard/liveness listeners, **IndexedDB** local video chunk buffering (`rims-proctoring-db`), **HMAC-SHA256** signed monitoring events, and server-side sequence validation with weighted risk scoring (`EVENT_WEIGHTS`).
- **Sandboxed Coding Engine (`backend/app/execution/` & `language_registry.py`):**
  - Config-driven via `CODING_ENABLED_LANGUAGES` (default active: **Java 21**, **SQL**, **Python 3**, **JavaScript / Node.js 20**; dormant/re-enableable: **C++ / GCC 13**, **Go 1.22**, **Rust 1.77**; permanently blocked: `csharp`, `typescript`).
  - **DockerExecutor (`docker_executor.py`):** Creates ephemeral DooD containers (`network_disabled=True`, `read_only=True`, tmpfs `/workspace` & `/tmp`, `cap_drop=["ALL"]`, `no-new-privileges:true`, CPU quota, PIDs limit, memory/swap cap, watchdog hard-deadline killer) and streams source + `stdin.txt` as an in-memory USTAR tar archive.
  - **SQL Sandbox (`sql_runner.py`):** Executes queries inside an ephemeral `:memory:` SQLite instance protected by `sqlite3.set_authorizer` (blocking `ATTACH`, `DETACH`, `load_extension`, and unsafe `PRAGMA`s) with `-- TEST_QUERY` DML verification.
  - **Judge (`judge.py`):** Normalizes CRLF/whitespace, enforces hidden test masking for candidates, and computes weighted scores with standard algorithmic verdicts (`accepted`, `wrong_answer`, `time_limit_exceeded`, `compilation_error`, `runtime_error`).

### 2.4 Infrastructure & DevOps (`docker-compose.prod.yml` · `nginx.conf` · `deploy-zero-downtime.sh`)

- **Blue-Green Zero-Downtime Orchestration (8 Services):**
  1. `nginx` (`nginx:alpine`, host port `9999` behind TLS-terminating host Nginx) — Dynamic Docker DNS (`127.0.0.11`), gzip compression, rate-limit zones (`auth`, `api`), per-route upload caps (`50m` interview media, `10m` applications), WebSocket upgrades (`/calrims/ws/`), and Next.js API exemptions (`/calrims/api/generate-pdf`, `/geocode`, `/health`).
  2. `redis` (`redis:7-alpine`) — Shared volatile cache for rate limiting, idempotency, job queue, tenant cache, and WebSocket Pub/Sub.
  3. `frontend_blue` & `frontend_green` (Next.js 16 standalone + system Chromium for Puppeteer).
  4. `backend_blue` & `backend_green` (Python 3.11 + Gunicorn `UvicornWorker`, `/var/run/docker.sock` mounted via `DOCKER_GID`, `calrims_storage` volume, `IMAP_WORKER=false`).
  5. `worker_blue` & `worker_green` (Dedicated single-active background container with `IMAP_WORKER=true` running `_imap_polling_loop` and `_sweep_stuck_applications`).
- **CI/CD & Runtime Provisioning:** `.github/workflows/deploy.yml` triggers `deploy-zero-downtime.sh` via SSH on `main` push—pre-pulling coding runtime images (`scripts/setup-coding-runtimes.sh`), building inactive color containers, running active health probes, atomically swapping Nginx upstreams with automatic rollback on cutover failure, handing off the active IMAP worker, and retaining old containers for a 15-minute rollback window.

---

## 3. Detailed Explanation of Every Module

The platform is organized into **17 functional & platform modules** spanning multi-tenant administration, AI recruitment automation, live multi-round assessments, onboarding, and enterprise security/infrastructure.

### 3.1 Authentication, Identity, RBAC & Account Security
- **Backend:** `app/api/auth.py`, `app/core/auth.py`, `app/domain/models.py` (`User`, `RevokedToken`)
- **Frontend:** `app/auth/login/page.tsx`, `register/page.tsx`, `verify/page.tsx`, `forgot-password/page.tsx`, `reset-password/page.tsx`, `dashboard/hr/approvals/page.tsx`, `dashboard/hr/profile/page.tsx`, `dashboard/lib/auth-context.tsx`
- **What It Does:** Manages user registration with 6-digit OTP email verification, password reset flows, JWT Bearer + HttpOnly cookie sessions, CSRF checks on cookie-authenticated mutations, per-account login/OTP lockouts (10 failed logins → 15-minute lockout), SHA-256 pre-hashing before bcrypt (`BUG-009` mitigation), and token revocation via `RevokedToken` + Redis JTI blocklist + `password_changed_at` invalidation. Enforces 5 RBAC roles (`root-admin`/`root_admin`, `super_admin`, `hr`, `pending_hr`, `candidate`) with an HR registration approval queue (`/dashboard/hr/approvals`) and resource reassignment upon HR deactivation.

### 3.2 Enterprise Multi-Tenancy, Organization Onboarding & White-Label Branding
- **Backend:** `app/api/tenants.py`, `app/core/middleware.py` (`TenantResolutionMiddleware`), `app/core/tenant_context.py`, `app/core/branding.py`, `app/core/ownership.py`, `app/infrastructure/database.py`, `app/domain/models.py` (`Tenant`)
- **Frontend:** `app/company/register/page.tsx`, `app/company/page.tsx`, `app/dashboard/tenants/page.tsx`, `app/api/geocode/route.ts`, `components/tenant-switcher.tsx`, `components/dynamic-branding.tsx`, `lib/branding*.ts`, `lib/tenant-host.ts`, `proxy.ts`
- **What It Does:** Powers shared-database, RLS-isolated multi-tenancy (`SET LOCAL app.current_tenant_id`). Provides a 3-step self-service organization onboarding wizard (`/company/register`) with slug selection, brand color presets, and OpenStreetMap Nominatim address geocoding (`/api/geocode`). Root Admins manage pending registrations, status transitions (`active`, `suspended`, `deactivated`, `rejected`, `trial`), and per-tenant support emails in `/dashboard/tenants`, and switch workspaces via `TenantSwitcher`. `DynamicBranding` injects per-tenant logos, favicons, titles, and `--primary-color` CSS tokens across dashboards and public portals.

### 3.3 Public Career Portal, Job Requisitions & LinkedIn Auto-Posting
- **Backend:** `app/api/jobs.py`, `app/services/linkedin_service.py`, `app/domain/models.py` (`Job`, `JobVersion`)
- **Frontend:** `app/page.tsx`, `app/jobs/page.tsx`, `app/jobs/[id]/page.tsx`, `app/dashboard/hr/jobs/page.tsx`, `create/page.tsx`, `[id]/edit/page.tsx`, `components/job-form.tsx`, `components/public-job-detail.tsx`
- **What It Does:** Enables HR teams to create and version job requisitions with AI-assisted job description parsing (`POST /api/jobs/extract`), skill tagging, and multi-round/multi-session interview configuration (`interview_rounds`, `interview_sessions`, `round_durations`, repository question sets, coding round duration & allowed languages). Automatically syncs untouched candidate interview sessions when rounds change (`sync_pending_interviews_for_job`). Public `/jobs` and `/jobs/[id]` pages perform tenant-scoped SSR with sanitized JSON-LD schema markup, while `linkedin_service.py` optionally auto-publishes new openings to LinkedIn Company Pages via OAuth2 refresh-token management.

### 3.4 Candidate Applications, AI Resume Parsing & False-Resume Guard
- **Backend:** `app/api/applications.py`, `app/services/resume_parser.py`, `app/services/ai_service.py`, `app/services/candidate_service.py`, `app/domain/models.py` (`Application`, `ResumeExtraction`, `ResumeExtractionVersion`, `CandidateSkill`)
- **Frontend:** `app/dashboard/hr/applications/page.tsx`, `[id]/page.tsx`, `app/dashboard/hr/batch-analysis/page.tsx`, `components/batch-upload-modal.tsx`, `lib/resume-validation.ts`
- **What It Does:** Handles candidate job applications (PDF/DOCX/TXT upload, disposable-email detection, SHA-256 resume hashing, encrypted phone normalization/uniqueness) and HR batch resume uploads (`/dashboard/hr/batch-analysis` with date/job/time filters and `xlsx` Excel export). Extracts resume text (with scanned-PDF detection), runs AI structured parsing and **False-Resume Validation** (`is_valid_resume`, flagging invoices/receipts/non-resumes and requiring explicit HR confirmation before advancing), computes skill match percentages across 29 domain categories, supports duplicate candidate merging (`POST /{id}/merge/{target_id}`), and surfaces failed parsing jobs (`/failures` + `retry-analysis`).

### 3.5 IMAP Email Resume Ingestion & Dedicated Background Worker
- **Backend:** `app/services/email_ingestion_service.py`, `app/api/applications.py` (`/ingest-emails`, `/ingested-emails*`), `app/main.py` (`_imap_polling_loop`, `_sweep_stuck_applications`), `app/domain/models.py` (`AttachmentResume`)
- **Frontend:** `app/dashboard/hr/ingested-emails/page.tsx`
- **What It Does:** Dedicated background worker (`IMAP_WORKER=true`) polls HR Gmail mailboxes over IMAP SSL (with IPv4 fallback, distributed DB `SELECT FOR UPDATE` lock in `GlobalSettings`, exponential-backoff circuit breaker up to 30 minutes, and automatic disablement on bad credentials). Filters automated bounce/marketing senders, matches email subjects to Job IDs/Titles (80% word-overlap threshold), stores resume attachments, auto-maps or queues unmatched resumes in the **Email Ingestion Inbox** (`/dashboard/hr/ingested-emails`) for HR assignment/bulk deletion, and runs a 15-minute self-healing sweeper for stuck parsing jobs (up to 3 retries).

### 3.6 Candidate Pipeline State Machine & Hiring Decisions
- **Backend:** `app/services/state_machine.py` (`CandidateStateMachine`), `app/api/decisions.py`, `app/domain/constants.py`, `app/domain/models.py` (`ApplicationStage`, `HiringDecision`)
- **Frontend:** `app/dashboard/hr/pipeline/page.tsx`, `app/dashboard/hr/pipelines/[id]/page.tsx`, `components/pipeline-board.tsx`, `components/reject-dialog.tsx`
- **What It Does:** Enforces strict, atomic finite state machine transitions across **11 pipeline states** (`applied`, `screened`, `interview_scheduled`, `interview_completed`, `review_later`, `physical_interview`, `offer_sent`, `offer_accepted`, `offer_rejected`, `onboarded`, `rejected`) and **13 actions** using PostgreSQL `SELECT FOR UPDATE` row locks (`2s` statement timeout), 120-second audit-based idempotency guards, precondition checks (e.g., all digital interview sessions terminal before hiring), `AuditLog` persistence, and post-commit email triggers. Visualized via job-scoped Kanban/pipeline boards (`PipelineBoard`).

### 3.7 Question Repository (Aptitude, Technical & Behavioral)
- **Backend:** `app/api/repository.py`, `app/services/interview_generation_service.py` (`_load_questions_from_repo_set`), `app/domain/models.py` (`QuestionSet`, `QuestionBank`)
- **Frontend:** `app/dashboard/repository/page.tsx`
- **What It Does:** Enables HR teams to author, tag (`job_roles`, `topic_tags`), edit, and import (Excel/JSON) tenant-scoped reusable question sets categorized by `aptitude`, `technical`, or `behavioural`. Includes 3-tier fuzzy role matching (exact → substring → ≥50% word-token overlap) so job requisitions automatically suggest matching sets as alternatives to ad-hoc file uploads or AI generation.

### 3.8 Coding Problem Repository & Multi-Language Registry
- **Backend:** `app/api/coding.py`, `app/core/language_registry.py`, `app/services/coding_repository_io.py`, `app/domain/models.py` (`CodingProblem`, `CodingTestCase`, `CodingQuestionSet`, `CodingQuestionSetItem`)
- **Frontend:** `app/dashboard/coding-repository/page.tsx`, `lib/coding-languages.ts`
- **What It Does:** Full authoring workbench (`/dashboard/coding-repository`) for algorithmic and SQL coding problems with difficulty tiers, input/output specs, constraints, per-language Monaco starter templates, encrypted multi-language reference solutions (`solution_code`), weighted sample vs. hidden test cases, and CPU/RAM limits. Includes an interactive **Validate Solution** runner (`POST /problems/{id}/validate-solution`) that runs reference solutions in the Docker sandbox and can auto-populate missing expected outputs, plus bulk **JSON** and multi-sheet **Excel (`.xlsx`)** export/import (`Problems`, `Test Cases`, `Question Sets`).

### 3.9 Multi-Round AI Interview Engine & Multi-Session Orchestration
- **Backend:** `app/api/interviews.py`, `app/services/interview_generation_service.py`, `app/services/interview_session_service.py`, `app/services/round_timer_service.py`, `app/services/job_queue.py`, `backend/interview_process/`, `app/domain/models.py` (`Interview`, `InterviewQuestion`, `InterviewAnswer`, `InterviewAnswerVersion`, `InterviewSession`, `InterviewEvent`)
- **Frontend:** `app/interview/access/page.tsx`, `app/interview/[id]/page.tsx`, `app/interview/live/[id]/page.tsx`, `app/demo/page.tsx`, `modules/interview/InterviewSession.tsx`, `QuestionPanel.tsx`, `AnswerInput.tsx`, `InterviewSidebar.tsx`, `ScoreIndicator.tsx`
- **What It Does:** Orchestrates secure candidate authentication via email + bcrypt-hashed access key, issuing an isolated `INTERVIEW_JWT_SECRET` token with single-session `active_session_jti` lock. Supports **multi-session blueprints** (splitting rounds across sequential sessions with `/continue-next` handoff) and dynamic stage progression (`aptitude` MCQ → `first_level` AI technical/behavioral Q&A → `coding`). Pre-generates/recovers questions asynchronously via `job_queue` (Redis + DB lock), transcribes candidate audio via **Groq Whisper (`POST /{id}/transcribe`)** with magic-byte & `X-Request-ID` idempotency checks, enforces server-authoritative per-round IST timers (`round_timers` + `/rounds/{round_key}/skip` on timeout), and includes an ephemeral `/demo` flow (`ENABLE_DEMO`) that cleans up provisional records on early exit.

### 3.10 Sandboxed Docker Coding Assessment Engine & Judge
- **Backend:** `app/api/coding.py` (`/session`, `/run`, `/submit`, `/complete`, `/runtimes/health`), `app/execution/docker_executor.py`, `app/execution/service.py`, `app/execution/judge.py`, `app/execution/sql_runner.py`, `app/execution/executor.py`, `app/domain/models.py` (`CodingSubmission`)
- **Frontend:** `modules/interview/CodingWorkspace.tsx`
- **What It Does:** Embeds a self-hosted **Monaco Editor** IDE inside the live interview room with multi-problem tabs, language switcher restricted to `Job.coding_allowed_languages`, custom `stdin` / visible sample case **Run Code** (`20/minute` rate limit), and weighted hidden+public **Submit Solution** (`10/minute` rate limit). Backend executes code inside ephemeral mount-free DooD containers (`--network=none`, `--read-only`, `cap_drop=ALL`, tmpfs, watchdog timeouts), enforces `coding_started_at + duration` server deadlines, computes equal-weighted aggregate scores across question-set problems, and updates `ApplicationStage('Coding Round')`.

### 3.11 Anti-Cheat AI Proctoring, Video Recording & Monitoring Review
- **Backend:** `app/api/interviews.py` (`/monitoring-events`, `/video-stream`, `/security-violation`, `/fail-device-test`, `/flag-false-positive`), `app/domain/models.py` (`InterviewMonitoringEvent`)
- **Frontend:** `modules/interview/InterviewSession.tsx`, `components/reports/MonitoringReviewer.tsx`, `public/models/blazeface/`
- **What It Does:** Runs continuous client-side proctoring using locally served **TensorFlow.js BlazeFace** models (`webgl` with `cpu` fallback) to detect `face_not_detected`, `multiple_people`, `gaze_deviation`, and `low_lighting`, alongside tab-switch, focus-loss, fullscreen-exit, clipboard, and liveness checks. Buffers webcam video chunks resiliently in **IndexedDB** (`rims-proctoring-db`), attaches **HMAC-SHA256** integrity signatures and frame snapshots to monitoring events, computes weighted `risk_score` on the server (with sequence-number tamper detection and auto-termination on critical violations across sibling sessions), and equips HR with `MonitoringReviewer` video/snapshot playback and false-positive flagging.

### 3.12 AI Evaluation, Composite Scoring, Ranking & Executive Reports
- **Backend:** `app/services/interview_evaluation_service.py`, `app/services/interview_reporting_service.py`, `app/services/analytics_service.py`, `app/services/candidate_service.py` (`update_composite_score`), `app/api/analytics.py`, `app/domain/models.py` (`InterviewReport`, `InterviewReportVersion`, `AIEvaluation`)
- **Frontend:** `app/dashboard/hr/page.tsx`, `app/dashboard/hr/reports/page.tsx`, `app/dashboard/hr/scorecard/[id]/page.tsx`, `app/dashboard/hr/ranking/[id]/page.tsx`, `components/reports/*` (`ReportDashboard`, `ReportCard`, `Charts`, `CodingReportView`, `MetricCard`, `CategoryScoreCard`, `ReportFilters`), `components/dashboard-chart.tsx`
- **What It Does:** Evaluates answers asynchronously with retry + rule-based heuristic fallback, aggregates multi-session Q&A, aptitude, and coding metrics into a single `InterviewReport` per application (`InterviewReportVersion` history), and computes weighted composite scores & hiring recommendations (`Strong Hire`, `Hire`, `Borderline`, `Reject`). Powers the HR executive dashboard, job candidate leaderboards (`/dashboard/hr/ranking/[id]`), detailed candidate scorecards (`/scorecard/[id]`), coding verdict & source-code inspector (`CodingReportView`), MUI calendar heatmap (`/reports/heatmap`), Recharts visualizations, and full filtered CSV export (`/reports/export`).

### 3.13 Offer Letter Management, Candidate Portal & Onboarding Pipeline
- **Backend:** `app/api/onboarding.py`, `app/services/offer_letter_service.py`, `app/resources/templates/id_card_template.html`, `app/domain/models.py` (`Offer`, `Onboarding`, `ReminderLog`)
- **Frontend:** `app/dashboard/onboarding/page.tsx`, `app/offer/respond/page.tsx`, `app/api/generate-pdf/route.ts`, `components/send-offer-dialog.tsx`, `components/capture-photo-dialog.tsx`
- **What It Does:** Automates post-selection workflows: renders HTML offer templates via Sandboxed Jinja2 (`offer_template_snapshot` preserved per offer), compiles pixel-perfect A4 PDFs via the internal **Next.js Puppeteer/Chromium** service (`/api/generate-pdf` with `DOMPurify` + `PDF_GENERATION_SECRET` auth and `ReportLab`/`xhtml2pdf` fallback), and emails token-signed links (`offer_token` + `offer_short_id`). Candidates preview and accept/decline offers at `/offer/respond` (recording IP and User-Agent). Once accepted, HR captures or uploads a candidate photo (`CapturePhotoDialog` via `react-webcam`), generates an `85.6mm × 54mm` Employee ID Card PDF (`id_card_template.html`), finalizes `onboarded` status with generated `employee_id`, and triggers idempotent cron reminders (`/cron/check-reminders`, `/cron/check-arrivals` backed by `ReminderLog`).

### 3.14 Support Tickets, Grievances, Feedback & Key Re-Issuance
- **Backend:** `app/api/tickets.py`, `app/api/support.py`, `app/api/hr_tickets.py`, `app/domain/models.py` (`InterviewIssue`, `InterviewFeedback`)
- **Frontend:** `app/support/page.tsx`, `app/dashboard/hr/tickets/page.tsx`, `components/interview-support.tsx`
- **What It Does:** Provides both in-interview issue reporting (`POST /api/tickets`) and a public candidate grievance portal (`/support` → `POST /api/support/ticket`) with constant-time 5-round bcrypt verification (`DUMMY_HASH` timing side-channel defense), `X-Request-ID` idempotency, Redis sliding-window anti-abuse throttling, and support for offer-token or interview-key appeals (`technical`, `interruption`, `misconduct`, `Onboarding Issue`). HR manages tickets in `/dashboard/hr/tickets`, replying, resolving, dismissing, or granting one-click **access key re-issuance** (`reissue_key`) across pending/cancelled multi-session interviews, while capturing candidate UI/UX star ratings (`InterviewFeedback`).

### 3.15 Tenant-Aware Transactional Email & Diagnostics
- **Backend:** `app/services/email_service.py`, `app/api/ops_email.py`, `app/core/email_utils.py`
- **Frontend:** `app/dashboard/settings/page.tsx`
- **What It Does:** Routes 17 transactional email workflows (OTP, password reset, application confirmation, screening, interview invite/approval, physical interview call, hired/rejected notices, key reissue, ticket resolution, completion/termination notices, offer letter, onboarding reminders/summary, joining confirmation) across **SMTP** (with IPv4 fallback), **Resend**, and **Brevo**, or writes timestamped `.html` previews to `backend/debug_emails/` in local dev. Resolves active tenant branding (sender display name, logo, button accent color, corporate footer address, and tenant-specific `Reply-To` mailbox) and auto-generates `multipart/alternative` HTML + plain-text MIME bodies. Exposes `/api/ops/email/health`, `/health-v2`, and `/test` for admin diagnostics.

### 3.16 Real-Time Notifications, Redis Pub/Sub & WebSockets
- **Backend:** `app/api/websocket.py`, `app/api/notifications.py`, `app/core/websocket.py` (`ConnectionManager`, `trigger_realtime_notification`), `app/core/redis_store.py`, `app/domain/models.py` (`Notification`)
- **Frontend:** `hooks/use-websocket.ts`, `components/notification-bell.tsx`
- **What It Does:** Maintains persistent notifications (encrypted messages, tenant-scoped `tenant_id`) paired with real-time WebSocket delivery at `/ws/notifications` authenticated via cookies or short-lived `/api/auth/ws-token` JWTs. Uses per-user **Redis Pub/Sub** channels (`rims:ws:notifications:{user_id}`) so notifications triggered on any Gunicorn worker deliver instantly across all workers, with automatic in-memory fallback and client exponential-backoff reconnection.

### 3.17 Platform Settings, Security Encryption, Storage & Audit Trail
- **Backend:** `app/api/settings.py`, `app/api/storage.py`, `app/core/storage.py`, `app/core/encryption.py`, `app/core/observability.py`, `app/core/idempotency.py`, `app/core/ephemeral_result_cache.py`, `app/domain/models.py` (`GlobalSettings`, `AuditLog`)
- **Frontend:** `app/dashboard/settings/page.tsx`, `app/privacy/page.tsx`, `app/terms/page.tsx`, `app/api/health/route.ts`
- **What It Does:** Centralizes organization white-labeling, company contact details, Jinja2 offer letter template editing, and per-HR IMAP auto-sync credentials in `/dashboard/settings` (backed by `Tenant.settings` JSONB and `GlobalSettings` with cache invalidation). Abstracts file storage across **Supabase Storage** buckets (`resumes`, `offers`, `id-cards`, `id-photos`, `videos`) with signed URLs and a traversal-safe local disk proxy (`/api/storage/{bucket}/{file_path}`). Enforces structured PII-redacted JSON logging (`filter_pii`), immutable `AuditLog` tracking, and `GET /health`, `/live`, `/ready` probes monitoring PostgreSQL, Redis, Supabase, SMTP, Groq, IMAP, and LinkedIn token expiry.

---

## 4. Quick Reference: Module-to-Route & Access Scope Map

| Functional Module | Primary API Mounts | Key Frontend Routes | Access Scope |
| :--- | :--- | :--- | :--- |
| **Auth & HR Approvals** | `/api/auth/*` | `/auth/login`, `/register`, `/verify`, `/forgot-password`, `/reset-password`, `/dashboard/hr/approvals`, `/profile` | Public · HR · Super Admin · Root Admin |
| **Multi-Tenancy & Branding** | `/api/tenants/*`, `/api/settings/branding`, `/api/geocode` | `/company`, `/company/register`, `/dashboard/tenants` | Public · Super Admin · Root Admin |
| **Jobs & Career Portal** | `/api/jobs/*` (`public`, CRUD, `extract`, `upload-*`) | `/`, `/jobs`, `/jobs/[id]`, `/dashboard/hr/jobs/*` | Public · HR · Super Admin |
| **Applications & Resume AI** | `/api/applications/*` (`apply`, `ranking`, `failures`, `merge`) | `/dashboard/hr/applications/*`, `/batch-analysis`, `/ranking/[id]`, `/scorecard/[id]` | Public (`apply`) · HR · Super Admin |
| **Email Resume Ingestion** | `/api/applications/ingest-emails`, `/ingested-emails*` | `/dashboard/hr/ingested-emails` | HR · Super Admin (Worker: `IMAP_WORKER=true`) |
| **Pipeline & Hiring Decisions** | `/api/decisions/*`, `/api/applications/{id}/status` | `/dashboard/hr/pipeline`, `/pipelines/[id]` | HR · Super Admin |
| **Question Repository** | `/api/repository/sets*` | `/dashboard/repository` | HR · Super Admin |
| **Coding Repository** | `/api/coding/problems*`, `/question-sets*`, `/repository/export`, `/import` | `/dashboard/coding-repository` | HR · Super Admin |
| **Live AI Interview & Demo** | `/api/interviews/*`, `/api/interviews/demo*` | `/interview/access`, `/interview/[id]`, `/interview/live/[id]`, `/demo` | Candidate Interview JWT · Public/Staff (`/demo`) |
| **Coding Sandbox Execution** | `/api/coding/session`, `/run`, `/submit`, `/complete`, `/languages`, `/runtimes/health` | `/interview/[id]` (`CodingWorkspace`) | Candidate Interview JWT · HR (`/submissions`) |
| **Proctoring & Monitoring** | `/api/interviews/{id}/monitoring-events*`, `/video-stream`, `/security-violation` | `/interview/[id]`, `/dashboard/hr/reports` (`MonitoringReviewer`) | Candidate Interview JWT · HR · Super Admin |
| **Analytics & Reports** | `/api/analytics/*` (`dashboard`, `reports`, `heatmap`, `export`) | `/dashboard/hr`, `/dashboard/hr/reports`, `/scorecard/[id]` | HR · Super Admin |
| **Offers & Onboarding** | `/api/onboarding/*`, `/api/generate-pdf` | `/dashboard/onboarding`, `/offer/respond` | Candidate Offer Token · HR · Super Admin |
| **Tickets & Support** | `/api/tickets/*`, `/api/support/ticket`, `/api/hr/tickets` | `/support`, `/dashboard/hr/tickets` | Public/Candidate (`support`) · Interview JWT · HR |
| **Notifications & WebSockets** | `/api/notifications/*`, `/ws/notifications`, `/api/auth/ws-token` | Global Navbar (`NotificationBell`, `use-websocket`) | Authenticated Staff |
| **Settings, Email & Storage** | `/api/settings/*`, `/api/ops/email/*`, `/api/storage/*` | `/dashboard/settings`, `/privacy`, `/terms` | Public (`branding`) · HR · Super Admin · Admin |
| **Platform System & Health** | `/health`, `/live`, `/ready`, `/api/health` | `/api/health` | System / Infrastructure Probes |
