# CAL Asset Management — Enterprise Material Handling & Asset Lifecycle System — Tech Stack & Modules Reference Guide

**Version:** 1.0  
**Scope:** Full-Stack Architecture, Technology Stack, and Module-by-Module Functional & Technical Reference  
**Scale Snapshot (Verified from Codebase):** 19 Mongoose/MongoDB Models · 21 Express Route Modules (119 Endpoints) · 34 React Router Routes (79 Page JSX Modules) · Graph-Driven Workflow Engine + ClamAV Upload Pipeline + 5 Automated Cron Jobs

---

## 1. Executive Architecture Overview

**CAL Asset Management** is an enterprise-grade **Material Handling (MH) & Asset Lifecycle Management Platform** engineered for manufacturing operations, plant engineering teams, design reviewers, procurement managers, and facility administrators. It unifies the end-to-end industrial asset lifecycle—from public telemetry showcase and MH request intake to graph-driven multi-tier approvals, rule-based lead time estimation, CAD design validation with SOP checklist scoring and ClamAV malware scanning, vendor QCD scoring and capacity loading, project milestone Gantt tracking, physical asset registration with sign-off archival, and scheduled executive reporting.

### Architectural Pattern
- **Frontend:** Interactive Single-Page Application built with **React 19** (`Vite 5`, `React Router DOM v7` with configurable subdirectory `VITE_BASE_URL` routing) combining **Redux Toolkit** (6 domain slices) and **React Context** (`AuthContext.jsx`), styled with **Tailwind CSS v4** and **Ant Design v6**, featuring **AG Grid Community v35**, **React Data Grid v7**, **React Flow (`@xyflow/react`)**, **Chart.js v4**, **Gantt Task React**, **Framer Motion v12**, and client-side **jsPDF / SheetJS (`xlsx`) / PptxGenJS** export engines.
- **Backend:** Modular **Node.js / Express 5** REST API (`backend/server.js`) backed by **MongoDB** via **Mongoose v9** (`backend/config/db.js`, including an automatic `mongodb-memory-server` fallback with baseline user seeding when no Atlas URI is present), **Multer v2** multipart disk storage, **Nodemailer v7** SMTP automation, and **5 `node-cron` background schedulers** (`alertCron.js`, `workflowEscalationCron.js`, `workflowNotificationCron.js`, `fileCleanupCron.js`, `reportScheduler.js`).
- **Security, RBAC & File Validation:** Every protected request and document upload passes through layered enforcement:
  1. **CORS Origin Allow-Listing & Cookie/JSON Parsing (`server.js`):** Credentialed origin checks for local/production hosts, `cookie-parser`, and `express.json()`.
  2. **Dual-Token JWT Authentication (`authMiddleware.js`, `authController.js`):** 15-minute `Bearer` access tokens (`JWT_SECRET`) paired with 7-day `HttpOnly`, `SameSite=strict` refresh cookies (`jwt_refresh`, `JWT_REFRESH_SECRET`), `bcryptjs` password hashing, SHA-256 hashed 15-minute reset tokens, `UserActivity` session tracking, and a 10-minute frontend inactivity auto-logout guard (`InactivityTracker.jsx`).
  3. **Permission & Role RBAC (`UserModel.js`, `RoleModel.js`):** Granular 18-key boolean permission matrix (`ROLE_PERMISSIONS`) auto-synchronized on save/update via Mongoose middleware hooks across 7 core roles (`Admin`, `Requester`, `L1 Approver`, `Plant Engineer`, `Designer`, `Checker`, `Final Approver`) plus dynamically extensible custom roles (`Role`).
  4. **5-Stage Secure Upload & Virus Scanning Pipeline (`secureUploadMiddleware.js` + `virusScanner.js`):** Enforces 15 MB Multer size limits → temporary `/uploads/quarantine` staging → `file-type` binary magic-number verification (blocking executables while permitting CAD `.stp`/`.step`/`.igs`/`.iges`/`.dwg`/`.dxf`, `.pdf`, and images) → local **ClamAV** daemon (`clamscan` on `127.0.0.1:3310` with local binary & EICAR-aware development fallback) → atomic move to permanent `/uploads/DesignDocuments`.
  5. **Centralized Error Redaction (`errorMiddleware.js`):** Standardized `notFound` and `errorHandler` middleware masking stack traces in production.
- **Workflow Engine & Analytics Layer:** Versioned **Graph-Driven Workflow Engine** (`backend/services/workflowEngine.js`) executing `WorkflowDefinition` DAGs authored in **Workflow Studio** (`@xyflow/react`) across 8 node types (`TRIGGER`, `LOGIC`, `ROUTING`, `HUMAN_TASK`, `ACTION`, `COMMUNICATION`, `SLA`, `END`), paired with **Rule-Based Lead Time Estimation** (`leadTimeService.js`) consulting `LeadTimeMaster` & `DesignLibrary` similarity matches, **Checker SOP Scoring** (`sopScoringService.js`), and **Vendor QCD Performance Scoring** (`0.4×QSR + 0.3×Cost + 0.3×Delivery`).

---

## 2. Detailed Technology Stack

