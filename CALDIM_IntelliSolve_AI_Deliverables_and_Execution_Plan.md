# CALDIM IntelliSolve AI

## Development Deliverables & Execution Plan

**Purpose:** Define the engineering outputs, scope, acceptance
expectations and delivery sequence for CALDIM IntelliSolve AI.\
**Project type:** New application\
**Primary milestone:** Five-day PSG Alumni Expo 2026\
**Long-term objective:** Permanent CALDIM AI business consulting and
customer engagement platform\
**Status:** Proposed delivery baseline --- subject to technical and
stakeholder approval

------------------------------------------------------------------------

## 1. Executive summary

This document converts the CALDIM IntelliSolve AI requirements into a
practical engineering delivery plan. It defines what the development
team is expected to produce, what each deliverable should contain, how
completion should be validated, and the recommended order of
implementation.

The project is not considered complete when screens or isolated modules
are created. Completion requires integrated, tested and documented
frontend, backend, AI, database, operational and security capabilities.

The recommended implementation is incremental: establish the
architecture and data/security foundations first, then build the visitor
experience, AI consultation, product knowledge, visual solutions,
continuity, email, staff operations and production readiness.

## 2. Deliverables at a glance

  -----------------------------------------------------------------------
  \#                      Deliverable             Expected output
  ----------------------- ----------------------- -----------------------
  1                       Architecture and system Approved architecture,
                          design                  component boundaries,
                                                  flows and technical
                                                  decisions

  2                       Database ERD, schema    ERD, normalized schema,
                          and migrations          constraints, indexes
                                                  and versioned
                                                  migrations

  3                       API specification and   Versioned API contract,
                          example payloads        request/response
                                                  examples and error
                                                  definitions

  4                       Frontend and backend    Integrated,
                          source code             maintainable React and
                                                  Django applications

  5                       AI orchestration and    Provider integration,
                          Gemini integration      orchestration,
                                                  structured outputs,
                                                  streaming and
                                                  safeguards

  6                       Product knowledge       Document ingestion,
                          ingestion and approval  source tracking, review
                                                  and publication
                                                  workflow

  7                       Product recommendation  Evidence-based CALDIM
                          engine                  product matching and
                                                  fit classification

  8                       Showcase/kiosk          Unattended product
                          experience              showcase, exploration
                                                  and safe reset behavior

  9                       Visual response and     Validated diagrams,
                          diagram renderer        charts and visual
                                                  explanations inside
                                                  conversations

  10                      Visitor registration,   Mandatory registration,
                          OTP and continuity      verified return access
                                                  and five-day history

  11                      Email and proposal      Consented email
                          generation              workflow, protected
                                                  proposals and delivery
                                                  tracking

  12                      Staff dashboard and     Lead management,
                          analytics               operational views and
                                                  accurate expo metrics

  13                      Automated tests and     Unit, integration,
                          test data               end-to-end, security
                                                  and resilience test
                                                  coverage

  14                      Docker/deployment and   Reproducible deployment
                          environment template    configuration and
                                                  documented environment
                                                  variables

  15                      Logging, monitoring,    Operational visibility,
                          backup and recovery     alerting, backup and
                                                  tested restore
                                                  procedures

  16                      Technical documentation Developer, deployment,
                          and operator runbook    administration and expo
                                                  operations guides
  -----------------------------------------------------------------------

## 3. Detailed deliverable requirements

### 3.1 Architecture and system design document

**Expected outputs** - System context and high-level architecture
diagram. - Frontend, backend, database, cache, background worker and
external integration boundaries. - AI orchestration and Gemini
integration design. - Visitor identity, session, conversation and
five-day continuity lifecycle. - Product knowledge retrieval and
recommendation flow. - Showcase-to-consultation state transitions. -
Email, proposal and staff follow-up workflows. - Security, privacy,
reliability and scalability decisions. - Architecture decision records
(ADRs) for significant choices. - Deployment topology and environment
separation.

**Acceptance criteria** - Every major requirement maps to one or more
components and workflows. - External dependencies and unresolved
decisions are explicitly listed. - No critical workflow depends on
undocumented assumptions. - Architecture is reviewed and approved before
broad implementation.

### 3.2 Database ERD, schema and migrations

