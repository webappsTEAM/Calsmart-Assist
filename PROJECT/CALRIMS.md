# CALRIMS Enterprise Knowledge Base & System Architecture Reference

> **Target Use:** High-Accuracy Retrieval-Augmented Generation (RAG) Document
> **Platform:** CALRIMS (Candidate & Applicant Lifecycle Recruitment Information Management System)
> **Version:** 2.0 (Production Release)
> **Classification:** Full System Architecture, Domain Models, Workflows, APIs, and State Specifications
> 
> 

---

## Executive Summary & System Overview

**CALRIMS** (**Candidate & Applicant Lifecycle Recruitment Information Management System**) is an end-to-end, multi-tenant, AI-powered hiring automation platform designed for modern enterprise human resources. It automates and governs the entire talent acquisition pipeline—from job requisition creation and multi-channel resume ingestion to AI-powered multi-stage interviews (Aptitude, Technical, Behavioral, and Coding), automated scorecard generation, selection decisions, offer release, and digital onboarding with employee ID card issuance.

### Technology Stack

| Layer | Technologies / Frameworks |
| --- | --- |
| **Frontend** | Next.js 15 (React 19, TypeScript, App Router, SWR for data caching, Tailwind CSS, Framer Motion, Radix UI / Shadcn UI) |
| **Backend API** | FastAPI (Python 3.11+, Pydantic v2, SQLAlchemy ORM, Uvicorn/Gunicorn async workers) |
| **Database** | PostgreSQL 15+ (Hosted on Supabase with Row Level Security, `pg_trgm` for text search) |
| **Object Storage** | Supabase Storage (Buckets: `resumes`, `id_photos`, `offers`, `id_cards`, `proctoring_frames`) |
| **AI / ML Engines** | Groq (`Llama-3-70b-versatile`, `Whisper-large-v3`), OpenAI (`GPT-4o`), Anthropic (`Claude 3.5 Sonnet`) |
| **PDF Generation** | Headless Puppeteer / Chromium (High-fidelity HTML-to-PDF rendering for Offer Letters & ID Cards) |
| **Code Execution** | Docker Sandboxed Executor / Isolated Subprocess Judge (Python 3, Java 21, C++, Node.js) |
| **Realtime / Web** | WebSockets (live interview streaming, real-time proctoring alerts, HR push notifications)

 |

### User Roles & Access Control Hierarchy

```
┌────────────────────────────────────────────────────────────────────────┐
│                        CALRIMS Role Hierarchy                          │
├──────────────────┬──────────────────┬─────────────────┬────────────────┤
│ Root Admin       │ Super Admin      │ HR Manager      │ Candidate      │
│ (System Host)    │ (Tenant Owner)   │ (Tenant Staff)  │ (Applicant)    │
└──────────────────┴──────────────────┴─────────────────┴────────────────┘

```

* **Root / Platform Admin (`root_admin`):** Global platform maintenance, system-wide health monitoring, creating and approving new tenant organizations, assigning initial tenant owners, and managing global configuration defaults.
* **Super Admin / Tenant Owner (`super_admin`):** Full control of their specific tenant organization—inviting/approving HR managers, configuring company branding (logo, colors, address), designing offer letter HTML templates, accessing high-level analytics, viewing audit logs, managing AI reliability monitors, and approving offer letters.
* **HR Manager / Recruiter (`hr`):** Creating and editing job postings, configuring interview stages (Aptitude, First-Level, Coding), reviewing incoming applications, triggering batch screening, advancing candidates in the pipeline FSM, generating interview access tokens, conducting reviews, issuing offers, capturing onboarding photos, and generating employee ID cards.
* **Candidate (`candidate` / Public Applicant):** Browsing public job boards, submitting job applications with resume uploads, taking multi-stage AI interviews via one-time secure tokens, reporting technical issues via the support ticket portal, viewing offer letters, and submitting digital accept/reject responses.



---

## 1. Modules

CALRIMS is organized into 12 core functional modules:

### Module 1: Job Management & Requisition Engine

* **Endpoints:** `/api/jobs`, `/api/jobs/public`, `/api/jobs/{id}`
* **Functionalities:**
* Create, publish, update, and close job postings scoped to a specific tenant organization.
* Configure interview stages per job requisition:
* `aptitude_enabled`: Toggle the MCQ aptitude round.
* `first_level_enabled`: Toggle the AI voice/text technical and behavioral round.
* `coding_round_enabled`: Toggle the sandboxed programming round.
* `duration_minutes`: Set the total interview session limit.
* `coding_round_duration_minutes`: Set the dedicated coding timer.