### 2.1 Frontend Stack (`frontend/package.json`)

| Layer | Technology / Package | Version | Purpose |
| :--- | :--- | :--- | :--- |
| **Core Framework** | `react`, `react-dom`, `vite`, `@vitejs/plugin-react` | `^19.2.0` / `^5.4.11` / `^4.3.4` | React 19 SPA with Vite bundling, single-vendor chunking, and configurable `VITE_BASE_URL` |
| **Routing & HTTP** | `react-router-dom`, `axios` | `^7.10.1` / `^1.13.2` | 34-route SPA navigation, JWT Bearer + silent 14-min refresh interceptors (`axiosConfig.js`, `AuthContext.jsx`) |
| **State Management** | `@reduxjs/toolkit`, `react-redux`, React Context | `^2.11.1` / `^9.2.0` | 6 domain slices (`assetRequests`, `vendors`, `vendorScoring`, `vendorLoading`, `employees`, `mhDevelopmentTracker`) + `AuthContext` |
| **UI Component Kits** | `antd`, `lucide-react`, `react-hot-toast` | `^6.1.0` / `^0.556.0` / `^2.6.0` | Ant Design forms, modals, calendar, selects, iconography, and toast notifications |
| **CSS & Styling** | `tailwindcss`, `@tailwindcss/postcss`, `autoprefixer`, `sass`, `clsx`, `tailwind-merge` | `^4.1.17` / `^10.4.22` / `^1.95.1` / `^2.1.1` / `^3.4.0` | Utility-first styling, custom sidebar/grid theme tokens, and class merging |
| **Enterprise Data Grids** | `ag-grid-community`, `ag-grid-react`, `react-data-grid` | `^35.0.1` / `^7.0.0-beta.59` | High-density grids with frozen columns/rows (`FrozenRowsDataGrid.jsx`), custom column filters, and live theming (`ColumnCustomizer.jsx`) |
| **Workflow & Gantt UI** | `@xyflow/react`, `gantt-task-react`, `@hello-pangea/dnd` | `^12.11.2` / `^0.3.9` / `^18.0.1` | Drag-and-drop node-graph Workflow Studio, interactive project milestone Gantt timelines, and Kanban/DnD support |
| **Charts & Metrics** | `chart.js`, `react-chartjs-2`, `react-circular-progressbar`, `react-countup` | `^4.5.1` / `^5.3.1` / `^2.2.0` / `^6.5.3` | Trend lines, donut distributions, department load bars, QCD performance charts, and animated KPI counters |
| **Motion & Viewport** | `framer-motion`, `react-intersection-observer` | `^12.34.0` / `^10.0.3` | Page transitions, animated KPI drawers, and scroll-triggered landing portal sections |
| **Client Exports & PDF** | `jspdf`, `jspdf-autotable`, `pptxgenjs`, `xlsx`, `puppeteer` | `^4.1.0` / `^5.0.2` / `^4.0.1` / `^0.18.5` / `^20.9.0` | Multi-page PDF analytics (`exportUtils.js`), Excel audit/data workbooks, 16:9 executive PPTX decks (`pptGenerator.js`) |
| **Linting & Quality** | `eslint`, `@eslint/js`, `eslint-plugin-react-hooks`, `eslint-plugin-react-refresh` | `^9.39.1` / `^7.0.1` / `^0.4.24` | Flat ESLint 9 rules enforcing hook safety and Fast Refresh compatibility |

### 2.2 Backend Stack (`backend/package.json`)

| Layer | Technology / Package | Version | Purpose |
| :--- | :--- | :--- | :--- |
| **Runtime & Server** | Node.js (`>=18`), `express`, `express-async-handler`, `cors`, `cookie-parser`, `dotenv` | `^5.2.1` / `^1.2.0` / `^2.8.5` / `^1.4.7` / `^17.2.3` | Modular Express 5 REST API (`21` route modules, `119` endpoints), async error forwarding, cookie parsing |
| **Database & ODM** | MongoDB Atlas, `mongoose`, `mongodb-memory-server` (dev) | `^9.0.1` / `^11.1.0` | Relational-style document schema (**19 models**), aggregation pipelines, automatic in-memory DB fallback |
| **Auth & Security** | `jsonwebtoken`, `bcryptjs`, Node `crypto` | `^9.0.3` / `^3.0.3` | 15-min access JWTs, 7-day `HttpOnly` refresh cookies, salted password hashes, SHA-256 reset tokens |
| **File Uploads & AV** | `multer`, `file-type`, `clamscan`, `fs-extra`, `path` | `^2.0.2` / `^16.5.4` / `^2.4.0` / `^11.3.2` / `^0.12.7` | Quarantine-first uploads (`15 MB` design / `10 MB` asset limits), magic-byte validation, ClamAV daemon scanning |
| **Scheduling & Cron** | `node-cron` | `^4.2.1` | 5 background automation jobs (KPI alerts, SLA escalations, email retries, file retention purge, scheduled reports) |
| **Email Transport** | `nodemailer` | `^7.0.11` | SMTP transactional templates, one-click engineer assignment links, mail composer, and audit-logged retries |
| **Spreadsheets** | `exceljs` | `^4.4.0` | Styled `.xlsx` report attachments with summary headers and scheduled email distribution |
| **Dev Tooling** | `nodemon` | `^3.1.11` | Auto-reloading local API development server |

