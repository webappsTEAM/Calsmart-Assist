# CALTIMS — Enterprise Workforce, Geofence Attendance & Payroll Operating System
## Comprehensive System Report & Technical Architecture

**Document Version:** 2.4.0  
**Application Name:** CALTIMS (Caldim Time & Information Management System)  
**Target Domains:** Private Enterprises & VII Central Pay Commission (VII CPC) Government Institutions  
**Classification:** Enterprise Technical & Functional Specification  

---

## Executive Summary

**CALTIMS** is an enterprise-grade, multi-tenant workforce management and payroll operating system designed to bridge the operational gap between field presence tracking, time and attendance, complex statutory compliance, and payroll compensation. Engineered from the ground up to support both **Private Corporate Enterprises (CTC-based compensation)** and **Public Sector / Autonomous Government Institutions (7th Central Pay Commission 18-Level Pay Matrix)**, CALTIMS eliminates the fragmentation caused by juggling disparate HR tools.

The platform unifies anti-tamper biometric geofencing, dynamic project timesheets, multi-regime Indian income tax withholding, automated batch payroll processing, loan amortization, retrospective arrears calculation, multi-department exit clearance with statutory gratuity math, and direct bank/PFMS treasury disbursement into a unified, secure architecture.

---

# 1. Modules and Their Functionalities

CALTIMS is organized into twelve (12) cohesive, enterprise modules comprising over 440 REST endpoints, 114 PostgreSQL database models managed via Prisma ORM, and 73 frontend views.

```
+----------------------------------------------------------------------------------------------------+
|                                    CALTIMS MODULE LANDSCAPE                                        |
+----------------------------------------------------------------------------------------------------+
| 1. Workforce Master Data & Multi-Tenant Org     | 7. Loans, Advances & Expense Reimbursements      |
| 2. Smart Biometric & Geofencing Engine          | 8. Salary Increments & Retrospective Arrears     |
| 3. Timesheet Management & Shift Rostering       | 9. Comprehensive Leave & Absence Management      |
| 4. Core Payroll Engine & Compensation           | 10. Employee Exit & Full and Final (F&F) Settl.  |
| 5. Indian Statutory Tax & TDS Compliance (TRACES| 11. Enterprise Security, RBAC & Audit Governance |
| 6. VII CPC Government Payroll & PFMS Treasury   | 12. Business Intelligence & Bank / Payout Export |
+----------------------------------------------------------------------------------------------------+
```

---

### Module 1: Workforce Master Data & Multi-Tenant Organization Management
* **Multi-Tenant Logical Partitioning:** Complete multi-tenancy backed by mandatory `organizationId` scoping across all database tables and queries, ensuring absolute data isolation between tenant organizations.
* **Organizational Structure Modeling:** Hierarchical configuration of legal entities, operating companies, physical branch locations, departments, cost centers, and designation bands.
* **Comprehensive Employee Master:** Centralized repository capturing:
  * Personal profile, contact coordinates, emergency contacts, blood group, and family details.
  * Employment timeline: Date of joining, confirmation dates, probation tracking, and employment classification (`PERMANENT`, `PROBATION`, `CONTRACT`, `INTERN`).
  * Statutory Identifiers: Permanent Account Number (PAN), Aadhaar Number, Universal Account Number (UAN), Provident Fund (PF) Member ID, and ESI Insurance Number.
  * Banking & Disbursement Details: Bank Name, Branch, Account Number, and IFSC code.
  * Reporting Hierarchy: Direct reporting manager (`reportingManagerId`) relationships powering automated multi-tier approval chains.
* **Employee Document Locker:** Secure cloud storage (backed by Cloudflare R2 object storage) for educational credentials, previous employment relieving letters, identity proofs, and signed employment contracts.
* **Sector Switch Architecture:** Organization-level toggle between Private Corporate Sector (CTC salary structure) and Government / Public Sector (VII Central Pay Commission pay levels and government allowances).

---

### Module 2: Smart Attendance, Biometric Gateways & Geofencing Engine
* **Dual-Session Geofencing (`START_DAY` & `END_DAY`):** Independent start-of-day morning check-in and end-of-day evening checkout sessions requiring concurrent biometric and geolocation verification.
* **Anti-Spoofing Biometric Selfie Capture:** Live webcam capture with magic-byte file signature verification (`image/jpeg`, `image/png`), preventing forged image uploads and client-side photo injection. Images are streamed and permanently archived in Cloudflare R2.
* **High-Precision GPS Radius Enforcement:** Dynamic Haversine distance evaluation against configured `LocationMaster` site coordinates (`latitude`, `longitude`, `radiusMeters`). Automatically categorizes punches as `WITHIN_FENCE`, `NEAR_BOUNDARY`, or `OUTSIDE`.
* **Cascading Location Policy Engine:** Fallback policy resolution matrix:
  $$\text{Employee-Level Policy} \longrightarrow \text{Designation Policy} \longrightarrow \text{Department Policy} \longrightarrow \text{Organization Default}$$
  Supports operating modes: `OFFICE`, `REMOTE`, `HYBRID`, `TRAVEL`, and `FLEXIBLE`, with configurable parameters for `gpsRequired`, `photoRequired`, `geoFenceRequired`, `minimumGpsAccuracy`, and `gracePeriodMinutes`.
