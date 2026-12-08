# CALProjects — Technical Architecture, Modules & Credentials Reference

**Document Version:** 1.0  
**Project:** CALProjects (Industrial Analytics & Project Command Center)  
**Production URL:** `https://caldimproducts.com/calproject`  
**API Base URL (Production):** `https://caldimproducts.com/calproject/api`  

---

## 1. Detailed Tech Stack

### 1.1 Frontend Stack (`frontend/package.json`)
| Layer | Technology / Library | Version | Purpose |
| :--- | :--- | :--- | :--- |
| **Core Framework** | React & React DOM | `18.3.1` | Component-based SPA UI with `React.lazy` code splitting |
| **Build Tool** | Vite | `5.0.0` | Fast HMR dev server and production bundling (`dist/`) |
| **Routing** | React Router DOM | `6.30.3` | Client-side routing under `basename="/calproject"` |
| **State Management** | Redux Toolkit + React Redux | `2.11.2` / `9.2.0` | Global auth, branding, navigation, and exchange rate state |
| **Server State & HTTP** | TanStack React Query + Axios | `5.100.10` / `1.13.4` | Cached API queries, health checks, and token interceptors |
| **Styling & UI** | Tailwind CSS + Radix UI | `4.2.2` | Utility-first styling, accessible dialogs, popovers, dropdowns |
| **Icons & Feedback** | Lucide React, React Icons, Sonner, React Hot Toast | `0.562.0` / `2.0.1` | Consistent iconography and non-blocking toast notifications |
| **Charts & Visualization** | Apache ECharts (`echarts-for-react`) & Recharts | `6.0.0` / `3.8.1` | Configurable executive KPI charts, variance & risk plots |
| **Spreadsheet & DnD** | Handsontable (`@handsontable/react`) & `@hello-pangea/dnd` | `16.2.0` / `18.0.1` | Excel-like in-browser tracker grids and drag-and-drop |
| **Motion & Media** | Framer Motion, GSAP, DotLottie, Voice Recorder | `12.38.0` / `3.12.5` | UI transitions, Lottie empty/error states, audio recording |
| **Export Engine** | `jspdf`, `jspdf-autotable`, `@react-pdf/renderer`, `pptxgenjs`, `xlsx`, `html2canvas-pro` | `4.2.0` / `4.0.1` / `0.18.5` | One-click PDF, PowerPoint (`.pptx`), and Excel (`.xlsx`) exports |

### 1.2 Backend Stack (`backend/requirements.txt`)
| Layer | Technology / Library | Version | Purpose |
| :--- | :--- | :--- | :--- |
| **API Framework** | FastAPI + Starlette | `0.135.1` / `0.52.1` | High-performance async REST & WebSocket API |
| **ASGI Server** | Uvicorn (`httptools`, `watchfiles`) | `0.41.0` | Production ASGI worker serving on port `8101` |
| **ORM & Validation** | SQLAlchemy + Pydantic | `2.0.48` / `2.12.5` | Relational data modeling, migrations, and request schemas |
| **Database Drivers** | `psycopg2-binary` & `asyncpg` | `2.9.11` / `0.31.0` | PostgreSQL connectivity (Supabase cloud pooler & local) |
| **Auth & Security** | `python-jose`, `passlib`, `argon2-cffi`, `slowapi`, `secure` | `3.5.0` / `25.1.0` / `0.1.9` | HS256 JWT auth, Argon2 password hashing, rate limiting, security headers |
| **AI & Data Processing** | OpenAI SDK, Pandas, NumPy, OpenPyXL | `2.34.0` / `3.0.1` / `2.4.3` | LLM meeting parsing, anomaly/risk scoring, Excel ingestion |
| **Background Jobs & Cache** | APScheduler & Redis | `3.11.2` / `8.0.0` | Scheduled report delivery and caching |
| **Real-Time & Integrations** | WebSockets, `httpx`, `requests` | `16.0` / `0.28.1` | Live notifications, Google/Zoom OAuth, Zoho SMTP, MS Teams |