* Attach reusable question sets (`aptitude_repo_set_id`, `technical_repo_set_id`, `behavioural_repo_set_id`, `coding_repo_set_id`).
* Provide public job search with full-text search across title, description, skills, domain, and experience level.





### Module 2: Multi-Channel Candidate Ingestion Engine

* **Endpoints:** `/api/applications/apply`, `/api/applications/ingest-emails`, `/api/applications/ingested-emails`
* **Functionalities:**
* **Channel A — Public Job Portal (`/jobs/[id]`):**
* Displays published job listings with requirements, domains, qualifications, and benefits.
* Accepts application forms containing Full Name, Email Address, Phone Number, Resume File (`.pdf`, `.docx`, `.doc` up to 5 MB), and optional Profile / ID Photo (`.jpg`, `.png`, `.webp`).
* Runs client-side and server-side pre-flight validations: enterprise RFC 5322 email format check, disposable/throwaway email domain blocking (e.g., mailinator, guerrilla, 10minutemail), phone normalization to pure digits (10–15 digits) with SHA-256 hash computation, file signature/magic-byte validation (`%PDF` header or DOCX zip signature), and text presence validation (rejecting blank, corrupted, or zero-text scanned PDFs).
* Enforces multi-tier duplicate detection via unique constraints `(job_id, candidate_email)`, `(job_id, candidate_phone_hash)`, and SHA-256 resume file byte hashing (`uq_application_resume_hash`), returning HTTP 409 Conflict on duplicates.
* Initializes application records in the `applied` state (`resume_status = 'pending'`), uploads files to Supabase Storage (`resumes/{application_id}/resume_{hash}.ext`), broadcasts real-time `NEW_APPLICATION` WebSocket events to the assigned HR Manager, sends confirmation emails, and queues `process_application_background`.


* **Channel B — Automated Email Ingestion (IMAP Mailbox Sync):**
* Syncs corporate recruiting email inboxes configured by HR Managers via IMAP credentials in Profile settings.
* Evaluates incoming email subjects and senders against job-related intent keywords (`job`, `resume`, `application`, `position`, `cv`, `JOB-XXXX`) while filtering out system bounces, newsletters, auto-replies, and marketing blasts.
* Matches subjects to open jobs using a hybrid matching algorithm: alphanumeric Job Code (`JOB-[A-Z0-9]{4,10}`), database Job ID, or fuzzy Job Title word intersection (80%+ threshold).
* Extracts and validates PDF/DOCX attachments, uploads them to Supabase Storage, and generates `Application` entries; unmatched attachments are routed to the **Ingested Emails Repository** (`mapping_failed = True`) for single-click manual HR assignment.







### Module 3: AI Resume Parsing & Screening Engine

* **Services:** `app.services.resume_parser`, `app.services.ai_service`
* **Functionalities:**
* Serializes processing through an async semaphore (`_ai_analysis_semaphore`) to prevent LLM API rate-limit errors during high-volume batch applications.
* Extracts raw text from PDFs (`pypdf.PdfReader` with stream-level encoding fallbacks) and DOCX files (`python-docx` paragraph iteration), flagging `[[SCANNED_PDF_DETECTED]]` when file size exceeds 50 KB with fewer than 100 extracted characters.
* Uses structured JSON schema LLM prompting against the job description, requirements, and experience level to extract: `candidate_name`, `email`, `phone_number`, `summary` (3-sentence profile overview), `skills`, `years_of_experience`, `education`, `previous_roles`, `experience_level` (`Intern`, `Junior`, `Mid-Level`, `Senior`, `Lead`), `score` (0.0–10.0), `match_percentage` (0%–100%), and `reasoning`.
* Persists extracted data in `resume_extractions`, archives re-parses in `resume_extraction_versions`, records scoring metadata transparency (weights, logic version `v2.0`, AI reasoning), auto-syncs higher-fidelity candidate credentials, and advances state via `system_parsing_complete` (`applied` → `screened`).





### Module 4: Question Repository & Problem Bank