* **GPS Accuracy & Jitter Filter:** Dynamically identifies poor satellite signals or cell-tower triangulation discrepancies; readings exceeding `minimumGpsAccuracy` (e.g. >50m) are flagged as `GPS_UNRELIABLE` rather than penalizing the employee as out-of-fence.
* **Continuous Presence & Heartbeat Tracking:** Records periodic location telemetry (`LocationPresenceEvent`), tracks active session intervals (`GeoPresenceSession`), and logs out-of-fence excursions (`GeoPresenceInterval`).
* **Presence Math & Reconciliation:** Authoritative system calculation of:
  $$\text{Verified Presence Minutes} = \text{Total Elapsed Minutes} - \text{Outside Fence Minutes (non-grace)}$$
  Compares verified presence against logged timesheet hours to detect discrepancies (`MATCHED`, `OVER_REPORTED`, `UNDER_REPORTED`).
* **Manager Exception Approval Drawer:** Interactive map review interface allowing supervisors to inspect out-of-boundary check-ins, examine captured selfie photos with distance overlays, and execute four actions: **Verify**, **Reject**, **Request Recapture**, or **Approve as Exception**.
* **Hardware Biometric Terminal Gateway:** Automated background cron workers (`hikvision.cron.js` and `hikcentral.cron.js`) querying Hikvision standalone biometric devices and HikCentral Enterprise OpenAPI streams every 5 minutes to synchronize physical turnstile and card swipe logs.

---

### Module 3: Timesheet Management, Shift Rostering & Project Time Tracking
* **Weekly & Daily Timesheet Entry Grid:** Project and task allocation interface supporting billable and non-billable hour tagging, task descriptions, and overtime logging.
* **One-Click "Fill from Attendance":** Automated ingestion of verified biometric and geofenced daily attendance hours directly into timesheet cells, eliminating manual data entry and reconciliation errors.
* **Configurable Approval Lifecycle:** Multi-stage state machine:
  $$\text{DRAFT} \longrightarrow \text{SUBMITTED} \longrightarrow \text{APPROVED} / \text{REJECTED} \longrightarrow \text{LOCKED}$$
* **Shift Rostering Master:** Multi-shift configuration (Morning, Afternoon, General, Night Shift) with custom start/end times, cross-midnight shift handling, and shift swap workflows.
* **Night Shift & Allowance Engine:** Automatic identification of night shifts crossing midnight thresholds, computing specialized night shift allowances and shift multipliers.
* **Hour Management & Rate Master:** Role, designation, and employee-specific rate cards defining base hourly rates, overtime multipliers (e.g., 1.5x, 2.0x), weekend rates, and public holiday premium multipliers with scheduled effective dates.
* **Batch Timesheet Locking:** Automatic freezing of approved timesheets upon payroll batch execution, preventing historical modifications once billing or payroll has commenced.

---

### Module 4: Core Payroll Processing Engine & Compensation Management
* **Automated 4-Step Payroll Execution Wizard:**
  1. *Period & Selection:* Choose fiscal month, target departments, or complete company roll.
  2. *Attendance & LOP Ingestion:* Ingest approved timesheets, calculate unapproved absences, and compute Loss of Pay (LOP) penalty days.
  3. *Dynamic Computation:* Calculate base pay, allowances, statutory deductions, loan repayments, arrears, and reimbursements.
  4. *Batch Finalization:* Generate `PayrollBatch` summary, lock records into `PayrollLedger`, and prepare disbursement files.
* **Salary Structure & Profile Modeling:** Supports grade-level salary structures (`RoleSalaryStructure`) and individual customized profiles (`PayrollProfile`) with base CTC, monthly CTC, and flexible compensation components.
* **Earnings Components:** Basic Pay, House Rent Allowance (HRA), Dearness Allowance (DA), Special Allowance, Conveyance Allowance, Medical Allowance, Performance Bonuses, and Overtime Pay.
* **Statutory Deductions Engine:**
  * **Employees' Provident Fund (EPF):** 12% employee contribution; employer 12% contribution bifurcated into 8.33% Employees' Pension Scheme (EPS, capped at ₹15,000 statutory wage ceiling = ₹1,250/month) and 3.67% EPF, alongside administrative inspection charges.
  * **Employee State Insurance (ESI):** 0.75% employee contribution, 3.25% employer contribution, evaluated against the statutory ₹21,000 monthly gross threshold.
  * **Professional Tax (PT):** Automated state-aware tax slab engine evaluating state jurisdiction (e.g., Maharashtra with February ₹300 spike, Karnataka, West Bengal, Telangana).
