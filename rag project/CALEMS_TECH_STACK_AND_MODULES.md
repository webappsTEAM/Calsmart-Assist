# CALems — Architecture, Tech Stack & Module Reference

**CALems** (Caldim Enterprise Management System) is a multi-tenant, AI-enabled Human Resource Management System (HRMS) and workforce operations suite. It combines core HR administration, payroll, statutory compliance, attendance/geo-fencing, travel & expense fraud analysis, performance & learning, visual workflow automation, live meeting intelligence, and predictive workforce AI across web, alumni, mobile, and microservice tiers.

---

## 1. Multi-App Ecosystem & High-Level Architecture

CALems is structured as a modular ecosystem of coordinated applications and services:

| Component | Directory | Role |
| :--- | :--- | :--- |
| **Core Backend API & Real-Time Server** | `backend/` | Fastify 5 TypeScript REST & WebSocket (Socket.IO) server handling multi-tenant HR business logic, auth/RBAC/MFA, cron automation, AI orchestration, and S3/R2 uploads |
| **Main Employee & Admin Web App** | `frontend/` | React 19 + Vite 8 + TypeScript SPA delivering role-based dashboards, HR Workspace AI analytics, visual workflow designer, chat, meetings, and operational modules |
| **Alumni Self-Service Portal** | `alumni-frontend/` | Dedicated React 19 + Vite 8 portal for former employees (`/Aluminiprotal/`) to access separation/settlement records and alumni directory features |
| **Mobile Companion App** | `ems_mobile_app/` | Cross-platform Flutter/Dart mobile app supporting geo-fenced attendance, payslips/PDF viewing, camera receipt capture, and employee self-service |
| **Receipt Fraud & Bill Deduction Service** | `fraud-detection/` | Python FastAPI microservice analyzing uploaded expense bills/receipts for duplicate detection, metadata anomalies, and claim verification |
| **Python ML & RAG Compute Engines** | `backend/src/.../*.py` | Embedded Python 3 analytical engines (`workday_predictor.py`, `analytics_engine.py`, `attrition_engine.py`, `employee360_rag.py`) invoked via Node bridges |
| **Sibling Integration (OrderNest)** | External / SSO | Cafeteria & meal-ordering integration connected via signed JWT Single Sign-On (`/api/sso/hungerbox`) |

### Multi-Tenant Architecture & Request Lifecycle

1. **Database-per-Tenant Isolation**:
   - A master database (`ems_new` in local/default setup) stores global organization records, Super Admin data, and subscriptions.
   - Each onboarded company operates on an isolated tenant database (`ems_tenant_<tenantId>`) resolved dynamically through `getTenantDb(tenantId)`.
2. **Async Context Propagation**:
   - Incoming requests extract `tenantId` from `x-tenant-id` header, query params, or request body, validate against cached master `organizations`, and bind `tenantLocalStorage`, `auditLocalStorage`, and `branchContext` (`AsyncLocalStorage`) for automatic tenant/branch scoping.
3. **Dual-Mounted API & Performance Hooks**:
   - Routes are dual-mounted under `/api/*` and `/api/v2/*`.
   - Global Fastify lifecycle hooks enforce:
     - `onRequest`: `responseCacheOnRequest` (serves tenant-keyed cached `GET` responses before auth overhead on cache hits), tenant extraction, and global JWT enforcement via `verifyTokenHook` (with explicit public allow-list exemptions for health, TTS audio streams, virtual ID/photo routes, and webhooks).
     - `onSend`: `responseCacheOnSend` and `responseCacheOnMutation` (automatic cache invalidation on writes).
     - `onResponse`: `autoAuditMutationHook` (records mutating actions into the enterprise audit ledger).

---

## 2. Detailed Tech Stack

### 2.1 Main Web Frontend (`frontend/`)