### 1.3 Infrastructure, CI/CD & Testing
| Layer | Technology | Configuration File(s) | Purpose |
| :--- | :--- | :--- | :--- |
| **Database** | PostgreSQL (Supabase Cloud Pooler / Local) | `backend/app/core/config.py`, `backend/.env` | Primary relational store (`DB_TYPE=cloud` in production) |
| **Process Manager** | PM2 | `ecosystem.config.js`, `deploy.sh` | Runs `calprojects-frontend` (`serve` on `:8100`) & `calprojects-backend` (`uvicorn` on `:8101`) |
| **Reverse Proxy** | Nginx | `nginx.conf.example` | Routes `/calproject/` → `:8100` and `/calproject/api/` → `:8101` with WebSocket upgrade |
| **CI/CD Pipeline** | GitHub Actions (`appleboy/ssh-action@v1.0.3`) | `.github/workflows/deploy.yml` | Auto-deploys `main` branch to `/home/caldim/CALProjects` on Ubuntu VPS |
| **Containerization** | Docker & Docker Compose | `docker-compose.yml`, `Dockerfile` | Optional containerized deployment |
| **Automated Testing** | Playwright (`@playwright/test` `1.48.0`) & Pytest (`9.0.3`) | `package.json`, `backend/tests/` | End-to-end UI, API, security, and regression test suites |

---

## 2. Important Modules & Explanations

### Module 1: Authentication, RBAC & Session Security
- **Backend:** `app/api/auth.py`, `app/api/roles.py`, `app/api/application_access.py`, `app/services/password_reset_service.py`, `app/core/security.py`, `app/models/user_session.py`
- **Frontend:** `pages/LoginPage.jsx`, `components/PrivateRoute.jsx`, `hooks/useInactivityTimeout.js`, `store/slices/authSlice.js`
- **Explanation:** Manages JWT-based login (access + refresh tokens), Argon2 password hashing, role-based access control (Super Admin, Head, Project Manager, Team Lead, Finance), module-level permissions (`Dashboard`, `MOM`, `Employee Master`, `Project Master`, `Department Master`, `Upload Trackers`, `Budget Upload`, `Settings`), password reset workflows, and automatic 30-minute inactivity logout.

### Module 2: Executive & Project Dashboards
- **Backend:** `app/api/dashboard_api.py`, `app/services/dashboard_service.py`
- **Frontend:** `pages/VPProjectDashboard.jsx`, `pages/ProjectDashboard.jsx`, `pages/Dashboard.jsx`, `pages/WorkspaceDashboard.jsx`, `components/dashboard/ConfigureDashboardModal.jsx`, `components/dashboard/AxesConfigPopover.jsx`, `components/dashboard/ChartMoreMenu.jsx`
- **Explanation:** Provides real-time portfolio health, milestone completion, budget burn, and risk visualizations powered by Apache ECharts and Recharts. Users can dynamically configure chart axes, widgets, and export live views to PDF and PowerPoint (`.pptx`).

### Module 3: Project Master, WBS Milestones & Critical Path
- **Backend:** `app/api/project.py`, `app/api/project_milestone.py`, `app/services/project_milestone_service.py`, `app/api/project_sub_category.py`, `app/api/project_team.py`, `app/api/project_cft_member.py`
- **Frontend:** `pages/Masters/ProjectMaster.jsx`, `pages/ProjectDetail.jsx`
- **Explanation:** Central registry for industrial programs (e.g., `PRJ-001`, `PRJ-003`, `PRJ-101`). Tracks Work Breakdown Structure (WBS) milestones, task dependencies, baselines, follow-ups, Cross-Functional Teams (CFT), subcategories, and critical-path schedule float.

### Module 4: Automotive 5-Gate Stage-Gate Governance
- **Backend:** `app/api/gateway_api.py`, `app/models/gateway.py`, `scripts/seed_gateway.py`
- **Frontend:** `pages/modules/GovernancePage.jsx`
- **Explanation:** Enforces structured five-gate review governance (`kickoff`, `design`, `gen1`, pilot, launch) with deliverable checklists, G/Y/R counts, maturity percentages, deviation documents, QA review notes, and formal sign-off tracking.

### Module 5: Budget Control & Multi-Currency Management
- **Backend:** `app/api/budget.py`, `app/api/currency.py`, `app/models/budget.py`
- **Frontend:** `pages/Masters/BudgetMaster.jsx`, `pages/Budget/BudgetSummaryView.jsx`, `pages/modules/BudgetPage.jsx`
- **Explanation:** Tracks approved budgets vs. actual spend and commitments across projects and departments. Supports multi-currency conversion via live exchange rates cached in Redux/React Query and flags budget variances.

