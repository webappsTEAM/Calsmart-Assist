# Interior Management SaaS — Tech Stack & Modules Reference Guide

**Version:** 1.0  
**Scope:** Full-Stack Architecture, Technology Stack, and Module-by-Module Functional & Technical Reference  
**Scale Snapshot (Verified from Codebase):** 284 Prisma/PostgreSQL Models · 95 PostgreSQL API Route Modules · 65 Frontend Page Workspaces · Multi-Tenant SaaS + Safe AI Layer

---

## 1. Executive Architecture Overview

**Interior Management** is a multi-tenant, AI-native **Interior Management & Execution SaaS** built for interior design studios, turnkey fit-out contractors, and modular manufacturing businesses. It unifies the entire project lifecycle—from lead capture, 2D/3D spatial design, BOQ estimation, and commercial proposals to procurement, factory cut-list production, site execution, quality snagging, financial accounting, and external client/vendor collaboration.

### Architectural Pattern
- **Frontend:** Single-Page Application (SPA) built with **React 18**, **Tailwind CSS**, **Ant Design**, and **Three.js / React Three Fiber** for 2D/3D interactive design.
- **Backend:** Modular **Express 4** REST API (`DB_PROVIDER=postgres`) backed by **Prisma 5** ORM and **PostgreSQL 16** (migrated from legacy MongoDB/Mongoose, with legacy Mongoose models retained for reference).
- **Security & Multi-Tenancy:** Every tenant-scoped API route passes through a standardized middleware pipeline:
  1. `authPg` (JWT Bearer / HttpOnly cookie authentication)
  2. `csrfGuard` (double-submit CSRF protection for cookie-authenticated unsafe requests)
  3. `requireActiveTenant` & `enforceSubscriptionStatus` (tenant isolation & active plan checks)
  4. `requireEntitlement` & `requireModuleEnabled` (plan-level & tenant-override module gating via `moduleCatalog.js`)
  5. `routePermission` (granular RBAC permission checks)
  6. `idempotency` (safe write retries via `Idempotency-Key`) & `customFieldsGuard` (tenant custom field validation)
- **Safe AI Layer:** Centralized AI Gateway (`backend/src/modules/ai/gateway.js`) with multi-provider abstraction (OpenAI, Anthropic, Google Gemini), per-tenant token/credit metering, rate limiting, tool-execution policies, and human-in-the-loop approval runners.

---

## 2. Detailed Technology Stack

### 2.1 Frontend Stack (`frontend/package.json`)

| Layer | Technology / Package | Version | Purpose |
| :--- | :--- | :--- | :--- |
| **Core Framework** | React & React DOM | `18.2.0` | Component-based SPA with `React.lazy` code splitting |
| **Routing** | `react-router-dom` | `6.15.0` | Client-side routing under `/interior` basename |
| **Build Tooling** | `react-scripts` (CRA) | `5.0.1` | Webpack bundling, dev server (Port `3004`), Jest runner |
| **CSS & Styling** | Tailwind CSS, PostCSS, Autoprefixer | `3.3.3` / `10.4.29` / `10.4.15` | Utility-first styling, dark/system theme support |
| **UI Component Kits** | Ant Design (`antd`), `@radix-ui/react-slot`, `react-tabs` | `6.0.0` / `1.5.0` / `6.1.0` | Enterprise tables, forms, modals, and accessible primitives |
| **Styling Utilities** | `class-variance-authority`, `clsx`, `tailwind-merge` | `0.7.1` / `2.1.1` / `3.7.0` | Variant-driven UI composition & class merging |
| **Motion & Icons** | `framer-motion`, `lucide-react`, `@heroicons/react`, `@phosphor-icons/react`, `react-icons`, `@number-flow/react` | `12.23.26` / `0.544.0` / `2.0.18` / `2.1.10` / `5.5.0` / `0.6.2` | Micro-animations, KPI number transitions, icon systems |
| **3D & Spatial Engine** | `three`, `@react-three/fiber`, `@react-three/drei` | `0.169.0` / `8.18.0` / `9.122.0` | Interactive 3D room modeling, camera controls, furnishing |
| **Charts & Analytics** | `recharts` | `2.8.0` | Financial, progress, and operational dashboards |
| **PDF & Document Export** | `@react-pdf/renderer`, `jspdf`, `jspdf-autotable`, `html2canvas` | `4.3.0` / `4.2.1` / `5.0.9` / `1.4.1` | Client proposals, BOQs, POs, and visual snapshots |
| **Spreadsheet I/O** | `read-excel-file`, `write-excel-file` | `9.3.20` / `4.1.1` | Bulk BOQ, Part Master, Cut-List, and report Excel import/export |
| **HTTP & Testing** | `axios`, `@testing-library/react`, `@testing-library/jest-dom` | `1.5.0` / `16.3.3` / `6.9.1` | API client with auth interceptors; lifecycle & UAT tests |