| Layer | Technology / Library | Purpose in CALems |
| :--- | :--- | :--- |
| **Core Framework & Build** | React `^19.2.6`, React DOM `^19.2.6`, Vite `^8.0.12`, TypeScript `^7.0.2` | SPA runtime, fast HMR/bundling, and static type checking |
| **Styling & UI Primitives** | Tailwind CSS `^4.3.0`, `@tailwindcss/vite`, `@blueprintjs/core` `^6.18.0`, Lucide React `^1.16.0`, Framer Motion `^12.40.0`, SweetAlert2 `^11.26.25` | Responsive utility-first styling, enterprise UI widgets, animations, and modal alerts |
| **State & Data Fetching** | `@tanstack/react-query` `^5.101.0`, MobX `^7.0.0`, `mobx-react-lite` `^5.0.0`, Axios `^1.18.0` | Server-state caching/invalidation, reactive stores, and authenticated HTTP requests |
| **Real-Time Transport** | `socket.io-client` `^4.8.3` | Live chat, channels, notifications, meeting events, and real-time updates |
| **Visualizations & Specialized UI** | Recharts `^3.9.0`, `@xyflow/react` `^12.11.1`, Fabric.js `^5.5.2`, `@dnd-kit` (`core`/`sortable`/`utilities`), Leaflet `^1.9.4` & `react-leaflet` `^5.0.0`, `@monaco-editor/react` `^4.7.0`, `qrcode.react` `^4.2.0`, `react-chessboard` `^5.10.0` | HR analytics charts, node-based Workflow Studio canvas, ID card visual designer, drag-and-drop boards, geo-location maps, JSON/script editing, QR badges, and Fun Zone games |
| **Client-Side Document Export** | `jspdf` `^4.2.1`, `jspdf-autotable` `^5.0.8` | Direct browser PDF generation for payslips, letters, and reports |
| **Linting & Quality** | ESLint `^10.3.0`, `typescript-eslint`, `eslint-plugin-react-hooks` | Code quality and hook rule enforcement |

### 2.2 Alumni Portal (`alumni-frontend/`)

| Layer | Technology / Library | Purpose in CALems |
| :--- | :--- | :--- |
| **Core & Routing** | React `^19.2.7`, React DOM `^19.2.7`, Vite `^8.1.1`, `react-router-dom` `^7.18.1` | Dedicated SPA for separated employees and alumni self-service |
| **API & Auth** | Axios `^1.18.1`, `jwt-decode` `^4.0.0` | Token decoding and authenticated communication with `/api/alumni/*` endpoints |
| **UX & Tooling** | Lucide React `^1.23.0`, `react-toastify` `^11.1.0`, Oxlint `^1.71.0` | Icons, toast notifications, and fast linting |

### 2.3 Mobile Application (`ems_mobile_app/`)

| Layer | Technology / Library | Purpose in CALems |
| :--- | :--- | :--- |
| **Framework** | Flutter / Dart SDK `>=3.0.0 <4.0.0` | Cross-platform Android/iOS client |
| **State & Networking** | `provider` `^6.1.2`, `dio` `^5.7.0` | Reactive state management and HTTP client with interceptors |
| **Storage & Security** | `flutter_secure_storage` `^9.2.2`, `shared_preferences` `^2.3.3` | Encrypted token storage and lightweight local preferences |
| **Device Capabilities & Docs** | `geolocator` `^13.0.2`, `image_picker` `^1.2.3`, `pdf` `^3.11.1`, `printing` `^5.13.2` | GPS attendance check-in/out, receipt/photo capture, mobile PDF rendering/printing |
| **Design System** | `google_fonts` `^6.2.1`, `lucide_icons_flutter` `^3.1.17`, `flutter_svg` `^2.0.17` | Typography, iconography, and vector graphics |

### 2.4 Backend Server (`backend/`)

