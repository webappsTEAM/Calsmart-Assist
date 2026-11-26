# TVS-PED Manufacturing Operations Portal Knowledge Base & System Architecture Reference

> **Target Use:** High-Accuracy Retrieval-Augmented Generation (RAG) Document  
> **Platform:** TVS-PED Manufacturing Operations Portal (TVS Motor Company – Plant Engineering Department Material Handling System)  
> **Version:** 2.0 (Enterprise Workflow & Visual Graph Studio Release)  
> **Classification:** Full System Architecture, Domain Models, Workflows, APIs, and State Specifications  

---

## Executive Summary & System Overview

The **TVS-PED Manufacturing Operations Portal** is an enterprise-grade manufacturing operations platform purpose-built for TVS Motor Company’s Plant Engineering Department (PED). The platform digitizes, orchestrates, and monitors the end-to-end lifecycle of Material Handling (MH) equipment and production asset requests across multiple manufacturing facilities, including Hosur Plant 1 (TN), Hosur Plant 2 (TN), Hosur Plant 3 (TN), Mysore (KA), and Nalagarh (HP).

The system replaces manual, paper-based, and fragmented departmental tracking with a centralized, event-driven web architecture. It enforces a strict 7-stage manufacturing approval matrix (Request Submission $\rightarrow$ L1 Validation $\rightarrow$ Design Creation $\rightarrow$ Checker Review with a 10-point SOP audit $\rightarrow$ Single Sign-Off Final Approval $\rightarrow$ In-Production $\rightarrow$ Implementation & Physical Asset Tagging). Built as a high-performance full-stack system, the portal combines a React 19 frontend (Vite, Ant Design 6, Tailwind CSS v4, Framer Motion, AG Grid, and XYFlow graph design) with a Node.js/Express 5 backend, MongoDB/Mongoose 9 database, an on-premise 5-stage secure file upload pipeline with ClamAV virus scanning, predictive lead-time estimation, vendor capacity loading, vendor QCD (Quality, Cost, Delivery) scoring, and automated background cron daemons for SLA escalations, bottleneck alerts, file lifecycle purging, and executive reporting.

### Technology Stack

| Layer | Technologies / Frameworks / Libraries |
| --- | --- |
| **Frontend & UI Presentation** | React 19, Vite 5, Tailwind CSS v4, Ant Design 6 (`antd`), Framer Motion, Redux Toolkit, `@xyflow/react` (React Flow 12 for visual DAG workflow design), AG Grid Community 35, `react-data-grid`, Chart.js 4 / `react-chartjs-2`, `gantt-task-react`, `@hello-pangea/dnd` (drag-and-drop Kanban), Lucide React, `jspdf`, `jspdf-autotable`, `pptxgenjs`, `xlsx` |
| **Backend & API Layer** | Node.js 22+, Express.js 5 (`express-async-handler`), RESTful API architecture, Cookie Parser, CORS with origin-pattern whitelisting, Vercel serverless / PM2 daemon readiness |
| **Database & Persistence** | MongoDB 7+ with Mongoose 9 ODM (strict schemas, compound indexes, pre-save/pre-update middleware, partial filter expressions, append-only audit sub-documents) |
| **Workflow & Graph Execution** | In-House Graph-Driven Workflow Engine (`workflowEngine.js`), Directed Acyclic Graph (DAG) schema (`WorkflowDefinition`), dynamic node/edge traversal with 8 node types, versioned publishing, and rollback |
| **Security & Antivirus Pipeline** | 5-Stage Quarantine Pipeline (`secureUploadMiddleware.js`), Magic Byte Validation (`file-type`), Local ClamAV Daemon (`clamscan`) with dev fallback, JWT (JSON Web Tokens), `bcryptjs`, Argon2/HMAC sanitization |
| **Email & Notification Engine** | SMTP Integration via Nodemailer, 14 event-driven responsive HTML templates (`workflowNotificationService.js`), persistent retry queue (`WorkflowNotificationLog`) |
| **Background Cron Schedulers** | `node-cron` 4 executing automated jobs: hourly workflow SLA escalation sweep, weekly KPI bottleneck monitoring, daily expired file purge, 15-minute email retry daemon, and scheduled executive reports |
| **Data Export & Reporting** | ExcelJS, SheetJS (`xlsx`), jsPDF, PptxGenJS (multi-format dashboard exports: PDF, XLSX, PPTX) |

### User Roles & Access Control Hierarchy

```
┌────────────────────────────────────────────────────────────────────────────────────────┐
│                              TVS-PED Role Hierarchy & RBAC                             │
├────────────────────┬────────────────────┬────────────────────┬─────────────────────────┤
│ Admin              │ L1 Approver /      │ Designer /         │ Requester (Employee)    │
│ (System Admin)     │ PED Engineer       │ Checker / Final    │ / Vendor Partner        │
└────────────────────┴────────────────────┴────────────────────┴─────────────────────────┘
```

* **Admin (`Admin`):** Full operational and administrative control across all manufacturing plants. Can configure system settings, add/edit dynamic custom roles, modify department mappings, design and publish workflow DAG definitions in the visual Workflow Studio, manage lead-time master rules, adjust KPI target thresholds, and perform manual state overrides.
* **Requester (`Requester` / `Employee`):** Shop-floor personnel, assembly-line supervisors, and production workers who identify material handling bottlenecks or equipment requirements. Can submit MH requests, upload initial reference drawings, track live status, review stage history, and receive automated email notifications.
* **L1 Approver (`L1 Approver`):** Shift managers, plant operations heads, or section managers. Validates operational necessity, assesses rule-based lead-time insights, approves or rejects initial submissions, and assigns responsible PED Engineers and Designers.
* **PED Engineer (`PED Engineer`):** Plant Engineering Department engineers. Coordinates technical realization, bridges design and manufacturing phases, assigns design tasks, monitors vendor loading, tracks development milestones in the Gantt tracker, oversees physical implementation, and initiates final asset generation.
* **Designer (`Designer`):** CAD and mechanical design specialists. Accesses assigned requests via the Design Queue, downloads reference drawings, creates 2D/3D CAD models, uploads verified design files through the secure ClamAV quarantine pipeline, and submits designs for checking.
* **Checker (`Checker`):** Senior engineering quality checkers. Inspects uploaded CAD models against a 10-point standard operating procedure (SOP) checklist (covering ergonomics, structural integrity, load capacities, safety clearances, and manufacturing feasibility), scores compliance (threshold $\ge 7/10$), and either approves or returns designs to the Designer.
* **Final Approver (`Final Approver`):** Department head or Chief Manufacturing Engineer. Holds single system-wide authority to review the complete engineering and quality package, sign off on design approval, and authorize manufacturing release.
* **Vendor (`Vendor`):** External fabrication and material handling equipment partners. Evaluated on monthly Quality-Cost-Delivery (QCD) scores, capacity loading limits, and project milestone delivery dates.

