# CalTIMS — Detailed Tech Stack & Module Architecture Guide

**Project:** CalTIMS (Time, Attendance, Geo-Location, HRMS, Payroll & Statutory Compliance Platform)  
**Architecture:** Multi-Tenant SaaS & On-Premises Enterprise Web Application  
**Generated:** December 7, 2026  

---

## 1. Executive Overview

**CalTIMS** is a full-stack, multi-tenant enterprise workforce management, time-tracking, geo-fenced attendance, HRMS, and payroll/statutory compliance platform. It supports both **Private Sector** payroll (customizable CTC structures, formula-driven salary components, Form 16, TDS 24Q/26Q, PT, PF/ESI, Gratuity) and **Government Sector** payroll (**VII CPC Pay Matrix**, contract teacher billing, supplementary bills).

The platform is built on a **React 18 + Vite** SPA frontend and a **Node.js + Express** modular backend backed by **PostgreSQL 16** (with **PgBouncer** transaction pooling and **Prisma ORM**), **Redis 7** (caching, pub/sub, Socket.IO scaling, and job queuing), and **Cloudflare R2** for S3-compatible document/media storage.

---

## 2. Detailed Technology Stack

### 2.1 Frontend Stack (`/frontend`)

| Layer | Technology / Package | Version | Purpose |
| :--- | :--- | :--- | :--- |
| **Core Framework** | React (`react`, `react-dom`) | `^18.3.1` | Component-based UI rendering |
| **Build Tool** | Vite (`vite`, `@vitejs/plugin-react`) | `^5.2.10` | Fast HMR dev server & production bundling |
| **Routing** | React Router DOM (`react-router-dom`) | `^6.26.1` | Client-side routing with dynamic subpath (`/caltims`) support |
| **Styling** | Tailwind CSS + PostCSS + Autoprefixer | `^3.4.3` | Utility-first responsive UI styling (`tailwind-merge`, `clsx`) |
| **Server State** | TanStack React Query (`@tanstack/react-query`) | `^5.28.0` | API caching, background refetching, mutations & devtools |
| **Client State** | Zustand (`zustand`) | `^4.5.2` | Lightweight global stores (`authStore`, `settingsStore`, `themeStore`, `uiStore`) |
| **Forms & Validation** | React Hook Form + Zod (`@hookform/resolvers`) | `^7.51.1` / `^3.23.0` | Schema-driven form validation and state management |
| **HTTP Client** | Axios (`axios`) | `^1.7.7` | REST API communication with interceptors for JWT refresh |
| **Real-Time** | Socket.IO Client (`socket.io-client`) | `^4.8.3` | Live notifications, payroll progress, and presence updates |
| **Data Visualization** | Recharts (`recharts`) | `^2.12.3` | Analytics dashboards, payroll charts, and compliance metrics |
| **Calendar & Scheduling** | React Big Calendar (`react-big-calendar`) | `^1.11.3` | Interactive shift, holiday, and company event calendars |
| **Date Utilities** | `date-fns`, `moment` | `^3.6.0` / `^2.30.1` | Date formatting, financial year calculations, and timezone handling |
| **Animations & Icons** | Framer Motion (`^12.38.0`), Lucide React (`^0.376.0`) | Latest | Micro-interactions, drawers, modals, and vector iconography |
| **Client-Side Exports** | `jspdf` (`^4.2.1`), `html-to-image` (`^1.11.13`) | Latest | Exporting charts, statements, and reports directly from UI |
| **UX & Onboarding** | React Joyride (`^3.0.0`), React Hot Toast (`^2.4.1`) | Latest | Guided product tours and toast notifications |
| **Shaders / Visuals** | `@paper-design/shaders-react` | `^0.0.72` | Visual shader effects for landing/auth surfaces |
| **Testing** | Vitest (`^1.5.0`), Testing Library, `jsdom` | Latest | Unit and component testing for hooks, utils, and UI flows |

---

### 2.2 Backend & API Stack (`/backend`)