| Layer | Technology / Library | Purpose in CALems |
| :--- | :--- | :--- |
| **Runtime & Framework** | Node.js (v20 Alpine in Docker / v25 local), Fastify `^5.10.0`, TypeScript `^7.0.2`, `tsx` `^4.23.1` | High-throughput REST API server with schema-validated configuration (`zod` `^4.4.3`) |
| **Security & Auth Middleware** | `@fastify/jwt` `^10.2.1`, `@fastify/helmet` `^13.1.0`, `@fastify/cors` `^11.3.0`, `@fastify/rate-limit` `^11.1.0`, `bcryptjs` `^2.4.3`, `speakeasy` `^2.0.0`, `ua-parser-js` `^2.0.10` | Stateless JWT auth, HTTP security headers, 5000 req/min rate limiting, password hashing, TOTP MFA, and device/session fingerprinting |
| **Database & Real-Time** | Mongoose `^8.3.1` (MongoDB 7.0), Socket.IO `^4.8.3` | Schema modeling, dynamic multi-tenant DB switching, and bi-directional WebSocket events |
| **File Handling & Storage** | `@fastify/multipart` `^10.1.0` (50 MB limit), `@aws-sdk/client-s3` `^3.1110.0`, `@aws-sdk/s3-request-presigner` `^3.1110.0` | Multipart uploads and Cloudflare R2 / AWS S3 presigned media management |
| **Document & Data Processing** | `pdfkit` `^0.19.1`, `pdf-lib` `^1.17.1`, `pdf-parse` `^2.4.5`, `xlsx` `^0.18.5`, `adm-zip` `^0.6.0`, `xml2js` `^0.6.2`, `qrcode` `^1.5.4` | Server-side payslip/appraisal/compliance PDF generation, Excel bulk import/export, archive packaging, XML parsing, and ID card QR generation |
| **Comms, Scheduling & Utilities** | `nodemailer` `^9.0.1`, `twilio` `^6.0.2`, `node-cron` `^4.2.1`, `googleapis` `^182.0.0`, `chess.js` `^1.0.0-beta.8` | Email/SMS delivery, automated background jobs (reminders, compliance monitors), Google Calendar/OAuth integrations, and Fun Zone game validation |
| **Testing** | Vitest `^4.1.10`, `mongodb-memory-server` `^11.2.0` | In-memory MongoDB integration & unit test execution |

### 2.5 AI, Machine Learning, RAG, Vision & Speech Stack

| Capability | Technologies Used | Primary Modules Powered |
| :--- | :--- | :--- |
| **LLM Inference & Reasoning** | `@google/genai` `^2.27.0` (Gemini), `openai` `^7.31.0` (OpenAI / Groq-compatible API) | Lera AI Assistant, Survey Insights & Sentiment, Meeting AI Reports, My Workday RAG, Learning Path Advisor, Policy Q&A |
| **Tabular ML & Forecasting** | Python 3 (`numpy` `2.4.6`, `pandas` `3.0.6`, `scikit-learn` `1.9.1`, `scipy` `1.17.1`, `joblib` `1.6.0`, `cloudpickle` `3.1.2`, `narwhals` `2.27.1`) | Attrition Prediction (`Random Forest` / `Logistic Regression`), Salary Expenditure Forecasting (`LinearRegression`), Overtime & Attendance Anomaly Detection (Z-score & IQR spike detection), and My Workday Predictive Scoring (velocity decay / deadline risk, schedule variance, workload imbalance) |
| **Enterprise RAG Pipelines** | Python & TypeScript custom RAG engines (`employee360_rag.py`, `workdayRag.service.ts`) | Natural-language Q&A over Employee 360 profiles, task context, HR policies, and multi-collection workforce records |
| **Speech & Voice Synthesis** | `node-edge-tts` `^1.2.12`, `@aws-sdk/client-transcribe-streaming` `^3.1161.0` | Lera AI neural Text-to-Speech voice responses and real-time meeting speech-to-text transcription |
| **OCR & Receipt Fraud Detection** | `tesseract.js` `^7.0.0` + Python FastAPI (`fastapi`, `uvicorn`, `pydantic`, `python-multipart`, `requests`) + OpenRouter Vision | Expense bill OCR text extraction, OpenRouter vision-based receipt extraction (`extract_receipt_info`), and deterministic fraud-rule risk scoring (`validate_receipt_data`, `determine_risk_level`) |

### 2.6 Infrastructure, Caching & DevOps