**Expected outputs** - Entity relationship diagram with cardinality and
ownership. - PostgreSQL schema and Django models. - Version-controlled
migrations. - Primary/foreign keys, uniqueness rules, indexes and
deletion behavior. - Audit and timestamp strategy. - Data retention,
consent withdrawal and deletion approach.

**Core entities to model** ExpoEvent, ExpoEventDay, Visitor,
VisitorIdentity, VisitorConsent, VisitorSession, Conversation,
ConversationMessage, BusinessProfile, PainPoint, DiagnosticFinding,
ConsultationState, Product, ProductCapability, ProductMedia,
ProductRecommendation, ExternalSolution, SolutionComparison,
GeneratedDiagram, GeneratedProposal, DemoRequest, FollowUpTask,
StaffAssignment, EmailNotification, EmailDeliveryAttempt and
ActivityAuditLog.

**Acceptance criteria** - A visitor can have multiple expo visits,
sessions and separate conversations. - Verified returning visitors can
be linked without creating duplicate visitor profiles. - Unique
visitors, visits, sessions and conversations can be counted
separately. - Conversation and proposal data are access-controlled. -
Migrations can create and upgrade a clean database reproducibly.

### 3.3 API specification and example payloads

**Expected outputs** - Versioned REST API specification, preferably
OpenAPI. - Authentication and authorization requirements per endpoint. -
Request/response examples, validation rules and error codes. -
Pagination, filtering and sorting conventions. - Streaming response
event contract for chat. - Idempotency behavior for email, proposal and
other side effects. - API versioning and compatibility policy.

**Suggested API domains** - `/api/v1/auth/` --- OTP request and
verification. - `/api/v1/visitors/` --- visitor profile and consent. -
`/api/v1/expo/` --- event, event-day and visit lifecycle. -
`/api/v1/sessions/` --- session creation, reset and restoration. -
`/api/v1/conversations/` --- messages, history and streaming. -
`/api/v1/consultations/` --- diagnostic state and findings. -
`/api/v1/products/` --- approved catalogue and product details. -
`/api/v1/recommendations/` --- product-fit results. -
`/api/v1/diagrams/` --- validated visual artifacts. -
`/api/v1/proposals/` --- generation and protected retrieval. -
`/api/v1/notifications/` --- email request and status. -
`/api/v1/demos/` --- demonstration requests. - `/api/v1/admin/` ---
product/content/knowledge management. - `/api/v1/dashboard/` --- staff
analytics and lead operations.

**Illustrative payload --- start consultation**

``` json
{
  "visitor_id": "visitor_123",
  "session_id": "session_456",
  "conversation_id": "conversation_789",
  "message": "We lose production time because machine downtime is recorded manually."
}
```

**Illustrative payload --- structured recommendation**

``` json
{
  "product_id": "product_caltims",
  "fit": "partial_fit",
  "rationale": "The verified product information supports workforce and attendance workflows, but does not establish machine-level downtime monitoring.",
  "evidence_ids": ["capability_101"],
  "gaps": ["Machine connectivity and downtime event capture require validation"],
  "requires_staff_review": true
}
```

These examples are illustrative contracts, not final API definitions.
Final fields, identifiers and validation must be agreed during design.

**Acceptance criteria** - Frontend and backend teams can implement
independently against the same contract. - All endpoints document
permissions and failure behavior. - Streaming, retries and
duplicate-request behavior are testable.

### 3.4 Frontend and backend source code

**Frontend expected outputs** - CALDIM-branded React + Vite + TypeScript
application. - Showcase/kiosk interface. - Consultation chat interface
with streaming and rich content. - Visitor registration and return
verification flows. - Product exploration and demo links. - Diagram and
chart rendering. - Proposal preview and protected download. - Staff
dashboard and admin content-management screens. - Responsive desktop
layouts, accessible controls and clear error/loading states.

**Backend expected outputs** - Django + Django REST Framework
application. - Domain models, migrations, APIs and authorization. -
Visitor/session/conversation lifecycle. - AI orchestration and knowledge
retrieval services. - Background tasks and email integration. - Product
administration and approval workflow. - Proposal generation and
protected artifact storage. - Analytics and audit logging.

**Acceptance criteria** - Frontend and backend operate as one integrated
application. - Business logic is not duplicated in the browser. -
Secrets are not committed to source control. - Code includes meaningful
tests, type/validation checks and setup instructions.

### 3.5 AI orchestration and Gemini integration