| Layer | Technology / Package | Version | Purpose |
| :--- | :--- | :--- | :--- |
| **Runtime & Framework** | Node.js (`>=18`, Docker `node:20-slim`) + Express | `^4.18.3` | Modular REST API server with domain-based routing |
| **ORM & Schema** | Prisma (`@prisma/client`, `prisma`) | `^5.22.0` | Type-safe database access across 80+ PostgreSQL models |
| **Authentication** | `jsonwebtoken` (`^9.0.2`), `bcryptjs` (`^2.4.3`), `passport` (`^0.7.0`) | Latest | JWT access/refresh tokens, password hashing, session control |
| **Social OAuth** | `passport-google-oauth20`, `passport-microsoft` | `^2.0.0` / `^2.1.0` | Enterprise Google Workspace & Microsoft Entra ID SSO |
| **Validation** | `joi` (`^17.12.2`), `express-validator` (`^7.1.0`) | Latest | Request payload, query, and parameter validation |
| **Security Middleware** | `helmet` (`^7.1.0`), `cors` (`^2.8.5`), `express-rate-limit` (`^7.5.1`) | Latest | CSP headers, CORS allowlisting, and tiered rate limiting |
| **Real-Time** | Socket.IO (`^4.8.3`) + `@socket.io/redis-adapter` (`^8.3.0`) | Latest | Multi-instance WebSocket broadcasting via Redis pub/sub |
| **Job Scheduling** | `node-cron` (`^4.2.1`) | Latest | Automated payroll, compliance, calendar, and biometric sync jobs |
| **PDF & Document Gen** | `pdfkit` (`^0.15.0`), `puppeteer` (`^24.40.0`) | Latest | Payslips, Form 16, compensation letters, and audit reports |
| **Spreadsheets & CSV** | SheetJS `xlsx` (`0.20.3`), `json2csv` (`^6.0.0-alpha.2`) | Latest | Bulk employee/payroll Excel imports and statutory CSV/XLSX exports |
| **File Uploads** | `multer` (`^1.4.5-lts.1`) | Latest | Multipart upload handling for proofs, selfies, and bulk sheets |
| **Email & Comms** | `nodemailer` (`^9.0.3`) | Latest | Transactional emails, OTPs, payslips, and renewal reminders |
| **Logging** | `winston` (`^3.13.0`), `winston-daily-rotate-file`, `morgan` | Latest | Structured HTTP & application logging with daily log rotation |
| **HTTP & Utilities** | `axios` (`^1.7.7`), `compression`, `date-fns`, `uuid`, `dotenv` | Latest | External API calls, gzip compression, and UUID generation |
| **Testing & Linting** | `jest` (`^29.7.0`), `supertest` (`^7.0.0`), `eslint` (`^8.57.0`) | Latest | Unit/integration API testing and code quality checks |

---

### 2.3 Data, Caching, Storage & External Integrations

| Component | Technology | Purpose & Configuration |
| :--- | :--- | :--- |
| **Primary Database** | **PostgreSQL 16** (`postgres:16`) | Multi-tenant relational store for all HR, timesheet, geo, and payroll data |
| **Connection Pooler** | **PgBouncer** (`edoburu/pgbouncer`) | Transaction-mode pooling (`MAX_CLIENT_CONN=1000`, `DEFAULT_POOL_SIZE=50`) |
| **In-Memory Store** | **Redis 7 Alpine** (`redis:7-alpine`, `ioredis`, `redis`) | Session/rate-limit store, Socket.IO adapter, and background job queue |
| **Object Storage** | **Cloudflare R2** (S3-compatible) | Custom zero-dependency AWS SigV4 client (`r2Storage.service.js`) with local fallback |
| **Payments** | **Razorpay** (`razorpay ^2.9.6`) | SaaS subscription checkout, order creation, and HMAC webhook verification |
| **AI Capabilities** | **OpenAI** (`openai ^6.36.0`) | AI-assisted project insights and productivity analysis (`projectAI.service.js`) |
| **Cloud / Calendar** | **Google APIs** (`googleapis ^171.4.0`) | Google Calendar integration and workspace sync |
| **Biometric Hardware** | **Hikvision & HikCentral** | Automated cron polling and log parsing for physical attendance devices |
| **Web Server / Proxy** | **Nginx** (`nginxinc/nginx-unprivileged:stable-alpine`) | Non-root static SPA serving on port `8080` and API reverse proxying |
| **Containerization** | **Docker & Docker Compose** | Orchestrated multi-container deployment with healthchecks and resource limits |