### 2.2 Backend Stack (`backend/package.json`)

| Layer | Technology / Package | Version | Purpose |
| :--- | :--- | :--- | :--- |
| **Runtime & Server** | Node.js, Express | `4.18.2` | REST API server, middleware pipeline, static/signed file serving |
| **Database & ORM** | PostgreSQL `16`, Prisma (`prisma`, `@prisma/client`) | `5.22.0` | Primary relational database with **284 models** & migrations |
| **Legacy Compatibility** | `mongoose` | `7.5.0` | Retained for legacy MongoDB reference/compatibility |
| **Auth & Cryptography** | `jsonwebtoken`, `bcryptjs`, `otp-generator`, custom `fieldCrypto.js` | `9.0.2` / `2.4.3` / `4.0.1` | JWT sessions, password hashing, OTP verification, AES PII encryption |
| **Web Security** | `helmet`, `cors`, custom `csrf-pg.js`, `signedDownload.js` | `8.3.0` / `2.8.5` | Security headers, origin allowlisting, CSRF guard, HMAC file URLs |
| **Validation** | `zod`, `express-validator` | `4.6.7` / `7.3.1` | Schema-level input validation and sanitization |
| **Logging** | `pino`, `pino-http` | `10.4.0` / `11.0.0` | Structured JSON logging with sensitive-field redaction |
| **PDF, OCR & Fonts** | `pdf-lib`, `pdfjs-dist`, `tesseract.js`, `jspdf`, `jspdf-autotable`, `dejavu-fonts-ttf` | `1.17.1` / `4.10.38` / `7.0.0` / `4.2.1` / `5.0.9` / `2.37.3` | Floor-plan PDF extraction, OCR recognition, server-side PDF generation |
| **File Uploads & Utils** | `multer`, `moment`, `axios`, `country-state-city` | `2.0.2` / `2.30.1` / `1.13.2` / `3.2.1` | Tenant-isolated uploads, date math, outbound HTTP, geo catalogs |
| **Email & Scheduling** | `nodemailer`, `node-cron` | `10.6.3` / `4.2.1` | Transactional emails, OTPs, daily/weekly automated reports |
| **Testing** | `jest`, `supertest`, `cross-env` | `29.7.0` / `7.0.0` / `7.0.3` | Characterization, tenant-isolation, and isolated PG integration tests |

### 2.3 AI & Agentic Stack (`backend/src/modules/ai/`)

- **Central AI Gateway (`gateway.js`):** Provider-agnostic interface supporting **OpenAI** (`openai.provider.js`), **Anthropic** (`anthropic.provider.js`), **Google Gemini** (`gemini.provider.js`), and a test-only **Mock** provider (`mock.provider.js`). Outside `NODE_ENV=test`, an unconfigured provider safely returns `503 AI_NOT_CONFIGURED`.
- **Metering & Quotas (`metering.js`):** Enforces per-tenant/user RPM limits (`AI_RATE_LIMIT_RPM`), daily token budgets (`AI_TOKEN_BUDGET_DAILY`), monthly plan credit quotas, and records estimated INR cost per completion.
- **Agent Loop & Governance (`agentLoop.js`, `toolPolicy.js`, `toolRunner.js`, `approvalRunner.js`, `auditReplay.js`):** Executes structured tool calls with role-based tool policies, document retrieval (`retrieval.js`, `ingestion.js`), and approval gates for state-mutating actions.
- **15 Built-in AI Tools (`modules/ai/tools/`):** `listProjects`, `getProjectFinancials`, `getStockPosition`, `listDelayedTasks`, `listLateDeliveries`, `listOverdueInvoices`, `crmPipelineInsights`, `draftPurchaseRequest`, `submitPurchaseRequest`, `createDraftPO`, `draftPaymentReminder`, `sendPaymentReminder`, `draftWeeklyReport`, `rescheduleTask`, and `searchDocuments`.