| Layer | Technology | Role in CALems |
| :--- | :--- | :--- |
| **Primary Database** | MongoDB `7.0` (`mongo-express` in dev compose) | Master organization DB + isolated `ems_tenant_*` DBs |
| **Caching Layer** | Redis `7-alpine` + In-Process `responseCache` | Fast response caching, session/rate-limit backing, and mutation-triggered invalidation |
| **Containers & Proxy** | Docker, Docker Compose, multi-stage `node:20-alpine` Dockerfile, Nginx (`infra/nginx-calems.conf`) | Reproducible runtime, reverse proxying (`/calems/`, `/calems/api/`, `/calems/socket.io/`, `/calems/health/`) |
| **CI/CD & Process Manager** | GitHub Actions (`deploy-prod.yml`), SSH deploy, PM2 (`ecosystem.config.js`) | Automated production rollout to VPS (`/var/www/calems`) |

---

## 3. Important Modules & Detailed Explanations

### 3.1 Core HR, Identity & Organization Administration

1. **Authentication, RBAC, MFA & SSO (`auth`, `roles`, `mfa`, `sso`)**
   - *What it does*: Handles tenant-aware user registration, login, password policies, role-based access control (`checkPermissionHook` down to module/action permissions), TOTP multi-factor authentication (`speakeasy` QR enrollment & verification), and cross-app Single Sign-On (including `/api/sso/hungerbox` for OrderNest).
   - *How it works*: Issues JWTs via `@fastify/jwt`, enforces `verifyTokenHook` globally on all non-allowlisted endpoints, tracks login devices/sessions via `ua-parser-js`, and signs short-lived SSO tokens for seamless companion app transitions.

2. **Employee Directory, Org Chart & Bulk Uploads (`employee`, `organization`, `uploads`, `importExport`)**
   - *What it does*: Centralizes employee master profiles, reporting hierarchies (`Organization Chart`), searchable `Company Directory`, branch/location assignments (`location`), and bulk onboarding via Excel/CSV templates.
   - *How it works*: Stores normalized employee records per tenant database, resolves manager/subordinate trees dynamically, and parses uploaded spreadsheets via `xlsx` with validation and rollback reporting.

3. **Onboarding, Exit Form & Alumni Management (`candidate`, `exitForm`, `alumni`)**
   - *What it does*: Covers the full employee lifecycle from pre-boarding candidates to structured offboarding (`Exit Form` with LWD reminder cron jobs) and post-employment self-service (`Alumni Management`).
   - *How it works*: Transitions separated staff into alumni credentials scoped exclusively to the dedicated `alumni-frontend` portal (`/api/alumni/*`), allowing self-service access to separation/settlement records and alumni directory features without accessing internal employee modules.

4. **ID Card Studio (`idCardTemplate`)**
   - *What it does*: Visual template designer and digital virtual ID card generator with scannable verification links (`/api/public/idcard/`, `/api/public/virtual-id/`).
   - *How it works*: Uses **Fabric.js** on the frontend for drag-and-drop badge layout design and `qrcode` / `qrcode.react` for public verification QR codes.

5. **Super Admin & Multi-Tenant Governance (`superadmin`, `organizationSettings`, `menu`)**
   - *What it does*: Platform-level control plane for creating/updating organizations, managing SaaS subscriptions, toggling per-tenant licensed modules (`getOrgModules` / `updateOrgModules`), and handling free-trial/demo/contact leads.
   - *How it works*: Operates against the global `ems_new` registry and pushes feature flags down to the frontend `modulesRegistry` and sidebar/menu configuration.

---

### 3.2 Time, Attendance & Workplace Presence

6. **Attendance & Regularization (`attendance`)**
   - *What it does*: Tracks daily check-in/check-out punches, attendance summaries, calendar views, late/early flags, LOP summaries, and employee regularization requests.
   - *How it works*: Integrates GPS coordinates from web/Flutter `geolocator`, calculates worked hours against shift schedules, and feeds anomaly models in HR Workspace.

7. **Office360 (`office360`)**
   - *What it does*: Hybrid workplace command center tracking real-time office vs. remote presence (`Live Presence`), biometric/virtual `Swipe History`, `WFO Compliance` percentages, workspace desk booking (`/book-workspace`), and active `Login Activity` sessions.
   - *How it works*: Aggregates check-in events and active login sessions per tenant/branch into monthly compliance dashboards and per-employee timelines.

