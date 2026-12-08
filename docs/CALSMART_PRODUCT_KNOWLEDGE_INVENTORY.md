# Product knowledge inventory — PSG Technology & Innovation Expo 2026

Prepared 7 December 2026 from the live voice UAT catalog, its knowledge documents, and the source files in the
repository (`rag project/`, `EMS.txt`, `callogisitic.txt`). Every statement is either copied from a catalog record or
document, or is a reviewer's observation marked as such. Catalog descriptions are **unreviewed marketing text**. Product
chat shows them only as the overview, never as verified capabilities.

Capability-level facts, including modules, architecture, technology, workflows and integrations, are quoted with their
sources in `CALSMART_PRODUCT_CAPABILITY_EVIDENCE_REVIEW.md`. They become chat answers only after administrator
approval. Pricing, timelines, deployment commitments and financial benefits are not documented for any product, and the
assistant is built to say so.

## CAL Logistics (WMS + TMS)

- Product ID: `52c071b1-8467-4aa0-9754-555722de5a9a` · slug `cal-logistics` · category: Supply Chain & Logistics
- Tagline (catalog): Integrated Warehouse Management, 3D Digital Twin & Fleet Transport
- Overview (catalog, unreviewed): Event-driven Warehouse Management System and Supply-Chain Execution Command Center purpose-built for high-velocity manufacturing hubs, automotive casting facilities, distribution centers, and 3PL networks. Unifies 3D spatial digital twin, gate OCR, weighbridge gross/tare capture, QC metallurgical hold, and fleet GPS telematics.
- Industries (catalog): Manufacturing, Textiles, Automotive, Steel & Metals, Logistics & 3PL, FMCG
- Business problems (catalog): Manual stock audits; Inbound QC lag; Mishandled pick lists; Fleet dispatch delays; Rack capacity overload
- Documents: CAL Logistics (WMS + TMS) — Project Overview & Technical Reference (published); CAL Logistics — Integrated Warehouse Management & Supply Chain Execution Command Center (published); CAL Logistics — Project Overview & Key Modules (pending approval)
- Capability records / modules (12): 3D Warehouse Digital Twin — evidence proposed; Dynamic Putaway Logic & Directed Pick Execution — evidence proposed; Fleet, Transportation & GPS Telematics — evidence proposed; Gate Management, Dock Scheduling & Digital Token System — evidence proposed; Material Traceability — evidence proposed; Multi-Facility Warehouse Structuring & 3D Spatial Digital Twin — evidence proposed; Outbound Staging, Dispatch Verification & E-Way Bill Integration — evidence proposed; QC Hold, Laboratory Sampling & Heat-Number Traceability — evidence proposed; Quality Control & QC Hold — evidence proposed; Receiving, Weighbridge Integration & Advance Ship Notices (ASN) — evidence proposed; TMS & GPS Fleet Tracking — evidence proposed; Warehouse Execution & Picking — evidence proposed
- Chat readiness: Overview only - no approved capability evidence (0 of 12 capabilities have approved evidence)
- Reviewer note: The "Project Overview & Key Modules" source (`callogisitic.txt`) describes the product as being developed; treat roadmap items in it as proposed, not delivered.
- Reviewer note: Several capability records overlap (e.g. "Quality Control & QC Hold" and "QC Hold, Laboratory Sampling & Heat-Number Traceability"; two digital-twin records). An administrator should decide whether both remain.
- Reviewer note: `CAL_LOGISTICS_PROJECT_OVERVIEW.md` contains a login-credentials table and must not be used as knowledge.

## CALems (Enterprise Management Suite)

- Product ID: `b91c3c94-a95c-4c08-8fbc-513fd47d6938` · slug `calems` · category: Workforce & Human Capital
- Tagline (catalog): Complete Enterprise Employee Lifecycle Suite with GPS Geofencing, Workflow DAG & LERA AI
- Overview (catalog, unreviewed): Modular enterprise employee lifecycle and operations hub encompassing GPS-polygon attendance punch, shift rotation, timesheets, CTC payroll calculation, automated expense fraud scanning, alumni self-service, and the LERA conversational AI co-pilot.
- Industries (catalog): IT & Services, Manufacturing, Healthcare, Engineering Consulting, Education, Textiles
- Business problems (catalog): Buddy-punching; Complex rotational shifts; Manual payslip generation; Lost alumni documents; Unmonitored desk presence
- Documents: CALems — Complete Module Blueprint & Deep-Dive Encyclopedia (pending approval); CALems — Enterprise Master Blueprint & Employee Lifecycle Suite (published); CALems — Tech Stack & Modules Reference (published)
- Capability records / modules (9): AI Anomaly & Suspicious Activity Detection Engine — evidence proposed; Attendance & GPS Geofencing — evidence proposed; Core Employee Management & Digital Profile (Employee360) — evidence proposed; Dynamic CTC & Automated Payroll — evidence proposed; LERA AI Co-Pilot — evidence proposed; Live Attendance, Biometrics & Shift Management — evidence proposed; Office360, Live Presence & Desk Geo-Monitoring — evidence proposed; Shift & 24/7 Roster Management — evidence proposed; Visual Workflow Studio (DAG) — evidence proposed
- Chat readiness: Overview only - no approved capability evidence (0 of 9 capabilities have approved evidence)
- Reviewer note: The "Complete Module Blueprint" (`EMS.txt`) is registered but pending approval.