* **Endpoints:** `/api/repository/question-sets`, `/api/coding/problems`, `/api/coding/question-sets`
* **Functionalities:**
* Maintains a centralized repository of curated questions categorized by domain, role, and difficulty (`easy`, `medium`, `hard`) across Aptitude, Technical, and Behavioral rounds.
* Manages the Coding Problem Bank: problem statements, markdown descriptions, constraints, input/output specifications, per-language starter code boilerplates (Python, Java, etc.), encrypted reference solutions for server-side validation, and weighted visible/hidden test cases.
* Provides a built-in solution validator tool allowing HR to verify reference code against test cases before publishing.





### Module 5: Live AI Interview Room & Proctoring

* **Endpoints:** `/api/interviews/access`, `/api/interviews/{id}/stage`, `/api/interviews/{id}/current-question`, `/api/interviews/{id}/submit-answer`, `/api/interviews/{id}/monitoring-events`
* **Functionalities:**
* **Authentication & Pre-Flight (`/interview/access` & `/interview/live/[id]`):** Performs constant-time password verification (`verify_password`) on candidate email and one-time access key, issues an ephemeral Interview Session JWT, and runs camera/microphone checks, audio input level metering, video stream checks, and fullscreen/focus warnings.
* **Round 1 — Aptitude Assessment (MCQs):** Delivers timed multiple-choice logical reasoning, quantitative analysis, and verbal aptitude questions sourced from uploaded job MCQ files (`aptitude_questions_file`), repository banks (`aptitude_repo_set_id`), or real-time AI generation, computing `aptitude_score` (0–100%).
* **Round 2 — First-Level AI Technical & Behavioral Interview:** Dynamically synthesizes questions using job title, domain, HR-selected primary evaluated skills, behavioral role profiles (`Leadership`, `Team Player`, `Problem Solver`), and resume claims alongside expected rubric points (`expected_points`). Supports Speech Mode (real-time audio transcribed via Groq Whisper `/transcribe` or browser Web Speech API) and Text Mode. Evaluates answers in real time across technical accuracy (1–10), completeness, communication clarity, and depth, triggering context-aware adaptive follow-up questions when responses are ambiguous or incomplete.
* **Active Proctoring & Anti-Cheat Monitoring:** Continuously analyzes the candidate's webcam stream and browser state for `focus_lost` (tab switching/window blur), `multiple_faces`, `no_face`, and persistent gaze deviation. Uploads violation snapshots to Supabase Storage (`proctoring_frames`), logs events in `interview_monitoring_events`, updates a dynamic `risk_score` (0.0–1.0), auto-terminates sessions exceeding thresholds (`is_terminated_by_violations = True`), and allows HR to review frames and dismiss false positives.





### Module 6: Sandboxed Coding Execution Engine

* **Endpoints:** `/api/coding/session`, `/api/coding/run`, `/api/coding/submit`, `/api/coding/complete`
* **Functionalities:**
* Provides an in-browser coding workspace featuring syntax highlighting, indentation, autocomplete, language selection (Python 3, Java 21, C++, Node.js), problem specifications, constraints, and sample test cases.
* **Run Code (`/api/coding/run`):** Executes submissions against visible sample test cases in real time, displaying standard output, execution time, and `stdout`/`stderr`.
* **Submit Code (`/api/coding/submit`):** Executes code inside isolated Docker containers with strict resource caps (2000 ms CPU timeout, 256 MB RAM limit, disabled internet/network access) against hidden weighted test cases. Produces verdicts (`Accepted (AC)`, `Wrong Answer (WA)`, `Time Limit Exceeded (TLE)`, `Memory Limit Exceeded (MLE)`, `Runtime Error / Compilation Error`) and calculates weighted problem scores (0–100%).





### Module 7: Interview Reporting & Candidate Ranking

* **Endpoints:** `/api/interviews/{id}/report`, `/api/hr/ranking/{id}`, `/api/hr/scorecard/{id}`
* **Functionalities:**
* Aggregates scores across Technical, Behavioral, Aptitude, and Coding rounds via background task `_finalize_interview_and_report`.
* Synthesizes an AI `InterviewReport` containing an executive summary, categorized key strengths, identified weaknesses, radar-chart evaluated skills breakdown, and hiring recommendation (`recommended`, `consider`, `not_recommended`).
* Calculates `composite_score` via `CandidateService.calculate_composite_score()`, classifies candidates (`Strong Hire` $\ge 80$, `Hire` $\ge 65$, `Borderline` $\ge 50$, `Reject` $< 50$), maintains versioned report history (`interview_report_versions`), and renders ranked leaderboards (`/dashboard/hr/ranking/[id]`) and scorecards (`/dashboard/hr/scorecard/[id]`) with transcripts, audio playback, and proctoring summaries.