**Expected outputs** - Gemini service integration behind a replaceable
provider interface. - Central conversation orchestrator with structured
state. - Discovery, diagnosis, product matching, research, costing,
diagram and proposal capabilities. - Context retrieval from approved
product knowledge and the visitor's authorized history. - Streaming
responses. - Structured output schemas and validation. - Model timeout,
retry, rate-limit and provider-error handling. - Token/context
management, caching and usage/cost monitoring. - Prompt-injection and
tool-permission safeguards.

**Acceptance criteria** - AI does not invent CALDIM capabilities,
customers, prices or commitments. - Facts, assumptions and unknowns are
distinguishable. - Relevant stored context is used only after visitor
verification. - Structured outputs are validated before persistence or
rendering. - Model failures produce graceful, understandable responses.

### 3.6 Product knowledge ingestion and admin approval workflow

**Expected outputs** - Ingestion pipeline for website content and
approved PDF, DOCX, XLSX and PPTX files. - Document metadata, source,
version, owner and ingestion timestamp. - Text extraction, chunking,
embeddings and retrieval indexing. - Admin review queue with draft,
approved, rejected and archived states. - Product/capability mapping and
source citations. - Re-indexing and stale-content handling. - Audit
trail for approval and publication.

**Acceptance criteria** - Only approved/published knowledge is used for
customer-facing recommendations. - Every material product claim can be
traced to a source record. - Unverified or conflicting content is
flagged for human review. - Draft content is not accidentally exposed to
visitors.

### 3.7 Product recommendation engine

**Expected outputs** - Structured representation of visitor requirements
and pain points. - Product capability matching and evidence retrieval. -
Fit classifications: Direct fit, Fit with customization, Partial fit,
Future/planned capability, No appropriate current fit. - Explanation of
match, gaps, assumptions and confidence. - Staff review/escalation for
uncertain or high-impact claims. - Evaluation dataset and
recommendation-quality tests.

**Acceptance criteria** - CALDIM products are considered first but are
not automatically endorsed. - A recommendation is supported by approved
capabilities. - Unsupported features are clearly identified as gaps or
planned capabilities. - The engine can return no suitable CALDIM match
when appropriate.

### 3.8 Showcase/kiosk experience

**Expected outputs** - Full-screen idle showcase with CALDIM company and
product content. - Product cards, approved videos, demos, client
references and business capabilities. - Calls to action for
consultation, product exploration and returning visitors. - Configurable
content rotation and inactivity thresholds. - Smooth transition into
consultation. - Safe public-screen reset after a visitor leaves. -
Offline cache for approved showcase content.

**Acceptance criteria** - Product exploration is available without
registration. - The showcase resumes after configured inactivity. -
Active AI responses and visitor actions are not interrupted by idle
timers. - Private visitor information is cleared from the public display
after reset. - Cached showcase content remains available during network
interruption.

### 3.9 Visual response and diagram renderer

**Expected outputs** - Schema for diagram and chart specifications. -
React Flow and/or Mermaid renderer. - Flowcharts, process diagrams,
architecture views, roadmaps and comparison visuals. - Chart rendering
for cost, timelines and ROI where data supports it. -
Zoom/fullscreen/download support where practical. - Reduced-motion and
accessibility support. - Export or attachment of relevant visuals into
proposals.

**Acceptance criteria** - AI-generated content is structured and
validated. - Arbitrary HTML, JavaScript or executable animation code is
never run. - Invalid diagram specifications fail safely. - Visuals
reflect confirmed workflows and approved product capabilities.

### 3.10 Visitor registration, OTP and five-day continuity

**Expected outputs** - Mandatory registration fields: full name,
company, industry, designation, mobile and email. - Mobile OTP
verification through a replaceable provider adapter. - Consent capture
for storage/history and consultation email; separate marketing
consent. - New visitor creation and verified returning visitor
identification. - Day-wise visit tracking and full history. - Session
and conversation restoration. - Multiple topics under one visitor
profile. - OTP expiry, attempt limits, resend cooldown and rate
limiting.

**Acceptance criteria** - Consultation is not enabled before required
registration, consent and mobile verification. - A visitor can return on
any expo day and resume the correct context. - Unverified identity
cannot retrieve previous conversations. - Multiple visitors cannot
access each other's sessions. - One visitor returning across five days
counts as one unique visitor and five visits.