## CALTIMS

- Product ID: `dde1e3c0-ba45-40a1-938d-c8918c5d446e` · slug `caltims` · category: Workforce & Industrial Operating System
- Tagline (catalog): Enterprise Workforce, Geofence Attendance & 7th CPC Government Payroll OS
- Overview (catalog, unreviewed): Enterprise-grade multi-tenant workforce management and payroll operating system supporting both Private Enterprises (CTC compensation) and Public Sector / Autonomous Government Institutions (VII Central Pay Commission 18-Level Pay Matrix). Unifies biometric geofencing, project timesheets, Indian income tax withholding, and retrospective arrears.
- Industries (catalog): Foundries & Heavy Machinery, Textiles & Spinning, Government & Autonomous Institutions, Automotive Manufacturing, Construction & Infrastructure
- Business problems (catalog): Buddy punching on factory floors; Multi-contractor labor reconciliation; 7th CPC government pay matrix complexity; Overtime wage disputes; Retrospective arrears and DA calculations
- Documents: CALTIMS — Enterprise Workforce, Geofence Attendance & 7th CPC Government Payroll OS (published); CALTIMS — Tech Stack & Modules Reference (published)
- Capability records / modules (8): Contractor Labor Roster — no evidence; Core Corporate CTC Payroll & Retrospective Arrears — evidence proposed; Dual-Session Biometric Geofencing & Anti-Spoofing — evidence proposed; Indian Statutory Tax & Enterprise TDS Engine — evidence proposed; Multi-Department Exit Clearance & Gratuity Calculation — evidence proposed; Overtime Verification Engine — no evidence; Timesheet Management & Dynamic Shift Rostering — evidence proposed; VII Central Pay Commission (VII CPC) Government Payroll — evidence proposed
- Chat readiness: Overview only - no approved capability evidence (0 of 8 capabilities have approved evidence)
- Reviewer note: No document describes contractor muster-roll verification, gate passes, or overtime validation against line output. Two capability records depend on this (see the evidence review).

## CALBUY

- Product ID: `70d2ec77-4638-467f-8da3-0dc579ce06fd` · slug `calbuy` · category: Procurement & Vendor Management
- Tagline (catalog): Strategic Direct & Indirect Sourcing Platform
- Overview (catalog, unreviewed): Automates purchase requisitions, RFQ floatation, comparative quote evaluation, vendor rating, and PO creation with multi-level budget sign-offs.
- Industries (catalog): Engineering & EPC, Chemical Processing, Consumer Goods
- Business problems (catalog): Rogue purchasing; Delayed RFQ approvals; Supplier quality discrepancies
- Documents: CALBUY — Tech Stack & Modules Reference (published)
- Capability records / modules (2): RFQ & Comparative Matrix — evidence proposed; Supplier Scorecard — evidence proposed
- Chat readiness: Overview only - no approved capability evidence (0 of 2 capabilities have approved evidence)
- Reviewer note: The documentation covers source-to-PO (requisition, RFQ, comparison, vendor rating, PO). Invoice matching, payment and accounts-payable steps are not documented.
- Reviewer note: Only one CALBUY document exists.

## CAL Asset Management