### Module 6: Two-Way Spreadsheet & Part/BOM Tracker Sync
- **Backend:** `app/api/tracker_api.py`, `app/services/tracker_service.py`, `app/api/upload_tracker.py`, `app/api/datasets.py`, `app/api/part_api.py`
- **Frontend:** `pages/Trackers/UploadTrackers.jsx`, `pages/Trackers/CreateTracker.jsx`
- **Explanation:** Combines an in-browser Handsontable spreadsheet grid with automated `.xlsx`/`.csv` ingestion (`openpyxl` / `pandas`). Validates missing fields, logs import errors (`ImportError` model), manages Part Master & Bill of Materials (BOM), and syncs tracker updates directly to project dashboards.

### Module 7: Audio-to-Action Meetings & Minutes of Meeting (MoM)
- **Backend:** `app/api/meetings.py`, `app/routers/mom.py`, `app/services/mom_parser.py`, `app/api/transcribe.py`, `app/api/transcript.py`, `app/services/meeting_creators.py`, `app/services/teams_meeting.py`
- **Frontend:** `pages/mom/MOMModule.jsx`, `pages/mom/MeetingCapturePage.jsx`, `pages/mom/MOMViewPage.jsx`, `pages/mom/TranscriptViewer.jsx`, `pages/mom/ScheduleMeetingPremiumPage.jsx`, `pages/mom/SavedMOMsPage.jsx`, `pages/calendar/CalendarPage.jsx`
- **Explanation:** Enables recording or uploading meeting audio, transcribing speech, and using LLM parsing (`mom_parser.py`) to extract structured Minutes of Meeting, decisions, and assigned action items with owners and due dates. Integrates with Google, Zoom, and Microsoft Teams calendars.

### Module 8: Issue Tracking, Quality Validation (PPAP) & Customer Feedback
- **Backend:** `app/api/issues.py`, `app/services/issue_service.py`, `app/api/validation_api.py`, `app/services/validation_service.py`, `app/api/quality_api.py`, `app/services/quality_service.py`, `app/api/customer_feedback_api.py`
- **Frontend:** `components/issues/`, `components/project/`, `components/customer/`
- **Explanation:** Manages engineering/production issues with root causes, escalations, and comments; tracks PPAP stages, DV results, validation checklists, line quality metrics, defects, and customer complaint sentiment analysis.

### Module 9: AI Insights, Predictive Risk, Anomaly Detection & Assistant
- **Backend:** `app/api/predictions_api.py`, `app/api/risks_api.py`, `app/services/risk_engine.py`, `app/services/risk_prediction_service.py`, `app/services/schedule_prediction_service.py`, `app/api/anomalies_api.py`, `app/services/cost_anomaly_service.py`, `app/services/failure_pattern_service.py`, `app/api/recommendations_api.py`, `app/services/llm_service.py`, `app/api/chats.py`, `app/api/mcp_server.py`
- **Frontend:** `pages/AgentView.jsx`, `components/risk/`
- **Explanation:** Surfaces predictive delay and defect scores, cost anomalies, failure patterns, and natural-language AI recommendations. Includes an interactive AI chat assistant and Model Context Protocol (MCP) server endpoints (`mcp_server.py`, `mcp_server_stdio.py`).

### Module 10: Organization Masters, Audit Logging, Notifications & Scheduled Reports
- **Backend:** `app/api/employees.py`, `app/api/departments.py`, `app/api/settings.py`, `app/api/audit_logs.py`, `app/api/notifications.py`, `app/api/websockets.py`, `app/api/report_schedule_api.py`, `app/services/scheduler_service.py`, `app/api/email.py`
- **Frontend:** `pages/Masters/EmployeeMaster.jsx`, `pages/Settings/SystemSettings.jsx`
- **Explanation:** Manages employee/department records, white-label branding settings, immutable audit logs, real-time WebSocket notifications, and automated APScheduler report emails via Zoho SMTP.

---

## 3. Project & VPS Credentials Reference

### 3.1 VPS & Deployment Credentials
> **Important Note on VPS Secrets:** The VPS SSH host IP and SSH password/key are **not** stored in plaintext in the repository; they are injected at deploy time via GitHub Actions Secrets.