### 2.4 Infrastructure & DevOps (`docker-compose.yml`)

- **Container Orchestration:** 4-service Docker Compose setup on an isolated `interior_management_network` bridge:
  1. `postgres` (`postgres:16-alpine`) — Primary relational database with persistent `pg_data` volume and `pg_isready` healthcheck.
  2. `postgres_test` (`postgres:16-alpine`) — Isolated test database (`pg_test_data`) for CI/local integration test suites.
  3. `backend` (Node/Express + Prisma 5) — Production API server with `backend_uploads` volume and `/api/health` healthcheck.
  4. `frontend` (React 18 + Nginx Alpine) — Compiled static SPA served via Nginx reverse proxy.

---

## 3. Detailed Explanation of Every Module

The platform is organized into **20 functional & platform modules** (spanning the 15 plan-gated SaaS modules in `moduleCatalog.js` plus core platform, financial, document, and AI/automation engines).

### 3.1 Authentication, Identity, RBAC & Multi-Tenant Core
- **Backend:** `routes/pg/auth.js`, `authAccess.js`, `employees.js`, `onboarding.js`, `tenantAdmin.js`, `platformAdmin.js`, `policies/permissions.js`
- **Frontend:** `Login.jsx`, `Signup.jsx`, `VerifyEmail.jsx`, `AcceptInvitation.jsx`, `ConfirmEmailChange.jsx`, `SetupOrganization.jsx`, `EmployeeMaster.jsx`, `EmployeeAccess.jsx`, `OrgSettings.jsx`, `PlatformAdminWorkspace.jsx`
- **What It Does:** Manages tenant registration with OTP email verification, JWT + cookie session lifecycle, employee invitations, branch/location hierarchy, and fine-grained RBAC (`routePermission`). Includes `PlatformAdminWorkspace` for SaaS operators to manage tenants, plans, and platform health, plus `fieldCrypto.js` for encrypting sensitive PII at rest.

### 3.2 SaaS Billing, Subscriptions & Module Entitlements
- **Backend:** `routes/pg/billing.js`, `saasModuleConfig.js`, `modules/billing/razorpay.provider.js`, `policies/moduleCatalog.js`, `policies/entitlements.js`
- **Frontend:** `BillingSubscription.jsx`, `OrgSettings.jsx`
- **What It Does:** Controls subscription plans (`starter`, `standard`, `professional`, `enterprise`), seat limits (`seatLimit.service.js`), and per-tenant module overrides (`moduleEntitlements`). Integrates with **Razorpay** via raw-body webhook signature verification (`/api/billing/webhook`) to handle plan upgrades, renewals, and subscription status enforcement.

### 3.3 Leads & CRM Pipeline (`leads_crm`)
- **Backend:** `routes/pg/leads.js`, `customers.js`, `customerSettings.js`, `modules/crm/lead.service.js`
- **Frontend:** `Leads.jsx`, `CustomerMaster.jsx`
- **What It Does:** Captures and tracks prospective interior clients through configurable pipeline stages, follow-up logs, source attribution, and conversion into formal `Customer` and `Project` records. Maintains centralized customer profiles, billing addresses, and project history.

### 3.4 Project Management, Scheduling & Tasks (`project_management`)
- **Backend:** `routes/pg/projects.js`, `schedule.js`, `milestones.js`, `inhouseMilestones.js`, `tasks.js`, `meetings.js`, `projectStatusUpdates.js`, `services/schedulingEngine.service.js`, `workingCalendar.service.js`
- **Frontend:** `ProjectMaster.jsx`, `ProjectSchedule.jsx`, `MilestoneManagement.jsx`, `MilestoneTracking.jsx`, `InhouseMilestone.jsx`, `TasksCalendarWorkspace.jsx`
- **What It Does:** Central hub for project lifecycle management. Supports Work Breakdown Structures (WBS), baseline vs. actual scheduling, working-day calendars, dependency-aware task rescheduling, client-facing and in-house milestones, meeting minutes, and executive status updates.