8. **Leave Tracker & Leave Settings (`leave`, `leaveSettings`)**
   - *What it does*: Manages leave policies, accrual balances, leave applications, manager approvals, cancellation requests, and regional holiday calendars.
   - *How it works*: Configurable per organization via `leaveSettings` with automated balance ledger updates and payroll LOP synchronization.

9. **Shift Management (`shifts`)**
   - *What it does*: Configures rotating/fixed shift rosters, shift access requests, overtime calculation rules, and shift allowances (`Calendar`, `Work Requests`, `Shift Access`, `Settings`).
   - *How it works*: Links shift definitions directly to attendance evaluation windows and payroll overtime payouts.

10. **Projects & Time Tracker (`project`, `timesheet`, `dailyPlan`)**
    - *What it does*: Manages project creation, employee allocations, task tracking, daily/weekly timesheets, pending manager approvals, and personal `Daily Planner` task checklists.
    - *How it works*: Ties logged billable/non-billable hours to project budgets and feeds directly into **My Workday** workload scoring.

---

### 3.3 Payroll, Statutory Compliance, Benefits & Expenses

11. **Payroll & Statutory Compliance (`payroll`, `compliance`)**
    - *What it does*: End-to-end salary runs (preview, bulk generation, submit/approve/reject/modify state machine), payslip PDF distribution, transport deductions, statutory settings, and automated **Compliance Monitoring**.
    - *How it works*: `payroll.routes.ts` orchestrates salary calculations and PDF generation (`pdfkit` / `jspdf`). `compliance` continuously monitors government statutory sources on a scheduler (`compliance/monitor/run`), detects `ruleMismatches` against active payroll rules, versions rules (`ruleKey/versions`), and routes changes through HR approval (`approveMismatch`).

12. **Insurance & Loans (`insurance`, `loan`)**
    - *What it does*: Administers corporate group insurance policies, renewals, dependent enrollments, reimbursement/cashless claims tracking, and employee salary advance / loan applications with EMI repayment schedules.
    - *How it works*: Tracks claim status workflows and auto-syncs active loan EMI deductions into monthly payroll runs.

13. **Travel & Expense with Automated Bill Deduction & Fraud Detection (`travel`, `expense`, `fraud-detection/`)**
    - *What it does*: Supports corporate flight and bus search/booking (`travel`), travel requests, expense claim submission, and automated **receipt bill deduction / fraud verification**.
    - *How it works*: Uploaded receipt images/PDFs undergo OCR via **`tesseract.js`** and are analyzed by the Python **FastAPI Fraud Detection microservice** (`fraud-detection/main.py` & `analyzer.py`), which invokes OpenRouter vision (`extract_receipt_info`) to parse receipt fields and executes deterministic rule checks (`validate_receipt_data`, `determine_risk_level`) to compute `risk_score`, `risk_level`, `requires_review`, and anomaly `indicators`.

---

### 3.4 Performance, Goals, Careers & Learning

14. **Performance Appraisals & Goal Master (`performance`, `goalMaster`)**
    - *What it does*: Full appraisal cycle management (goal masters, attribute masters, cycle setup, self-review draft/submit, manager review, resync, score calculation, and published appraisal/increment PDF letters).
    - *How it works*: Supports multi-source feedback tied to projects and goals, computing weighted appraisal scores and generating signed PDF letters (`/letter-pdf`).

15. **Career Path, Mentorship & Internal Opportunities (`mentorship`, `modulesRegistry`)**
    - *What it does*: Connects employees with internal mentors (`Mentorship Program`), showcases internal job postings (`Internal Opportunities`), and visualizes role progression (`Career Path`).

16. **Learning Management & AI Learning Recommendations (`learning`, `developmentAdvisor`)**
    - *What it does*: Delivers structured training catalogs (`My Learnings`), tracks course completion, identifies skill gaps from appraisal/project history, and recommends targeted courses (including curated YouTube learning tracks).
    - *How it works*: Combines `learningRecommendation.service.ts`, `youtubeCourse.service.ts`, and `developmentAdvisor.service.ts` with LLM reasoning (Gemini/OpenAI) to match employee goals and performance gaps to personalized upskilling paths.