| Item | Value / Source | Reference File |
| :--- | :--- | :--- |
| **VPS OS & Path** | Ubuntu VPS — `/home/caldim/CALProjects` | `PM2_VPS_Deployment_SOP.md` |
| **VPS Username (`VPS_USERNAME`)** | `caldim` | `PM2_VPS_Deployment_SOP.md` (line 41) |
| **VPS Host (`VPS_HOST`)** | Stored in GitHub Actions Secret `${{ secrets.VPS_HOST }}` *(not in repo)* | `.github/workflows/deploy.yml` |
| **VPS Password / Key (`VPS_PASSWORD`)** | Stored in GitHub Actions Secret `${{ secrets.VPS_PASSWORD }}` *(not in repo)* | `.github/workflows/deploy.yml` |
| **PM2 Processes** | `calprojects-frontend` (port `8100`), `calprojects-backend` (port `8101`) | `ecosystem.config.js` |
| **Production URL** | `https://caldimproducts.com/calproject` | `backend/.env`, `frontend/.env.production` |
| **Production API URL** | `https://caldimproducts.com/calproject/api` | `frontend/.env.production` |

### 3.2 Application Login Credentials (Seeded Accounts)
Defined in `backend/app/scripts/create_super_admin.py` and `backend/app/scripts/seed_master.py`. All seeded accounts share the default password **`Caldim@2026`**:

| Employee ID | Name | Email | Role | Department |
| :--- | :--- | :--- | :--- | :--- |
| `SA001` | Super Admin | `superadmin@caldim.com` | Super Admin | IT Administration |
| `EMP-101` | Rajesh Verma | `rajesh.verma@caldim.com` | Head | R&D / Simulation |
| `EMP-102` | Amit Sharma | `amit.sharma@caldim.com` | Project Manager | Product Management |
| `EMP-103` | Arjun Mehta | `arjun.mehta@caldim.com` | Team Lead | Engineering |
| `EMP-104` | Suresh Patil | `suresh.patil@caldim.com` | Head | Operations |
| `EMP-105` | Dr. K. Ramanathan | `k.ramanathan@caldim.com` | Project Manager | Engineering |
| `EMP-106` | Neha Gupta | `neha.gupta@caldim.com` | Team Lead | R&D / Simulation |
| `EMP-107` | Vikram Singh | `vikram.singh@caldim.com` | Team Lead | Procurement / Purchase |
| `EMP-108` | Ananya Sharma | `ananya.sharma@caldim.com` | Team Lead | Mechatronics |
| `EMP-109` | Kunal Sen | `kunal.sen@caldim.com` | Team Lead | Quality Assurance |
| `EMP-110` | Pradeep Kumar | `pradeep.kumar@caldim.com` | Project Manager | Product Management |
| `EMP-111` | Priya Nair | `priya.nair@caldim.com` | Finance | Finance |

### 3.3 Database, SMTP & Integration Credentials (`backend/.env`)
| Service | Key / Endpoint | Configured Value (from `backend/.env`) |
| :--- | :--- | :--- |
| **Cloud DB (Supabase Pooler)** | `DB_TYPE=cloud` / `DATABASE_URL` | `postgresql://postgres.bgxojiuuchfndhdubneq:Caldim%402026@aws-1-ap-south-1.pooler.supabase.com:6543/postgres` |
| **Local DB Fallback** | `DB_HOST` / `DB_PORT` / `DB_NAME` / `DB_USER` / `DB_PASSWORD` | `localhost:5432` / `dashboard_app` / `postgres` / `Caldim@2026` |
| **JWT Auth** | `JWT_SECRET` / `JWT_ALGORITHM` / `JWT_EXPIRE_MINUTES` | `change-this-secret` / `HS256` / `1440` (`REFRESH_TOKEN_DAYS=7`) |
| **SMTP Email (Zoho)** | `SMTP_HOST` / `SMTP_PORT` / `SMTP_USER` / `SMTP_PASS` | `smtp.zoho.com:587` / `support@caldimengg.in` / `gVKWQtqwxkkc` |
| **Google OAuth** | `GOOGLE_CLIENT_ID` / `GOOGLE_CLIENT_SECRET` | `56566861545-mdqg97mpdnl29sd957g8lp3mtiajq2rd.apps.googleusercontent.com` / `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` |
| **Zoom OAuth** | `ZOOM_CLIENT_ID` / `ZOOM_CLIENT_SECRET` | `qcPqcgUyRC6PzVXoZ3q32A` / `dsTrK5E6H2b4ja0UPBa6sAM7XVX8zoqE` |
| **AI / LLM (OpenRouter)** | `OPENAI_API_KEY` | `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` |
| **Frontend API (Local)** | `frontend/.env` → `VITE_API_BASE_URL` | `http://localhost:8000/api` |
| **Frontend API (Prod)** | `frontend/.env.production` → `VITE_API_BASE_URL` | `https://caldimproducts.com/calproject/api` |