### 2.3 Workflow Engine, Security & Analytics Stack

- **Graph-Driven Workflow Engine (`backend/services/workflowEngine.js`):** Replaces rigid transition controllers with a single `submitAction()` interpreter executing published `WorkflowDefinition` graphs (`TRIGGER`, `LOGIC`, `ROUTING`, `HUMAN_TASK`, `ACTION`, `COMMUNICATION`, `SLA`, `END`). Supports location-aware role assignment (`locationMatch.js`), `ACTION_HANDLERS` (`SOP_SCORING`, `LEAD_TIME_ESTIMATE`, `SECURE_FILE_UPLOAD`, `REQUESTER_STATUS_EMAIL`), `IF_ELSE` condition branching (`eq`/`neq`/`gt`/`gte`/`lt`/`lte`), edge metadata syncing (`workflowStateLabel`, `legacyFields`, `stageFlag`, `commentField`), and append-only `stageHistory` auditing with a 25-hop infinite-loop guard.
- **Lead Time Estimation & SLA Telemetry (`leadTimeService.js` & `leadTimeStatus.js`):** Computes estimated completion days (`3–95` days clamped) and confidence (`30–95%`) from `LeadTimeMaster` rules, request-type adjustments, `DesignLibrary` similarity/variant matches, standard vs. custom equipment flags, and plant logistics offsets. `computeLeadTimeStatus()` derives real-time `ON_TRACK`, `ATTENTION` (`>=80%` consumed), and `OVERDUE` (`>100%` consumed) badges shared across APIs, UI chips, emails, and escalation crons.
- **Checker SOP Scoring & ClamAV Malware Pipeline (`sopScoringService.js`, `secureUploadMiddleware.js`, `virusScanner.js`):** Enforces a 10-rule engineering SOP checklist (`scoreSopAnswers`, default pass threshold `7/10`) before Checker approval and gates CAD/PDF submissions through quarantine staging, `file-type` magic-number checks, and `clamscan` (`127.0.0.1:3310` with local binary & EICAR-aware fallback).
- **Vendor QCD & Capacity Engine (`VendorScoring.js`, `VendorLoading.js`):** Computes weighted monthly vendor scores (`qcdScore = 0.4×qsrScore + 0.3×costScore + 0.3×deliveryScore` on a 1–5 scale) via Mongoose pre-save/update hooks and live-aggregates vendor workload (`loadingPercentage`, capacity `gap`, and per-stage project counts) directly from `MHDevelopmentTracker`.

### 2.4 Infrastructure, Deployment & Background Cron Architecture

- **CI/CD & Production Deployment (`.github/workflows/deploy.yml`, `deploy.sh`, `vercel.json`):**
  1. GitHub Actions triggers `deploy.sh` via SSH (`appleboy/ssh-action@v1.0.3`) on pushes to `main`.
  2. `deploy.sh` pulls `origin/main`, installs root/backend/frontend dependencies (`npm run install-all`), compiles the Vite React bundle with subdirectory environment variables (`VITE_BASE_URL`, `VITE_API_BASE_URL`, `VITE_API_URL`), syncs static assets into the configured Nginx subdirectory target, and reloads the backend process via **PM2** (`pm2 reload` with fallback `pm2 start`).
  3. Dual `vercel.json` manifests (root + `frontend/`) export `module.exports = app` in `backend/server.js` and SPA rewrites for optional serverless/cloud hosting.
- **Automated Background Cron Jobs (`backend/jobs/`, initialized after DB connection in `server.js`):**
  1. `alertCron.js` (`0 11 * * 1` — Weekly Mon 11:00 AM): Compares active `MHDevelopmentTracker` phase dwell times against `KPITargetSettings.phaseTargets` and emails bottleneck alerts.
  2. `workflowEscalationCron.js` (`0 * * * *` — Hourly): Audits active workflow requests via `computeLeadTimeStatus()` and dispatches `ESCALATION_REMINDER` notices to the current stage owner with a 12-hour cooldown (`stageFlags.lastReminderAt`).
  3. `workflowNotificationCron.js` (`*/15 * * * *` — Every 15 min): Retries `FAILED` email jobs in `WorkflowNotificationLog` up to `maxAttempts` (`3`).
  4. `fileCleanupCron.js` (`0 2 * * *` — Daily 2:00 AM): Purges local design documents on terminal rejected/cancelled requests older than 30 days (`RETENTION_DAYS = 30`).
  5. `reportScheduler.js`: Evaluates `ReportSettings` frequencies (`Daily`, `Weekly`, `Fortnightly`, `Monthly`) to compile HTML + `ExcelJS` `.xlsx` reports; configurable via `Settings.jsx` with on-demand preview and `send-now` triggers.

---

## 3. Detailed Explanation of Every Module