* **Pro-Rata Calculations:** Exact calendar-day prorating for mid-month joiners, mid-month exits, and unpaid leaves:
  $$\text{Per-Day Wage} = \frac{\text{Monthly Fixed Component}}{\text{Calendar Days in Month}}$$
* **Dynamic Payslip Generation:** Pixel-perfect PDF payslips generated via headless Puppeteer with corporate branding, detailed earnings/deductions breakdown, YTD tax summaries, amount in words, and QR code verification.
* **Automated Email Dispatch:** Asynchronous email dispatch delivering password-protected PDF payslips directly to employee inboxes.
* **Segregation of Duties Enforcement:** Strict two-person rule in compliance with financial auditing standards: the user who calculates/approves a payroll batch cannot be the user who disburses/marks it PAID.

---

### Module 5: Indian Statutory Tax Compliance & Enterprise TDS (TRACES / Form 16 / 24Q)
* **Dual Tax Regime Engine:** Simultaneous calculation and side-by-side comparison under the **Old Tax Regime** (with exemptions and deductions) versus the **New Tax Regime** (Section 115BAC default concessional slabs).
* **Automated TDS Projection:** Annual tax liability projected over 12 months, dynamically adjusting monthly TDS deductions based on actual year-to-date payouts and verified investments.
* **Standard Deductions & Rebates:** Automatic application of statutory standard deductions (₹50,000 / ₹75,000), Section 87A tax rebate (full tax waiver up to ₹7 Lakhs taxable income under New Regime), surcharge brackets, and 4% Health & Education Cess.
* **Employee Self-Service (ESS) Tax Declarations:** Portal for employees to declare tax-saving investments:
  * Section 80C (PPF, ELSS, EPF, Life Insurance, Tuition Fees — up to ₹1,50,000).
  * Section 80D (Mediclaim health insurance for self, family, and senior citizen parents).
  * Section 80CCD(1B) (National Pension System additional ₹50,000 deduction).
  * Section 24(b) (Home loan interest deduction up to ₹2,00,000).
  * Section 10(13A) (HRA exemption calculated dynamically based on rent paid, city type, and basic salary).
* **Investment Proof Verification Workflow:** End-of-year audit workflow allowing HR/Finance to inspect uploaded proof receipts with magic-byte validation, approve full/partial amounts, reject invalid claims with mandatory feedback, and trigger March tax true-up adjustments.
* **Annual Form 16 Generation:**
  * *Part A:* TRACES quarterly TDS certificates mapped by BSR code, challan serial number, and transfer voucher date.
  * *Part B:* Comprehensive breakdown of salary paid, exempt allowances under Section 10, Chapter VI-A deductions, and net tax liability.
* **Quarterly TDS Returns (Forms 24Q & 26Q):**
  * Automated aggregation of quarterly salary deductions (Form 24Q) and contractor/vendor payments (Form 26Q).
  * Annexure I (deductee-wise breakups) and Annexure II (annual salary tax summaries for Q4).
  * Form 27A control summary generation and NSDL File Validation Utility (FVU) structure compatibility.
* **TDS Challan Master & BSR Tracking:** Recording of government challan deposits (`TdsChallanMaster`), BSR codes, challan numbers, tender dates, and automatic mapping against individual employee tax withholdings with Challan Status Inquiry (CSI) file reconciliation.
* **Vendor & Contractor TDS (Sections 194C, 194J, 194Q):** Vendor master data management with Section 206AA non-PAN penalty enforcement (mandatory 20% flat withholding for payees without valid verified PAN).

---

### Module 6: VII Central Pay Commission (VII CPC) Government Payroll & PFMS Treasury
* **7th CPC 18-Level Pay Matrix:** Pre-seeded 720-cell pay matrix covering Level 1 (Grade Pay ₹1,800) through Level 18 (Cabinet Secretary Grade Pay ₹10,000) with vertical index steps.
* **Central Government Allowances:**
  * **Dearness Allowance (DA):** Bi-annual revision management (e.g., 50% to 55%) with effective-date scheduling and automated retroactive arrear triggering.
  * **House Rent Allowance (HRA):** City tier classification: Class X (30%), Class Y (20%), and Class Z (10%) of Basic Pay.
  * **Transport Allowance (TPTA):** Higher TPTA cities vs other localities, dynamically multiplied by $(1 + \frac{\text{DA}\%}{100})$.