### Module 8: Offer Letter Management System

* **Endpoints:** `/api/onboarding/applications/{id}/send-offer`, `/api/onboarding/offer`, `/api/onboarding/respond`
* **Functionalities:**
* Populates offer parameters (future-validated Joining Date, Designation, Department, Compensation, Office Location, Reporting Manager) into the tenant's active HTML offer template using a sandboxed Jinja2 environment (`{{ candidate_name }}`, `{{ job_role }}`, `{{ department }}`, `{{ joining_date }}`, `{{ company_name }}`, `{{ company_logo_url }}`, `{{ hr_name }}`, `{{ hr_email }}`, `{{ hr_phone }}`, `{{ company_address }}`).
* Renders tamper-proof PDF documents via Headless Puppeteer, uploads them to Supabase Storage (`offers/offer_{app_id}_{timestamp}.pdf`), and generates a 30-day expiring `offer_token` and `offer_short_id`.
* Provides a secure Candidate Offer Acceptance Portal (`/offer/respond?token=UUID`) for interactive review, PDF download, and digital acceptance/rejection, logging IP address, browser User-Agent, and timestamp for legal non-repudiation while locking `offer_token_used = True`.





### Module 9: Onboarding & Employee ID Card Generation

* **Endpoints:** `/api/onboarding/applications/{id}/capture-photo`, `/api/onboarding/applications/{id}/generate-id-card`, `/api/onboarding/applications/{id}/onboard`, `/api/onboarding/cron/check-reminders`
* **Functionalities:**
* Captures official candidate photos via live HR webcam or file upload, validates face presence, dimensions, and format (JPEG/PNG), and stores them in Supabase bucket `id_photos`.
* Generates unique sequential enterprise Employee IDs (`generate_employee_id()`, e.g., `EMP-2026-0042`).
* Renders print-ready PDF ID cards via Jinja2 (`id_card_template.html`) and Headless Puppeteer with Base64-inlined photos, corporate branding, and employee metadata, saving them to Supabase bucket `id_cards`.
* Runs a scheduled cron job dispatching automated joining reminders at 7 days, 3 days, and 1 day prior to joining with idempotency tracking in `reminder_logs`, and finalizes arrival into the terminal `onboarded` state (`system_onboard`).





### Module 10: HR Analytics & Compliance Reports

* **Endpoints:** `/api/analytics/dashboard`, `/api/analytics/reports`, `/api/analytics/reports/heatmap`, `/api/analytics/reports/export`
* **Functionalities:**
* Displays KPI metric cards: Total Applications, Total Interviews, Completed Interviews, Hiring Success Rate, Average Score, Offers Released, and Total Onboarded.
* Renders interactive pipeline stage distribution charts and calendar activity heatmaps showing application volume over time.
* Supports report filtering by date range, job requisition, candidate status, and score thresholds, with streaming CSV and PDF dataset exports.





### Module 11: Support & Grievance Ticketing System

* **Endpoints:** `/api/tickets`, `/api/hr/tickets`
* **Functionalities:**
* Enables candidates to submit support tickets during or after interviews for technical glitches, network interruptions, or misconduct appeals.
* Provides an HR ticketing dashboard with status filters (`pending`, `resolved`, `dismissed`) and resolution workflows—including re-issuing fresh one-time interview access keys (resetting session state) or sending custom resolution emails.





### Module 12: Multi-Tenancy & Administration

* **Endpoints:** `/api/tenants`, `/api/settings`
* **Functionalities:**
* Manages tenant organization registration, lifecycle statuses (`pending`, `active`, `suspended`, `deactivated`), and custom domain mapping.
* Configures tenant-level branding (corporate name, logo URL, address, contact email) and global offer letter HTML templates with live previews.
* Includes a Super Admin Reliability Monitor to inspect stuck background tasks, monitor worker status, and retry failed AI parsing jobs.





---

## 2. Module Linkages