**CAL Asset Management** is structured into **17 functional & platform modules** covering identity/RBAC, public telemetry, material handling intake, visual workflow authoring, quality/virus gating, vendor & employee masters, project planning, executive analytics, and automated notifications.

### 3.1 Authentication, Session Activity, RBAC & Dynamic Role Management
- **Backend:** `controllers/authController.js`, `controllers/userController.js`, `controllers/roleController.js`, `controllers/userActivityController.js`, `middleware/authMiddleware.js`, `models/UserModel.js`, `models/RoleModel.js`, `models/UserActivity.js`, `routes/authRoutes.js`, `userRoutes.js`, `roleRoutes.js`, `userActivityRoutes.js`
- **Frontend:** `pages/Login.jsx`, `pages/ForgotPassword.jsx`, `pages/ResetPassword.jsx`, `context/AuthContext.jsx`, `components/ProtectedRoute.jsx`, `components/InactivityTracker.jsx`, `pages/Settings.jsx`
- **What It Does:** Handles credential login (`POST /api/auth/login`), 15-minute JWT Bearer access tokens, 7-day `HttpOnly` `SameSite=strict` refresh cookie rotation (`/refresh`), silent 14-minute background refresh in `AuthContext.jsx`, 10-minute client inactivity auto-logout (`InactivityTracker.jsx`), and 15-minute SHA-256 password reset email flows (`/forgot-password`, `/reset-password/:token`). Enforces 18 boolean permission flags auto-synced via `UserModel.ROLE_PERMISSIONS` hooks across 7 system roles (`Admin`, `Requester`, `L1 Approver`, `Plant Engineer`, `Designer`, `Checker`, `Final Approver`) plus extensible custom `Role` records, while tracking login/logout durations and self-healing unclosed sessions in `UserActivity`.

### 3.2 Public Operations Landing Portal & Telemetry Showcase
- **Backend:** `routes/publicRoutes.js` (`/api/public/status`, `/api/public/stats`, `/api/public/recent-activity`)
- **Frontend:** `services/landingService.js`, `pages/landing/LandingPage.jsx`, `LandingNav.jsx`, `HeroSection.jsx`, `MarqueeStrip.jsx`, `StatsBar.jsx`, `ProcessSection.jsx`, `FeaturesSection.jsx`, `HowItWorks.jsx`, `ModuleGrid.jsx`, `SmartInsightsSection.jsx`, `DashboardPreview.jsx`, `FAQSection.jsx`, `CTASection.jsx`, `LandingFooter.jsx`, `ScrollToTop.jsx`
- **What It Does:** Provides an unauthenticated corporate landing portal (`/landing`) displaying real-time database health (`mongoose.connection.readyState`), aggregated live operational counters (total/accepted/rejected/implemented requests, active vendors, average QCD score, employees, registered assets), an animated live request status preview card, recent activity ticker, video showcase modal, and permission-aware navigation redirects into `/login` or workspace modules.

### 3.3 Material Handling (MH) Request Intake, Tracking & Mail Composer
- **Backend:** `controllers/mhRequestController.js`, `routes/assetRequestRoutes.js`, `models/MHRequest.js`, `utils/locationMatch.js`
- **Frontend:** `pages/CreateMHRequest/CreateMHRequestList.jsx`, `MHRequestSubPanel.jsx`, `components/Forms/MHRequestForm.jsx`, `CreateAssetRequestForm.jsx`, `pages/RequestTracker.jsx`, `pages/MyRequests/MyRequestsPage.jsx`, `components/MailComposer.jsx`, `redux/slices/assetRequestSlice.js`
- **What It Does:** Manages end-to-end creation, image reference attachment (`uploads/AssetRequest/`), structured multi-segment request ID generation (`<ORG>/<LOC>/<DEPT><SERIAL>`), status immutability once finalized (`Accepted`/`Rejected`), and cascading deletion across linked trackers, plans, and assets. Automatically initializes the workflow graph position (`initializeWorkflowPosition`), calculates initial lead time estimates, and notifies location-matched L1 Approvers with one-click email assignment links (`ALL /api/asset-request/:id/assign-link/:engineerId`). Includes `MailComposer` for custom SMTP notifications logged to `MHRequest.emailLog` and dedicated requester (`MyRequestsPage`) and global overview (`RequestTracker`) grids.

### 3.4 Graph-Driven Workflow Execution Engine & Lead Time Estimation
- **Backend:** `services/workflowEngine.js`, `controllers/mhRequestWorkflowController.js`, `services/leadTimeService.js`, `services/sopScoringService.js`, `utils/leadTimeStatus.js`, `routes/workflowRoutes.js`
- **Frontend:** `api/workflowApi.js`, `pages/WorkflowDetail/WorkflowDetailPage.jsx`, `WorkflowTimeline.jsx`, `WorkflowActions.jsx`, `LeadTimeInsightCard.jsx`, `StageHistory.jsx`, `components/LeadTimeChip.jsx`
- **What It Does:** Executes every approval, assignment, design upload, validation, and production step through a single polymorphic endpoint (`POST /api/workflow/:requestId/workflow-action`). Evaluates role authorization, decision validity, comment length rules, required payload fields (`mustDifferFrom` guards so Designer != Checker), pre-decision SOP scoring, and conditional `SECURE_FILE_UPLOAD` middleware directly from the active `WorkflowDefinition` node, then chains automatic `ROUTING`, `ACTION`, `COMMUNICATION`, `SLA`, and `LOGIC` nodes until the next human gate while appending immutable `stageHistory` records. `WorkflowDetailPage` polls every 30s and renders `LeadTimeInsightCard`, SLA consumption status, and dynamic action buttons.