* **Government Statutory Deductions:**
  * **National Pension System (NPS):** 10% employee contribution $+ 14\%$ central government co-contribution on $(\text{Basic} + \text{DA})$.
  * **General Provident Fund (GPF):** Deduction management for pre-2004 pension-eligible employees.
  * **Central Health Scheme (CHSS / CGHS):** Graded monthly contribution based on pay level.
  * **Group Insurance (GSLIS) & Family Relief Scheme (FRS):** Statutory welfare risk fund deductions.
* **Government Pay Bill Register:** Official multi-column Pay Bill Register print format complying with Comptroller General of Accounts (CGA) standards.
* **Public Financial Management System (PFMS) Export:** Automated generation of treasury-compliant PFMS bank schedules in official CGA CSV format for direct treasury disbursement.
* **Contract Teachers & Visiting Faculty Billing:** Hourly and fixed-rate lecture billing, flat 10% statutory TDS deduction under Section 194J, Form 138 certificate generation, and batch disbursement vouchers.

---

### Module 7: Employee Benefits, Loans, Advances & Expense Reimbursements
* **Complete Loan Lifecycle:** Application $\to$ Manager Recommendation $\to$ HR/Finance Eligibility Review $\to$ Approval $\to$ Fund Disbursement $\to$ Amortized EMI Generation $\to$ Recurring Payroll Deduction $\to$ Skip EMI Request $\to$ Pre-Closure Settlement.
* **Policy-Driven Lending Controls:** Configurable maximum borrowing limits (absolute cap or multiple of monthly gross salary), maximum repayment tenures, interest calculations, and active loan concurrency limits.
* **Expense Reimbursements & Claims:** Category-based expense submissions (Travel, Lodging, Meals, Client Entertainment, Mobile/Internet) with multi-currency receipts, anti-tamper magic-byte document verification, multi-stage approval, and automated inclusion in monthly payroll as non-taxable earnings.

---

### Module 8: Salary Increments, Retrospective Arrears & Pay Adjustments
* **Salary Increment Master:** Percentage or fixed CTC revisions with promotion tagging, department budget checks, and future or backdated effective scheduling.
* **Automated Retrospective Arrears Engine:** Automatically detects backdated salary increments or retrospective DA revisions, recalculates monthly pay differentials across past closed payroll batches, recomputes statutory tax and PF impacts, and injects clean arrears line items into the next active payroll batch.
* **Ad-Hoc Adjustments & Discrepancies:** Dedicated audit workflow for one-off bonuses, attendance penalties, or corrective payroll balance entries.

---

### Module 9: Comprehensive Leave & Absence Management
* **Configurable Leave Types:** Casual Leave (CL), Sick Leave (SL), Earned / Privilege Leave (EL/PL), Maternity Leave, Paternity Leave, Compensatory Off, and Bereavement Leave.
* **Policy Engine Rules:** Automated monthly/annual accruals, pro-rated grants for new joiners, carry-forward caps, encashment thresholds, and **Sandwich Rule** enforcement (counting intervening weekends or public holidays as leave if surrounded by leave days).
* **Manager Approval Workflow & Team Availability:** Interactive calendar view displaying departmental leave schedules to prevent team understaffing during peak operations.
* **Loss of Pay (LOP) Integration:** Automatically detects unapproved leaves or quota exhaustion, converting days into LOP penalties that dynamically reduce gross monthly pay in the payroll engine.

---

### Module 10: Employee Exit, Departmental Clearance & Full and Final (F&F) Settlement
* **Resignation & Separation Workflow:** Formal resignation submission, manager review, HR confirmation, notice period shortfall calculation, and Last Working Day (LWD) finalization.
* **Multi-Department Clearance Workflow:** Cross-functional clearance task tracking:
  * *IT Department:* Return of laptops, monitors, peripheral assets, and software access de-provisioning.
  * *Admin & Facilities:* Access card return, locker clearance, and company vehicle handover.
  * *Finance Department:* Outstanding loan balance recovery, unsubmitted expense vouchers, and travel advance clearances.
  * *HR Department:* Exit interview completion, non-disclosure agreement signoff, and statutory document filing.
* **Hard Clearance Gates:** System rule prohibiting the finalization or disbursement of Full & Final (F&F) settlement until 100% of departmental clearance tasks are marked `CLEARED`.
* **Statutory Gratuity Engine:** Automated calculation under the Payment of Gratuity Act, 1972:
  $$\text{Gratuity} = \frac{15}{26} \times \text{Last Drawn Basic Pay} \times \text{Completed Years of Service}$$
  Enforces the statutory 5-year vesting threshold (with pro-rated credit for service $>6$ months) and the statutory tax exemption ceiling of ₹20,00,000.