**Open dependency:** SMS OTP provider selection remains pending. The
implementation must not be tightly coupled to a single provider.

### 3.11 Email and proposal generation

**Expected outputs** - CALDIM SMTP integration using secure
configuration. - Consent-aware email trigger and templates. - Background
sending, retry policy and idempotency. - Email status and
delivery-attempt records. - Proposal generation as a protected
downloadable artifact. - Proposal versioning and access control. - Links
to approved CALDIM products, demos and business contact details.

**Acceptance criteria** - Email is sent only to a validated address when
the required consent exists. - Retries do not create duplicate emails. -
Unapproved client references and confidential information are
excluded. - Failed delivery is visible to authorized staff. - Proposal
calculations, assumptions and source data are traceable.

### 3.12 Staff dashboard and analytics

**Expected outputs** - Secure staff login and role-based access. -
Unique visitor, daily visit, returning visitor, session and conversation
metrics. - Industry and pain-point analytics. - Product interest and
recommendation metrics. - Demo requests, follow-up tasks and staff
assignments. - Email delivery status. - Lead status and priority
workflow. - Day-wise and event-wide reporting. - Authorized Excel/PDF
export.

**Acceptance criteria** - Metric definitions are documented and
consistently calculated. - Repeat visits are not counted as new unique
visitors. - Staff see only data permitted by their role. - Dashboard
data reconciles with underlying event and visitor records.

### 3.13 Automated tests and test data

**Expected outputs** - Unit tests for domain services, validation and
calculations. - API integration tests. - Frontend component and
interaction tests. - End-to-end visitor journey tests. - AI evaluation
tests for grounding and product fit. - Privacy/session-isolation and
authorization tests. - OTP/email retry and idempotency tests. - Load,
reconnect and failure-recovery tests. - Seed data for products,
capabilities, expo days and sample visitors. - CI pipeline that runs
required checks.

**Acceptance criteria** - Critical visitor and privacy flows are
covered. - Tests include failure and abuse scenarios, not only
successful paths. - Test data contains no real visitor personal
information. - Release-blocking tests pass before deployment.

### 3.14 Docker, deployment and environment template

**Expected outputs** - Dockerfiles and Docker Compose for local
development. - Separate configuration for development, staging and
production. - Environment variable template with descriptions and safe
placeholders. - Database and Redis service configuration. - ASGI
application and Celery worker/beat configuration where required. -
Static/media storage configuration. - Health checks and deployment
instructions. - CI/CD pipeline or documented deployment process.

**Acceptance criteria** - A new developer can start the application
using documented steps. - Production secrets are injected securely and
not stored in Git. - Database migrations and static asset deployment are
repeatable. - Health checks identify unavailable critical dependencies.

### 3.15 Logging, monitoring, backup and recovery

**Expected outputs** - Structured application and worker logs. -
Correlation/request IDs across frontend, API and background tasks. -
Error monitoring and alerting. - Metrics for API latency, error rates,
AI usage, task queues and email failures. - Health/readiness
endpoints. - Database backup schedule and retention policy. - Protected
backup storage. - Documented and tested restore procedure. - Incident
and recovery runbook.

**Acceptance criteria** - Logs do not expose OTPs, passwords, API keys
or unnecessary personal data. - Critical service failures are
detectable. - Backups are verified and restoration is tested before expo
operation. - Recovery steps have a named owner and clear sequence.

### 3.16 Technical documentation and operator runbook

**Expected outputs** - Developer setup guide. - Architecture and data
model documentation. - API reference. - AI prompts, tools and evaluation
documentation. - Product knowledge administration guide. - Deployment
and environment guide. - Staff/admin user guide. - Expo operator
runbook. - Troubleshooting and incident response guide. - Backup/restore
and post-expo maintenance procedures.

**Acceptance criteria** - A developer can set up and run the project
without undocumented assistance. - An authorized staff member can update
approved showcase/product content. - Expo operators can handle kiosk
reset, network issues and escalation. - Deployment and recovery steps
have been rehearsed.