### 3.5 Visual Workflow Studio (No-Code DAG Builder & Versioning)
- **Backend:** `controllers/workflowDefinitionController.js`, `routes/workflowDefinitionRoutes.js`, `models/WorkflowDefinition.js`, `models/WorkflowNodePreset.js`, `scripts/seedWorkflowDefinition.js`
- **Frontend:** `api/workflowDefinitionApi.js`, `pages/WorkflowStudio/WorkflowStudioPage.jsx`, `NodeLibrarySidebar.jsx`, `ParamPanel.jsx`, `StudioToolbar.jsx`, `nodeTypes.jsx`
- **What It Does:** Interactive `@xyflow/react` visual workflow editor (`/workflow-studio`) with a searchable 8-category `NodeLibrarySidebar` (Triggers, Logic, Human Tasks, Routing, Actions, Communication, SLA, End + database-backed `CUSTOM` user presets), drag-and-drop canvas, edge/node parameter inspector (`ParamPanel`), and `StudioToolbar`. Enforces single-draft partial-unique constraints per `processKey`, runs strict graph integrity checks on publish (single `TRIGGER`, valid edge targets, decision-to-edge coverage, reachability from trigger), maintains immutable published version history (`version`, `isActive`), supports JSON import/export, and provides a non-mutating **Test Run** dry-run path simulator.

### 3.6 Role-Based Work Queues (L1 Approval, Design, Checker & Final Approval)
- **Backend:** `controllers/mhRequestWorkflowController.js` (`getWorkflowQueue`), `services/sopScoringService.js`, `routes/workflowRoutes.js`
- **Frontend:** `pages/L1ApprovalQueue/L1ApprovalQueuePage.jsx`, `pages/DesignQueue/DesignQueuePage.jsx`, `pages/CheckerQueue/CheckerQueuePage.jsx`, `pages/FinalApprovalQueue/FinalApprovalQueuePage.jsx`, `components/Sidebar.jsx`
- **What It Does:** Provides dedicated, permission-gated operational queues (`/workflow-queue/l1`, `/design-queue`, `/checker-queue`, `/final-approval-queue`) backed by `GET /api/workflow/queue/:queueType` with Active vs. History tabs and live 60-second sidebar badge counters. `L1ApprovalQueue` highlights workflow stage context and SLA chips; `DesignQueue` surfaces Plant Engineer assignments and Designer CAD upload tasks; `CheckerQueue` routes to the interactive 10-point SOP checklist (`SOP_SCORING`, default pass threshold `7/10`) before approval; `FinalApprovalQueue` governs senior sign-off prior to production handoff.

### 3.7 5-Stage Secure Upload Pipeline, Virus Scanning & Retention Cleanup
- **Backend:** `middleware/secureUploadMiddleware.js`, `services/virusScanner.js`, `jobs/fileCleanupCron.js`
- **Frontend:** `pages/WorkflowDetail/WorkflowActions.jsx` (conditional multipart `designDocuments` upload up to 10 files)
- **What It Does:** Protects the platform against disguised executables and malware in uploaded CAD/engineering attachments (`15 MB` per-file limit). Streams files first to `/uploads/quarantine`, inspects binary magic bytes via `file-type` (blocking `.exe`/executable MIMEs while whitelisting `.pdf`, `.dwg`, `.dxf`, `.stp`, `.step`, `.igs`, `.iges`, `.png`, `.jpg`, `.jpeg`), runs local **ClamAV** daemon scanning via `clamscan` (`127.0.0.1:3310` with local binary fallback and EICAR test-signature detection in dev mode), and promotes verified files to `/uploads/DesignDocuments`. A daily 2:00 AM cron (`fileCleanupCron.js`) purges files older than 30 days on rejected/cancelled requests.

### 3.8 Design Library & Lead Time Rules Master
- **Backend:** `controllers/designLibraryController.js`, `routes/designLibraryRoutes.js`, `models/DesignLibrary.js`, `models/LeadTimeMaster.js`, `scripts/seedDesignLibrary.js`, `scripts/seedLeadTimeMaster.js`
- **Frontend:** `pages/DesignLibrary/DesignLibraryPage.jsx`, `pages/Settings.jsx` (Audit & Compliance deleted-design `.xlsx` export)
- **What It Does:** Maintains a versioned catalog of standardized material handling designs (`/design-library`) categorized across `Trolley`, `Conveyor`, `Rack`, `Fixture`, `Pallet`, `Container`, and `Other`, with nested engineering variants (`variantId`, `specifications`, `drawingRef`, `standardLeadTimeDays`, `complexityScore`), tags, and historical actual lead-time records. Soft-deletes set `activeStatus=false` to preserve auditability, while `LeadTimeMaster` rules store baseline days, default confidence, and adjustment factors consulted automatically by `leadTimeService.js`.