- Product ID: `cae46f26-18a8-40db-951e-4bca1ba9ce66` · slug `asset-management` · category: Asset Management & Plant Operations
- Tagline (catalog): Enterprise Equipment Lifecycle, 7-Stage DAG Approval Matrix & Asset Tracking Portal
- Overview (catalog, unreviewed): Enterprise-grade asset management and equipment operations platform. Digitizes, orchestrates, and monitors the end-to-end lifecycle of production assets, equipment maintenance, and material handling requests across multi-facility manufacturing operations (Hosur Plant 1, Hosur Plant 2, Hosur Plant 3, Mysore, and Nalagarh). Features a strict 7-stage manufacturing approval matrix, visual DAG workflow engine with 8 node primitives, 10-point SOP engineering audit, 5-stage secure CAD file quarantine with ClamAV virus scanning, predictive lead-time estimation, vendor capacity loading, and vendor Quality-Cost-Delivery (QCD) scoring.
- Industries (catalog): Automotive & Two-Wheelers, Discrete Manufacturing, Heavy Engineering, Industrial Machinery, Plant Engineering & Tooling
- Business problems (catalog): Physical asset tagging and inventory discrepancies; Multi-plant equipment approval bottlenecks; Unverified CAD drawings and ergonomics defects; Vendor capacity overload and missed milestones; Uncalibrated equipment lead times; Fragmented paper-based equipment tracking
- Documents: CAL Asset Management — Enterprise Equipment Lifecycle, DAG Approval Matrix & Multi-Plant Operations Portal (published); CAL Asset Management — Tech Stack & Modules Reference (published)
- Capability records / modules (8): Enterprise 7-Stage DAG Workflow Approval Matrix — evidence proposed; Equipment Request Lifecycle & Asset Bridging — evidence proposed; Physical Asset Tagging & Equipment Lifecycle Management — evidence proposed; Predictive Lead Time Estimation & Rule-Based AI Engine — evidence proposed; Secure 5-Stage CAD File Upload Pipeline & ClamAV Antivirus — evidence proposed; Technical Quality Review & 10-Point SOP Checklist Engine — evidence proposed; Vendor Registry, Capacity Loading & Monthly QCD Scoring — evidence proposed; Visual Workflow Studio (XYFlow / React Flow DAG) — evidence proposed
- Chat readiness: Overview only - no approved capability evidence (0 of 8 capabilities have approved evidence)
- Reviewer note: The source document is written for a specific client deployment (multi-plant Hosur operations, TVS-PED). Plant names and approval chains are client configuration, not general product facts.

## Cal Cart

- Product ID: `71aa7a83-1d68-45ab-af78-7b2303613f6d` · slug `calcart` · category: Digital Retail & Modular Commerce
- Tagline (catalog): Multi-Tenant Modular Commerce, Inventory & Statutory GST Billing Engine
- Overview (catalog, unreviewed): Multi-tenant modular e-commerce engine bridging merchant store administration with high-conversion consumer storefronts. Features concurrency-safe inventory allocation, statutory Indian GST compliance with legal invoice sequencing, cryptographic Razorpay payment workflows, double-entry stored-value ledgers, and automated reverse logistics.
- Industries (catalog): Retail & D2C, Consumer Brands, Apparel & Fashion, Electronics, Omnichannel Retail
- Business problems (catalog): Overselling during flash sales; Complex GST invoicing errors; Payment reconciliation discrepancies; Messy return and refund flows; Multi-tenant custom domain configuration
- Documents: Cal Cart — Enterprise Modular Commerce Engine & Knowledge Base (published); Cal Cart — Tech Stack & Modules Reference Guide (published)
- Capability records / modules (6): Concurrency-Safe Inventory & Stock Reservation — evidence proposed; Double-Entry Stored-Value Financial Ledgers — evidence proposed; Indian Statutory GST & Fiscal Invoicing Engine — evidence proposed; Multi-Tenant Store Engine & Two-Phase Custom Domains — evidence proposed; Razorpay Cryptographic Payment Pipeline — evidence proposed; Reverse Logistics & Return Lifecycle FSM — evidence proposed
- Chat readiness: Overview only - no approved capability evidence (0 of 6 capabilities have approved evidence)

## CALProjects

- Product ID: `2e14516f-1c6c-47ab-b236-a156c8a38422` · slug `calprojects` · category: Project Portfolio & Industrial Analytics
- Tagline (catalog): Industrial Analytics, 5-Gate Governance & Project Command Center
- Overview (catalog, unreviewed): Industrial Analytics & Project Command Center built with React 18, Vite, Redux Toolkit, TanStack React Query, ECharts/Recharts, and Handsontable for WBS milestone tracking, 5-gate automotive stage-gate governance, budget control, audio-to-action MoM, PPAP quality validation, predictive risk insights, and one-click PDF/PPTX/XLSX exports.
- Industries (catalog): Automotive & Tier-1 Suppliers, Discrete Manufacturing, Industrial R&D & Engineering, Enterprise PMO & Operations
- Business problems (catalog): Fragmented spreadsheet project trackers and manual status reporting; Lack of standardized 5-gate stage-gate governance and PPAP tracking; Delayed visibility into budget variances and critical-path schedule slips; Unstructured meeting minutes without owner-tracked action items
- Documents: CALProjects — Technical Architecture & Modules Reference (published)
- Capability records / modules (6): Audio-to-Action Meetings & Minutes of Meeting (MoM) — no evidence; Automotive 5-Gate Stage-Gate Governance & PPAP — no evidence; Executive Portfolio Dashboards & KPI Analytics — no evidence; Predictive Risk, Anomaly Detection & AI Assistant — no evidence; Two-Way Handsontable & Part/BOM Tracker Sync — no evidence; WBS Milestones, Critical Path & Budget Control — no evidence
- Chat readiness: Overview only - no approved capability evidence (0 of 6 capabilities have approved evidence)
- Reviewer note: Added to the catalog by `ingest_rag_project.py` during this work; no evidence prepared. Its published document contains a database connection string with credentials.