---

### 3.5 AI & Predictive HR Workspace (`HRWorkspace`, `lera`, `myWorkday`, `employee360`, `aiAnalytics`, `attritionPrediction`)

CALems embeds an extensive AI & ML suite under **HR Workspace** and **Lera AI**:

17. **Lera AI Assistant & Live Meeting Intelligence (`lera`, `meeting`)**
    - *What it does*: Conversational multi-turn AI assistant for employees and HR supporting voice responses (`TTS`), plus **Live Meeting Intelligence** with consent tracking, live transcription, structured AI meeting reports (summary, action items, key decisions), human approval, and downloadable PDF minutes.
    - *How it works*: Uses `@google/genai` and `openai` (Groq/OpenAI) for reasoning/summarization, **`node-edge-tts`** for neural speech synthesis (`/api/lera/tts`), and **`@aws-sdk/client-transcribe-streaming`** for real-time transcript streaming.

18. **My Workday AI Hub (`myWorkday`)**
    - *What it does*: Unified daily productivity cockpit aggregating tasks from projects, daily plans, surveys, appraisals, offboarding, tickets, and compliance—augmented with AI priority ranking, overload alerts, smart task recommendations, and natural-language Q&A.
    - *How it works*: Combines `workdayRecommendation.engine.ts`, `workdayRag.service.ts` (context-grounded RAG Q&A), and Python `workday_predictor.py` (`compute_task_risks`, deadline risk via velocity decay scoring, project delay indicators, workload imbalance, potential blockers, and resource requirements).

19. **Employee 360 RAG (`employee360`)**
    - *What it does*: Unified 360-degree employee intelligence view allowing HR/managers to ask natural-language questions across an employee's attendance, performance, leaves, payroll, engagement, and project records.
    - *How it works*: `employee360RagBridge.ts` bridges Fastify TypeScript requests to Python `employee360_rag.py`, indexing cross-module employee context for grounded LLM synthesis.

20. **Attendance, Overtime, Salary & Anomaly Analytics (`aiAnalytics` + `analytics_engine.py`)**
    - *What it does*: Surfaces departmental absenteeism and attendance anomaly classifications, overtime statistical spikes, and multi-month payroll expenditure forecasts.
    - *How it works*: Python `analytics_engine.py` uses `pandas`, `numpy`, and `scikit-learn` (`LinearRegression` for `run_salary_prediction`, Z-score & statistical IQR spike detection for overtime anomalies, and smart attendance anomaly pattern classification), exposed via `aiAnalytics.service.ts` and visualized with Recharts.

21. **Attrition Prediction Engine (`attritionPrediction` + `attrition_engine.py`)**
    - *What it does*: Scores active employees on attrition risk using evidence-based database signals (attendance/absenteeism, leave history, salary brackets, appraisal scores/ratings, goal completion, skill gaps, learning progress, and career progression).
    - *How it works*: Python `attrition_engine.py` evaluates `scikit-learn` **Random Forest / Logistic Regression** models over validated numerical/categorical HR features (guarded against data leakage), returning calibrated probabilities and descriptive career insights via `attritionPrediction.service.ts`.

22. **Compensation & Benefits Intelligence (`compensationAnalysis`)**
    - *What it does*: Benchmarks internal pay bands, identifies pay parity gaps, analyzes compensation structures across departments, and supports compensation review modeling.
    - *How it works*: `compensationAnalysis.service.ts` combines MongoDB aggregation pipelines across payroll and employee compensation records with AI-assisted commentary.

23. **Employee Engagement Surveys & AI Sentiment (`engagement` + `surveyAiAnalytics.service.ts`)**
    - *What it does*: Full survey builder (ratings, scales, MCQs, open text), anonymous/identified response collection, engagement dashboards, and AI thematic/sentiment breakdown across employee comments.
    - *How it works*: Calculates engagement metrics per department/question and passes qualitative feedback batches through LLM sentiment classification and executive summary generation (`surveyAiAnalytics.service.ts`).