### 3.9 MH Development Tracker, Vendor Allocation & Project Gantt Planning
- **Backend:** `controllers/mhDevelopmentTrackerController.js`, `controllers/projectPlanController.js`, `routes/mhDevelopmentTrackerRoutes.js`, `routes/projectPlanRoutes.js`, `models/MHDevelopmentTracker.js`, `models/ProjectPlan.js`
- **Frontend:** `pages/MHDevelopmentTracker/MHDevelopmentTracker.jsx`, `VendorSelectionPopup.jsx`, `ProjectPlanModal.jsx`, `pages/ProjectPlanModel.jsx`, `ProjectPlanActualModal.jsx`, `components/ProjectGanttChart.jsx`, `redux/slices/mhDevelopmentTrackerSlice.js`
- **What It Does:** Auto-synchronizes accepted MH Requests into post-approval procurement and fabrication tracking (`/mh-development-tracker`) across 6 stages (`Not Started`, `Design`, `PR/PO`, `Sample Production`, `Production Ready`, `Completed`). Equips teams with location-filtered, QCD-ranked `VendorSelectionPopup` allocation (automatically syncing `VendorLoading` counts and emailing both vendor and requester), drawing uploads (`uploads/drawings/`), milestone plan vs. actual tracking (`ProjectPlan`), dynamic delay/status derivation (`On Track`, `Likely Delay`, `Delayed`), and interactive `gantt-task-react` timelines (`ProjectGanttChart`).

### 3.10 Asset Registry, Sign-Off Archival & Asset Summary Grids
- **Backend:** `controllers/assetManagementController.js`, `routes/assetManagementRoutes.js`, `models/AssetManagement.js`
- **Frontend:** `pages/AssetManagementUpdate.jsx`, `pages/AssetSummary.jsx`
- **What It Does:** Manages physical plant asset records (`/asset-management-update` and read-optimized `/asset-summary`) with sequential auto-generated Asset IDs (`<PREFIX>/<SERIAL>`), cross-validation against `VendorScoring` and `Employee` departments, and dedicated `10 MB` Multer uploads for `signOffDocument` (`.pdf`, `.doc`, `.docx`) and engineering `drawing` files (`uploads/AssetManagement/`). Supports generating Asset IDs directly from accepted MH Requests (`POST /api/asset-request/:id/generate-asset`), replacing or deleting individual attached documents with disk cleanup, and filtering/exporting live inventories via `FrozenRowsDataGrid`.

### 3.11 Vendor Master, QCD Performance Scoring & Capacity Loading
- **Backend:** `controllers/vendorController.js`, `controllers/vendorScoringController.js`, `controllers/vendorLoadingController.js`, `routes/vendorRoutes.js`, `vendorScoringRoutes.js`, `vendorLoadingRoutes.js`, `models/Vendor.js`, `models/VendorScoring.js`, `models/VendorLoading.js`
- **Frontend:** `pages/VendorMaster/VendorMaster.jsx`, `VendorForm.jsx`, `VendorView.jsx`, `VendorScoring.jsx`, `VendorLoadingChart.jsx`, `redux/slices/vendorSlice.js`, `vendorScoringSlice.js`, `vendorLoadingSlice.js`
- **What It Does:** Centralizes supplier onboarding (`/vendor-master`) with regex-validated unique `GSTIN`, auto-incrementing `sNo`, capacity baselines, and `ACTIVE`/`INACTIVE` status. `VendorScoring` (`/vendor-master/scoring`) tracks monthly Quality (`qsrScore`), Cost (`costScore`), and Delivery (`deliveryScore`) ratings (1–5 scale), computing composite `qcdScore` (`0.4×QSR + 0.3×Cost + 0.3×Delivery`), live project reliability indexes, Chart.js trend visualizations, and Excel bulk imports. `VendorLoadingChart` (`/vendor-master/loading`) aggregates active project counts from `MHDevelopmentTracker` to compute real-time utilization `%`, capacity `gap`, inline QCD modal editing, and vendor project drill-downs.

### 3.12 Employee Master, Department Directory & Bulk Excel Operations
- **Backend:** `controllers/employeeController.js`, `controllers/departmentController.js`, `routes/employeeRoutes.js`, `departmentRoutes.js`, `models/EmployeeModel.js`, `models/Department.js`
- **Frontend:** `pages/EmployeeMaster/EmployeeMaster.jsx`, `EmployeeForm.jsx`, `EmployeeView.jsx`, `redux/slices/employeeSlice.js`
- **What It Does:** Maintains the cross-plant workforce directory (`/employee-master`) with department, plant location, access level, workflow role, and granular permission synchronization—automatically provisioning or updating the linked `User` login record whenever an employee is created or edited, while blocking deletion of `Active` personnel. Exposes role-filtered lookups (approvers, plant engineers), department/location filters, keyword search, and SheetJS (`xlsx`) bulk upload & export pipelines.