---

## 3. Important Modules & Detailed Explanations

CalTIMS is organized into **34 backend domain modules** (`backend/src/modules/`) and **21 frontend feature modules** (`frontend/src/features/`), supported by shared services and middleware. Below is the complete breakdown grouped by functional domain.

---

### Domain 1: Core Identity, Multi-Tenancy & Access Control

#### 1. `auth` (Authentication & Session Security)
- **Backend:** `auth.controller.js`, `auth.routes.js`, `auth.service.js`, `auth.validation.js` | **Frontend:** `LoginPage`, `SignupPage`, `ForgotPasswordPage`, `ResetPasswordPage`, `OAuthSuccessPage`, `OnboardingPage`
- **Explanation:** Manages user registration, tenant onboarding, JWT access/refresh token issuance, OTP-based password resets, and Google/Microsoft OAuth 2.0 social logins via Passport. Protected by a strict `authLimiter` (30 requests / 15 min per IP+email).

#### 2. `users` (User, Employee & Role Management)
- **Backend:** `user.controller.js`, `user.model.js`, `user.service.js`, `role.controller.js`, `role.model.js`, `role.routes.js` | **Frontend:** `employees/` (`EmployeesPage`, `EmployeeFormPage`, `EmployeeDetailPage`, `ProfilePage`)
- **Explanation:** Handles employee master data, bulk CSV/Excel employee imports, profile management, and dynamic Role-Based Access Control (RBAC). Supports custom organization-scoped roles and fine-grained permission assignments.

#### 3. `organizations` (Multi-Tenant Isolation)
- **Backend:** `organization.model.js`
- **Explanation:** Anchors the multi-tenant data model in PostgreSQL. Every core entity (employees, timesheets, payroll batches, tax configs, geo-locations) carries an `organizationId` foreign key, ensuring strict tenant data isolation across private and government (`sector`) organizations.

#### 4. `team` (Department, Designation & Hierarchy)
- **Backend:** `team.controller.js`, `team.routes.js`, `team.service.js` | **Frontend:** `TeamManagementPage.jsx`
- **Explanation:** Manages organizational structure including departments, designations, reporting manager hierarchies, and team-level views for approvals and attendance tracking.

#### 5. `admin` (Platform & Tenant Administration)
- **Backend:** `admin.controller.js`, `admin.routes.js` | **Frontend:** `admin/` (`AdminDashboard`, `MetricCard`)
- **Explanation:** Provides super-admin and organization-admin operational controls, system health metrics, tenant-wide summaries, and administrative overrides.

#### 6. `settings` (Organization & Module Configuration)
- **Backend:** `settings.model.js`, `settings.routes.js`, `payrollModulesConfig.service.js`, `permissionAuditLog.model.js` | **Frontend:** `settings/` (`ConfigurationCenterTab`, `BrandingTab`, `UsersAndRolesTab`, `PayrollModulesTab`, `ComplianceLocksTab`, `IntegrationsTab`, etc.)
- **Explanation:** Central configuration hub for company branding, leave/timesheet/payroll policies, feature toggles (`payrollModulesConfig`), compliance period locks, and permission change audit trails.

---

### Domain 2: Time, Attendance, Geo-Location & Biometrics

#### 7. `timesheets` & `shifts` (Time Tracking & Roster Management)
- **Backend:** `timesheet.controller.js`, `timesheet.service.js`, `timesheet.model.js`, `shifts.routes.js` | **Frontend:** `timesheets/` (`TimesheetEntryPage`, `TimesheetHistoryPage`, `AdminTimesheetPage`, `AdminTimesheetCompliancePage`, `ShiftsPage`)
- **Explanation:** Powers daily/weekly timesheet logging, project/task hour allocation, multi-level approval workflows, timesheet compliance tracking, and employee shift/roster scheduling.