* **Comprehensive F&F Settlement Statement:** Unifies earned pay to LWD, accrued leave encashment, pending arrears, gratuity, notice period shortfall recoveries, and outstanding loan deductions into an audit-ready settlement voucher.
* **Automated Deactivation & Archival:** Final settlement freeze deactivates user login credentials, revokes active JWT sessions, generates final Form 16 Part B, and excludes the employee from future payroll cycles while preserving full historical records.

---

### Module 11: Enterprise Security, Granular RBAC & Immutable Audit Governance
* **Multi-Tenant Scoping:** Architectural enforcement of `organizationId` filtering on every database query, eliminating Insecure Direct Object Reference (IDOR) vulnerabilities.
* **Granular Role-Based Access Control (RBAC):** Permission system gating access by module, sub-module, and action (`view`, `create`, `edit`, `delete`, `approve`, `reject`, `run`, `disburse`, `manage`).
* **Segregation of Duties:** Native enforcement preventing conflict of interest: employees cannot approve their own requests; payroll creators cannot disburse payroll batches.
* **Immutable Audit Trails:** Full state change logging with before-and-after JSON diffing in `AuditLog`, `PermissionAuditLog`, and `LocationAuditLog` capturing user ID, IP address, user agent, and timestamp.
* **Scaling & Indexing Architecture:** Database optimizations including partial and composite indexes designed for 30,000+ active employees.

---

### Module 12: Business Intelligence, Reporting & Automated Bank / Treasury Exports
* **Executive & Operational Dashboards:** Real-time analytics showing workforce attendance rates, active project burn rates, pending approval queues, and department-wise payroll distributions.
* **Corporate Bank Payout Schedules (NEFT / RTGS):** Bank-ready CSV/Excel payment files with account number masking, IFSC verification, and disbursement checksums.
* **Statutory Compliance Exports:** Pre-formatted exports for EPF Electronic Challan-cum-Return (ECR), ESI monthly filings, and Professional Tax returns.
* **Operational Reports:** Detailed daily attendance sheets, geofence exception audit reports, project cost allocation reports, and employee compensation histories.

---

# 2. Module Linkages and End-to-End Workflow Architecture

The power of CALTIMS lies in how these discrete modules interlock to form an automated, end-to-end operational pipeline. Data captured at the workforce edge flows seamlessly into project billing, statutory tax compliance, payroll ledgers, and government treasury exports.

### 2.1 The Architectural Flow & Inter-Module Communication Model

```mermaid
flowchart TD
    subgraph EDGE_LAYER["1. Edge Data Capture & Attendance Layer"]
        GEO["Geofence Verification\n(GPS + Biometric Selfie)"]
        BIO["Biometric Hardware Terminals\n(Hikvision / HikCentral Cron)"]
        LEAVE["Leave Management\n(Approved / LOP Absences)"]
    end

    subgraph WORKFORCE_LAYER["2. Workforce & Time Allocation Layer"]
        PRESENCE["Presence Engine & Reconciliation\n(GeoPresenceSession & Intervals)"]
        TS["Timesheet Management\n(Project & Task Billing)"]
        FILL["'Fill from Attendance'\n1-Click Sync"]
    end

    subgraph COMPENSATION_LAYER["3. Compensation & Entitlements Engine"]
        TAX["Tax Compliance & TDS Engine\n(Old vs New Regimes / Declarations)"]
        LOAN["Loan & Advance Engine\n(Amortized EMI Schedules)"]
        REIMB["Expense Reimbursements\n(Approved Non-Taxable Claims)"]
        ARREAR["Retrospective Arrears Engine\n(Backdated Increments / DA)"]
        VII_CPC["VII CPC Pay Matrix Engine\n(Levels 1-18 / DA / HRA / NPS)"]
    end

    subgraph MASTER_PAYROLL["4. Master Payroll Processing Wizard"]
        BATCH["Payroll Batch Wizard\n(Pro-Rata Math + LOP Deductions)"]
        LEDGER["Payroll Ledger & Audit Freeze\n(Two-Person Segregation of Duties)"]
    end

    subgraph SEPARATION_LAYER["5. Separation & Exit Management"]
        EXIT["Exit Request & Multi-Dept Clearance\n(IT, Admin, Finance, HR)"]
        GRATUITY["Statutory Gratuity Engine\n(15/26 Formula + Leave Encashment)"]
        FNF["Full & Final Settlement\n(Final Freeze & Token Revocation)"]
    end

    subgraph DISBURSEMENT_LAYER["6. Disbursement & Regulatory Outputs"]
        BANK["Corporate Bank File Export\n(NEFT / RTGS CSV)"]
        PFMS["PFMS Treasury Export\n(CGA Format for Govt)"]
        PAYSLIP["Puppeteer PDF Payslips\n(Password-Protected Bulk Email)"]
        FORM16["Form 16 & TDS Returns\n(TRACES Part A + B, 24Q / 26Q)"]
    end

    %% Linkages
    GEO --> PRESENCE
    BIO --> PRESENCE
    PRESENCE --> FILL
    FILL --> TS
    LEAVE --> BATCH

    TS -->|Approved Hours & Overtime| BATCH
    TAX -->|Projected Monthly TDS| BATCH
    LOAN -->|Active Monthly EMIs| BATCH
    REIMB -->|Approved Claims| BATCH
    ARREAR -->|Retroactive Pay Differentials| BATCH
    VII_CPC -->|Govt Base + Allowances| BATCH

    BATCH --> LEDGER
    LEDGER --> BANK
    LEDGER --> PFMS
    LEDGER --> PAYSLIP
    LEDGER --> FORM16

    EXIT --> GRATUITY
    LOAN -.->|Outstanding Principal| FNF
    LEAVE -.->|Unused Balance| GRATUITY
    GRATUITY --> FNF
    FNF --> LEDGER
```