---

### 3.6 Workflows, Service Desk, Collaboration & Workplace Culture

24. **Workflow Studio & Approval Center (`workflowStudio`, `workflow`, `approval`)**
    - *What it does*: No-code **visual workflow builder** allowing admins to design automated approval chains, conditional branching, webhook triggers (`/api/webhooks/trigger/:tenantId/:workflowId`), versioned publishing, execution logs, and a template marketplace, paired with a unified employee/manager **Approval Center**.
    - *How it works*: Powered on the frontend by **`@xyflow/react` (React Flow)** graph canvas and executed asynchronously in the backend with HMAC-verified webhook triggers and version snapshots.

25. **IT & HR Helpdesk (`helpdesk`, `ticketTransfer`)**
    - *What it does*: Enterprise ticketing system with SLA policies, multi-category routing, agent dashboards, FAQ Knowledge Base, ticket transfers, ticket merging, watchers, star ratings, and workflow-linked approvals.
    - *How it works*: Routes tickets to designated agents/queues, tracks SLA timers, and connects approvals cleanly to Workflow Studio executions.

26. **Files, Policies & Audit Ledger (`file`, `policy`, `audit`, `history`)**
    - *What it does*: Cloud document vault (`My Files`, `Shared with Me`, `Favorites`), versioned corporate `Policies` with employee acknowledgment tracking, and an immutable enterprise `Audit` trail.
    - *How it works*: Streams files to/from Cloudflare R2 / AWS S3 via presigned URLs (`@aws-sdk/s3-request-presigner`), while `autoAuditMutationHook` logs who changed what, when, from which IP/User-Agent, and in which tenant.

27. **Real-Time Messaging, Channels & Groups (`message`, `channels`, `groups`)**
    - *What it does*: Direct 1:1 chat, department/project Channels, and Interest Groups for workplace communication.
    - *How it works*: Backed by **Socket.IO 4** rooms scoped per tenant and real-time push notifications (`notification`).

28. **Workplace Culture & Engagement Suites (`announcement`, `ceoCorner`, `companyEvent`, `galleryAlbum`, `employeeSpotlight`, `idea`, `funzone`, `technicalChallenges`, `note`)**
    - *What it does*:
      - **Company Articles & CEO Corner**: Executive communications and company news feeds.
      - **Appreciation Wall & Employee Spotlight**: Peer recognition badges and high-performer spotlights.
      - **Idea Box & Technical Challenges**: Innovation submission portal and internal coding/technical challenges.
      - **Company Events & Gallery**: Event RSVPs and photo albums.
      - **Fun Zone**: Interactive workplace quizzes and live chess matches (`react-chessboard` + server-side move validation via `chess.js`).
      - **Notes**: Personal markdown/rich-text scratchpads.

29. **Enterprise Data Migration Suite (`modules/migration/*`)**
    - *What it does*: Specialized 12-route migration framework (`intelligence`, `validation`, `mapping`, `transformation`, `blueprint`, `simulation`, `impact`, `execution`, `recovery`, `queue`, `export`, `monitoring`) for safely onboarding legacy HRMS datasets into CALems.
    - *How it works*: Guides admins through schema mapping, dry-run simulation, impact analysis, queued batch execution, and point-in-time recovery.

---

## 4. API Design & Operational Highlights

- **Dual-Version Routing**: Every domain exposes both `/api/<module>` and `/api/v2/<module>` endpoints for seamless backward compatibility across web, mobile, and alumni clients.
- **Health & Observability**: Kubernetes/Docker-ready `/health/liveness`, `/health/readiness` (verifying live MongoDB state), and `/api/health` (returning uptime and memory telemetry).
- **Automated Background Jobs (`node-cron`)**: Scheduled reminders for Last Working Day (LWD) exit forms, attendance reconciliations, and statutory government compliance checks.
- **Global CORS Image Proxy (`/api/proxy-image`)**: Prevents broken external avatars/logos on PDF exports (`jsPDF` / canvas) by securely proxying remote images server-side with timeouts and cache headers.