#### 8. `geolocation` (Geo-Fenced Attendance & Selfie Verification)
- **Backend:** `geofence.engine.js`, `geolocation.controller.js`, `geolocation.service.js`, `verification.controller.js`, `verification.service.js` | **Frontend:** `timesheets/` (`GeoFenceVerificationPage`, `LocationDashboardPage`, `EnterpriseGeoMap`, `PhotoCaptureModal`, `StartDayVerificationCard`, `EndDayVerificationCard`, `AdminVerificationReviewPanel`) & `settings/` (`LocationManagementPage`, `LocationPolicyPage`, `GeoLocationHubTab`)
- **Explanation:** Enforces GPS-based geo-fencing around authorized office/site coordinates (`geofence.engine.js`), captures start-of-day and end-of-day selfie verifications (`faceValidation.service.js`), tracks presence intervals, and provides an admin review queue for location exceptions.

#### 9. `attendance` (Biometric Hardware Sync — Hikvision & HikCentral)
- **Backend:** `attendance.service.js`, `device.model.js`, `hikvision.controller.js`, `hikvision.cron.js`, `hikvision.parser.js`, `hikvision.service.js`, `hikcentral.cron.js`, `hikcentral.parser.js`, `hikcentral.service.js`
- **Explanation:** Integrates directly with physical biometric attendance terminals (Hikvision & HikCentral) via scheduled cron jobs and parsers, normalizing punch logs into CalTIMS attendance records.

#### 10. `leaves` (Leave Management & Balances)
- **Backend:** `leave.model.js`, `leave.routes.js`, `leave.service.js`, `leave.validation.js` | **Frontend:** `leaves/` (`LeavePage.jsx`)
- **Explanation:** Manages configurable leave types, accrual/balance tracking, leave applications, manager approval/rejection workflows, and integration with payroll LOP (Loss of Pay) and leave encashment.

#### 11. `calendar` (Company Events, Holidays & External Sync)
- **Backend:** `calendar.cron.js`, `calendar.model.js`, `calendar.routes.js`, `calendar.service.js` | **Frontend:** `calendar/` (`CalendarPage`, `AdminCalendarPage`, `CalendarWidget`, `CalendarEventModal`)
- **Explanation:** Maintains organization holiday calendars, company events, and external calendar integrations (e.g., Google Calendar) used by working-day and payroll calculators.

---

### Domain 3: Project, Task & Productivity Management

#### 12. `projects` (Project Tracking & AI Productivity)
- **Backend:** `project.model.js`, `project.routes.js`, `project.service.js`, `projectAI.service.js`, `projectProductivity.service.js` | **Frontend:** `projects/` (`ProjectsPage.jsx`)
- **Explanation:** Manages client/internal projects, budgets, billable hours, and team assignments. Includes `projectAI.service.js` (powered by OpenAI) and `projectProductivity.service.js` to analyze timesheet utilization and project efficiency.

#### 13. `tasks` (Task Assignment & Tracking)
- **Backend:** `task.controller.js`, `task.model.js`, `task.routes.js`, `task.service.js` | **Frontend:** `tasks/` (`TasksPage.jsx`)
- **Explanation:** Provides granular task creation, status tracking, and linkage to projects and employee timesheet entries.

---

### Domain 4: Enterprise Payroll, Compensation & Adjustments