## CALRIMS

- Product ID: `727c289c-d8f1-4315-8d83-8a34562f4587` · slug `calrims` · category: Human Capital & Talent Acquisition
- Tagline (catalog): AI-Powered Talent Acquisition, Proctoring & Recruitment OS
- Overview (catalog, unreviewed): End-to-end multi-tenant AI hiring automation platform automating talent pipelines from job requisition and multi-channel resume parsing to AI-powered multi-stage video/audio interviews, sandboxed coding evaluations, proctoring anomaly detection, and automated employee onboarding with digital ID cards.
- Industries (catalog): IT & Software Services, Engineering & R&D, BFSI & Fintech, BPO & Shared Services, Enterprise Manufacturing
- Business problems (catalog): Manual resume screening bottleneck; Interview scheduling friction; Proxy interview fraud and cheating; Slow offer release cycles; Disorganized applicant onboarding
- Documents: CALRIMS — AI-Powered Talent Acquisition & Recruitment Operating System (published); CALRIMS — Tech Stack & Modules Reference (published)
- Capability records / modules (5): AI Resume Parsing & Multi-Dimensional Screening — evidence proposed; Automated Offer Letter & Dynamic Template Pipeline — evidence proposed; Digital Onboarding & Employee ID Card Generator — evidence proposed; Live AI Multi-Stage Interview & Proctoring Room — evidence proposed; Sandboxed Multi-Language Coding Execution Engine — evidence proposed
- Chat readiness: Overview only - no approved capability evidence (0 of 5 capabilities have approved evidence)

## CalSteel

- Product ID: `64669545-0fe9-4bdb-b2e0-942ae1e4df58` · slug `calsteel` · category: Structural Engineering & Construction AI
- Tagline (catalog): From 2D Structural Blueprints to Complete 3D Models & BOM in Minutes
- Overview (catalog, unreviewed): AI-powered structural steel takeoff, estimation, and 3D reconstruction platform. Combines Computer Vision (Ultralytics YOLO, EasyOCR/Tesseract) and Gemini grid reconciliation to convert multi-page 2D structural PDF blueprints into verified columns, beams, braces, engineering-validated BOMs, and connected 3D IFC structural models.
- Industries (catalog): Structural Steel Fabrication, AEC & Construction Engineering, Industrial & Commercial Infrastructure
- Business problems (catalog): Slow manual 2D blueprint takeoff and member schedule cross-referencing; Error-prone manual steel weight, bolt, and weld estimation in spreadsheets; Time-consuming manual 3D BIM rebuilding from 2D PDF framing plans
- Documents: CalSteel — AI Structural Steel Takeoff, Estimation & 3D Reconstruction Overview (published)
- Capability records / modules (4): 3D Structural Reconstruction & IFC / BOM Export — no evidence; AI Blueprint Ingestion & Multi-Modal CV Extraction — no evidence; Engineering Build Engine & AISC/AWS Validation — no evidence; Interactive Takeoff & Blueprint Review Workspace — no evidence
- Chat readiness: Overview only - no approved capability evidence (0 of 4 capabilities have approved evidence)
- Reviewer note: Added to the catalog by `ingest_rag_project.py` during this work; no evidence prepared.

## Interior Management