---

## 1. Modules

The TVS-PED system comprises 16 core functional modules, domain engines, and operational services:

### Module 1: Material Handling (MH) Request Generation & Lifecycle Management

* **Endpoints:** `POST /api/asset-request`, `GET /api/asset-request`, `GET /api/asset-request/:id`, `PUT /api/asset-request/:id`, `DELETE /api/asset-request/:id`, `PATCH /api/asset-request/:id/assign-engineer`, `PATCH /api/asset-request/:id/assign-designer`, `POST /api/asset-request/:id/generate-asset`, `POST /api/asset-request/:id/email-log`
* **Services / Controllers / Models:** `mhRequestController.js`, `MHRequest.js`, `locationMatch.js`
* **Functionalities:**
  * Captures initial material handling requirements across 7 standardized request types (`New Project`, `Modification`, `Replacement`, `Upgrade`, `Refresh`, `Capacity`, `Special Improvements`).
  * Enforces mandatory operational attributes: Requesting Department, User Name, Contact Email, Location, Material Handling Equipment Name, Problem Statement, Handling Part Name, From/To Logistics Points, Daily Volume, and Plant Location (`Hosur Plant 1`, `Hosur Plant 2`, `Hosur Plant 3`, `Mysore`, `Nalagarh`).
  * Generates human-readable, unique alphanumeric tracking identifiers (`mhRequestId`).
  * Handles initial reference drawing uploads (PDF, PNG, JPG) with file-system storage.
  * Implements location-aware assignment filtering (`sameLocation`), matching PED engineers and designers whose plant location matches the request's origin.
  * Provides granular search, pagination, and multi-field filtering across statuses (`Active`, `Accepted`, `Rejected`) and progress stages (`Initial`, `Design`, `Design Approved`, `Production`, `Implementation`).
  * Bridges completed requests directly into the Asset Management registry via `generateAssetForRequest`.

---

### Module 2: Enterprise Multi-Tier Approval Matrix & Workflow Execution Engine

* **Endpoints:** `POST /api/workflow/:requestId/workflow-action`, `GET /api/workflow/:requestId/state`, `GET /api/workflow/queue/:queueType`, `GET /api/workflow/lead-time/estimate/:requestId`, `GET /api/workflow/notifications`
* **Services / Controllers / Models:** `workflowEngine.js`, `mhRequestWorkflowController.js`, `MHRequest.js`, `WorkflowDefinition.js`, `workflowNotificationService.js`
* **Functionalities:**
  * Executes a graph-driven finite state machine walking an active `WorkflowDefinition` directed acyclic graph (DAG).
  * Evaluates incoming human actions (`Approved`, `Rejected`, `Revert`, `Complete`) against active graph nodes and role permissions.
  * Dynamically advances requests through 7 enterprise stages:
    1. **Stage 1 (Submitted):** Initial requirement capture and validation.
    2. **Stage 2 (L1 Approval):** Shift manager business review, lead-time insight consultation, and designer assignment.
    3. **Stage 3 (Design Creation):** CAD engineering, 3D modeling, and design document upload.
    4. **Stage 4 (Design Review / Checker):** 10-point SOP quality and ergonomics audit.
    5. **Stage 5 (Final Approval):** Executive department sign-off.
    6. **Stage 6 (Production):** Fabrication, purchase requisition/order (PR/PO) release, and vendor manufacturing.
    7. **Stage 7 (Implementation):** Shop-floor installation, trial runs, and asset handover.
  * Manages role-isolated work queues (`/workflow-queue/l1`, `/design-queue`, `/checker-queue`, `/final-approval-queue`).
  * Enforces mandatory action comments and minimum comment lengths on rejection or revert transitions.
  * Records an append-only audit trail in `stageHistory` capturing stage, state, action, actor ID, user name, role, timestamp, and transition metadata.

---

### Module 3: Visual Workflow Studio & Graph-Driven Process Modeler

* **Endpoints:** `GET /api/workflow-definitions/draft`, `PUT /api/workflow-definitions/draft`, `POST /api/workflow-definitions/publish`, `GET /api/workflow-definitions/history`, `GET /api/workflow-definitions/:version`, `GET /api/workflow-definitions/export`, `POST /api/workflow-definitions/import`, `POST /api/workflow-definitions/test-run`, `GET /api/workflow-definitions/presets`, `POST /api/workflow-definitions/presets`, `DELETE /api/workflow-definitions/presets/:presetId`
* **Services / Controllers / Models:** `workflowDefinitionController.js`, `WorkflowDefinition.js`, `WorkflowNodePreset.js`, `WorkflowStudioPage.jsx`, `NodeLibrarySidebar.jsx`, `ParamPanel.jsx`
* **Functionalities:**
  * Provides a web-based, drag-and-drop workflow canvas built on `@xyflow/react` (React Flow 12).
  * Supports 8 specialized workflow node primitives:
    * `TRIGGER`: Ingestion point for new MH requests.
    * `HUMAN_TASK`: User interaction gates with role constraints, decision buttons, comments, and pre-action checks.
    * `ROUTING`: Automated field assignment by payload parameter or active role-location lookup.
    * `ACTION`: Automated background tasks (lead-time computation, SOP scoring, state updates).
    * `COMMUNICATION`: Automated event email dispatch using specified templates and dynamic recipient resolution.
    * `LOGIC`: Conditional branch evaluation (`eq`, `neq`, `gt`, `gte`, `lt`, `lte`) driving boolean edge selection.
    * `SLA`: Time-based operational duration thresholds and escalation pathways.
    * `END`: Terminal lifecycle nodes with terminal state labeling.
  * Implements an immutable versioning model: edits occur on a single live draft document (`isDraft: true`); publishing clones the validated draft into an immutable published version (`version: N+1`, `isActive: true`), deactivating previous versions while preserving full audit history.
  * Supports workflow graph export/import (JSON format) and simulation test runs (`/test-run`).
  * Offers reusable node presets (`WorkflowNodePreset`) for rapid drag-and-drop workflow modeling.