#### 14. `payroll` (Core Payroll Engine, Payslips & Batch Processing)
- **Backend:** `payroll.service.js`, `payroll.queue.js`, `payroll.worker.js`, `payroll.chunker.js`, `payroll.scheduler.js`, `ctcBreakdown.service.js`, `compensationVersion.service.js`, `compensationLetterPdf.service.js`, `compensationStatementPdf.service.js`, `payslip.service.js`, `payslipRenderer.js`, `payslipTemplate.service.js`, `hourManagement.service.js`, `workingDays.service.js`, `excelReport.service.js`, `industryPresets.js` | **Frontend:** `payroll/` (`RunPayroll`, `PayrollExecution`, `PayrollHistory`, `PayrollSetupWizard`, `MyPayslipsPage`, `MyCompensationPage`, `HourManagementPage`, `IncrementsPage`, `LoansPage`, `ReimbursementsPage`, `PayslipTemplatesTab`)
- **Explanation:** The core payroll engine. Supports chunked/queued batch payroll execution via Redis workers (`payroll.chunker.js`, `payroll.worker.js`) for high-scale runs, CTC breakdown modeling, versioned compensation letters, customizable payslip templates rendered to PDF, hour-based pay, working-day calculations, and bank/register Excel exports.

#### 15. `formulaEngine` (Dynamic Salary Formula Evaluator)
- **Backend:** `dependencyResolver.js`, `evaluator.js`, `formula.service.js`
- **Explanation:** A topological dependency resolver and safe expression evaluator for custom salary components (e.g., calculating HRA, Special Allowance, or PF dynamically from Basic/Gross formulas without hardcoding).

#### 16. `policyEngine` (Organization & Payroll Rule Engine)
- **Backend:** `organizationPolicy.model.js`, `payrollPolicy.model.js`, `policy.controller.js`, `policy.routes.js`, `policy.service.js` | **Frontend:** `PolicySettings.jsx`, `PayrollPolicyTab.jsx`
- **Explanation:** Stores and evaluates tenant-specific HR and payroll policies (rounding rules, overtime multipliers, attendance grace periods, and LOP rules).

#### 17. `arrears` (Retrospective Salary Arrears & Adjustments)
- **Backend:** `arrears.controller.js`, `arrears.routes.js`, `arrears.service.js`, `arrears.validation.js` | **Frontend:** `arrears/` (`AdminArrearsPage`, `ArrearsDetailPage`, `EmployeeArrearsPage`, `PayrollAdjustmentsPage`, `MyPayrollAdjustmentsPage`)
- **Explanation:** Calculates and processes retrospective salary revisions, one-time bonuses, and payroll adjustments across historical pay periods.

#### 18. `discrepancies` (Payroll Discrepancy Resolution)
- **Backend:** `discrepancies.controller.js`, `discrepancies.routes.js`, `discrepancies.service.js`, `discrepancies.validation.js` | **Frontend:** `discrepancies/` (`AdminDiscrepanciesPage`, `EmployeeDiscrepanciesPage`)
- **Explanation:** Enables employees to flag payslip or attendance discrepancies and routes them through an admin review and resolution workflow.

#### 19. `nightShift` (Night Shift Allowance Claims)
- **Backend:** `nightShift.controller.js`, `nightShift.routes.js`, `nightShift.service.js`, `nightShift.validation.js` | **Frontend:** `nightShift/` (`AdminNightShiftPage`, `EmployeeNightShiftPage`)
- **Explanation:** Manages employee night-shift allowance claims, manager/admin approvals, and automated payout inclusion in payroll runs.

#### 20. `contractors` (Contractor & Vendor Payouts)
- **Backend:** `contractor.controller.js`, `contractor.routes.js`, `contractor.service.js`, `contractor.validation.js`
- **Explanation:** Tracks non-payroll/contractual workforce engagements, invoicing, and TDS deductions under contractor categories.

---

### Domain 5: Statutory, Indian Tax Compliance & Government Payroll