### 3.5 Design Studio — 2D/3D Floor Plans & Product Library (`design_studio`)
- **Backend:** `routes/pg/designStudio.js`, `productLibrary.js`, `ffeSchedules.js`, `modules/design/*` (`floorGeometryEngine.js`, `wallTopologyEngine.js`, `autoFurnishEngine.js`, `staircaseEngine.js`, `pdfFloorPlanExtractor.js`, `svgFloorPlanParser.js`, `rasterFloorPlanExtractor.js`, `geometryIntegrityValidator.js`)
- **Frontend:** `DesignStudio.jsx`, `ProductLibrary.jsx`
- **What It Does:** An architectural 2D/3D spatial design suite powered by Three.js/React Three Fiber. Supports importing floor plans from PDF, SVG, or raster images (with OCR/geometry extraction), building parametric wall/room topologies and staircases, running rule-based **Auto-Furnish**, managing reusable 3D/catalog items in `ProductLibrary`, and generating FF&E (Furniture, Fixtures & Equipment) schedules synced to BOQs.

### 3.6 BOQ, Costing, Budgets & Variations (`boq_budget`)
- **Backend:** `routes/pg/boq.js`, `boqSettings.js`, `projectBudgets.js`, `costLedger.js`, `variations.js`, `modules/estimation/boq.calc.js`, `boq.revision.js`
- **Frontend:** `BoqWorkspace.jsx`, `BOQCostingWorkspace.jsx`, `CustomerBoqManagement.jsx`, `InHouseBoqManagement.jsx`, `ProjectBudgetManagement.jsx`, `BOQPDFPreview.jsx`
- **What It Does:** Manages Customer BOQs (client-facing pricing, margins, taxes) and In-House BOQs (internal cost breakdown, assemblies, material/labour rates). Tracks BOQ revisions, links directly to `ProjectBudget` baselines, records real-time actuals in `costLedger`, and handles scope variations.

### 3.7 Commercial, Estimates & Proposals (`estimates_proposals`)
- **Backend:** `routes/pg/commercial.js`, `modules/estimation/*`
- **Frontend:** `EstimatesProposals.jsx`, `EstimateEditor.jsx`
- **What It Does:** Powers pre-contract commercial workflows—building structured estimates, branded proposals, payment schedules, and contract amendments. Enforces role-based field stripping on reads so non-privileged users cannot view internal cost/margin figures.

### 3.8 Change Orders (`change_orders`)
- **Backend:** `routes/pg/variations.js`, `modules/estimation/variation.service.js`
- **Frontend:** `ChangeOrders.jsx`, `ChangeOrderForm.jsx`
- **What It Does:** Formalizes post-contract scope changes, cost/schedule impact assessments, client approval routing, and automatic reconciliation into project budgets and active BOQs.

### 3.9 Procurement & Subcontracting (`procurement`)
- **Backend:** `routes/pg/purchaseRequests.js`, `rfq.js`, `purchaseOrders.js`, `purchases.js`, `procurement.js`, `goodsReceipts.js`, `receipts.js`, `purchaseReturns.js`, `subcontracts.js`
- **Frontend:** `ProcurementWorkspace.jsx`
- **What It Does:** End-to-end procure-to-pay workflow: Material Requisitions (PR) → Request for Quotation (RFQ) & supplier bid evaluation → Purchase Order (PO) issuance & amendments → Goods Receipt Notes (GRN) with quality checks → Purchase Returns → Subcontractor work orders and RA bill tracking.

### 3.10 Inventory, Warehouses & Dispatches (`inventory`)
- **Backend:** `routes/pg/inventory.js`, `warehouse.js`, `reorder.js`, `dispatches.js`, `stockCounts.js`, `materialExecution.js`, `traceability.js`, `parts.js`, `partSettings.js`
- **Frontend:** `InventoryManagement.jsx`, `WarehouseManagement.jsx`, `Dispatches.jsx`, `PartMaster.jsx`
- **What It Does:** Multi-warehouse stock ledger tracking raw materials, hardware, and finished goods. Provides a centralized `PartMaster` catalog with UOM conversions, automated reorder-point alerts, stock reservation per project, cycle/physical stock counts, lot traceability, and outward material dispatches to sites or factory floors.