---

### Module 4: Design Library, Variant Merchandising & Component Standardization

* **Endpoints:** `GET /api/design-library`, `GET /api/design-library/search`, `GET /api/design-library/:id`, `POST /api/design-library`, `PUT /api/design-library/:id`, `DELETE /api/design-library/:id`, `GET /api/design-library/lead-time-master`, `POST /api/design-library/lead-time-master`
* **Services / Controllers / Models:** `designLibraryController.js`, `DesignLibrary.js`, `LeadTimeMaster.js`, `DesignLibraryPage.jsx`
* **Functionalities:**
  * Catalogs standardized manufacturing equipment templates across 7 categories: `Trolley`, `Conveyor`, `Rack`, `Fixture`, `Pallet`, `Container`, and `Other`.
  * Manages multi-variant configurations per equipment family, recording dimensional specifications, drawing references, standard lead times, and complexity scores (scale: 1–10).
  * Stores historical lead-time records per variant, tracking actual manufacturing days achieved across plant locations.
  * Powers full-text and tag-based catalog discovery, enabling design reuse and reducing CAD drafting lead times.
  * Governs the `LeadTimeMaster` registry, mapping request types and complexity bands to baseline lead times.

---

### Module 5: Secure 5-Stage File Upload Pipeline & ClamAV Antivirus Engine

* **Endpoints:** Invoked via `secureUpload` and `secureUploadMultiple` on `/api/workflow/:requestId/workflow-action` and `/api/asset-management`
* **Services / Controllers / Models:** `secureUploadMiddleware.js`, `virusScanner.js`, ClamAV Daemon (`clamd`), `file-type`
* **Functionalities:**
  * Implements a zero-trust, 5-stage file upload pipeline designed for confidential manufacturing environments:
    1. **Size & Extension Screening:** Restricts uploads to 15MB maximum file size; validates extensions against allowed CAD and document formats (`.pdf`, `.dwg`, `.dxf`, `.stp`, `.step`, `.igs`, `.iges`, `.png`, `.jpg`).
    2. **Isolated Quarantine Storage:** Directs incoming files immediately to an unserved local quarantine directory (`backend/uploads/quarantine`), preventing premature execution or download.
    3. **Magic Byte Inspection:** Inspects header bytes via `file-type` to detect disguised executables (`application/x-msdownload`, Windows `.exe`, `.dll`, Linux ELF), rejecting spoofed extensions.
    4. **Local ClamAV Virus Scanning:** Streams quarantined files through the local ClamAV daemon (`clamdscan` over port 3310). Instantly deletes infected files and throws security exceptions. Employs a local mock scanner with EICAR test string detection for non-production environments.
    5. **Promotion to Permanent Storage:** Moves clean, validated files into permanent directory trees (`/uploads/DesignDocuments` or `/uploads/AssetManagement`), updating database metadata with immutable URLs.

---

### Module 6: Technical Quality Review & 10-Point SOP Checklist Engine

* **Endpoints:** Invoked within `POST /api/workflow/:requestId/workflow-action` (Node: `CHECKER_REVIEW`, Action: `SOP_SCORING`)
* **Services / Controllers / Models:** `sopScoringService.js`, `MHRequest.js`, `CheckerQueuePage.jsx`
* **Functionalities:**
  * Enforces an automated, 10-point standard operating procedure (SOP) audit checklist during the Checker review phase:
    1. Overall layout and dimensional clearance verification.
    2. Component load-bearing capacity and structural safety factor.
    3. Ergonomic lift height and operator reach compliance.
    4. Material specification and thickness validation.
    5. Welding standards and joint strength verification.
    6. Wheel, caster, and floor friction specifications.
    7. Protective coating, painting, and anti-corrosion treatment.
    8. Component serviceability and maintenance accessibility.
    9. Safety lock mechanisms, stoppers, and pinch-point guards.
    10. Compliance with plant-specific color-coding and safety signage.
  * Scores checklist responses in real time, calculating the total count of passing (`yes`) rules.
  * Evaluates pass/fail status against a configurable threshold (default: $\ge 7/10$).
  * Blocks approval if the threshold is not met or if any rules remain unanswered, enforcing either rejection or return to the Designer for revision.

---

### Module 7: Predictive Lead Time Estimation & Rule-Based AI Engine

* **Endpoints:** `GET /api/workflow/lead-time/estimate/:requestId`, `GET /api/design-library/lead-time-master`, `POST /api/design-library/lead-time-master`
* **Services / Controllers / Models:** `leadTimeService.js`, `LeadTimeMaster.js`, `DesignLibrary.js`, `LeadTimeInsightCard.jsx`
* **Functionalities:**
  * Computes dynamic lead-time estimates and confidence ratings (30%–95%) during initial request validation and L1 approval.
  * Integrates multi-parameter evaluation:
    * Request type adjustments (e.g., `Modification`: $-2$ days, $+8\%$ confidence; `New Project`: $+5$ days, $-10\%$ confidence).
    * Plant location logistics offsets (e.g., Hosur Plants: $0$ days; Mysore: $+2$ days; Nalagarh: $+3$ days).
    * Design Library similarity matching: grants a $-3$ day lead-time bonus and $+10\%$ confidence boost when matching standard equipment models exist in the library.
    * Standard vs. custom equipment identification: applies $-1$ day for standard catalog equipment.
  * Generates rule-based advisory recommendations (e.g., "Approve for Design Phase", "Approve with close tracking – high uncertainty").
  * Exposes calculated metrics to the L1 Approver UI via interactive radar and insight cards.

---

### Module 8: Material Handling (MH) Development Tracker & Milestone Management