### Architectural & Data Interconnections

The modules are tightly coupled through shared tenant boundaries, a central Finite State Machine (`CandidateStateMachine`), asynchronous background queues, real-time WebSockets, and a unified PostgreSQL/Supabase entity schema:

```
┌──────────────┐       1:N       ┌──────────────┐       1:N       ┌──────────────────┐
│   tenants    ├────────────────►│    users     ├────────────────►│       jobs       │
└──────┬───────┘                 └──────────────┘                 └────────┬─────────┘
       │                                                                   │
       │ 1:N                                                               │ 1:N
       ▼                                                                   ▼
┌──────────────┐                  1:1                             ┌──────────────────┐
│question_sets ├─────────────────────────────────────────────────►│   applications   │
└──────────────┘                                                  └────────┬─────────┘
                                                                           │
               ┌───────────────────────┬───────────────────────┬───────────┴──────────┐
               │ 1:1                   │ 1:1                   │ 1:1                  │ 1:1
               ▼                       ▼                       ▼                      ▼
      ┌─────────────────┐     ┌─────────────────┐     ┌─────────────────┐    ┌─────────────────┐
      │resume_extraction│     │   interviews    │     │     offers      │    │   onboardings   │
      └─────────────────┘     └────────┬────────┘     └─────────────────┘    └─────────────────┘
                                       │
                      ┌────────────────┴────────────────┐
                      │ 1:N                             │ 1:N
                      ▼                                 ▼
             ┌─────────────────┐               ┌─────────────────┐
             │interview_quest. │               │coding_submission│
             └────────┬────────┘               └─────────────────┘
                      │ 1:N
                      ▼
             ┌─────────────────┐
             │interview_answers│
             └─────────────────┘

```

* **Multi-Tenancy & Administration (Module 12) → All Modules:** Every tenant record establishes the isolation boundary (`X-Tenant-ID`, subdomain, or custom domain) enforced across `users`, `jobs`, `question_sets`, `applications`, `audit_logs`, and branding/template settings.
* **Job Management (Module 1) + Question Repository (Module 4) → Ingestion (Module 2) & Live Interview (Modules 5 & 6):** Job requisitions bind role criteria, round toggles (`aptitude_enabled`, `first_level_enabled`, `coding_round_enabled`), timers, and curated question/problem sets (`aptitude_repo_set_id`, `technical_repo_set_id`, `behavioural_repo_set_id`, `coding_repo_set_id`). Ingestion modules match incoming applications against open jobs, while live interview and coding modules pull configuration and problem sets directly from the parent job.
* **Ingestion (Module 2) → AI Resume Screening (Module 3) → FSM State Progression:** Submitting an application via the public portal or IMAP sync writes the file to Supabase Storage, broadcasts a WebSocket alert, and queues `process_application_background`. Module 3 extracts structured credentials (`resume_extractions`), computes `resume_score`, and invokes `system_parsing_complete` to move the application from `applied` to `screened`.
* **HR Review → Live Interview (Module 5) + Sandboxed Coding (Module 6) + Ticketing (Module 11):** When HR triggers `approve_for_interview`, the FSM transitions the application to `interview_scheduled`, creates an `Interview` record (`test_id`), and dispatches a bcrypt-hashed one-time access key (`raw_access_key`, 10-day expiry). During the session, Module 5 orchestrates Aptitude and Technical/Behavioral rounds while streaming proctoring frames/events (`risk_score`), and hands off to Module 6 when coding is enabled. If an interruption occurs outside the 4-hour recovery window, Module 11 links back to Module 5 to reissue keys and reset session state.
* **Interview Completion → Reporting & Ranking (Module 7) → Offer (Module 8) → Onboarding (Module 9):** Completing all configured rounds triggers `_finalize_interview_and_report`, combining Resume, Aptitude, Technical/Behavioral, and Coding scores into `composite_score` and advancing the state to `interview_completed`. HR decision actions route candidates to `physical_interview`, `review_later`, `rejected`, or `hire` (`offer_sent`). Module 8 generates the Puppeteer PDF offer using Module 12's branding/templates; candidate acceptance (`accept_offer` → `offer_accepted`) unlocks Module 9 to capture photos, allocate sequential Employee IDs, render PDF ID cards, run cron reminders, and complete `system_onboard` (`onboarded`).
* **All Modules → HR Analytics & Compliance (Module 10) & Audit Logging:** Every FSM transition, score calculation, proctoring event, and candidate response feeds into real-time dashboard KPIs, stage distribution charts, heatmaps, and append-only `AuditLog` entries.