## 4. Recommended implementation sequence

  -----------------------------------------------------------------------
  Phase                   Focus                   Main outputs
  ----------------------- ----------------------- -----------------------
  0                       Discovery and design    Architecture, ERD, API
                          approval                contracts, UX flows,
                                                  security decisions

  1                       Platform foundation     Repositories,
                                                  environments, DB, RBAC,
                                                  visitor identity,
                                                  consent, OTP adapter

  2                       Showcase and product    Kiosk, content admin,
                          catalogue               product catalogue,
                                                  media and offline
                                                  showcase

  3                       AI consultation         Gemini integration,
                                                  orchestration,
                                                  discovery, diagnosis,
                                                  product knowledge

  4                       Recommendation and      Product matching,
                          visuals                 structured diagrams,
                                                  charts and conditional
                                                  research

  5                       Visitor continuity and  Five-day restore,
                          follow-up               proposals, SMTP email
                                                  and delivery tracking

  6                       Staff operations        Dashboard, analytics,
                                                  lead assignment,
                                                  follow-up and exports

  7                       Production hardening    Automated tests,
                                                  security, load,
                                                  backup/restore,
                                                  monitoring and expo
                                                  rehearsal

  8                       Long-term evolution     Post-expo improvements,
                                                  additional languages,
                                                  voice and approved
                                                  integrations
  -----------------------------------------------------------------------

Phases may overlap after interfaces and dependencies are agreed. Do not
parallelize work that depends on unstable schemas or API contracts.

## 5. Definition of done

A deliverable is complete only when all applicable conditions are met:

1.  Code or document is committed to the project repository.
2.  Requirements and acceptance criteria are traceable.
3.  Frontend/backend integration is working where applicable.
4.  Automated tests are added and passing.
5.  Authorization, privacy and failure handling are implemented.
6.  Logging and operational behavior are considered.
7.  Setup and usage documentation is updated.
8.  Stakeholder/product-owner review is completed where required.
9.  No placeholder, mock or hardcoded behavior is represented as
    production functionality.
10. Known limitations and deferred items are documented.

## 6. Dependencies and decisions requiring stakeholder input

  -----------------------------------------------------------------------
  Dependency                          Required action
  ----------------------------------- -----------------------------------
  CALDIM website and brand assets     Provide official URLs, logo, fonts
                                      and brand guidance

  Product source material             Collect brochures, presentations,
                                      internal documents and product URLs

  Product readiness                   Assign owners to verify features,
                                      limitations and maturity

  Client references                   Approve names, logos, testimonials
                                      and case studies for public display

  OTP provider                        Evaluate MSG91, 2Factor and
                                      Firebase; approve provider and
                                      budget

  SMTP                                Confirm sender identity,
                                      authentication method, sending
                                      limits and operational owner

  Gemini                              Approve model, quota, budget, data
                                      handling and usage limits

  Hosting                             Select hosting provider, region,
                                      environments and deployment owner

  Privacy                             Approve notice, consent wording,
                                      retention and deletion policy

  Expo operations                     Confirm event dates, staff roles,
                                      escalation contacts and support
                                      hours

  External research                   Select search provider, acceptable
                                      sources and budget controls
  -----------------------------------------------------------------------

Never put real credentials or secrets in project documents, source code,
sample payloads or Git. Use a secure secret manager or deployment
environment variables.

## 7. Suggested milestone reviews

**Architecture review:** Confirm component boundaries, ERD, API
contracts, identity model, data security and deployment plan.

**MVP review:** Demonstrate unattended showcase, visitor registration,
verified consultation, grounded product recommendations and persistent
session storage.

**Feature-complete review:** Demonstrate visuals, proposal generation,
consented email, returning visitor continuity and staff dashboard.

**Expo readiness review:** Validate multi-visitor isolation, kiosk
reset, network recovery, monitoring, backups, restore and operator
rehearsal.

**Post-expo review:** Evaluate usage, product interest, lead outcomes,
AI quality, operational cost and prioritized improvements.

## 8. Final expected outcome

The delivered platform should allow a visitor to discover CALDIM while
the screen is unattended, explore approved products without
registration, begin a verified and consented consultation, explain a
real business problem, receive a grounded recommendation with
understandable visuals, request a proposal and follow-up email, and
return on another expo day to continue securely.

The engineering delivery must include the source code, database, API
contracts, AI and knowledge workflows, tests, deployment assets,
operational controls and documentation required to run and maintain the
platform after the exhibition.

**Delivery standard:** Integrated, secure, testable, observable,
documented and maintainable software---not a collection of disconnected
screens or prototype-only features.