* **Endpoints:** `GET /api/mh-development-tracker`, `GET /api/mh-development-tracker/vendors`, `GET /api/mh-development-tracker/vendor-projects`, `GET /api/mh-development-tracker/:id`, `POST /api/mh-development-tracker`, `PUT /api/mh-development-tracker/:id`, `PUT /api/mh-development-tracker/:id/allocate-vendor`, `DELETE /api/mh-development-tracker/:id`, `POST /api/mh-development-tracker/:id/upload-drawing`
* **Services / Controllers / Models:** `mhDevelopmentTrackerController.js`, `MHDevelopmentTracker.js`, `MHDevelopmentTracker.jsx`
* **Functionalities:**
  * Tracks approved requests transitioning from design approval into physical manufacturing and procurement.
  * Governs progression across 6 development stages: `Design`, `PR/PO`, `Sample Production`, `Production Ready`, `Completed`, and `Not Started`.
  * Monitors operational delivery health: `On Track`, `Likely Delay`, `Delayed`, and `Not Started`.
  * Manages vendor assignment, mapping vendor code, vendor name, and vendor plant location to development trackers.
  * Embeds project milestone planning arrays, calculating plan vs. actual variances and delays.
  * Provides visual stage-gate funnel charts and automated milestone progression.

---

### Module 9: Project Planning & Interactive Milestone Tracking

* **Endpoints:** `GET /api/project-plan/:trackerId`, `PUT /api/project-plan/:trackerId`
* **Services / Controllers / Models:** `projectPlanController.js`, `ProjectPlan.js`, `ProjectPlanModel.jsx`, `ProjectPlanModal.jsx`, `ProjectGanttChart.jsx`
* **Functionalities:**
  * Provides granular Gantt and tabular milestone tracking linked to specific development tracker records.
  * Tracks standardized milestone activities: PR Generation, PO Release, Raw Material Procurement, Fabrication, Sample Assembly, Trial Run & Testing, Bulk Lot Production, and Handover.
  * Computes automated schedule variances: calculates `delayInDays` based on `actualEnd` vs. `planEnd`.
  * Renders interactive Gantt charts using `gantt-task-react`, illustrating critical-path milestones and delivery targets.

---

### Module 10: Vendor Registry, Capacity Loading & Workload Allocation

* **Endpoints:** `GET /api/vendors`, `GET /api/vendors/next-id`, `GET /api/vendors/:id`, `POST /api/vendors`, `PUT /api/vendors/:id`, `DELETE /api/vendors/:id`, `GET /api/vendor-loading`, `PUT /api/vendor-loading/:id`, `POST /api/vendor-loading/bulk-import`
* **Services / Controllers / Models:** `vendorController.js`, `vendorLoadingController.js`, `Vendor.js`, `VendorLoading.js`, `VendorLoadingChart.jsx`
* **Functionalities:**
  * Maintains the master registry of approved fabrication vendors with auto-incrementing serial numbers, unique vendor codes, legal names, validated 15-character GSTINs, locations, contact emails, and nominal capacities.
  * Tracks live vendor workload distribution across project phases: Design Stage, Trial Stage, Bulk Production, and Completed Projects.
  * Dynamically computes Vendor Loading Percentage against configured capacity thresholds.
  * Calculates Vendor Capacity Gap ($Capacity - Total Projects$), alerting procurement teams to overbooked or underutilized suppliers.
  * Supports bulk import of vendor loading parameters from Excel/CSV spreadsheets.

---

### Module 11: Vendor Performance Evaluation & QCD Scoring Engine

* **Endpoints:** `GET /api/vendor-scoring`, `GET /api/vendor-scoring/analytics/:vendorId`, `GET /api/vendor-scoring/:id`, `POST /api/vendor-scoring`, `PUT /api/vendor-scoring/:id`, `DELETE /api/vendor-scoring/:id`, `POST /api/vendor-scoring/bulk-import`
* **Services / Controllers / Models:** `vendorScoringController.js`, `VendorScoring.js`, `VendorScoring.jsx`
* **Functionalities:**
  * Manages monthly vendor performance scoring across three core pillars:
    * **Quality (QSR Score):** Evaluated on a 1–5 scale.
    * **Cost Score:** Evaluated on a 1–5 scale.
    * **Delivery Score:** Evaluated on a 1–5 scale.
  * Automatically calculates the composite QCD (Quality, Cost, Delivery) weighted score via Mongoose pre-save and pre-update hooks.
  * Tracks operational performance metrics: Completion Rate (%) and Delay Rate (%).
  * Enforces uniqueness per vendor per month via compound indexing (`{ vendorId: 1, scoringMonth: 1, scoringYear: 1 }`).
  * Generates historical performance trend analytics and ranking matrices.

---

### Module 12: Asset Management, Physical Equipment Inventory & Sign-Off Documentation

* **Endpoints:** `GET /api/asset-management`, `GET /api/asset-management/vendors/list`, `GET /api/asset-management/departments/list`, `GET /api/asset-management/:id`, `POST /api/asset-management`, `PUT /api/asset-management/:id`, `DELETE /api/asset-management/:id`, `DELETE /api/asset-management/:id/file/:fileType`
* **Services / Controllers / Models:** `assetManagementController.js`, `AssetManagement.js`, `AssetSummary.jsx`, `AssetManagementUpdate.jsx`
* **Functionalities:**
  * Maintains the definitive inventory of implemented, operational material handling assets across all TVS manufacturing plants.
  * Enforces sequential, standard physical asset tagging via an automated pre-validation regex generator producing `ASSEST/TVS/XXX` IDs.
  * Stores verified handover documentation: signed sign-off acceptance certificates and final "as-built" engineering drawings.
  * Links physical assets to manufacturing plant locations, department zones, operating lines, and responsible vendors.
  * Provides full asset lifecycle auditing, updating, and asset retirement operations.

---

### Module 13: Executive Dashboard, Real-Time Analytics & Calendar Milestone Timeline

* **Endpoints:** `GET /api/dashboard`, `GET /api/dashboard/calendar`, `GET /api/dashboard/stats`, `GET /api/dashboard/trends`, `GET /api/dashboard/recent-activity`, `GET /api/dashboard/phase-items`
* **Services / Controllers / Models:** `dashboardController.js`, `Dashboard/index.jsx`, `KPIGrid.jsx`, `DashboardCalendar.jsx`, `MHTrendChart.jsx`, `KanbanPipeline.jsx`, `PhaseTimelineGantt.jsx`, `exportUtils.js`
* **Functionalities:**
  * Computes unified executive analytics, aggregating metrics across requests, trackers, vendor scores, and physical assets.
  * Displays high-level KPI cards with animated count-up counters: Total Requests, Accepted, Rejected, Implemented, and Completion Rate.
  * Provides visual multi-phase representations:
    * Status donut charts and department workload distribution bar charts.
    * Drag-and-drop Kanban pipeline (`@hello-pangea/dnd`) showing stage distribution.
    * Interactive Gantt timeline (`gantt-task-react`) tracking project phases.
    * Dynamic milestone calendar aggregating request creation dates, vendor delivery milestones, and project deadlines.
  * Offers multi-format export capabilities: generates executive reports in PDF (jsPDF), Excel (XLSX), and PowerPoint presentations (PptxGenJS).