---

### 2.2 Detailed Operational Workflows

#### Workflow A: Daily Presence to Timesheet & Attendance Synchronization
1. **Edge Punch:** An employee logs in via mobile or desktop browser and triggers Start-of-Day (`START_DAY`) verification.
2. **Biometric & Geo-Verification:** The browser captures a live webcam selfie and device GPS coordinates. The backend validates magic bytes, verifies GPS accuracy ($<50$m), and evaluates distance against `LocationMaster`. If within 200m, status is set to `WITHIN_FENCE`. If outside, status is flagged `OUTSIDE` and routed to the manager review drawer.
3. **Session Heartbeat:** Background heartbeats record presence intervals. Any temporary excursion outside the boundary under the configured `gracePeriodMinutes` (e.g., 15 mins) is flagged `isGraceExempt = true`.
4. **Attendance Reconciliation:** At day's end, End-of-Day (`END_DAY`) verification computes `verifiedPresenceMinutes`.
5. **Timesheet Sync:** In the Timesheets module, the employee clicks **"Fill from Attendance"**. The system maps daily presence hours into the weekly grid, allowing the employee to allocate hours across active projects and tasks before submitting for manager approval.

#### Workflow B: The Master Monthly Payroll Run
1. **Pre-Flight Readiness Gate:** Finance initiates the payroll wizard for the month. The system checks:
   * Are all timesheets for the period approved? (Warning with override log).
   * Are all leave requests processed? (Unapproved leaves flagged as pending LOP).
   * Does every employee have an active `PayrollProfile` or `GovtEmployee` level? (Hard blocking if missing).
   * Has this month already been marked `PAID`? (Hard blocking; corrections must route via Supplementary Bill).
2. **Input Aggregation:** The engine dynamically pulls:
   * Approved hours and billable overtime from **Timesheets**.
   * Unpaid absence days from **Leaves**, calculating LOP deduction:
     $$\text{LOP Deduction} = \frac{\text{Monthly Gross Pay}}{\text{Days in Month}} \times \text{LOP Days}$$
   * Monthly TDS withholdings from the **Income Tax Engine** (evaluating Old vs New regime and verified 80C/80D proofs).
   * Active repayment amounts from the **Loans & Advances** schedule.
   * Approved, unpaid expense claims from **Reimbursements**.
   * Retroactive pay adjustments from the **Arrears Engine**.
3. **Batch Execution & Two-Person Segregation:**
   * Step 1: Finance creates and simulates the batch (`DRAFT` $\to$ `PROCESSING` $\to$ `PROCESSED`).
   * Step 2: HR / Finance Manager reviews the payroll ledger and signs off (`APPROVED`).
   * Step 3: A distinct Finance Disburser exports the Bank NEFT/RTGS CSV or PFMS Treasury file and marks the batch `PAID`.
4. **Post-Disbursement Finalization:** Marking the batch `PAID` locks all underlying timesheets, updates loan EMI statuses to `DEDUCTED`, marks arrears as `PAID`, triggers asynchronous Puppeteer PDF payslip generation, and emails password-protected payslips to all employees.