### End-to-End Operational Workflow & State Machine Governance

```
[Candidate Application / Email Ingestion]
                   │
                   ▼
       [Deduplication & Storage]
                   │
                   ▼
     [AI Resume Parsing & Scoring] ────► (State: screened)
                   │
                   ▼
     [HR Review & Approve for Interview] ──► (State: interview_scheduled)
                   │
                   ▼
         [Candidate Authenticates via Token]
                   │
                   ▼
        ┌──────────────────────────────────────────────┐
        │        LIVE MULTI-STAGE AI INTERVIEW         │
        ├──────────────────────────────────────────────┤
        │ Stage 1: Aptitude Round (MCQs)              │
        │ Stage 2: 1st Level Technical & Behavioral    │
        │ Stage 3: Coding Assessment (Docker Sandbox)  │
        │ (Real-time Video / Face / Eye Proctoring)    │
        └──────────────────────────────────────────────┘
                   │
                   ▼
 [Automated Report Generation & Composite Scoring] ──► (State: interview_completed)
                   │
                   ▼
         [Candidate Ranking & HR Decision]
                   ├──► [Physical Interview] (Optional)
                   ├──► [Review Later] (Optional)
                   └──► [Hire Candidate] 
                             │
                             ▼
               [Offer Letter Approval & Dispatch] ──► (State: offer_sent)
                             │
                             ▼
         [Candidate Portal: Accept or Decline]
                   ├──► [Declined] ──► (State: offer_rejected)
                   └──► [Accepted] ──► (State: offer_accepted)
                             │
                             ▼
     [Onboarding: Photo Capture & ID Card Generation] ──► (State: onboarded)

```

Arbitrary database status edits are prohibited; every state transition is governed by `CandidateStateMachine` with database row-level locking (`with_for_update()`) and validated preconditions:

| Current State | Permitted Action (`TransitionAction`) | Target State | Trigger Type | Required Preconditions |
| --- | --- | --- | --- | --- |
| `applied` | `system_parsing_complete` | `screened` | Automated System | Resume parsed by AI background worker. |
| `applied` | `mark_screened` | `screened` | HR Manual | Resume parsing completed. |
| `applied` | `reject` | `rejected` | HR Manual | None. |
| `screened` | `approve_for_interview` | `interview_scheduled` | HR Manual | `resume_status == 'parsed'` or `resume_score > 0`. |
| `screened` | `reject` | `rejected` | HR Manual | None. |
| `interview_scheduled` | `system_interview_complete` | `interview_completed` | Automated System | Candidate submitted all answers or time expired. |
| `interview_scheduled` | `complete_interview` | `interview_completed` | System / HR | Interview completed. |
| `interview_scheduled` | `reject` | `rejected` | HR Manual | Violation termination or manual drop. |
| `interview_completed` | `hire` | `offer_sent` | HR Manual | Interview completed (`first_level_completed == True`), valid joining date supplied. |
| `interview_completed` | `call_for_interview` | `physical_interview` | HR Manual | None. |
| `interview_completed` | `review_later` | `review_later` | HR Manual | None. |
| `interview_completed` | `reject` | `rejected` | HR Manual | None. |
| `review_later` | `call_for_interview` | `physical_interview` | HR Manual | None. |
| `review_later` | `reject` | `rejected` | HR Manual | None. |
| `physical_interview` | `hire` | `offer_sent` | HR Manual | Valid joining date supplied (overrides digital interview completion guard). |
| `physical_interview` | `reject` | `rejected` | HR Manual | None. |
| `offer_sent` | `accept_offer` | `offer_accepted` | Candidate Portal | Valid unexpired token. |
| `offer_sent` | `decline_offer` | `offer_rejected` | Candidate Portal | Valid unexpired token. |
| `offer_accepted` | `system_onboard` | `onboarded` | HR / System | Candidate photo captured; ID generated.

 |

---

## 3. Key Features

### Important Features & Unique Capabilities