---

### Module 14: Automated Background Cron Ecosystem & Escalation Engine

* **Runtimes:** `backend/jobs/*` (`workflowEscalationCron.js`, `alertCron.js`, `fileCleanupCron.js`, `workflowNotificationCron.js`, `reportScheduler.js`)
* **Functionalities:**
  * Runs resilient, scheduled background daemons without external task orchestrators:
    * **Workflow Escalation Daemon (`workflowEscalationCron.js`):** Runs hourly sweeps of active requests; computes current lead-time status (`BEHIND` or `AT_RISK`); dispatches escalation emails to stage owners with a 12-hour cooldown timer.
    * **KPI Bottleneck Alert Daemon (`alertCron.js`):** Runs weekly (Monday at 11:00 AM); compares active development tracker phase durations against configured target cycle times in `KPITargetSettings`; sends bottleneck alerts to assigned PED engineers.
    * **File Lifecycle Purge Daemon (`fileCleanupCron.js`):** Runs daily at 2:00 AM; permanently unlinks and purges CAD design files from local disk for requests in terminal rejected states (`L1_REJECTED`, `FINAL_REJECTED`, `CANCELLED`) older than 30 days.
    * **Notification Retry Daemon (`workflowNotificationCron.js`):** Runs every 15 minutes; scans `WorkflowNotificationLog` for failed email events and retries delivery up to maximum attempts.
    * **Report Scheduler (`reportScheduler.js`):** Executes scheduled report generation, compiles Excel attachments, and emails executive summaries.

---

### Module 15: User Identity, Dynamic Role Management & Plant Access Control

* **Endpoints:** `POST /api/auth/login`, `POST /api/auth/logout`, `GET /api/auth/me`, `POST /api/auth/refresh`, `POST /api/auth/forgot-password`, `PUT /api/auth/reset-password/:token`, `GET /api/users`, `PATCH /api/users/:id/role`, `GET /api/roles`, `POST /api/roles`, `GET /api/employees`, `POST /api/employees`, `GET /api/departments`
* **Services / Controllers / Models:** `authController.js`, `userController.js`, `roleController.js`, `employeeController.js`, `departmentController.js`, `UserModel.js`, `RoleModel.js`, `EmployeeModel.js`, `authMiddleware.js`
* **Functionalities:**
  * Manages enterprise authentication using JWT tokens stored in secure, HTTP-only cookies with token refresh rotations.
  * Bridges user accounts to physical employee records containing plant locations and official email addresses.
  * Implements dynamic role management: enables runtime addition of custom roles in `RoleModel` without hardcoded schema enumerations.
  * Governs an 18-point granular permission matrix stored directly on user records, auto-populated by Mongoose pre-save and pre-update hooks.
  * Implements password reset workflows with cryptographically secure, time-bounded hash tokens.

---

### Module 16: Audit Trail, User Activity Logging & System Health Monitoring

* **Endpoints:** `GET /api/user-activity/stats`, `GET /api/public/status`, `GET /api/public/stats`, `GET /api/public/recent-activity`, `GET /api/kpi-settings`, `PUT /api/kpi-settings`, `GET /api/report-settings`, `POST /api/report-settings`
* **Services / Controllers / Models:** `userActivityController.js`, `kpiSettingsController.js`, `reportSettingsController.js`, `publicRoutes.js`, `UserActivity.js`, `KPITargetSettings.js`, `ReportSettings.js`
* **Functionalities:**
  * Captures real-time user activity logs across authentication, request creation, workflow approvals, and administrative mutations.
  * Exposes unauthenticated public endpoints (`/api/public/*`) for corporate landing pages and status monitors.
  * Governs configurable KPI cycle time targets across manufacturing stages (`Initiated`, `Design`, `PR/PO`, `Sample Prod.`, `Prod. Ready`, `Released`).
  * Manages automated report subscription schedules and recipient distribution lists.

---

## 2. Module Linkages

### Architectural & Data Interconnections

The TVS-PED system enforces clean domain boundaries while establishing relational linkages across MongoDB collections through foreign key references (`ObjectId`), denormalized tracking fields, and automated lifecycle triggers.

```
┌────────────────────────────────────────────────────────────────────────────────────────┐
│                                 roles & departments                                    │
└───────────────────────────────────────────┬────────────────────────────────────────────┘
                                            │ 1:N
                                            ▼
┌────────────────────────────────────────────────────────────────────────────────────────┐
│                                employees & users                                       │
└───────┬──────────────┬─────────────┬──────────────┬─────────────┬──────────────┬───────┘
        │ 1:N          │ 1:N         │ 1:N          │ 1:N         │ 1:N          │ 1:N
        ▼              ▼             ▼              ▼             ▼              ▼
  ┌───────────┐  ┌───────────┐ ┌───────────┐  ┌───────────┐ ┌───────────┐  ┌───────────┐
  │Requester  │  │L1 Approver│ │PED Engineer│ │ Designer  │ │  Checker  │  │Final Appr.│
  └─────┬─────┘  └─────┬─────┘ └─────┬─────┘  └─────┬─────┘ └─────┬─────┘  └─────┬─────┘
        │              │             │              │             │              │
        │ Submits      │ Validates   │ Assigns      │ Uploads CAD │ 10-Point SOP │ Signs Off
        ▼              ▼             ▼              ▼             ▼              ▼
  ┌────────────────────────────────────────────────────────────────────────────────────┐
  │                                    mhrequests                                      │
  │     (mhRequestId, Plant Location, Lead-Time Estimate, Stage History, Documents)    │
  └──────────────────────────────────────────┬─────────────────────────────────────────┘
                                             │ Driven By
                                             ▼
  ┌────────────────────────────────────────────────────────────────────────────────────┐
  │                               workflowdefinitions                                  │
  │                     (DAG Canvas Nodes, Edges, Actions, SLAs)                       │
  └──────────────────────────────────────────┬─────────────────────────────────────────┘
                                             │ Transits Upon Final Approval
                                             ▼
  ┌────────────────────────────────────────────────────────────────────────────────────┐
  │                              mhdevelopmenttrackers                                 │
  │                 (Vendor Allocation, Milestone Tracking, Phase Funnel)              │
  └─────────────────────┬──────────────────────────────────────────┬───────────────────┘
                        │ 1:1                                      │ 1:N
                        ▼                                          ▼
  ┌───────────────────────────────────────────┐ ┌──────────────────────────────────────┐
  │               projectplans                │ │         vendors & loadings           │
  │     (Gantt Activities & Delay Metrics)    │ │   (Workload Allocation & QCD Scores) │
  └─────────────────────┬─────────────────────┘ └──────────────────────────────────────┘
                        │
                        │ Physical Implementation Complete
                        ▼
  ┌────────────────────────────────────────────────────────────────────────────────────┐
  │                                 assetmanagements                                   │
  │              (Tagged ASSEST/TVS/XXX, Handover Sign-Offs, As-Built Drawings)        │
  └────────────────────────────────────────────────────────────────────────────────────┘
```