### 3.13 Operations Analytics Dashboard, Calendar & Executive Exports
- **Backend:** `controllers/dashboardController.js`, `routes/dashboardRoutes.js` (`/api/dashboard`, `/calendar`, `/stats`, `/trends`, `/phase-items`)
- **Frontend:** `pages/Dashboard/index.jsx`, `DashboardHeader.jsx`, `KPIGrid.jsx`, `KPIAlertsPanel.jsx`, `MHTrendChart.jsx`, `StatusDonutChart.jsx`, `DeptLoadChart.jsx`, `VendorPerformanceList.jsx`, `EngineerUtilList.jsx`, `PhaseTimelineGantt.jsx`, `TeamPerformanceMetrics.jsx`, `RecentRequestsTable.jsx`, `ActivityFeed.jsx`, `AssetBreakdownChart.jsx`, `DevTrackerFunnel.jsx`, `InlineDetailPanel.jsx`, `DashboardCalendar.jsx`, `exportUtils.js`, `utils/pptGenerator.js`
- **What It Does:** Powers the dual-tab executive command center (`/`) with 30-second live polling, date-range presets (`Today`, `Week`, `Month`, `Quarter`, `Custom`), department/type/plant filtering, and MongoDB aggregation pipelines (`GET /api/dashboard`). Renders interactive KPI cards with inline stage drill-downs (`phase-items`), 12-month trend charts, status donuts, department load bars, engineer utilization meters, development funnels, a unified **Request & Delivery Calendar** modal (`DashboardCalendar`), and one-click **PDF** (`jsPDF` + `jspdf-autotable`), **Excel** (`xlsx`), and **16:9 PowerPoint** (`PptxGenJS`) executive report exports.

### 3.14 Estimation Workspace (Multi-Tab Structural & Contract Modeling UI)
- **Backend:** Protected SPA route integration via `ProtectedRoute` (`AuthContext.jsx`)
- **Frontend:** `components/EstimationLayout.jsx`, `pages/Estimation/EstimationDashboard.jsx`, `components/EmptyStates/NoProjectSelected.jsx`
- **What It Does:** Delivers a dedicated full-screen `/estimation` workspace decoupled from the main sidebar shell, featuring a live clock/notification header (`EstimationLayout`), project selector dropdown, empty-state guidance (`NoProjectSelected`), and a 7-tab estimation workflow framework (`Contracts`, `ESTIMATION MODEL`, `Erection Take-off`, `Field Moment Conn.`, `Misc Metals`, `Breakdown`, `Estimate Datas`).

### 3.15 Automated SMTP Notifications, Escalations & Retry Auditing
- **Backend:** `services/workflowNotificationService.js`, `controllers/emailController.js`, `routes/emailRoutes.js`, `jobs/workflowEscalationCron.js`, `jobs/workflowNotificationCron.js`, `jobs/alertCron.js`, `models/WorkflowNotificationLog.js`
- **Frontend:** `pages/NotificationLogSection.jsx`, `components/MailComposer.jsx`
- **What It Does:** Dispatches event-driven HTML SMTP notifications via `Nodemailer` across 15 workflow event types (including embedded request tables, Checker SOP scorecards, SLA lead-time status blocks, and one-click Plant Engineer assignment buttons), vendor allocation/status updates, weekly KPI bottleneck alerts, and hourly SLA escalation reminders. Persists every attempt in `WorkflowNotificationLog` (`SENT`, `FAILED`, `PENDING`, `PERMANENTLY_FAILED`), auto-retries failures every 15 minutes (`workflowNotificationCron.js`), provides SMTP connection diagnostics (`POST /api/email/test-connection`), and surfaces a live audit viewer in Settings (`NotificationLogSection`).

### 3.16 Scheduled Reporting, KPI Target Governance & UI Personalization
- **Backend:** `controllers/reportSettingsController.js`, `controllers/kpiSettingsController.js`, `services/reportGenerator.js`, `services/emailService.js`, `jobs/reportScheduler.js`, `routes/reportSettingsRoutes.js`, `kpiSettingsRoutes.js`, `models/ReportSettings.js`, `models/KPITargetSettings.js`
- **Frontend:** `pages/Settings.jsx`, `pages/KPISettingsSection.jsx`, `components/Sidebar.jsx`, `config/sidebarThemeConfig.js`, `components/Layout.jsx`, `components/Header.jsx`
- **What It Does:** Centralizes administrative governance in `/settings` across 7 tabs: `Report Settings` (scheduling `Daily`/`Weekly`/`Fortnightly`/`Monthly` HTML + `ExcelJS` `.xlsx` digests, instant `jsPDF` browser previews, and on-demand delivery), `User Management` (live role switching synced with `Employee` & `ROLE_PERMISSIONS`), `Bulk Uploads`, `Interface Customisation` (9 sidebar themes, 4 font families, 3 layout densities stored in `localStorage`), `Audit & Compliance` (soft-deleted `DesignLibrary` Excel export), `KPI Targets & Thresholds` (editable `KPITargetSettings` phase day targets and alert thresholds), and `System Diagnostics & Logs`.