* **Deterministic Finite State Machine (FSM) Governance:** Enforces strict lifecycle progression across 11 states (`applied`, `screened`, `interview_scheduled`, `interview_completed`, `review_later`, `physical_interview`, `offer_sent`, `offer_accepted`, `offer_rejected`, `onboarded`, `rejected`) using PostgreSQL row-level locking (`with_for_update()`) and idempotent transactions to prevent race conditions or invalid state jumps.
* **Multi-Modal LLM Ensemble & Adaptive Interviewing:** Combines Groq (`Llama-3-70b-versatile`, `Whisper-large-v3`), OpenAI (`GPT-4o`), and Anthropic (`Claude 3.5 Sonnet`) for sub-second structured resume extraction, live voice-to-text transcription, dynamic question synthesis tailored to resume claims, real-time rubric scoring, and context-aware follow-up probing.
* **Quantitative Composite & Weighted Scoring Engine:**
* **Normalized Resume Score ($S_{\text{res}}$):** Scales $S_{\text{raw}} \times 10$ if $S_{\text{raw}} \le 10$, else uses $S_{\text{raw}}$.
* **Interview Score Rollup ($S_{\text{int}}$):** Uses $0.70 \times \bar{S}_{\text{tech}} + 0.30 \times \bar{S}_{\text{behav}}$ when both exist, or the active single-round mean.
* **Composite Score ($S_{\text{comp}}$):**
* *With Aptitude Enabled:* $S_{\text{comp}} = (0.30 \times S_{\text{res}}) + (0.20 \times S_{\text{apt}}) + (0.50 \times S_{\text{int}})$
* *Without Aptitude Enabled:* $S_{\text{comp}} = (0.40 \times S_{\text{res}}) + (0.60 \times S_{\text{int}})$


* **Coding Problem Score:** $\frac{\sum_{i=1}^{N} (W_i \times \mathbb{I}(\text{Test Case } i \text{ Passed}))}{\sum_{i=1}^{N} W_i} \times 100$


* **Isolated Docker Sandboxed Code Judge:** Runs Python 3, Java 21, C++, and Node.js code with zero network access, 2000 ms CPU timeouts, and 256 MB memory caps against weighted visible and hidden test cases.
* **Active Computer Vision Proctoring & Recovery Resilience:** Tracks tab switches (`focus_lost`), multiple faces, missing faces, and gaze deviation with automated snapshot uploads (`proctoring_frames`), dynamic `risk_score` calculation, auto-termination on threshold breaches, a 4-hour session recovery window for power/network outages, and HR key re-issuance via integrated support tickets.
* **Zero-Trust PII Protection & Enterprise Security:** Encrypts candidate phone numbers and sensitive HR notes at rest with Fernet (`EncryptedText`), uses indexed deterministic SHA-256 phone hashes (`candidate_phone_hash`) and file byte hashes (`uq_application_resume_hash`) for instant deduplication without decrypting PII, validates file magic bytes, blocks disposable email domains, enforces 10-attempt/15-minute account lockouts, blacklists revoked JWTs (`revoked_tokens`), and logs non-repudiation metadata (IP, User-Agent, timestamps) into an append-only `AuditLog`.
* **End-to-End Document Automation & Self-Healing Operations:** Renders tamper-proof HTML-to-PDF offer letters and Base64-photo employee ID cards via Headless Puppeteer, automates 7/3/1-day joining reminders with idempotency logs (`reminder_logs`), and provides a Super Admin Reliability Monitor to inspect and retry stuck AI tasks without developer intervention.



### Business Benefits

* **Complete Hiring Lifecycle Automation:** Eliminates manual bottlenecks from job posting and inbox resume harvesting through screening, multi-round interviewing, offer generation, and day-one ID card issuance within a single unified platform.
* **Consistent, Objective Candidate Evaluation:** Replaces subjective screening with transparent, versioned AI rubrics, weighted multi-stage composite scoring (`Strong Hire`, `Hire`, `Borderline`, `Reject`), and ranked leaderboards.
* **Enterprise-Grade Compliance & Multi-Tenant Scalability:** Guarantees strict data isolation across tenant organizations while maintaining full auditability, PII encryption at rest, and legally verifiable offer acceptance records.
* **Reduced Operational Overhead & Candidate Friction:** Combines zero-setup IMAP email ingestion, automated candidate scheduling/reminders, self-service support ticket recovery, and browser-based voice/coding assessments to accelerate time-to-hire.