#### 21. `compliance` (Statutory Compliance, F&F, Loans & Form 16)
- **Backend:** `compliance.routes.js`, `me.routes.js`, `complianceReports.service.js`, `declarationWindow.service.js`, `fnf.service.js`, `form16.service.js`, `form16Eligibility.service.js`, `gratuityRuleEngine.service.js`, `leaveEncashment.service.js`, `loanAdvance.service.js`, `professionalTax.routes.js`, `professionalTaxRemittance.service.js`, `professionalTaxRule.service.js`, `statutoryRuleEngine.service.js`, `statutoryWageBasisResolver.service.js`, `statutoryWageEngine.service.js`, `taxComplianceAdmin.service.js`, `taxEligibility.service.js`, `tdsReturn.service.js` | **Frontend:** `payroll/` (`FnFSettlementPage`, `Form16Page`, `TaxDeclarationPage`, `TDSReturnsPage`, `LoansPage`)
- **Explanation:** Implements Indian statutory compliance: state-wise Professional Tax (PT) rules & remittances, Gratuity calculation, Leave Encashment, Full & Final (FnF) settlement, employee loans/advances, investment declaration windows, and Form 16 generation.

#### 22. `statutory` (PF, ESI & Statutory Masters)
- **Backend:** `statutory.controller.js`, `statutory.routes.js`, `statutory.service.js`, `statutory.validation.js`
- **Explanation:** Manages statutory PF/ESI/LWF configurations, wage ceilings, and employer/employee contribution rules.

#### 23. `taxCompliance` (Enterprise TDS, Challans, 24Q/26Q & TRACES)
- **Backend:** `taxConfig.service.js`, `employeeTaxProfile.service.js`, `regimeSync.service.js`, `taxDeclarationWorkflow.service.js`, `taxComputationSnapshot.service.js`, `perquisite.service.js`, `exemptIncome.service.js`, `salaryRevision.service.js`, `tdsLedger.service.js`, `challan.service.js`, `interestEngine.service.js`, `lateFeeEngine.service.js`, `form24q.service.js`, `form26q.service.js`, `form27a.service.js`, `fvuValidation.service.js`, `panValidation.service.js`, `digitalSignature.service.js`, `tracesIntegration.service.js`, `tracesParser.service.js`, `businessPartner.routes.js`, `dashboard.service.js` | **Frontend:** `payroll/taxCompliance/` (`TaxComplianceWorkspace`, `TaxComplianceDashboard`, `ChallansTab`, `Returns24QTab`, `Returns26QTab`, `TracesTab`, `TDSLedgerTab`, `ProofVerificationTab`, `Form16AdminTab`, `TaxReconciliationTab`, `PTRemittanceTab`)
- **Explanation:** A full-scale Indian TDS compliance engine supporting Old vs. New Tax Regime synchronization, investment proof verification, perquisites & exemptions, TDS ledgering, Challan 281 management, Section 201(1A) interest & Section 234E late fee engines, Form 24Q/26Q/27A generation, FVU validation, PAN verification, DSC signing, and TRACES portal integration.

#### 24. `govtPayroll` (VII CPC Government Payroll & Academic Billing)
- **Backend:** `viiCpc.service.js`, `contractTeacher.service.js`, `supplementaryBill.service.js`, `govtPayroll.routes.js`, `import.routes.js` | **Frontend:** `payroll/` (`GovtPayrollPage`, `SupplementaryBillPage`)
- **Explanation:** Tailored for government and educational institutions (e.g., AECS): implements the **7th Central Pay Commission (VII CPC) Pay Matrix**, Dearness Allowance (DA) & government advances, hourly/contract teacher billing, and supplementary pay bills.

---

### Domain 6: Employee Lifecycle, Operations & Reporting

#### 25. `exit` (Employee Separation & Clearance)
- **Backend:** `exit.routes.js`, `exitConfig.service.js`, `exitNotice.service.js`, `exitWorkflow.service.js` | **Frontend:** `exit/` (`ExitRequestsPage`, `MyExitRequestPage`), `settings/` (`ExitManagementTab`)
- **Explanation:** Automates resignation submission, notice period tracking, multi-department exit clearance checklists, exit interviews, and handoff to FnF settlement.

#### 26. `announcements` & `notifications` (Internal Comms & Real-Time Alerts)
- **Backend:** `announcement.model.js`, `announcement.routes.js`, `notification.model.js`, `notification.service.js`, `notification.routes.js` | **Frontend:** `announcements/` (`AnnouncementsPage`), `components/NotificationBell`
- **Explanation:** Delivers organization-wide announcements and real-time in-app/WebSocket/email notifications for approvals, payroll runs, and compliance deadlines.