- Product ID: `47836b54-342f-450d-9720-d86c1ad82a77` · slug `interior-management` · category: Interior Design & Turnkey Execution SaaS
- Tagline (catalog): Multi-Tenant AI-Native Interior Management & Execution SaaS
- Overview (catalog, unreviewed): Multi-tenant, AI-native Interior Management & Execution SaaS unifying lead capture, 2D/3D spatial design (Three.js/React Three Fiber), Customer & In-House BOQ estimation, commercial proposals, procurement, factory cut-list production, site DPR execution, quality snagging, financial accounting, and handover aftercare on PostgreSQL/Prisma.
- Industries (catalog): Interior Design Studios, Turnkey Fit-Out Contractors, Modular Furniture & Millwork Manufacturing, Commercial & Residential Real Estate Execution
- Business problems (catalog): Disconnected 2D/3D design, BOQ estimation, and factory cut-list workflows; Margin leakage between client proposals, site variations, and procurement actuals; Lack of real-time site Daily Progress Reports (DPR), snag closure, and warranty tracking; Manual multi-project vendor payables and inventory dispatch reconciliation
- Documents: Interior Management SaaS — Tech Stack & Modules Guide (published)
- Capability records / modules (5): 2D/3D Design Studio & Auto-Furnish Engine — no evidence; Customer & In-House BOQ, Costing & Change Orders — no evidence; Multi-Tenant SaaS Security & Safe AI Gateway — no evidence; Procurement, Inventory & Modular Cut-List Production — no evidence; Site Operations, Quality Snagging & Handover Aftercare — no evidence
- Chat readiness: Overview only - no approved capability evidence (0 of 5 capabilities have approved evidence)
- Reviewer note: Added by `ingest_rag_project.py`; its source file is `VOOMET_TECH_STACK_AND_MODULES_GUIDE.md` (Voomet appears on caldimproducts.com as a client). Confirm the product name before the expo.

## CALMISC

- Product ID: `1ded744b-0831-4e94-a20f-c7134f34b3b9` · slug `calmisc` · category: Miscellaneous Steel & Stair Estimation
- Tagline (catalog): Interactive 3D Stair, Landing & Railing Configurator and Steel Estimation System
- Overview (catalog, unreviewed): Full-stack miscellaneous steel estimation system featuring an interactive Three.js / React Three Fiber 3D configurator for multi-flight stairs, landings, guardrails, and wall grab rails. Computes live AISC weights, shop/field labor hours, and company-scoped pricing overrides with one-click PDF and Excel estimate exports.
- Industries (catalog): Miscellaneous Metals & Stair Fabrication, Commercial & Industrial Steel Detailing, Architectural Metalwork Contractors
- Business problems (catalog): Complex manual weight and labor estimation for custom stairs, landings, and railings; Inconsistent steel, galvanize, powder-coat, and anchor pricing across estimators; Lack of instant 3D visual verification during steel estimation
- Documents: CALMISC — Technical Overview & Modules (published)
- Capability records / modules (4): AISC Weight & Shop/Field Labor Estimation Engine — no evidence; Customer Master, Calculators & PDF/Excel Exports — no evidence; Global & Company-Scoped Pricing Matrix — no evidence; Interactive 3D Stair, Landing & Railing Configurator — no evidence
- Chat readiness: Overview only - no approved capability evidence (0 of 4 capabilities have approved evidence)
- Reviewer note: Added by `ingest_rag_project.py` from `PROJECT_DOCUMENTATION.md`; no evidence prepared.

## AI Beauty Consultant (no longer in the UAT catalog)

- Was product ID `c985316a-3748-4564-bd79-0965d18d2148`; removed from the UAT catalog between 15:48 and 16:22 on 7 December by a change outside this work.
- Overview (catalog at 15:21, unreviewed): Enterprise-grade multi-tenant computer vision diagnostics and beauty commerce platform. Unifies 468-point 3D facial mesh diagnostics, personalized algorithmic skincare regimens, virtual makeover AR, two-sided salon marketplace with predictive no-show ML, B2B partner operations, and dynamic Model Memory Guard architecture.
- 6 capability passages were prepared from "AI Beauty Consultant — Enterprise System Architecture & Knowledge Base". Two are partial: the No-Show engine is documented as rule-based, not XGBoost, and Virtual Try-On does not document blush or eyeshadow.

## Not catalog products

CalSteel, CALProjects and the Voomet / Interior Management material were not catalog products at the start of this task.
`ingest_rag_project.py` added them, together with CALMISC, during the work. Steel Estimation material is covered only through
CalSteel and CALMISC. Whether these appear at the expo is an administrator decision.

## Gaps common to all products

- No documented pricing, licensing, implementation timelines, SLAs or ROI figures.
- Integrations are documented only as named in each technology reference. The only ERP mention found in the source
  files is the Interior Management guide's "structured accounting exports (e.g., Tally/ERP-ready ledgers)". No product
  documents a direct connector to SAP, Oracle or Dynamics 365.
- Deployment options (cloud, on-premise) are described only where a technology reference names infrastructure. They
  are not stated as commercial offerings.