### 3.11 Production & Cut-List Management (`production_management`)
- **Backend:** `routes/pg/production.js`, `productionWorkspace.js`, `cutList.js`, `services/production*.service.js`
- **Frontend:** `ProductionWorkspace.jsx`, `CutListImporter.jsx`
- **What It Does:** Manages modular factory manufacturing: importing panel cut-lists (Excel/CSV), planning production batches, tracking Work-In-Progress (WIP) stages (cutting, edge-banding, boring, assembly, QC), managing scrap/remnants, and coordinating production subcontracting.

### 3.12 Site Operations & Daily Progress Reports (`site_operations`)
- **Backend:** `routes/pg/siteExecution.js`, `dpr.js`, `labour.js`, `services/site*.service.js`
- **Frontend:** `SiteOperations.jsx`, `DailyReportForm.jsx`
- **What It Does:** Digitizes on-site execution with Daily Progress Reports (DPR), labour attendance and productivity logs, site mobilization/safety checklists, site material consumption, measurements, and site instructions.

### 3.13 Quality Management & Snagging (`quality_management`)
- **Backend:** `routes/pg/quality.js`, `snags.js`, `modules/quality/snag.service.js`, `services/qualityLifecycle.service.js`
- **Frontend:** `QualityManagement.jsx`
- **What It Does:** Enforces QA/QC inspection checklists across factory production and site installation. Logs defects/snags with photo evidence, assigns rectification owners and SLAs, and tracks closure verification prior to client handover.

### 3.14 Handover, Warranties & Aftercare (`handover_aftercare`)
- **Backend:** `routes/pg/handover.js`, `warranties.js`, `modules/quality/warranty.service.js`, `services/warrantyAftercare.service.js`
- **Frontend:** `HandoverAftercareWorkspace.jsx`
- **What It Does:** Orchestrates formal project closeout: compiling handover dossiers (as-built drawings, manuals, sign-off certificates), activating product/workmanship warranties, and managing post-handover aftercare/service tickets.

### 3.15 Financial Operations, Payables & Accounting Export
- **Backend:** `routes/pg/payments.js`, `vendorPayments.js`, `billingPayables.js`, `financeOperations.js`, `projectExpenditures.js`, `logisticExpenditures.js`, `miscellaneousExpenditures.js`, `accountingExport.js`
- **Frontend:** `FinancialWorkspace.jsx`, `PaymentMaster.jsx`, `Vendorpayment.jsx`, `ProjectExpenditureManagement.jsx`, `LogisticExpenditureManagement.jsx`, `MiscellaneousExpenditures.jsx`, `ProfitLossSummary.jsx`
- **What It Does:** Consolidates client receivables/receipts, 3-way invoice matching & vendor payables, project/logistic/miscellaneous expense tracking, real-time project Profit & Loss (P&L) summaries, and structured accounting exports (e.g., Tally/ERP-ready ledgers).

### 3.16 Supplier Relationship Management (SRM) & Vendor Portal (`supplier_management`)
- **Backend:** `routes/pg/srm.js`, `vendors.js`, `vendorPortal.js`, `vendorPortalAdmin.js`
- **Frontend:** `SupplierManagementWorkspace.jsx`, `VendorMaster.jsx`, `portal/VendorPortal.jsx`, `PortalManagementWorkspace.jsx`
- **What It Does:** Manages vendor onboarding, compliance/KYC documents, performance scorecards, and a dedicated **Vendor Portal** (`/portal/vendor`) where suppliers view RFQs, submit quotes, acknowledge POs, update delivery schedules, and upload invoices.

### 3.17 Client Portal & Public Approvals (`client_portal`)
- **Backend:** `routes/pg/clientPortal.js`, `clientPortalAdmin.js`, `approvalLinks.js`, `publicApprovals.js`
- **Frontend:** `portal/ClientPortal.jsx`, `ClientPortalAdmin.jsx`, `PortalManagementWorkspace.jsx`
- **What It Does:** Provides a branded external **Client Portal** (`/portal/client`) for homeowners/enterprise clients to view project timelines, 3D designs, site progress photos, invoices, and raise support requests—plus token-signed **Public Approval Links** for one-click BOQ/design/variation sign-offs.