#### 27. `reports` & `reportSchedules` (Analytics & Scheduled Exports)
- **Backend:** `pdfGenerator.service.js`, `report.routes.js`, `reportSchedule.model.js`, `reportSchedule.routes.js` | **Frontend:** `reports/` (`ReportsPage`, `LocationReportsPage`), `settings/ReportsAutomationTab`
- **Explanation:** Generates on-demand and cron-scheduled PDF/CSV/Excel reports across timesheets, attendance, geo-location, and payroll, protected by `financeLimiter`.

#### 28. `audit` (Immutable Audit & User Activity Logs)
- **Backend:** `audit.model.js`, `audit.routes.js`, `audit.service.js`, `userActivityLog.model.js` | **Frontend:** `audit/` (`AuditLogPage`, `LocationAuditPage`, `ActivityFeed`), `settings/AuditLogsTab`
- **Explanation:** Records tamper-evident audit trails of sensitive actions (payroll approvals, role/permission changes, tax overrides, geo-location exceptions, and login history).

#### 29. `incidents` & `support` (Helpdesk & Incident Ticketing)
- **Backend:** `incident.controller.js`, `incident.service.js`, `support.controller.js`, `support.service.js` | **Frontend:** `pages/` (`IncidentList`, `IncidentDetails`), `components/` (`CreateIncidentModal`, `SupportFloatingButton`, `SupportTicketDetail`)
- **Explanation:** Provides built-in IT/HR incident reporting and customer support ticketing with SLA tracking and attachment support.

---

### Domain 7: SaaS Monetization & Billing

#### 30. `subscriptions` & `payments` (Plans, Trials & Razorpay Checkout)
- **Backend:** `subscription.controller.js`, `subscription.service.js`, `trialTracking.model.js`, `payment.controller.js`, `payment.service.js`, `razorpay.client.js` | **Frontend:** `subscriptions/` (`SubscriptionPage`, `UpgradeContactModal`), `components/` (`Paywall`, `ProGuard`, `TrialBanner`)
- **Explanation:** Manages SaaS subscription tiers, free trial tracking, feature gating (`checkSubscription` middleware & `ProGuard`), Razorpay payment order creation, invoice PDF generation, and raw-body webhook signature verification.

---

### Domain 8: Cross-Cutting Shared Services & Frontend Architecture

- **Shared Backend Services (`backend/src/shared/services/` & `backend/src/services/`):**
  - `r2Storage.service.js`: Custom AWS SigV4 client for Cloudflare R2 object storage (presigned URLs, org-scoped folder isolation, local fallback).
  - `socket.service.js`: Socket.IO server with Redis adapter for horizontal scaling across backend instances.
  - `scheduler.service.js` & `subscriptionReminder.service.js`: Centralized cron orchestration (`ENABLE_CRONS` / `INSTANCE_ROLE=scheduler`).
  - `email.service.js`, `otp.service.js`, `notifier.js`: Nodemailer-based transactional email, OTP verification, and multi-channel alerting.
  - `complianceEngine.js` & `incomeTaxEngine.js`: Core statutory and Indian income tax computation utilities.
  - `ssrf.js`, `security.js`, `prismaHelper.js`, `pagination.js`: SSRF guards, cryptographic helpers, and standardized API pagination.
- **Frontend Core (`frontend/src/`):**
  - `store/`: Zustand stores (`authStore`, `settingsStore`, `themeStore`, `uiStore`) with persisted theme/auth state.
  - `hooks/`: `useAuth`, `useFeatureAccess`, `useInactivityTimer` (auto-logout warning), `usePermission`, `useSocket`.
  - `layouts/`: `AppLayout`, `AuthLayout`, `Navbar`, `Sidebar` with dynamic RBAC-filtered navigation (`constants/navigation.js`).
  - `services/`: Centralized Axios instance (`api.js`) and endpoint registry (`endpoints.js`).