* **Employees & Users (Module 15) $\rightarrow$ All Modules:** Every request action, approval, assignment, and audit log links to an authenticated `User` and `Employee` document, maintaining location constraints (`plantLocation`) across multi-plant divisions.
* **MH Requests (Module 1) $\rightarrow$ Workflow Engine (Module 2) & Studio (Module 3):** When an MH request is created, `workflowEngine.js` places it onto the active `WorkflowDefinition` graph at the initial trigger node. Subsequent transitions evaluate graph edges and node rules in real time.
* **Lead Time Engine (Module 7) & Design Library (Module 4) $\rightarrow$ MH Requests (Module 1):** During request creation and L1 validation, the lead time engine queries the `DesignLibrary` for matching equipment types. If found, it reduces estimated days, boosts confidence scores, and writes insights onto the request.
* **Secure Upload Pipeline (Module 5) $\rightarrow$ Design Creation (Module 2) & Asset Management (Module 12):** When designers upload CAD packages or engineers upload asset sign-offs, files pass through `secureUploadMiddleware.js` for magic byte validation and ClamAV scanning before persistent path resolution.
* **SOP Checklist (Module 6) $\rightarrow$ Checker Queue (Module 2):** Checkers submit scores across the 10-point checklist. If score $\ge 7/10$, the workflow engine advances the request to `DESIGN_APPROVED`; otherwise, the request reverts to `DESIGN_IN_PROGRESS` with mandatory feedback remarks.
* **MH Requests (Module 1) $\rightarrow$ Development Tracker (Module 8) $\rightarrow$ Project Plan (Module 9):** Upon final executive sign-off, the request transitions to development tracking. The system initializes an `MHDevelopmentTracker` and companion `ProjectPlan` document to monitor manufacturing milestones.
* **Vendors & Scoring (Modules 10 & 11) $\rightarrow$ Development Tracker (Module 8):** During vendor selection, engineers review vendor loading percentages, capacity gaps, and monthly QCD performance scores to assign fabrication orders.
* **Development Tracker (Module 8) $\rightarrow$ Asset Management (Module 12):** When equipment completes shop-floor implementation, the tracker triggers asset creation, assigning a sequential `ASSEST/TVS/XXX` ID and attaching verified sign-off documents.
* **Cron Schedulers (Module 14) $\rightarrow$ Workflows, Trackers, and Storage:** Background daemons sweep across requests and trackers to flag SLA escalations, detect phase bottlenecks, purge expired files, and retry failed notification events.

---

### End-to-End Operational Workflow & State Machine Governance

```
 [Employee Submits MH Request]
              │
              ▼
 [Stage 1: SUBMITTED] ────────────────► (Awaiting L1 Validation)
              │                          • AI Lead Time Estimated & Attached
              ▼                          • Automated Notification to Shift L1 Approver
 [Stage 2: L1 Approval]
              ├──────────────────────► [Decision: L1_REJECTED] ──► (Terminal Rejection)
              ▼
         [Decision: L1_APPROVED]
              │                          • L1 Approver Assigns Designer & PED Engineer
              ▼
 [Stage 3: DESIGN_IN_PROGRESS] ──────► (Designer Accesses CAD Queue)
              │                          • CAD Files Uploaded via 5-Stage ClamAV Pipeline
              ▼
 [Stage 4: DESIGN_SUBMITTED] ────────► (Awaiting Checker Review)
              │
              ▼
 [Checker 10-Point SOP Audit]
              ├──────────────────────► [Score < 7: DESIGN_REJECTED] ──► (Reverts to Designer)
              ▼
         [Score >= 7: DESIGN_APPROVED]
              │                          • Automated Escalation to Final Approver
              ▼
 [Stage 5: Final Approval]
              ├──────────────────────► [Decision: FINAL_REJECTED] ───► (Reverts to L1 Approver)
              ▼
         [Decision: FINAL_APPROVED]
              │                          • Enterprise Sign-Off Completed
              ▼
 [Stage 6: IN_PRODUCTION] ───────────► (Transfers to MH Development Tracker)
              │                          • Vendor Selected based on QCD & Capacity Gap
              │                          • PR/PO Released, Sample Fabricated & Tested
              ▼
 [Stage 7: IMPLEMENTATION] ──────────► (Physical Installation at Plant Line)
              │                          • Shop-Floor Trial Run & Handover Sign-Off
              ▼
 [COMPLETED: Asset Generation] ──────► (Physical Asset Tagged: ASSEST/TVS/XXX)
```

The system manages state transitions across four primary Finite State Machines (FSMs), enforced by database validations, pre-save hooks, and permission assertions:

#### 1. MH Request Workflow State Machine FSM (`mhrequests.workflowState`)