#### Workflow C: Dual-Track Compensation (Private CTC vs. VII CPC Government)
* **Track 1 (Private Sector CTC):** Evaluates `PayrollProfile.monthlyCTC`. Splits CTC into Basic (e.g. 50%), HRA (40-50% of Basic), and residual Special Allowance. Computes statutory PF, ESI, and state-specific Professional Tax.
* **Track 2 (Government Sector VII CPC):** Evaluates `GovtEmployee.payLevel` and `indexNumber` against the pre-seeded `ViiCpcPayMatrix`. Computes:
  $$\text{Basic Pay} = \text{Cell Value from 18-Level Matrix}$$
  $$\text{DA} = \text{Basic Pay} \times \text{DA}\% \quad (\text{e.g., } 50\%)$$
  $$\text{HRA} = \text{Basic Pay} \times \text{City Tier Rate} \quad (\text{Class X: } 30\%, \text{ Y: } 20\%, \text{ Z: } 10\%)$$
  $$\text{NPS Deduction} = 10\% \times (\text{Basic Pay} + \text{DA})$$
  Produces the formal government Pay Bill Register and generates the PFMS treasury bank schedule.

#### Workflow D: Retrospective Salary Increments & Arrears Engine
1. HR proposes a salary revision (e.g., promotion effective 3 months prior).
2. Once approved, the system updates `PayrollProfile.annualCTC` and invokes `arrears.service.js`.
3. The engine fetches closed `ProcessedPayroll` records for the 3 retroactive months, re-runs the calculation using the revised salary, computes gross differences component-by-component, adjusts statutory PF and tax withholdings, and creates an `Arrear` record.
4. When the upcoming payroll batch executes, it ingests this approved `Arrear` as a dedicated earnings line item, ensuring full tax compliance without re-opening sealed historical ledgers.

#### Workflow E: Employee Exit, Multi-Department Clearance & F&F Settlement
1. **Resignation Submission:** Employee submits resignation; reporting manager and HR approve, setting the Last Working Day (LWD).
2. **Clearance Task Generation:** System auto-generates clearance records across IT, Admin, Finance, and HR.
3. **Hard Clearance Enforcement:** If IT has not received the company laptop, the clearance status remains `BLOCKED`. The F&F engine prevents settlement finalization.
4. **Automated Settlement Calculation:** Once all departments mark `CLEARED`, the system calculates:
   * Pro-rata earned basic pay up to LWD.
   * Accrued Earned Leave encashment:
     $$\text{Encashment} = \frac{\text{Last Basic Pay}}{26} \times \text{Unused Leave Days}$$
   * Statutory Gratuity (if service $\ge 5$ years):
     $$\text{Gratuity} = \frac{15}{26} \times \text{Last Basic Pay} \times \text{Years of Service}$$
   * Deductions: Outstanding loan balances, notice period shortfall recovery.
5. **Freeze & Deactivation:** Finance disburses the settlement voucher. The system sets the employee status to `INACTIVE`, invalidates JWT tokens, excludes them from future payroll cycles, and publishes their final Form 16 Part B.

---

# 3. Key Features, Unique Capabilities & Business Benefits

### 3.1 Important Functional Features
| Category | Feature | Description & Technical Capability |
| :--- | :--- | :--- |
| **Geofencing & Biometrics** | Dual-Session Verification | Independent morning (`START_DAY`) and evening (`END_DAY`) biometric check-ins. |
| **Geofencing & Biometrics** | Anti-Tamper Selfie Capture | Magic-byte validation on image uploads prevents synthetic injection and proxy punches. |
| **Time Tracking** | 1-Click Biometric Sync | "Fill from Attendance" transfers verified hours directly into project billing timesheets. |
| **Time Tracking** | Shift & Night Allowance Engine | Automatically detects overnight cross-midnight shifts and applies hourly multipliers. |
| **Payroll Processing** | 1-Click Batch Wizard | 4-step wizard processing thousands of employees with automated LOP and overtime math. |
| **Payroll Processing** | Pro-Rata Salary Math | Exact calendar-day prorating for mid-month joiners, terminations, and unpaid leaves. |
| **Tax Compliance** | Dual-Regime Tax Optimizer | Simultaneous real-time tax calculation under Old vs New (Section 115BAC) regimes. |
| **Tax Compliance** | Digital Form 16 Engine | Dynamic generation of digitally signed Form 16 Part A (TRACES) and Part B PDFs. |
| **Tax Compliance** | TDS Returns (24Q / 26Q) | Quarterly return preparation, Annexure I/II formatting, and CSI challan reconciliation. |
| **Government Payroll** | VII CPC 18-Level Matrix | Pre-seeded 720-cell pay scale with automated bi-annual DA revisions and City Tier HRA. |
| **Government Payroll** | Direct PFMS Treasury Export | Formats bank disbursement schedules directly for Central Government PFMS processing. |
| **Employee Benefits** | Auto Loan Amortization | Full loan lifecycle with automated monthly EMI schedules, skip-EMI, and pre-closure. |
| **Adjustments** | Retrospective Arrears | Backdated increment and DA differential calculation without altering closed ledgers. |
| **Offboarding** | Multi-Department Exit | Unified clearance workflow across IT, Admin, Finance, and HR with hard gates. |
| **Offboarding** | Statutory Gratuity Engine | Payment of Gratuity Act formula with statutory 5-year eligibility and ₹20L ceiling. |