### 3.17 Reusable Enterprise Data Grid Engine & Layout Customization
- **Backend:** Paginated, searchable, and filterable master/tracker endpoints across `controllers/*`
- **Frontend:** `components/FrozenRowsDataGrid.jsx`, `components/FreezeToolbar.jsx`, `components/ColumnCustomizer.jsx`, `components/AgGridCustom/CustomCheckboxFilter.jsx`, `CustomHeader.jsx`, `config/agGridConfig.js`, `config/rdgConfig.js`
- **What It Does:** Standardizes high-volume operational tables across MH Requests, Tracker, Asset Management, Asset Summary, Employee Master, Vendor Master, Vendor Scoring, and Vendor Loading. Combines `buildAutoFitColumns()` proportional scaling, pinned summary/frozen columns (`FreezeToolbar`), per-column checkbox search filters, global `agGridConfig.js` (`paginationPageSize: 20`, sortable/resizable/floating filters), and `ColumnCustomizer` offering 16 header gradient palettes, 10 row tint presets, 8 border themes, striped toggles, and 3 density modes (`Compact` 32px, `Normal` 44px, `Comfortable` 56px).

---

## 4. Quick Reference: Module-to-Route & Access Scope Map

| Functional Module | Primary API Mounts | Key Frontend Routes | Access Scope |
| :--- | :--- | :--- | :--- |
| **Auth, RBAC & Sessions** | `/api/auth/*`, `/api/users/*`, `/api/roles/*`, `/api/user-activity/*` | `/login`, `/forgot-password`, `/reset-password/:token`, `/settings` | Public (Auth) · Authenticated · Admin (`settings`) |
| **Public Operations Portal** | `/api/public/*` (`status`, `stats`, `recent-activity`) | `/landing` | Public (No Auth Required) |
| **MH Request Management** | `/api/asset-request/*` (CRUD, `assign-link`, `generate-asset`, `email-log`) | `/mh-requests`, `/mh-requests/add`, `/mh-requests/edit/:id`, `/request-tracker`, `/my-requests` | Requester · L1 Approver · Plant Engineer · Admin |
| **Workflow Engine & Detail** | `/api/workflow/*` (`/:requestId/state`, `workflow-action`, `lead-time/estimate`) | `/workflow/:id`, `/my-requests` | Authenticated Stakeholders |
| **Visual Workflow Studio** | `/api/workflow-definitions/*` (`draft`, `publish`, `history`, `test-run`, `presets`) | `/workflow-studio` | Admin (`workflowStudio`) |
| **Approval & Design Queues** | `/api/workflow/queue/:queueType` (`l1`, `design`, `checker`, `final`, `production`) | `/workflow-queue/l1`, `/design-queue`, `/checker-queue`, `/final-approval-queue` | L1 Approver · Plant Engineer · Designer · Checker · Final Approver · Admin |
| **Secure Upload & AV Gate** | `POST /api/workflow/:requestId/workflow-action` (`SECURE_FILE_UPLOAD`) | `/workflow/:id` (`WorkflowActions`) | Designer · Plant Engineer · Admin |
| **Design Library & Lead Time** | `/api/design-library/*` (CRUD, `search`, `lead-time-master`) | `/design-library` | Authenticated (Read) · Admin (Write) |
| **MH Dev Tracker & Gantt** | `/api/mh-development-tracker/*`, `/api/project-plan/*` | `/mh-development-tracker`, `/project-plan-model` | L1 Approver · Plant Engineer · Designer · Checker · Final Approver · Admin |
| **Asset Registry & Summary** | `/api/asset-management/*` (CRUD, `vendors/list`, `departments/list`, file delete) | `/asset-management-update`, `/asset-summary` | Plant Engineer · Admin (`assetSummary`) |
| **Vendor Intelligence** | `/api/vendors/*`, `/api/vendor-scoring/*`, `/api/vendor-loading/*` | `/vendor-master`, `/add`, `/edit/:id`, `/view/:id`, `/scoring`, `/loading` | Authenticated (Read) · Admin (`vendorMaster`) |
| **Employee & Dept Master** | `/api/employees/*` (CRUD, bulk upload/export, filters), `/api/departments/*` | `/employee-master`, `/add`, `/edit/:id`, `/view/:id` | Authenticated (Lookups) · Admin (`employeeMaster`) |
| **Executive Dashboard** | `/api/dashboard/*` (unified KPIs, `calendar`, `trends`, `phase-items`) | `/` | Authenticated (`dashboard`) |
| **Estimation Workspace** | Protected Route Shell | `/estimation` | Authenticated Users |
| **SMTP Alerts & Diagnostics** | `/api/email/*` (`send`, `test-connection`), `/api/workflow/notifications` | `/settings` (System Diagnostics & Logs), `MailComposer` | Authenticated (`send`) · Admin (`notifications`) |
| **Settings, Reports & KPIs** | `/api/report-settings/*`, `/api/kpi-settings/*` | `/settings` | Admin (`settings`) |
| **Enterprise Data Grids** | Server-paginated Master & Tracker Endpoints | All Grid Views (`FrozenRowsDataGrid`, `AG Grid`) | Role / Permission Scoped |