### 3.18 Document Studio, Approvals & Customization Platform
- **Backend:** `routes/pg/documentStudio.js`, `documents.js`, `customization.js`, `configurableLists.js`, `approvalRules.js`, `approvalRequests.js`, `approvalWorkflow.js`
- **Frontend:** `DocumentsWorkspace.jsx`, `CustomizationStudio.jsx`, `CustomizationWorkflowWorkspace.jsx`, `components/Settings/DocumentCustomizationStudio.jsx`, `MyApprovals.jsx`
- **What It Does:** Enables no-code tenant customization: custom fields on entities (validated via `customFieldsGuard`), configurable dropdown lists, multi-step conditional **Approval Rules & Chains**, centralized document vault, and **Document Customization Studio** for branding PDF templates (BOQ, Proposal, PO, Invoice).

### 3.19 Reports, Analytics & E2E Workflow Tracking (`reports_analytics`)
- **Backend:** `routes/pg/reports.js`, `dashboard.js`, `e2eWorkflow.js`, `audit.js`, `search.js`
- **Frontend:** `Reports.jsx`, `Dashboard.jsx`, `AuditLog.jsx`
- **What It Does:** Provides executive KPIs, cross-module operational & financial reports (with PDF/Excel export), global search across entities, end-to-end project traceability (`e2eWorkflow`), and immutable security/compliance audit logs (`AuditLog`).

### 3.20 AI Workspace, Automation, Webhooks & Omnichannel Notifications
- **Backend:** `routes/pg/ai.js`, `aiChatSessions.js`, `automation.js`, `webhooks.js`, `whatsapp.js`, `notifications.js`, `support.js`
- **Frontend:** `AiWorkspace.jsx`, `AutomationAlertsWorkspace.jsx`, `InboxWorkspace.jsx`, `WebhookSettings.jsx`
- **What It Does:** Houses the conversational **AI Workspace** (chat sessions + specialized agents for project, finance, and procurement insights), rule-based **Automation & Alerts** (`node-cron` scheduler), **WhatsApp** messaging integration, in-app notification inbox, and HMAC-signed outbound **Webhooks** with configurable retry limits.

---

## 4. Quick Reference: Module-to-Route & Entitlement Map

| SaaS Catalog Key (`moduleCatalog.js`) | Primary API Mounts | Starter | Standard | Pro / Ent |
| :--- | :--- | :---: | :---: | :---: |
| `leads_crm` | `/api/leads` | Yes | Yes | Yes |
| `project_management` | `/api/projects`, `/api/schedule`, `/api/milestones`, `/api/tasks`, `/api/approvals` | Yes | Yes | Yes |
| `design_studio` | `/api/design-studio`, `/api/product-library`, `/api/ffe` | Yes | Yes | Yes |
| `boq_budget` | `/api/boq`, `/api/project-budgets`, `/api/cost-entries`, `/api/accounting/export` | Yes | Yes | Yes |
| `estimates_proposals` | `/api/commercial` | Yes | Yes | Yes |
| `reports_analytics` | `/api/reports`, `/api/e2e-workflows` | Yes | Yes | Yes |
| `procurement` | `/api/purchase-requests`, `/api/rfqs`, `/api/purchase-orders`, `/api/goods-receipts`, `/api/subcontracts` | — | Yes | Yes |
| `inventory` | `/api/inventory`, `/api/warehouses`, `/api/dispatches` | — | Yes | Yes |
| `production_management` | `/api/production`, `/api/cut-list` | — | — | Yes |
| `site_operations` | `/api/site-execution`, `/api/daily-progress-reports` | — | — | Yes |
| `quality_management` | `/api/quality`, `/api/snags` | — | — | Yes |
| `handover_aftercare` | `/api/handover`, `/api/warranties` | — | — | Yes |
| `client_portal` | `/api/client-portal` | — | — | Yes |
| `supplier_management` | `/api/srm`, `/api/vendor-portal-admin` | — | — | Yes |
| `change_orders` | `/api/change-orders` | — | — | Yes |
