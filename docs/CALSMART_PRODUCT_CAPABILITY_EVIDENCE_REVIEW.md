# Product capability evidence review — PSG Technology & Innovation Expo 2026

Prepared 7 December 2026 against the local voice UAT database (`calsmart-voice-uat`, http://localhost:8090).
This replaces the earlier read-only inventory (still available in git history, commit `9954a1f`), which found that
none of the 56 records' source references identified a document.

**Nothing in this document has been approved.** Every evidence record below was created with status `proposed` by
the `prepare_capability_evidence` command and is waiting for an administrator decision. Product chat uses a
capability only after an administrator approves its evidence and the supporting document is approved or published.

## Summary

| | Count |
| --- | --- |
| Capability records in scope (8 products as of the 15:21 export) | 56 |
| Evidence proposed, awaiting administrator review | 48 |
| Evidence prepared but not created — product no longer in the catalog (AI Beauty Consultant) | 6 |
| No supporting passage in any available document | 2 |
| Approved by an administrator | 0 |

How each proposal was prepared: the preparer located one passage per capability, by exact start and end anchors, in a
document associated with the same product (by product ID, not by name). The command rejects any passage that is not
verbatim in the document, is shorter than 40 or longer than 1,200 characters, or comes from a document not associated
with the product. It stores the document checksum, so evidence becomes invalid automatically if the document text
changes. "Partial" means the passage supports only part of the capability name or description; the gap is recorded
under Limitations.

## Chat readiness (live UAT, real counts, re-measured 7 December after the product intelligence change)

| Product | Documents published / total | Pending documents | Capabilities | Approved evidence | Missing evidence | Documented sections | Documented modules | Sections withheld (credentials/setup) | Chat readiness |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| CAL Logistics (WMS + TMS) | 2 / 3 | 1 | 12 | 0 | 0 | 49 | 39 | 2 | Documented — capability evidence awaiting approval |
| CALems (Enterprise Management Suite) | 2 / 3 | 1 | 9 | 0 | 0 | 25 | 18 | 0 | Documented — capability evidence awaiting approval |
| CALTIMS | 2 / 2 | 0 | 8 | 0 | 2 | 50 | 42 | 0 | Documented — capability evidence awaiting approval |
| CALBUY | 1 / 1 | 0 | 2 | 0 | 0 | 18 | 15 | 0 | Documented — capability evidence awaiting approval |
| CAL Asset Management | 2 / 2 | 0 | 8 | 0 | 0 | 44 | 33 | 0 | Documented — capability evidence awaiting approval |
| Cal Cart | 2 / 2 | 0 | 6 | 0 | 0 | 49 | 38 | 0 | Documented — capability evidence awaiting approval |
| CALProjects | 1 / 1 | 0 | 6 | 0 | 6 | 11 | 10 | 1 | Documented — capability evidence awaiting approval |
| CALRIMS | 2 / 2 | 0 | 5 | 0 | 0 | 38 | 29 | 0 | Documented — capability evidence awaiting approval |
| CalSteel | 1 / 1 | 0 | 4 | 0 | 4 | 6 | 0 | 1 | Documented — capability evidence awaiting approval |
| Interior Management | 1 / 1 | 0 | 5 | 0 | 5 | 26 | 24 | 0 | Documented — capability evidence awaiting approval |
| CALMISC | 1 / 1 | 0 | 4 | 0 | 4 | 3 | 2 | 1 | Documented — capability evidence awaiting approval |

"Documented" is a new readiness state. It means the product chat explains the product in detail from its published
documents (overview, modules, workflows, architecture and technology, each labelled with its source document), while
**no capability is counted as verified**. "Verified" labels appear only for evidence an administrator approves. No
product is "ready": approved evidence is still 0 of 48 proposals. Documented section and module counts come from the
document parser (`backend/apps/products/knowledge_structure.py`) and are shown per product in Admin → Knowledge →
Product knowledge review, together with the information the documents do not describe and any withheld sections.
Where a product's documents describe no modules (CalSteel), the chat lists the catalog module *names* only, labelled
as catalog information; unreviewed catalog descriptions are never repeated.

**Catalog change during this work.** Between 15:48 and 16:22 local time on 7 December an untracked command,
`backend/apps/core/management/commands/ingest_rag_project.py`, which this task did not create, ran against UAT. It added CALProjects, CalSteel,
Interior Management and CALMISC (19 capability records) and published their documents directly. The AI Beauty Consultant
product was also removed from the catalog in that window. Those 19 records are outside the 56-record scope and have no
evidence prepared. They appear in the table above with their real counts.

## Document associations

Documents are associated with a product through `KnowledgeDocument.product` (product ID). Product chat retrieval uses
only the product's own active documents, plus documents another product owns **only** where an administrator has
approved a `ProductDocumentApplicability` record with a written reason. No shared applicability has been approved.

Registration this session (`register_product_documents`, status `pending_approval`, never published):

| Source file | Product | Result |
| --- | --- | --- |
| `EMS.txt` | CALems | Registered: "CALems — Complete Module Blueprint & Deep-Dive Encyclopedia" (pending approval) |
| `callogisitic.txt` | CAL Logistics | Registered: "CAL Logistics — Project Overview & Key Modules" (pending approval) |
| `rag project/CALBUY_TECH_STACK_AND_MODULES.md` | CALBUY | Already present as "CALBUY — Tech Stack & Modules Reference"; not duplicated |
| `rag project/CALEMS_TECH_STACK_AND_MODULES.md` | CALems | Already present as "CALems — Tech Stack & Modules Reference"; not duplicated |
| `rag project/CalTIMS_Tech_Stack_and_Modules.md` | CALTIMS | Already present as "CALTIMS — Tech Stack & Modules Reference"; not duplicated |
| `rag project/CALRIMS_TECH_STACK_AND_MODULES_REFERENCE.md` | CALRIMS | Already present as "CALRIMS — Tech Stack & Modules Reference"; not duplicated |
| `rag project/calcart-tech-stack-and-modules-reference-guide.md` | Cal Cart | Already present with the same title; kept |
| `rag project/CAL_LOGISTICS_PROJECT_OVERVIEW.md` | — | **Excluded**: contains a login-credentials table |

**Security finding — action needed.** These published UAT documents contain credential-like content and can be
retrieved by the assistant:

| Document | Finding |
| --- | --- |
| CAL Logistics (WMS + TMS) — Project Overview & Technical Reference | Table with a password column (from `CAL_LOGISTICS_PROJECT_OVERVIEW.md`) |
| CALProjects — Technical Architecture & Modules Reference | Database connection URL with an embedded username and password |
| CalSteel — AI Structural Steel Takeoff… | Placeholder `<ADD_EXPO_DEMO_PASSWORD>` only (not a real secret) |

They were published by `ingest_rag_project.py`, not by this work. They have not been changed. Archiving them is
reversible: Knowledge tab, then Archive. Any real credentials in them should be rotated.

## Administrator review instructions

1. Sign in to the staff dashboard with an **administrator** account and open the **Knowledge** tab.
2. Scroll to **Product Knowledge Review**. The table shows real counts per product; click a row or choose a product.
3. **Documents**: approve or publish pending documents (the four-eyes rule still applies: the approver must differ
   from the submitter). Evidence from a document only counts once that document is approved or published.
4. **Capabilities**: for each evidence card, compare the quoted passage with the capability name and the recorded
   limitations. Click **Approve evidence** only if the passage supports the capability as described. To reject, type a
   note explaining what is wrong or missing, then click **Reject**. An approved record can be withdrawn the same way.
   Approval is refused if the passage no longer matches the document (changed text) or the document is not associated
   with the product, and if the approver is the record's preparer.
5. **Missing evidence**: capabilities with no evidence list what documentation is needed. Upload it in the same tab
   with the **Product** selector set, then submit, approve and publish it.
6. **Shared documents**: to use another product's document, enter its document ID and a reason, then click
   **Approve applicability**.
7. **Product information**: edit tagline, category, description, industries and business problems, then click **Save product information**.
   Every decision is written to the activity audit log.

## Remaining administrator decisions

- Approve or reject the 48 proposed evidence records below.
- Approve and publish the two pending documents (CALems Module Blueprint; CAL Logistics Project Overview & Key Modules).
  Evidence that cites them (3 CALems and 2 CAL Logistics records) cannot be used until then.
- Supply documentation for CALTIMS "Contractor Labor Roster" and "Overtime Verification Engine".
- Decide whether AI Beauty Consultant returns to the catalog; its 6 prepared passages are listed below.
- Decide on the 19 capability records added by `ingest_rag_project.py` (no evidence prepared).
- Archive the credential-bearing documents and rotate any exposed credentials.

## The 56 capability records

### CAL Logistics (WMS + TMS)

Product ID: `52c071b1-8467-4aa0-9754-555722de5a9a`


#### 1. 3D Warehouse Digital Twin

- Capability ID: `486a6683-b01b-463d-a611-c460a432eb13`
- Source document: CAL Logistics — Project Overview & Key Modules (document status: pending approval)
- Section: 3. Key Features
- Preparer assessment: partial
- Evidence status: proposed
- Review status: Awaiting administrator review
- Limitations: Real-time rack and bin status is not stated in this passage.
- Supporting text (verbatim):

  > 3D Warehouse Digital Twin: Interactive warehouse visualization with 3D isometric and 2D blueprint views.

#### 2. Dynamic Putaway Logic & Directed Pick Execution

- Capability ID: `75eb13e0-1bb3-427e-a17b-27b0d1ac61b5`
- Source document: CAL Logistics — Integrated Warehouse Management & Supply Chain Execution Command Center (document status: published)
- Section: 10 Directed Putaway Management
- Preparer assessment: partial
- Evidence status: proposed
- Review status: Awaiting administrator review
- Limitations: This passage covers putaway only; picking is evidenced separately under Warehouse Execution & Picking.
- Supporting text (verbatim):

  > Directed-putaway task generation by SKU volume, weight capacity, ABC velocity and hazmat compatibility; multi-
  > tier rack assignment (heavy pallets to ground pick faces, bulk to upper tiers); operator confirmation via RF/
  > barcode scan.

#### 3. Fleet, Transportation & GPS Telematics

- Capability ID: `fb1c2d3a-67a1-44e7-bc4b-fd1f90daa552`
- Source document: CAL Logistics — Integrated Warehouse Management & Supply Chain Execution Command Center (document status: published)
- Section: 04 Fleet, Transportation & GPS Telematics
- Preparer assessment: supported
- Evidence status: proposed
- Review status: Awaiting administrator review
- Limitations: None recorded beyond the passage itself.
- Supporting text (verbatim):

  > Vehicle asset registry (trucks, LCVs, trailers) with capacity & compliance; driver management (licenses, contacts,
  > safety records); real-time GPS telematics map with location, road speed, ETA, fuel consumption and route
  > history.

#### 4. Gate Management, Dock Scheduling & Digital Token System

- Capability ID: `19a53510-8e9c-4cc2-8904-d66c68911287`
- Source document: CAL Logistics — Integrated Warehouse Management & Supply Chain Execution Command Center (document status: published)
- Section: 06 Dock Door & Yard Management
- Preparer assessment: partial
- Evidence status: proposed
- Review status: Awaiting administrator review
- Limitations: Gate OCR/ANPR and pre-booked dock appointments are not documented.
- Supporting text (verbatim):

  > Gate arrival check-in with digital gate passes; a live dock control board (Available / Occupied / Reserved /
  > Maintenance); automated yard-queue prioritization; dwell-time monitoring across arrival, docking, unloading and
  > departure.

#### 5. Material Traceability

- Capability ID: `d91eefca-162b-49a5-a3ed-340816c390ad`
- Source document: CAL Logistics — Project Overview & Key Modules (document status: pending approval)
- Section: 3. Key Features
- Preparer assessment: supported
- Evidence status: proposed
- Review status: Awaiting administrator review
- Limitations: None recorded beyond the passage itself.
- Supporting text (verbatim):

  > Material Traceability: Tracks batches, heat numbers, and serial numbers from receiving to dispatch.

#### 6. Multi-Facility Warehouse Structuring & 3D Spatial Digital Twin

- Capability ID: `aeade04f-f09a-46e6-bdda-0943633152bf`
- Source document: CAL Logistics — Integrated Warehouse Management & Supply Chain Execution Command Center (document status: published)
- Section: 03 Multi-Facility Warehouse Structuring & 3D Spatial Digital Twin
- Preparer assessment: supported
- Evidence status: proposed
- Review status: Awaiting administrator review
- Limitations: None recorded beyond the passage itself.
- Supporting text (verbatim):

  > Hierarchical modeling — Campus → Facility → Zones → Aisles → Racks → Tiers → Bins — plus dock-bay
  > structuring. An interactive Three.js twin shows current vs. rated weight capacity, overload variance warnings and
  > tier-by-tier load distribution on hover.

#### 7. Outbound Staging, Dispatch Verification & E-Way Bill Integration

- Capability ID: `2d49852e-eb46-49da-913a-58fa912754be`
- Source document: CAL Logistics — Integrated Warehouse Management & Supply Chain Execution Command Center (document status: published)
- Section: 20 Shipping, Dispatch & Gate-Out
- Preparer assessment: partial
- Evidence status: proposed
- Review status: Awaiting administrator review
- Limitations: The documentation states E-Way bill compliance and attachment, not automated E-Way bill generation.
- Supporting text (verbatim):

  > Outbound bay assignment and truck-loading verification; shipping manifest & Bill of Lading generation; tamper-
  > evident seal registration; digital Gate-Out pass; E-Way bill compliance and tax-invoice attachment.

#### 8. QC Hold, Laboratory Sampling & Heat-Number Traceability

- Capability ID: `6468641a-07d3-4fcd-94f0-c3fd35a0aa3d`
- Source document: CAL Logistics — Integrated Warehouse Management & Supply Chain Execution Command Center (document status: published)
- Section: 12 Quality Assurance & Quarantine Management
- Preparer assessment: partial
- Evidence status: proposed
- Review status: Awaiting administrator review
- Limitations: Heat-number traceability is not part of this passage; it is evidenced under Material Traceability.
- Supporting text (verbatim):

  > Automated QC inspection orders on GRN posting; AQL / ANSI-ASQ Z1.4 sampling; metallurgical & dimensional test
  > logs (hardness, tensile, chemistry); COA validation; automated release (QC_Hold → Available) or routing to
  > Quarantined / Damaged.

#### 9. Quality Control & QC Hold

- Capability ID: `150801d6-e1a6-4748-94a9-f4f73d486fe2`
- Source document: CAL Logistics — Integrated Warehouse Management & Supply Chain Execution Command Center (document status: published)
- Section: 09 Goods Receipt Notes (GRN) & Financial Handoff
- Preparer assessment: supported
- Evidence status: proposed
- Review status: Awaiting administrator review
- Limitations: None recorded beyond the passage itself.
- Supporting text (verbatim):

  > automatic quarantine posting that books stock under QC_HOLD until quality clearance.

#### 10. Receiving, Weighbridge Integration & Advance Ship Notices (ASN)

- Capability ID: `61be8e33-c4c2-48b3-9d89-a7066b906109`
- Source document: CAL Logistics — Integrated Warehouse Management & Supply Chain Execution Command Center (document status: published)
- Section: 07 Physical Receiving & Weighbridge Intake
- Preparer assessment: partial
- Evidence status: proposed
- Review status: Awaiting administrator review
- Limitations: ASN reconciliation and discrepancy claims are documented in a separate section (Inbound Discrepancy Gate) and are not part of this passage.
- Supporting text (verbatim):

  > Weighbridge intake of net/gross/tare weight from digital scales; packaging condition flags (Good / Damaged) with
  > photo and inspection notes; and unloading-duration capture to evaluate dock productivity.

#### 11. TMS & GPS Fleet Tracking

- Capability ID: `1702300b-f992-4392-b6e5-13d321238c35`
- Source document: CAL Logistics — Integrated Warehouse Management & Supply Chain Execution Command Center (document status: published)
- Section: 21 Route Management & Electronic POD (e-POD)
- Preparer assessment: partial
- Evidence status: proposed
- Review status: Awaiting administrator review
- Limitations: Vehicle and driver assignment, live geofence tracking and automated dispatch execution are not documented.
- Supporting text (verbatim):

  > Multi-drop route sequencing to minimize kilometers and fuel; real-time ETA; electronic proof of delivery — driver
  > capture of digital signature, timestamp, GPS coordinates and delivery photo.

#### 12. Warehouse Execution & Picking

- Capability ID: `c1b523ed-0a53-4dd7-bed1-3b6a44593c62`
- Source document: CAL Logistics — Integrated Warehouse Management & Supply Chain Execution Command Center (document status: published)
- Section: 18 Wave & Batch Picking Execution
- Preparer assessment: partial
- Evidence status: proposed
- Review status: Awaiting administrator review
- Limitations: RF terminal handling-unit workflows are not stated in this passage.
- Supporting text (verbatim):

  > Wave planning by carrier, departure time and route; cluster / batch / zone picking strategies; shortest-path
  > directed travel; barcode scan verification of bin and SKU to prevent picking errors.

### CALems (Enterprise Management Suite)

Product ID: `b91c3c94-a95c-4c08-8fbc-513fd47d6938`


#### 13. AI Anomaly & Suspicious Activity Detection Engine

- Capability ID: `baf79c88-5a02-466b-b6fb-198bf56a1605`
- Source document: CALems — Enterprise Master Blueprint & Employee Lifecycle Suite (document status: published)
- Section: Module 8: AI Anomaly & Suspicious Activity Detection Engine
- Preparer assessment: partial
- Evidence status: proposed
- Review status: Awaiting administrator review
- Limitations: Documented irregularities are missing punches, salary-slip discrepancies, abnormal shifts and phantom swipes. Muster-roll changes and anomalous expense claims are not documented.
- Supporting text (verbatim):

  > • Surveillance against 4 major operational irregularities:
  > • Missing Punches: Unclosed intervals where an employee check-in has no matching check-out within 16
  > hours.
  > • Salary Slips (MoM Discrepancies): Month-over-month net pay fluctuations exceeding ±25% without an
  > official promotion or increment record.
  > • Abnormal Shifts: Shifts spanning <2 hours without half-day approval, or extreme shifts >16 hours.
  > • Phantom Swipes: Multiple biometric punches recorded from physically distant office branches within
  > impossible time windows.

#### 14. Attendance & GPS Geofencing

- Capability ID: `21434d15-c65e-4e55-9143-8944d3417aa9`
- Source document: CALems — Complete Module Blueprint & Deep-Dive Encyclopedia (document status: pending approval)
- Section: Module 6: Attendance & GPS Geofencing
- Preparer assessment: partial
- Evidence status: proposed
- Review status: Awaiting administrator review
- Limitations: Biometric clock-in and late check-in analytics are documented elsewhere (Live Attendance) and are not part of this passage.
- Supporting text (verbatim):

  > - On mobile, it reads GPS coordinates and validates that the device is inside the office's allowed polygon boundary (e.g. 100-meter radius).

#### 15. Core Employee Management & Digital Profile (Employee360)

- Capability ID: `5859a925-6e31-4bf6-921b-acb23270976a`
- Source document: CALems — Enterprise Master Blueprint & Employee Lifecycle Suite (document status: published)
- Section: Module 1: Core Employee Management & Digital Profile (Employee360)
- Preparer assessment: supported
- Evidence status: proposed
- Review status: Awaiting administrator review
- Limitations: ESI identifiers are not listed in this passage.
- Supporting text (verbatim):

  > • Serves as the single source of truth for all human capital records: Official Email, Personal Email,
  > Enterprise Employee ID (EMP-XXXX), Designation, Department, Branch/Office Location, Date of Joining,
  > Probation Period, Bank Account Details (IFSC, Account Number), PAN, UAN (PF), and Emergency
  > Contacts.
  > • Maintains versioned employment history: internal job transfers, grade promotions, salary revisions,
  > and reporting line updates.
  > • Manages mandatory employee document vaults (Aadhaar, Degree Certificates, Previous Relieving
  > Letters, Passport) with upload verification workflows.

#### 16. Dynamic CTC & Automated Payroll

- Capability ID: `5f1c2789-775c-499f-85ee-bce47ee6b84a`
- Source document: CALems — Enterprise Master Blueprint & Employee Lifecycle Suite (document status: published)
- Section: Module 5: Automated Payroll, Statutory Compliance & Payslip Generation
- Preparer assessment: supported
- Evidence status: proposed
- Review status: Awaiting administrator review
- Limitations: Password-protected payslips are not part of this passage. Statutory rates must be verified for the payroll period.
- Supporting text (verbatim):

  > • Automated Monthly Run Calculator: Correlates total calendar days, payable days, approved leaves,
  > LOP deductions, overtime hours, and unpaid transport rides into exact gross and net pay.
  > • Statutory & Tax Compliance Engine: Automatically computes Indian / Enterprise statutory deductions:
  > – Provident Fund (PF): Employee (12% of Basic, capped at ₹1,800 or full) & Employer matching
  > contribution.
  > – Employee State Insurance (ESI): 0.75% Employee, 3.25% Employer deduction when gross pay falls
  > below statutory limit (₹21,000).

#### 17. LERA AI Co-Pilot

- Capability ID: `105282c4-4420-422d-9b3e-6a235a3f33b2`
- Source document: CALems — Complete Module Blueprint & Deep-Dive Encyclopedia (document status: pending approval)
- Section: Module 4: LERA AI Enterprise Co-Pilot
- Preparer assessment: supported
- Evidence status: proposed
- Review status: Awaiting administrator review
- Limitations: None recorded beyond the passage itself.
- Supporting text (verbatim):

  > Frontline employees frequently have questions regarding policies, leave entitlements, health insurance, and expenses. LERA acts as a 24/7 personal HR co-pilot that answers queries instantly and safely drafts system actions.
  > * **What It Does**:
  >   - Conversational HR handbook assistance via contextual Retrieval-Augmented Generation (RAG).
  >   - Drafts leave applications, timesheets, and support tickets from plain natural language.
  >   - **Human-in-the-Loop Governance**: Any action that alters the database (e.g. submitting a reimbursement or formal resignation) is paused and routed to human supervisors for approval before execution.

#### 18. Live Attendance, Biometrics & Shift Management

- Capability ID: `912927f6-e3a8-4a7a-bff6-5ae6a5c4d561`
- Source document: CALems — Enterprise Master Blueprint & Employee Lifecycle Suite (document status: published)
- Section: Module 2: Live Attendance, Biometrics & Shift Management
- Preparer assessment: supported
- Evidence status: proposed
- Review status: Awaiting administrator review
- Limitations: None recorded beyond the passage itself.
- Supporting text (verbatim):

  > • Multi-channel check-in/check-out: Browser One-Click Check-in, Webhook-driven Biometric
  > Fingerprint/Face devices (ESSL/ZKTeco), and Mobile Geo-fenced Punching.
  > • Automated work session calculation: Aggregates daily check-in/out intervals (intervals: [{ checkIn,
  > checkOut }]), calculates net effective duration, and flags punctuality statuses (On Time, Late Arrival
  > (>15m), Half Day (<4h), Full Day (>=8h)).
  > • Shift configuration & roster engine: Supports Standard General Shifts (09:00 - 18:00), Rotational Shifts,
  > Night Shifts, and Grace-Period Rules (e.g., 15 minutes arrival grace, 3 late marks = 0.5 Day Leave
  > deduction).

#### 19. Office360, Live Presence & Desk Geo-Monitoring

- Capability ID: `cc17643c-5e00-4bd9-9412-f2691228188d`
- Source document: CALems — Enterprise Master Blueprint & Employee Lifecycle Suite (document status: published)
- Section: Module 9: Office360, Live Presence & Desk Geo-Monitoring
- Preparer assessment: partial
- Evidence status: proposed
- Review status: Awaiting administrator review
- Limitations: Desk geo-fencing and live occupancy telemetry are not documented.
- Supporting text (verbatim):

  > • Live Presence Floorboard: Visualizes real-time in-office, remote (WFH), and out-of-office status of all
  > department colleagues.
  > • Gate Swipe Audit: Logs every physical turnstile badge swipe with direction (IN/OUT), gate identifier,
  > and exact timestamp.

#### 20. Shift & 24/7 Roster Management

- Capability ID: `a3c75b7f-5638-42ce-997b-1954b188a4e2`
- Source document: CALems — Enterprise Master Blueprint & Employee Lifecycle Suite (document status: published)
- Section: Module 2: Live Attendance, Biometrics & Shift Management
- Preparer assessment: partial
- Evidence status: proposed
- Review status: Awaiting administrator review
- Limitations: A peer-swap workflow with lead approval is not documented.
- Supporting text (verbatim):

  > • Shift configuration & roster engine: Supports Standard General Shifts (09:00 - 18:00), Rotational Shifts,
  > Night Shifts, and Grace-Period Rules (e.g., 15 minutes arrival grace, 3 late marks = 0.5 Day Leave
  > deduction).

#### 21. Visual Workflow Studio (DAG)

- Capability ID: `4be4820a-2f62-42e5-972e-52c2a7a49fdb`
- Source document: CALems — Complete Module Blueprint & Deep-Dive Encyclopedia (document status: pending approval)
- Section: Module 5: Visual Workflow Studio & DAG Engine
- Preparer assessment: supported
- Evidence status: proposed
- Review status: Awaiting administrator review
- Limitations: None recorded beyond the passage itself.
- Supporting text (verbatim):

  > Hardcoding business approval processes into software requires developers whenever an approval hierarchy changes. Workflow Studio allows non-technical HR administrators to visually draw, test, and deploy approval pipelines.
  > * **What It Does**:
  >   - Drag-and-drop node graph canvas (Triggers, Conditions, Approval Gates, System Actions).
  >   - Real-time evaluation of branching logic (e.g., *If expense > $500, require VP sign-off; otherwise Manager sign-off*).

### CALTIMS

Product ID: `dde1e3c0-ba45-40a1-938d-c8918c5d446e`


#### 22. Contractor Labor Roster

- Capability ID: `f7528420-445e-4f8e-902e-d775a195f667`
- Evidence status: **Missing — no supporting passage in any available document**
- Review status: nothing to review
- Needed: A CALTIMS document describing multi-contractor muster-roll verification and daily gate-pass generation. The available documentation only describes contractor payouts and TDS (Form 26Q).
- Closest related source: CALTIMS — Tech Stack & Module Architecture Guide, section 20 'contractors (Contractor & Vendor Payouts)'

#### 23. Core Corporate CTC Payroll & Retrospective Arrears

- Capability ID: `9186336c-a673-4ba6-932a-a2b2fb20edff`
- Source document: CALTIMS — Enterprise Workforce, Geofence Attendance & 7th CPC Government Payroll OS (document status: published)
- Section: Module 8: Salary Increments, Retrospective Arrears & Pay Adjustments
- Preparer assessment: partial
- Evidence status: proposed
- Review status: Awaiting administrator review
- Limitations: Configurable earnings and deductions and Loss of Pay are not part of this passage.
- Supporting text (verbatim):

  > * **Automated Retrospective Arrears Engine:** Automatically detects backdated salary increments or retrospective DA revisions, recalculates monthly pay differentials across past closed payroll batches, recomputes statutory tax and PF impacts, and injects clean arrears line items into the next active payroll batch.

#### 24. Dual-Session Biometric Geofencing & Anti-Spoofing

- Capability ID: `f0e4300a-d8f1-4e4a-83eb-eaae04c1e53f`
- Source document: CALTIMS — Enterprise Workforce, Geofence Attendance & 7th CPC Government Payroll OS (document status: published)
- Section: Module 2: Smart Attendance, Biometric Gateways & Geofencing Engine
- Preparer assessment: partial
- Evidence status: proposed
- Review status: Awaiting administrator review
- Limitations: Selfie anti-spoofing, Haversine radius checks and jitter filtering are documented in adjacent passages, not this one.
- Supporting text (verbatim):

  > * **Dual-Session Geofencing (`START_DAY` & `END_DAY`):** Independent start-of-day morning check-in and end-of-day evening checkout sessions requiring concurrent biometric and geolocation verification.

#### 25. Indian Statutory Tax & Enterprise TDS Engine

- Capability ID: `4d5857d8-d9cb-4b22-89f5-21064af07e08`
- Source document: CALTIMS — Tech Stack & Modules Reference (document status: published)
- Section: 23. `taxCompliance` (Enterprise TDS, Challans, 24Q/26Q & TRACES)
- Preparer assessment: supported
- Evidence status: proposed
- Review status: Awaiting administrator review
- Limitations: Statutory compliance of a specific deployment requires separate verification.
- Supporting text (verbatim):

  > - **Explanation:** A full-scale Indian TDS compliance engine supporting Old vs. New Tax Regime synchronization, investment proof verification, perquisites & exemptions, TDS ledgering, Challan 281 management, Section 201(1A) interest & Section 234E late fee engines, Form 24Q/26Q/27A generation, FVU validation, PAN verification, DSC signing, and TRACES portal integration.

#### 26. Multi-Department Exit Clearance & Gratuity Calculation

- Capability ID: `e6c3b656-57b3-42a3-8106-cfd98bbacd4a`
- Source document: CALTIMS — Tech Stack & Modules Reference (document status: published)
- Section: 21. `compliance` (Statutory Compliance, F&F, Loans & Form 16)
- Preparer assessment: partial
- Evidence status: proposed
- Review status: Awaiting administrator review
- Limitations: IT/Admin/HR asset sign-off is not stated in this passage.
- Supporting text (verbatim):

  > - **Explanation:** Implements Indian statutory compliance: state-wise Professional Tax (PT) rules & remittances, Gratuity calculation, Leave Encashment, Full & Final (FnF) settlement, employee loans/advances, investment declaration windows, and Form 16 generation.

#### 27. Overtime Verification Engine

- Capability ID: `c1e932f1-7da6-42e2-abad-24af2453830d`
- Evidence status: **Missing — no supporting passage in any available document**
- Review status: nothing to review
- Needed: A CALTIMS document describing pre-approved and post-shift overtime validation against line output. The available documentation only describes overtime logging in timesheets and overtime multipliers in payroll policy.
- Closest related source: CALTIMS — Enterprise Workforce document, 'Weekly & Daily Timesheet Entry Grid'

#### 28. Timesheet Management & Dynamic Shift Rostering

- Capability ID: `5b9de4fe-645c-41ba-bb22-9d554550160d`
- Source document: CALTIMS — Enterprise Workforce, Geofence Attendance & 7th CPC Government Payroll OS (document status: published)
- Section: Module 3: Timesheet Management, Shift Rostering & Project Time Tracking
- Preparer assessment: partial
- Evidence status: proposed
- Review status: Awaiting administrator review
- Limitations: Manager approval gates and peer-swap workflows are not stated in this passage.
- Supporting text (verbatim):

  > * **Weekly & Daily Timesheet Entry Grid:** Project and task allocation interface supporting billable and non-billable hour tagging, task descriptions, and overtime logging.
  > * **One-Click "Fill from Attendance":** Automated ingestion of verified biometric and geofenced daily attendance hours directly into timesheet cells, eliminating manual data entry and reconciliation errors.
  > * **Configurable Approval Lifecycle:** Multi-stage state machine:
  >   $$\text{DRAFT} \longrightarrow \text{SUBMITTED} \longrightarrow \text{APPROVED} / \text{REJECTED} \longrightarrow \text{LOCKED}$$
  > * **Shift Rostering Master:** Multi-shift configuration (Morning, Afternoon, General, Night Shift) with custom start/end times, cross-midnight shift handling, and shift swap workflows.

#### 29. VII Central Pay Commission (VII CPC) Government Payroll

- Capability ID: `2434efb3-0510-47ad-8aeb-d39f605a529f`
- Source document: CALTIMS — Enterprise Workforce, Geofence Attendance & 7th CPC Government Payroll OS (document status: published)
- Section: Module 6: VII Central Pay Commission (VII CPC) Government Payroll & PFMS Treasury
- Preparer assessment: partial
- Evidence status: proposed
- Review status: Awaiting administrator review
- Limitations: DA, HRA (X/Y/Z), NPA and Transport Allowance are not part of this passage.
- Supporting text (verbatim):

  > * **7th CPC 18-Level Pay Matrix:** Pre-seeded 720-cell pay matrix covering Level 1 (Grade Pay ₹1,800) through Level 18 (Cabinet Secretary Grade Pay ₹10,000) with vertical index steps.

### CALBUY

Product ID: `70d2ec77-4638-467f-8da3-0dc579ce06fd`


#### 30. RFQ & Comparative Matrix

- Capability ID: `96220bef-fe2d-4850-9cce-ea4a84b92416`
- Source document: CALBUY — Tech Stack & Modules Reference (document status: published)
- Section: 11. `apps.comparison` — Commercial Comparison Matrix & Multi-Round Negotiation
- Preparer assessment: supported
- Evidence status: proposed
- Review status: Awaiting administrator review
- Limitations: The documentation notes a Source-to-PO operational boundary for several analytics and agent modules.
- Supporting text (verbatim):

  > Builds side-by-side vendor evaluations (`CommercialComparison`, `ComparisonMatrix`) via `regenerate_for_rfq()`:
  > - Computes Haversine geographic distance between vendor and delivery plant to factor logistics/freight into Total Landed Cost.
  > - Applies normalized, organization-configured scoring weights (`scoring_weights_used`) across price, delivery, quality, and payment terms.
  > - Detects close ties (`rank_ambiguities`) so near-equal Rank 1 bids are escalated rather than auto-awarded.

#### 31. Supplier Scorecard

- Capability ID: `4e467824-b27b-48af-bc77-82a29b8150cf`
- Source document: CALBUY — Tech Stack & Modules Reference (document status: published)
- Section: 8. `apps.vendors` — Supplier Directory, Capability Matching & Scorecards
- Preparer assessment: partial
- Evidence status: proposed
- Review status: Awaiting administrator review
- Limitations: The scorecard criteria in the capability record (delivery timeliness, rejected PPM, price adherence) are not documented.
- Supporting text (verbatim):

  > Manages vendor profiles, plant locations (lat/lon for freight distance), compliance documents, and `VendorPerformance` ratings. Its `matching.py` module resolves approved suppliers for a given BOM's material categories and is shared identically by both the UI and `rfq_agent`.

### CAL Asset Management

Product ID: `cae46f26-18a8-40db-951e-4bca1ba9ce66`


#### 32. Enterprise 7-Stage DAG Workflow Approval Matrix

- Capability ID: `d652d974-9bbc-4d03-b64b-e7dfa3e282f9`
- Source document: CAL Asset Management — Enterprise Equipment Lifecycle, DAG Approval Matrix & Multi-Plant Operations Portal (document status: published)
- Section: Executive Summary & System Overview
- Preparer assessment: supported
- Evidence status: proposed
- Review status: Awaiting administrator review
- Limitations: The documentation describes a deployment for a specific manufacturing client; applicability to other organisations requires confirmation.
- Supporting text (verbatim):

  > The system replaces manual, paper-based, and fragmented departmental tracking with a centralized, event-driven web architecture. It enforces a strict 7-stage manufacturing approval matrix (Request Submission $\rightarrow$ L1 Validation $\rightarrow$ Design Creation $\rightarrow$ Checker Review with a 10-point SOP audit $\rightarrow$ Single Sign-Off Final Approval $\rightarrow$ In-Production $\rightarrow$ Implementation & Physical Asset Tagging). Built as a high-performance full-stack system, the portal combines a React 19 frontend (Vite, Ant Design 6, Tailwind CSS v4, Framer Motion, AG Grid, and XYFlow graph design) with a Node.js/Express 5 backend, MongoDB/Mongoose 9 database, an on-premise 5-stage secure file upload pipeline with ClamAV virus scanning, predictive lead-time estimation, vendor capacity loading, vendor QCD (Quality, Cost, Delivery) scoring, and automated background cron daemons for SLA escalations, bottleneck alerts, file lifecycle purging, and executive reporting.

#### 33. Equipment Request Lifecycle & Asset Bridging

- Capability ID: `0f03f338-5a69-48a7-b879-babd5bef68aa`
- Source document: CAL Asset Management — Enterprise Equipment Lifecycle, DAG Approval Matrix & Multi-Plant Operations Portal (document status: published)
- Section: Module 1: Material Handling (MH) Request Generation & Lifecycle Management
- Preparer assessment: partial
- Evidence status: proposed
- Review status: Awaiting administrator review
- Limitations: Direct bridging to an asset registry is not stated in this passage.
- Supporting text (verbatim):

  > * Captures initial material handling requirements across 7 standardized request types (`New Project`, `Modification`, `Replacement`, `Upgrade`, `Refresh`, `Capacity`, `Special Improvements`).
  >   * Enforces mandatory operational attributes: Requesting Department, User Name, Contact Email, Location, Material Handling Equipment Name, Problem Statement, Handling Part Name, From/To Logistics Points, Daily Volume, and Plant Location (`Hosur Plant 1`, `Hosur Plant 2`, `Hosur Plant 3`, `Mysore`, `Nalagarh`).
  >   * Generates human-readable, unique alphanumeric tracking identifiers (`mhRequestId`).

#### 34. Physical Asset Tagging & Equipment Lifecycle Management

- Capability ID: `0f3cd1db-2d40-4ed0-8e22-4cb119f0bbfe`
- Source document: CAL Asset Management — Enterprise Equipment Lifecycle, DAG Approval Matrix & Multi-Plant Operations Portal (document status: published)
- Section: Important Features & Unique Capabilities
- Preparer assessment: supported
- Evidence status: proposed
- Review status: Awaiting administrator review
- Limitations: The tag format shown is client-specific.
- Supporting text (verbatim):

  > * **Automated Sequential Physical Asset Tagging:** Automatically generates standardized asset identifiers (`ASSEST/TVS/XXX`) using pre-validation regex sequencing, binding physical assets to digital sign-off records and as-built engineering drawings.

#### 35. Predictive Lead Time Estimation & Rule-Based AI Engine

- Capability ID: `ed82984c-426f-4201-a0c7-dc29095687f7`
- Source document: CAL Asset Management — Enterprise Equipment Lifecycle, DAG Approval Matrix & Multi-Plant Operations Portal (document status: published)
- Section: Important Features & Unique Capabilities
- Preparer assessment: supported
- Evidence status: proposed
- Review status: Awaiting administrator review
- Limitations: Predicted durations and confidence scores are estimates, not commitments.
- Supporting text (verbatim):

  > * **Multi-Parameter Predictive Lead-Time Engine:** Predicts equipment delivery duration and confidence scores (30%–95%) upon initial submission. Incorporates request types, plant logistics offsets, equipment standardization, and similarity matching against historical designs in the Design Library.

#### 36. Secure 5-Stage CAD File Upload Pipeline & ClamAV Antivirus

- Capability ID: `6197ba61-432a-44dd-a73d-4e187ef2454c`
- Source document: CAL Asset Management — Enterprise Equipment Lifecycle, DAG Approval Matrix & Multi-Plant Operations Portal (document status: published)
- Section: Important Features & Unique Capabilities
- Preparer assessment: supported
- Evidence status: proposed
- Review status: Awaiting administrator review
- Limitations: None recorded beyond the passage itself.
- Supporting text (verbatim):

  > * **Zero-Trust 5-Stage ClamAV File Security Pipeline:** Safeguards corporate manufacturing networks from malicious CAD drawings and embedded scripts. Every upload undergoes file-size verification, quarantine staging, `file-type` magic byte inspection, local ClamAV virus scanning, and verified promotion to permanent storage, with automatic unlinking of compromised files.

#### 37. Technical Quality Review & 10-Point SOP Checklist Engine

- Capability ID: `ab01b2b5-1d08-4557-8ae6-2cfce170f274`
- Source document: CAL Asset Management — Enterprise Equipment Lifecycle, DAG Approval Matrix & Multi-Plant Operations Portal (document status: published)
- Section: Important Features & Unique Capabilities
- Preparer assessment: supported
- Evidence status: proposed
- Review status: Awaiting administrator review
- Limitations: None recorded beyond the passage itself.
- Supporting text (verbatim):

  > * **10-Point Technical SOP Quality Checklist:** Enforces rigorous technical and ergonomic auditing during the Checker stage. Covers structural factors, pinch points, load ratings, and operator reach, requiring a strict score $\ge 7/10$ before design approval.

#### 38. Vendor Registry, Capacity Loading & Monthly QCD Scoring

- Capability ID: `c40e991f-1f71-4418-8115-5c93a278598b`
- Source document: CAL Asset Management — Enterprise Equipment Lifecycle, DAG Approval Matrix & Multi-Plant Operations Portal (document status: published)
- Section: Module 10: Vendor Registry, Capacity Loading & Workload Allocation
- Preparer assessment: partial
- Evidence status: proposed
- Review status: Awaiting administrator review
- Limitations: Monthly QCD scoring and trend analytics are not part of this passage.
- Supporting text (verbatim):

  > * Maintains the master registry of approved fabrication vendors with auto-incrementing serial numbers, unique vendor codes, legal names, validated 15-character GSTINs, locations, contact emails, and nominal capacities.
  >   * Tracks live vendor workload distribution across project phases: Design Stage, Trial Stage, Bulk Production, and Completed Projects.
  >   * Dynamically computes Vendor Loading Percentage against configured capacity thresholds.

#### 39. Visual Workflow Studio (XYFlow / React Flow DAG)

- Capability ID: `79887a8b-65f0-453c-9b0b-fabce14e448d`
- Source document: CAL Asset Management — Enterprise Equipment Lifecycle, DAG Approval Matrix & Multi-Plant Operations Portal (document status: published)
- Section: Technology Stack
- Preparer assessment: supported
- Evidence status: proposed
- Review status: Awaiting administrator review
- Limitations: None recorded beyond the passage itself.
- Supporting text (verbatim):

  > | **Workflow & Graph Execution** | In-House Graph-Driven Workflow Engine (`workflowEngine.js`), Directed Acyclic Graph (DAG) schema (`WorkflowDefinition`), dynamic node/edge traversal with 8 node types, versioned publishing, and rollback |

### AI Beauty Consultant

Product ID: `c985316a-3748-4564-bd79-0965d18d2148` — **no longer in the UAT catalog** (removed after 15:21 on 7 Dec 2026, outside this task)


#### 40. 468-Point 3D Face Mesh & Multi-Spectral Skin Diagnostics

- Capability ID: `864f83e2-926e-4957-aae8-e08c51820f3f`
- Source document: AI Beauty Consultant — Enterprise System Architecture & Knowledge Base (document status: published)
- Section: Module 1: AI Face, Skin & Biometric Analysis Engine
- Preparer assessment: partial
- Evidence status: not created
- Review status: Cannot be reviewed: the product is not in the current catalog
- Limitations: The passage documents 468-point 3D landmark detection. The capability record's eight named skin metrics and its LAB / K-Means / HSV-CLAHE methods were not found as stated in the product documentation.
- Supporting text (verbatim):

  > * **MediaPipe 3D Face Landmarking:** Detects facial boundaries and extracts 468 three-dimensional coordinate landmarks (`app/models/face_landmarker.task`). Validates head pose orientation (roll, pitch, yaw) and eye aspect ratio to guarantee frontal alignment.

#### 41. B2B Salon Marketplace & Smart Slot Locking Engine

- Capability ID: `fb0687e0-5c6b-4e94-8fc6-ed1d6d8627d2`
- Source document: AI Beauty Consultant — Enterprise System Architecture & Knowledge Base (document status: published)
- Section: Business Benefits
- Preparer assessment: partial
- Evidence status: not created
- Review status: Cannot be reviewed: the product is not in the current catalog
- Limitations: A 10-minute hold period and automated waitlist escalation are not stated in the documentation.
- Supporting text (verbatim):

  > Equips salon owners with modern enterprise tools: online booking calendars, atomic slot protection, staff commission tracking, daily attendance management, marketing automations, and AI-driven no-show risk reduction.

#### 42. Ingredient Safety & Conflict Scanner (OCR)

- Capability ID: `8f6e908e-c0b6-4014-9a32-32ae98cfe5f1`
- Source document: AI Beauty Consultant — Enterprise System Architecture & Knowledge Base (document status: published)
- Section: Module 5: Ingredient Intelligence & Safety Scanner (OCR & Conflict Engine)
- Preparer assessment: supported
- Evidence status: not created
- Review status: Cannot be reviewed: the product is not in the current catalog
- Limitations: The OCR engine is not named in this passage.
- Supporting text (verbatim):

  > * **OCR Label Parsing:** Accepts uploaded cosmetic packaging photos, performs text extraction via OCR, normalizes ingredient naming conventions (INCI standards), and parses individual chemical constituents.
  >   * **Toxicology & Safety Database (`ingredient_db.py`):** Cross-references extracted ingredients against safety indices: comedogenic rating ($0\text{--}5$), irritation index ($0\text{--}5$), allergen status, EWG hazard level, and functional purpose (humectant, emollient, active acid, preservative).
  >   * **Multi-Product Contraindication Engine:** Evaluates user routines to prevent hazardous active ingredient pairings (e.g., flagging Retinol combined with AHA/BHA chemical exfoliants, Vitamin C combined with high-strength Niacinamide, or multiple overlapping peeling acids).

#### 43. Model Memory Guard & Dynamic Fallback Engine

- Capability ID: `23a85661-0e59-4d21-975e-21b9aa6ba608`
- Source document: AI Beauty Consultant — Enterprise System Architecture & Knowledge Base (document status: published)
- Section: Executive Summary & System Overview
- Preparer assessment: partial
- Evidence status: not created
- Review status: Cannot be reviewed: the product is not in the current catalog
- Limitations: A specific memory threshold (< 1 GB) and 'zero downtime' are not stated in the documentation.
- Supporting text (verbatim):

  > Designed with operational resilience as a primary architectural pillar, AI Beauty Consultant employs an adaptive **Model Memory Guard** architecture. Deep neural networks (DenseNet-201 and EfficientNetV2-S) are lazily loaded and gated by real-time hardware memory and cgroup checks. If host memory is constrained (such as on cloud tiers with $\le 1.0\text{ GB}$ RAM), the system gracefully and transparently falls back to high-precision classical computer vision heuristics (MediaPipe 468-point 3D face mesh geometry, LAB color space K-Means clustering, HSV Value-channel CLAHE luminance ratios, and Shannon image entropy) with zero service disruption or out-of-memory (OOM) crashes.

#### 44. Predictive No-Show ML Engine

- Capability ID: `65e8c30c-0568-4981-a591-919b55ac0009`
- Source document: AI Beauty Consultant — Enterprise System Architecture & Knowledge Base (document status: published)
- Section: Module 9: AI Business Insights, Predictive Analytics & No-Show Predictor
- Preparer assessment: partial
- Evidence status: not created
- Review status: Cannot be reviewed: the product is not in the current catalog
- Limitations: Documented as a rule-based points model with SMS or email reminders. XGBoost/LightGBM models, weather inputs and WhatsApp deposit prompts are not documented.
- Supporting text (verbatim):

  > * **Predictive No-Show Risk Engine (`_calculate_noshow_score`):** Analyzes incoming appointments using a multi-factor risk model:
  >     * First-time client penalty ($+30\text{ pts}$) vs repeat client discount.
  >     * Time of day risk (early morning before 9 AM or late evening after 7 PM adds $+20\text{ pts}$).
  >     * High-risk days of week (Mondays and Fridays add $+15\text{ pts}$).
  >     * Historical client cancellations ($\ge 2$ cancellations adds $+25\text{ pts}$).
  >     * Same-day impulsive bookings ($+10\text{ pts}$).
  >   * **Targeted Automated Reminders:** Enables single-click dispatch of SMS or email appointment confirmations specifically targeting high-risk bookings to protect salon revenue.

#### 45. Virtual Try-On & Digital Makeover Studio

- Capability ID: `7ce2f545-bc82-4cdd-8030-99d7220ae945`
- Source document: AI Beauty Consultant — Enterprise System Architecture & Knowledge Base (document status: published)
- Section: Module 4: Virtual Try-On & Digital Makeover Studio
- Preparer assessment: partial
- Evidence status: not created
- Review status: Cannot be reviewed: the product is not in the current catalog
- Limitations: Documented: lip colour, foundation shade matching and hair colour. Blush and eyeshadow rendering are not documented.
- Supporting text (verbatim):

  > * **AR Lip Color Simulation:** Detects outer and inner lip landmark polygons via MediaPipe; applies realistic color blending in the LAB color space with configurable opacity, gloss sheen specular highlights, and matte diffusion.
  >   * **Foundation Shade Matching Engine:** Extracts calibrated skin hexadecimal values from the cheek ROI; computes perceptual color distance ($\Delta E$) against a database of commercial foundation shades (MAC, Fenty Beauty, Maybelline, Estée Lauder) to suggest exact shade codes.
  >   * **Hair Color Transformation:** Isolates hair regions using localized color segmentation and applies chromatic hue shifts for instant virtual try-on.

### Cal Cart

Product ID: `71aa7a83-1d68-45ab-af78-7b2303613f6d`


#### 46. Concurrency-Safe Inventory & Stock Reservation

- Capability ID: `d23ffa28-9598-4dfc-8f70-761f3e12ff49`
- Source document: Cal Cart — Enterprise Modular Commerce Engine & Knowledge Base (document status: published)
- Section: Important Features & Unique Capabilities
- Preparer assessment: supported
- Evidence status: proposed
- Review status: Awaiting administrator review
- Limitations: PostgreSQL advisory locks are not stated; the passage documents row-level locking.
- Supporting text (verbatim):

  > * **Concurrency-Safe Inventory & Anti-Overselling Pipeline:** Protects catalog stock using pessimistic row locking (`SELECT ... FOR UPDATE`) in PostgreSQL transactions during checkout reservation. Employs a two-phase stock reservation lifecycle (*Available* -> *Reserved* -> *Committed*) backed by automated expiration recovery jobs (`InventoryExpirationRecoveryJob`), guaranteeing zero overselling during viral product drops.

#### 47. Double-Entry Stored-Value Financial Ledgers

- Capability ID: `d88ae94e-9be7-4a9f-8ef5-28f6e3c2b287`
- Source document: Cal Cart — Enterprise Modular Commerce Engine & Knowledge Base (document status: published)
- Section: Important Features & Unique Capabilities
- Preparer assessment: supported
- Evidence status: proposed
- Review status: Awaiting administrator review
- Limitations: None recorded beyond the passage itself.
- Supporting text (verbatim):

  > * **Double-Entry Stored-Value Ledger (GAP-14 / GAP-13):** Manages gift cards and customer store credits through append-only financial ledgers (`gift_card_ledger`, `store_credit_ledger`). Allows stacking multiple gift cards and store credits on a single checkout, supports zero-payment orders when balances cover the total, and automatically issues digital gift cards upon order completion.

#### 48. Indian Statutory GST & Fiscal Invoicing Engine

- Capability ID: `03da9c78-4052-48b9-afdb-2b271c1a5170`
- Source document: Cal Cart — Enterprise Modular Commerce Engine & Knowledge Base (document status: published)
- Section: Important Features & Unique Capabilities
- Preparer assessment: supported
- Evidence status: proposed
- Review status: Awaiting administrator review
- Limitations: Statutory compliance of a specific deployment requires separate verification.
- Supporting text (verbatim):

  > * **Statutory Indian GST Compliance Engine (GAP-11):** Provides an automated tax computation engine that validates 15-character GSTIN checksums, resolves HSN codes across 5 tax slabs, dynamically splits tax into CGST/SGST (intra-state) or IGST (inter-state), freezes tax snapshots on checkouts, and issues sequential legal tax invoices (`INV-YYYY-XXXX`) numbered independently per financial year.

#### 49. Multi-Tenant Store Engine & Two-Phase Custom Domains

- Capability ID: `059f8a07-4154-4e82-b290-7e8908224de3`
- Source document: Cal Cart — Enterprise Modular Commerce Engine & Knowledge Base (document status: published)
- Section: Module 1: Stores & Multi-Tenant Domain Engine
- Preparer assessment: supported
- Evidence status: proposed
- Review status: Awaiting administrator review
- Limitations: None recorded beyond the passage itself.
- Supporting text (verbatim):

  > * Implements two-phase custom domain verification: generates CNAME and TXT DNS challenge records, validates ownership via active DNS lookups, tracks verification status (`PENDING_DNS`, `VERIFIED`, `FAILED`), and provisions SSL certificates.

#### 50. Razorpay Cryptographic Payment Pipeline

- Capability ID: `e3fcde4f-f119-4e09-8878-2bddae14d9a2`
- Source document: Cal Cart — Enterprise Modular Commerce Engine & Knowledge Base (document status: published)
- Section: Technology Stack
- Preparer assessment: partial
- Evidence status: proposed
- Review status: Awaiting administrator review
- Limitations: Automatic refunds on failure are not stated in this passage.
- Supporting text (verbatim):

  > | **Payments & Gateway** | Official Razorpay Server SDK, Client Checkout Integration, HMAC-SHA256 Cryptographic Signature Verification, Idempotent Webhook Engine |

#### 51. Reverse Logistics & Return Lifecycle FSM

- Capability ID: `a0b5748c-add7-4e87-94ab-8618d870dd8b`
- Source document: Cal Cart — Enterprise Modular Commerce Engine & Knowledge Base (document status: published)
- Section: Important Features & Unique Capabilities
- Preparer assessment: partial
- Evidence status: proposed
- Review status: Awaiting administrator review
- Limitations: Depot inspection grading and automated exchange-order generation are not stated in this passage.
- Supporting text (verbatim):

  > * **Reverse Logistics & Flexible Return Routing (GAP-13 / GAP-14):** Provides an end-to-end customer return system with automated policy checks, merchant inspection queues, restocking controls, and flexible refund routing to either the original payment gateway or instant store credit.

### CALRIMS

Product ID: `727c289c-d8f1-4315-8d83-8a34562f4587`


#### 52. AI Resume Parsing & Multi-Dimensional Screening

- Capability ID: `c02e300f-70c4-489b-85bd-93e0c6fd63b4`
- Source document: CALRIMS — AI-Powered Talent Acquisition & Recruitment Operating System (document status: published)
- Section: Module 3: AI Resume Parsing & Screening Engine
- Preparer assessment: partial
- Evidence status: proposed
- Review status: Awaiting administrator review
- Limitations: Screening free of recruiter bias is not established by the documentation; AI scoring should be reviewed by recruiters.
- Supporting text (verbatim):

  > * Uses structured JSON schema LLM prompting against the job description, requirements, and experience level to extract: `candidate_name`, `email`, `phone_number`, `summary` (3-sentence profile overview), `skills`, `years_of_experience`, `education`, `previous_roles`, `experience_level` (`Intern`, `Junior`, `Mid-Level`, `Senior`, `Lead`), `score` (0.0–10.0), `match_percentage` (0%–100%), and `reasoning`.

#### 53. Automated Offer Letter & Dynamic Template Pipeline

- Capability ID: `28bb045c-3bc9-4a3e-bae9-64e2763eb5f4`
- Source document: CALRIMS — Tech Stack & Modules Reference (document status: published)
- Section: 3.13 Offer Letter Management, Candidate Portal & Onboarding Pipeline
- Preparer assessment: partial
- Evidence status: proposed
- Review status: Awaiting administrator review
- Limitations: A digital-signature workflow is not stated in this passage.
- Supporting text (verbatim):

  > - **What It Does:** Automates post-selection workflows: renders HTML offer templates via Sandboxed Jinja2 (`offer_template_snapshot` preserved per offer), compiles pixel-perfect A4 PDFs via the internal **Next.js Puppeteer/Chromium** service (`/api/generate-pdf` with `DOMPurify` + `PDF_GENERATION_SECRET` auth and `ReportLab`/`xhtml2pdf` fallback), and emails token-signed links (`offer_token` + `offer_short_id`). Candidates preview and accept/decline offers at `/offer/respond` (recording IP and User-Agent). Once accepted, HR captures or uploads a candidate photo (`CapturePhotoDialog` via `react-webcam`), generates an `85.6mm × 54mm` Employee ID Card PDF (`id_card_template.html`), finalizes `onboarded` status with generated `employee_id`, and triggers idempotent cron reminders (`/cron/check-reminders`, `/cron/check-arrivals` backed by `ReminderLog`).

#### 54. Digital Onboarding & Employee ID Card Generator

- Capability ID: `2361d0f3-e0d9-43ce-bc58-e638cee8a65c`
- Source document: CALRIMS — Tech Stack & Modules Reference (document status: published)
- Section: 2.1 Frontend Stack (`frontend/package.json`)
- Preparer assessment: partial
- Evidence status: proposed
- Review status: Awaiting administrator review
- Limitations: The passage documents PDF rendering for offer letters and ID cards only. Self-service document upload, automated photo capture and QR verification are not stated.
- Supporting text (verbatim):

  > | **Server PDF & Sanitization** | `puppeteer`, `isomorphic-dompurify` | `^24.40.0` / `^3.14.0` | Headless Chromium HTML-to-PDF rendering (`/api/generate-pdf`) for offer letters & ID cards |

#### 55. Live AI Multi-Stage Interview & Proctoring Room

- Capability ID: `5a48285e-bbbb-4a80-b7c2-0a7e80d61053`
- Source document: CALRIMS — AI-Powered Talent Acquisition & Recruitment Operating System (document status: published)
- Section: Module 5: Live AI Interview Room & Proctoring
- Preparer assessment: partial
- Evidence status: proposed
- Review status: Awaiting administrator review
- Limitations: This passage covers proctoring; the aptitude and AI interview rounds are documented in the same module but outside this passage.
- Supporting text (verbatim):

  > * **Active Proctoring & Anti-Cheat Monitoring:** Continuously analyzes the candidate's webcam stream and browser state for `focus_lost` (tab switching/window blur), `multiple_faces`, `no_face`, and persistent gaze deviation. Uploads violation snapshots to Supabase Storage (`proctoring_frames`), logs events in `interview_monitoring_events`, updates a dynamic `risk_score` (0.0–1.0), auto-terminates sessions exceeding thresholds (`is_terminated_by_violations = True`), and allows HR to review frames and dismiss false positives.

#### 56. Sandboxed Multi-Language Coding Execution Engine

- Capability ID: `acf3208e-c02f-4b04-8f87-d8a2f545dd92`
- Source document: CALRIMS — AI-Powered Talent Acquisition & Recruitment Operating System (document status: published)
- Section: Technology Stack
- Preparer assessment: partial
- Evidence status: proposed
- Review status: Awaiting administrator review
- Limitations: Test-case verification and complexity analysis are not stated in this passage.
- Supporting text (verbatim):

  > | **Code Execution** | Docker Sandboxed Executor / Isolated Subprocess Judge (Python 3, Java 21, C++, Node.js) |

## Product chat presentation (2026-12-08)

Visitors now see a consultant-style explanation built from published documents: functional capabilities are separated from technical components (backend/frontend groups, gateways, auth layers), developer artifacts are removed, and sources are listed once per answer. Approved evidence is still the only source of the "verified" label; no proposed record was approved by this change (48 proposed, 0 approved). Credential tables in the published CALMISC, CAL Logistics and CALProjects documents remain stored; they are withheld from chat and retrieval and should be removed by an administrator.