| Current State | Permitted Action | Target State | Triggering Actor | Required Preconditions |
| --- | --- | --- | --- | --- |
| `SUBMITTED` | `L1 Approve` | `L1_APPROVED` | L1 Approver / Admin | Validated request; PED Engineer selected; Designer optionally assigned. |
| `SUBMITTED` | `L1 Reject` | `L1_REJECTED` | L1 Approver / Admin | Mandatory rejection comment provided ($\ge 5$ characters). Terminal state. |
| `L1_APPROVED` | `Assign Designer` | `DESIGN_IN_PROGRESS` | L1 Approver / Admin | Active Designer selected from employee master matching plant location. |
| `DESIGN_IN_PROGRESS` | `Submit Design` | `DESIGN_SUBMITTED` | Assigned Designer | Design files uploaded via ClamAV pipeline; drawing details captured. |
| `DESIGN_SUBMITTED` | `Checker Approve` | `DESIGN_APPROVED` | Assigned Checker | 10-point SOP checklist answered; score $\ge 7/10$. |
| `DESIGN_SUBMITTED` | `Checker Reject` | `DESIGN_REJECTED` | Assigned Checker | Mandatory checker comment provided; score $< 7/10$. |
| `DESIGN_REJECTED` | `Revise Design` | `DESIGN_IN_PROGRESS` | Assigned Designer | Designer acknowledges checker remarks; initiates revised CAD modeling. |
| `DESIGN_APPROVED` | `Final Sign-Off` | `FINAL_APPROVED` | Final Approver / Admin | Single system-wide Final Approver credentials; sign-off comments recorded. |
| `DESIGN_APPROVED` | `Final Reject` | `FINAL_REJECTED` | Final Approver / Admin | Rejection comment captured; reverts request back to L1 Approver. |
| `FINAL_APPROVED` | `Release Prod.` | `IN_PRODUCTION` | PED Engineer / Admin | Transferred to MH Development Tracker; vendor code and milestones mapped. |
| `IN_PRODUCTION` | `Deploy Asset` | `IMPLEMENTATION` | PED Engineer / Admin | Bulk fabrication cleared; trial assembly verified on plant floor. |
| `IMPLEMENTATION` | `Complete Handover`| `COMPLETED` | PED Engineer / Admin | Sign-off certificate uploaded; sequential `ASSEST/TVS/XXX` ID generated. |

#### 2. Design Quality Review & SOP Verification FSM (`mhrequests.checkerSopResult`)

| Current SOP State | Action / Event | Target SOP State | Trigger | System Validation Rules |
| --- | --- | --- | --- | --- |
| `PENDING_REVIEW` | `Submit Incomplete` | `PENDING_REVIEW` | Checker UI | Rejected: all 10 SOP checklist items must be explicitly marked 'yes' or 'no'. |
| `PENDING_REVIEW` | `Score Below 7` | `FAILED_AUDIT` | SOP Scoring Engine | Score $< 7$; workflow triggers transition to `DESIGN_REJECTED`. |
| `PENDING_REVIEW` | `Score >= 7` | `PASSED_AUDIT` | SOP Scoring Engine | Score $\ge 7$; workflow triggers transition to `DESIGN_APPROVED`. |
| `FAILED_AUDIT` | `Resubmit CAD` | `PENDING_REVIEW` | Designer Action | New CAD version uploaded; previous SOP results reset to null. |

#### 3. MH Development Tracker Progression FSM (`mhdevelopmenttrackers.currentStage`)

| Current Stage | Allowed Action | Target Stage | Prerequisites & Business Rules |
| --- | --- | --- | --- |
| `Not Started` | `Initiate Design` | `Design` | Request final-approved; tracker created; initial drawing linked. |
| `Design` | `Release PR/PO` | `PR/PO` | Final CAD released; vendor allocated based on QCD score and capacity. |
| `PR/PO` | `Start Prototype` | `Sample Production` | Purchase order acknowledged by vendor; raw material procured. |
| `Sample Production` | `Validate Trial` | `Production Ready` | Physical sample delivered to plant; inspection protocol cleared. |
| `Production Ready` | `Clear Bulk Lot` | `Completed` | Full batch manufactured; handover sign-off executed; asset generated. |

#### 4. Vendor Capacity & Workload Allocation FSM (`vendorloadings`)

| Current Status | Event / Transition | Target Status | System Evaluation Rules |
| --- | --- | --- | --- |
| `NORMAL_CAPACITY` | `Allocate Project` | `HIGH_UTILIZATION` | Total Projects / Capacity $\ge 80\%$. |
| `HIGH_UTILIZATION` | `Allocate Project` | `OVER_CAPACITY` | Total Projects $>$ Capacity (Gap $< 0$); triggers procurement warning. |
| `OVER_CAPACITY` | `Project Completed` | `NORMAL_CAPACITY` | Total Projects decreases; gap returns to positive balance. |

---

## 3. Key Features

### Important Features & Unique Capabilities

* **Graph-Driven Visual Workflow Engine:** Replaces hardcoded controller routing with a dynamic, graph-based execution engine (`workflowEngine.js`). Workflows are modeled as Directed Acyclic Graphs (DAGs) on an interactive `@xyflow/react` canvas, allowing administrators to modify approval stages, insert automated actions, configure SLA escalations, and adapt routing rules with zero code deployments.
* **Zero-Trust 5-Stage ClamAV File Security Pipeline:** Safeguards corporate manufacturing networks from malicious CAD drawings and embedded scripts. Every upload undergoes file-size verification, quarantine staging, `file-type` magic byte inspection, local ClamAV virus scanning, and verified promotion to permanent storage, with automatic unlinking of compromised files.
* **10-Point Technical SOP Quality Checklist:** Enforces rigorous technical and ergonomic auditing during the Checker stage. Covers structural factors, pinch points, load ratings, and operator reach, requiring a strict score $\ge 7/10$ before design approval.
* **Multi-Parameter Predictive Lead-Time Engine:** Predicts equipment delivery duration and confidence scores (30%–95%) upon initial submission. Incorporates request types, plant logistics offsets, equipment standardization, and similarity matching against historical designs in the Design Library.
* **Vendor QCD Scoring & Workload Loading Matrix:** Dynamically calculates Quality, Cost, Delivery (QCD) scores on a 1–5 scale using a weighted matrix (40% Quality, 30% Cost, 30% Delivery) alongside capacity loading percentages and gaps, preventing vendor bottlenecking.
* **Automated Sequential Physical Asset Tagging:** Automatically generates standardized asset identifiers (`ASSEST/TVS/XXX`) using pre-validation regex sequencing, binding physical assets to digital sign-off records and as-built engineering drawings.
* **Automated Background Cron & Escalation Daemons:** Built-in schedulers handle hourly SLA overdue sweeps with 12-hour reminder cooldowns, weekly Monday morning KPI bottleneck alerts, and daily 2:00 AM purges of rejected CAD documents older than 30 days.
* **Interactive Multi-View Dashboards & Multi-Format Exports:** Combines real-time KPI metrics with drag-and-drop Kanban pipelines, Gantt timelines, milestone delivery calendars, and one-click report exports to PDF, Excel, and PowerPoint.