---

### 3.2 Unique Capabilities

1. **Dual-Sector Hybrid Architecture:**  
   Unlike traditional payroll solutions that exclusively cater to either private corporations or government organizations, CALTIMS operates seamlessly in both environments. A single configuration toggle adapts the platform between Private CTC-based structures and Government VII Central Pay Commission pay matrices with CGA-compliant Pay Bill Registers.

2. **Tamper-Evident Geofence Presence Math:**  
   CALTIMS does not rely on simple binary coordinate checks. It implements continuous heartbeat presence sessions (`GeoPresenceSession`) and excursion interval tracking (`GeoPresenceInterval`). With dynamic GPS jitter filtering and grace period exemptions, it provides mathematically verified physical presence data that stands up to labor audits.

3. **Cryptographic & File-Signature Security:**  
   All uploaded investment proofs, expense receipts, and biometric selfies undergo server-side magic-byte inspection (`image/jpeg`, `image/png`, `application/pdf`). This completely neutralizes file-extension spoofing and malicious payload execution.

4. **Audit-Grade Segregation of Duties:**  
   Built-in governance rules ensure that no single user has unmonitored authority over organizational capital. Requesters cannot approve their own claims; managers can recommend but not disburse loans; and payroll batch creators are strictly blocked from authorizing banking payouts.

5. **TRACES & BSR Challan Reconciliation:**  
   The platform bridges internal payroll deductions directly with the Income Tax Department's TRACES portal. It links BSR codes, challan serials, and deductee records to guarantee mismatch-free quarterly Form 24Q filings and penalty-free annual Form 16 issuance.

6. **High-Performance Scalability (30,000+ Concurrent Employees):**  
   The database schema includes tailored composite indexes, partial indexes, and optimized query paths designed to execute batch calculations, PDF generations, and high-frequency location heartbeats across large distributed workforces without database degradation.

---

### 3.3 Strategic Business Benefits

```
+----------------------------------------------------------------------------------------------------+
|                                    STRATEGIC BUSINESS IMPACT                                       |
+----------------------------------------------------------------------------------------------------+
| 1. 100% Statutory Compliance       -> Zero penalties across EPF, ESI, PT, TDS, Gratuity, & 7th CPC |
| 2. 80%+ Reduction in Payroll Time  -> End-to-end payroll turnaround reduced from days to minutes   |
| 3. Zero Time Theft & Proxy Punching-> Anti-spoofing selfies and GPS geofences stop buddy-punching  |
| 4. Zero Asset & Financial Leakage  -> Hard exit clearance gates recover all loans, laptops & dues  |
| 5. Enhanced Employee Transparency  -> Self-service tax comparison, proof tracking, and payslips    |
| 6. Public Sector Tender Readiness  -> Pre-certified for GeM, C-DAC, AEES/DAE, and PFMS guidelines  |
+----------------------------------------------------------------------------------------------------+
```

* **Elimination of Statutory Non-Compliance & Tax Penalties:**  
  Non-compliance with Indian statutory tax and labor mandates carries severe financial penalties and executive liability. CALTIMS guarantees 100% adherence to EPF ceilings, ESI thresholds, state-specific PT rules, Section 206AA non-PAN surcharges, and Section 192 TDS guidelines.
* **Radical Operational Efficiency:**  
  By replacing manual spreadsheets, paper investment declarations, physical sign-in sheets, and disconnected tax calculators with a unified 1-click batch engine, HR and Finance teams save over 80% of monthly administrative time.
* **Eradication of Time Theft and Billing Leakage:**  
  Proxy attendance ("buddy punching") and fabricated timesheets cause significant margin erosion in client projects. Dual-session geofencing combined with biometric selfie verification guarantees that paid and billed hours reflect verified physical presence.
* **Complete Capital Protection During Offboarding:**  
  Unreturned IT hardware and uncollected loan balances frequently result in unrecoverable losses during employee separations. The hard multi-department clearance gates in CALTIMS guarantee that not a single rupee of Full & Final settlement is disbursed until all company assets and advances are fully accounted for.
* **Government Tender & Enterprise Audit Readiness:**  
  Pre-engineered compliance with VII CPC pay matrices, PFMS treasury export formats, and immutable audit trails positions organizations using CALTIMS to compete and win high-value Government e-Marketplace (GeM) tenders (such as C-DAC and AEES/DAE) without costly custom development.

---

*Report prepared and maintained by Caldim Engineering.*