---

### Mathematical Formulas & Business Calculations

#### 1. Vendor Composite QCD Performance Score
Vendor evaluation combines quality, cost, and delivery scores using weighted basis percentages:

$$\text{QCD Score} = \left(\text{QSR} \times 0.40\right) + \left(\text{Cost} \times 0.30\right) + \left(\text{Delivery} \times 0.30\right)$$

Where $\text{QSR}, \text{Cost}, \text{Delivery} \in [1.0, 5.0]$, rounded to two decimal places:

$$\text{QCD Score} = \operatorname{round}_{2}\left(0.40 \cdot \text{QSR} + 0.30 \cdot \text{Cost} + 0.30 \cdot \text{Delivery}\right)$$

#### 2. Vendor Capacity Loading Percentage & Allocation Gap
Vendor loading evaluates active assigned projects against declared nominal monthly capacity:

$$\text{Loading Percentage} = \begin{cases} 
\operatorname{round}_{2}\left(\dfrac{\text{Total Projects}}{\text{Vendor Capacity}} \times 100\right), & \text{if } \text{Vendor Capacity} > 0 \\ 
0, & \text{otherwise} 
\end{cases}$$

$$\text{Capacity Gap} = \text{Vendor Capacity} - \text{Total Projects}$$

Where $\text{Total Projects}$ combines all active non-completed commitments:

$$\text{Total Projects} = N_{\text{completed}} + N_{\text{design}} + N_{\text{trial}} + N_{\text{bulk}}$$

#### 3. Predictive Lead Time Estimation & Confidence Clamping
The lead-time prediction engine computes total estimated days ($D_{\text{est}}$) and confidence ($C_{\text{est}}$):

$$D_{\text{est}} = \max\left(3, \; \operatorname{round}\left(D_{\text{base}} + \Delta D_{\text{type}} + \Delta D_{\text{plant}} + \Delta D_{\text{library}} + \Delta D_{\text{standard}} + \sum \Delta D_{\text{factors}}\right)\right)$$

$$C_{\text{est}} = \min\left(95, \; \max\left(30, \; \operatorname{round}\left(C_{\text{base}} + \Delta C_{\text{type}} + \Delta C_{\text{library}} + \Delta C_{\text{standard}} + \sum \Delta C_{\text{factors}}\right)\right)\right)$$

*Parameters Applied:*
* $\Delta D_{\text{plant}} = \{0 \text{ (Hosur 1/2)}, +1 \text{ (Hosur 3)}, +2 \text{ (Mysore)}, +3 \text{ (Nalagarh)}\}$
* $\Delta D_{\text{type}} = \{-2 \text{ (Modification)}, -1 \text{ (Replacement)}, +5 \text{ (New Project)}, +2 \text{ (Capacity)}\}$
* $\Delta D_{\text{library}} = -3 \text{ days if similar design exists in library, else } 0$
* $\Delta C_{\text{library}} = +10\% \text{ confidence boost if design matches}$

#### 4. Checker SOP 10-Point Audit Pass Score
The checker score counts confirmed compliance answers across the 10 standard operating rules:

$$S_{\text{SOP}} = \sum_{i=0}^{9} \mathbb{I}\left(A_i = \text{'yes'}\right)$$

$$\text{Passed} = \begin{cases} 
\text{True}, & \text{if } S_{\text{SOP}} \ge 7 \quad \text{and} \quad \sum_{i=0}^{9} \mathbb{I}\left(A_i \in \{\text{'yes'}, \text{'no'}\}\right) = 10 \\ 
\text{False}, & \text{otherwise} 
\end{cases}$$

#### 5. Cycle Time Bottleneck Identification
Stage duration is measured against configured thresholds from `KPITargetSettings`:

$$\Delta T_{\text{stage}} = \frac{T_{\text{now}} - T_{\text{stage\_start}}}{86,400,000 \text{ ms/day}}$$

$$\text{Bottleneck Flag} = \begin{cases} 
\text{True}, & \text{if } \Delta T_{\text{stage}} > T_{\text{target\_phase}} \\ 
\text{False}, & \text{otherwise} 
\end{cases}$$

#### 6. Auto-Incrementing Physical Asset Sequence ID Generator
Generates sequential asset identifiers prefixed with `ASSEST/TVS/`:

$$\text{Next Index} = \max\left(\{ k \mid \text{Asset ID matches } \texttt{ASSEST/TVS/}k \} \cup \{0\}\right) + 1$$

$$\text{Asset ID} = \texttt{ASSEST/TVS/} + \operatorname{padStart}_{3}\left(\text{Next Index}, \text{'0'}\right)$$

---

### Business Benefits

* **100% End-to-End Workflow Digitization:** Eliminates lost paperwork, verbal approvals, and untracked emails across plant engineering divisions, establishing complete operational accountability.
* **Accelerated Approval Cycle Times:** Transparent work queues, automated email triggers, and proactive SLA escalation daemons significantly reduce approval turnaround times across all 5 manufacturing facilities.
* **Zero-Trust Proprietary CAD Protection:** The on-premise 5-stage ClamAV security pipeline ensures engineering drawings and CAD files are verified and virus-scanned locally, protecting proprietary intellectual property.
* **Standardized Engineering Quality Control:** The mandatory 10-point SOP audit checklist prevents unfeasible, unsafe, or non-ergonomic equipment from reaching fabrication.
* **Optimized Vendor Allocation & Cost Management:** Transparent QCD scoring and live capacity loading charts prevent vendor overloading, identify reliable partners, and enforce delivery schedules.
* **Audit-Proof Compliance & Historical Record Keeping:** The append-only `stageHistory` audit trail and structured asset handover documentation guarantee complete compliance with industrial safety and ISO manufacturing standards.
* **Agile Operational Flexibility:** The visual Workflow Studio empowers administrators to adapt approval hierarchies, routing logic, and notification rules visually without requiring code changes or system downtime.
