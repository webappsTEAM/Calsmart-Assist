# CALDIM IntelliSolve AI

## Developer Handover & Implementation Brief

**Document status:** Initial developer handover\
**Project:** New application\
**Primary event:** PSG Alumni Expo 2026 (five consecutive days; planned
opening 8 December 2026, subject to event confirmation)\
**Long-term direction:** Permanent CALDIM AI business consulting and
engagement platform\
**Initial language:** English\
**Primary deployment experience:** Laptop/desktop with monitor\
**AI provider:** Google Gemini API

------------------------------------------------------------------------

## 1. Executive summary

CALDIM IntelliSolve AI is a new AI-powered industrial business
consulting and customer engagement platform for CALDIM. It must do
substantially more than answer general questions. It should understand a
visitor's business, discover operational pain points, ask relevant
follow-up questions, identify likely root causes, assess CALDIM product
suitability, compare alternatives when needed, and produce clear,
actionable solution proposals.

The platform has two visible operating experiences:

1.  **Automatic CALDIM product showcase:** When the application is idle,
    it presents CALDIM's company information, products, approved
    clients/case studies, capabilities, videos and demonstrations.
    Visitors can explore without registering.
2.  **Active AI consultation:** When a visitor starts a personalized
    consultation, the application collects the required visitor details,
    obtains the required consent and verifies the mobile number before
    enabling the consultation. The AI then conducts an adaptive business
    discovery conversation.

The platform must also support secure returning-visitor recognition
across all five expo days, persistent storage, personalized consultation
emails, visual explanations, staff lead management and analytics. The
architecture must support continued use after the expo as a permanent
CALDIM business consultant.

**Core principle:** Understand the business problem before recommending
a product. CALDIM products receive first consideration, but must not be
recommended unless their actual verified capabilities fit the
requirement.

## 2. Confirmed project decisions

  -----------------------------------------------------------------------
  Area                                Decision
  ----------------------------------- -----------------------------------
  Codebase                            Completely new project

  Branding                            Official CALDIM branding and
                                      existing website identity

  Exhibition hardware                 Laptop / desktop with monitor

  AI provider                         Gemini API

  Email delivery                      Existing CALDIM company SMTP

  Mobile OTP provider                 Not decided; design provider
                                      abstraction

  Product knowledge sources           Existing website, product
                                      brochures/PDFs/presentations and
                                      internal documentation

  External research                   Perform only when the visitor's
                                      problem requires external
                                      alternatives

  Initial language                    English only

  Post-expo direction                 Continue as a permanent CALDIM
                                      business consultant
  -----------------------------------------------------------------------

The following technical stack is the recommended starting point, not an
immutable constraint. Confirm versions and deployment choices during
architecture sign-off.

  -----------------------------------------------------------------------
  Layer                               Recommended technology
  ----------------------------------- -----------------------------------
  Frontend                            React + Vite + TypeScript

  Styling and components              Tailwind CSS + reusable accessible
                                      components

  Animation                           Framer Motion

  Backend                             Python + Django + Django REST
                                      Framework

  Async / streaming                   Django ASGI + Server-Sent Events
                                      (SSE); use WebSockets only where
                                      justified

  Database                            PostgreSQL

  Semantic retrieval                  pgvector

  Background processing               Celery + Redis

  AI                                  Gemini API behind a
                                      provider/service abstraction

  Diagrams                            React Flow and/or Mermaid, using
                                      validated structured diagram data

  Charts                              Recharts

  Email                               CALDIM SMTP through background jobs

  Document ingestion                  Parsers for PDF, DOCX, XLSX and
                                      PPTX

  Deployment                          Docker-based deployment; hosting
                                      provider to be selected
  -----------------------------------------------------------------------

## 3. Product vision and outcomes

The platform must serve as:

-   An AI industrial business consultant.
-   An interactive CALDIM product and capability showcase.
-   An industry pain-point discovery engine.
-   A CALDIM product suitability and recommendation engine.
-   A conditional global solution research and cost comparison tool.
-   A visual solution explanation and proposal generator.
-   A persistent expo visitor relationship manager.
-   A staff-facing lead and expo command center.
-   A permanent business development platform after the expo.

### Success criteria

A visitor should be able to:

1.  Approach an unattended screen and understand what CALDIM offers.
2.  Explore products and approved demonstrations without registering.
3.  Start a consultation and complete mandatory registration.
4.  Explain a real business problem in natural language.
5.  Receive relevant questions and a grounded diagnosis.
6.  Understand the proposed solution through a suitable visual.
7.  Review CALDIM product fit and, where necessary, alternatives.
8.  Request or receive a personalized consultation email and proposal.
9.  Return on another expo day, verify identity and continue securely.
10. Be followed up by an authorized CALDIM team member where
    appropriate.

## 4. Operating modes and visitor journey

### 4.1 Mode A --- Automatic product showcase

When no visitor is actively interacting, show a polished, full-screen
CALDIM experience.

Required content:

-   CALDIM company introduction and business capabilities.
-   Approved industries served.
-   CALDIM product catalogue, grouped by industry or business problem.
-   Approved product features, screenshots, videos and demonstrations.
-   Approved client references, case studies and testimonials.
-   Links to official CALDIM website, product pages, demo pages and
    inquiry pages.
-   Clear calls to action: **Ask CALDIM AI**, **Explore Products**,
    **Find Solutions for My Industry**, **Watch Demo**, and **Continue
    My Previous Visit**.
-   Content rotation configurable by an authorized administrator and
    optionally by expo day.
-   Offline caching of approved showcase assets and product information.

Initial inactivity behavior proposed in the requirements:

-   Show a gentle inactivity prompt after approximately 60 seconds.
-   Return to showcase after approximately 120 seconds of genuine
    inactivity.

These timings must be configurable. Do not reset or interrupt an active
consultation while the AI is responding, a visitor is reading a
proposal, a video is playing or a modal/action is in progress.

When a visitor leaves, save the authorized session state, clear private
information from the public screen and return to generic showcase
content. Never expose the previous visitor's details on the unattended
display.

### 4.2 Mode B --- Active AI consultation

The consultation interface should provide:

-   Natural multi-turn chat and streaming responses.
-   Markdown, tables, cards, charts and structured visual content.
-   Industry-aware discovery and adaptive follow-up questions.
-   Root-cause hypotheses, clearly distinguished from confirmed facts.
-   CALDIM product fit assessment.
-   Conditional external research and alternatives.
-   Cost and implementation comparisons with explicit assumptions.
-   Conversation history, copy/export and session reset controls.
-   Visual diagrams embedded in the conversation.
-   Proposal generation and consented email follow-up.

The assistant should communicate with business owners, executives,
managers, engineers and nontechnical visitors in clear, accessible
language. Avoid unnecessary jargon and avoid asking repetitive
questions.

### 4.3 Visitor onboarding

Registration is required when a visitor starts a personalized AI
consultation. Browsing the automatic product showcase does not require
registration.

Mandatory visitor fields:

-   Full name.
-   Company name.
-   Industry.
-   Job role / designation.
-   Mobile number.
-   Email address.

Validation and consent:

-   Validate mobile number and email format.
-   Verify mobile ownership through OTP before enabling the personalized
    consultation.
-   Email verification may be added as an additional control; it is not
    yet confirmed as mandatory.
-   Obtain explicit consent for storing visitor information and
    consultation history.
-   Obtain consent for sending the consultation summary.
-   Keep future promotional communication consent separate.
-   Do not require all business discovery information up front; collect
    it naturally during chat.

**Open decision:** Select the SMS OTP provider. MSG91, 2Factor and
Firebase Phone Authentication are candidates to evaluate. Keep the
implementation provider-independent.

## 5. Returning visitors and five-day continuity

This is a core architectural requirement and must be included in the
initial data model, not bolted on later.

### 5.1 Returning visitor flow

1.  Visitor chooses **Continue My Previous Visit**.
2.  Visitor enters registered mobile number or email address.
3.  System sends an OTP to the selected registered contact method.
4.  Verify OTP with expiry, retry limits and rate limiting.
5.  Resolve the verified visitor identity.
6.  Restore the visitor's prior sessions, conversation state, pain
    points, recommendations, proposals and pending follow-ups.
7.  Present a polite, context-aware greeting and offer to continue,
    review previous recommendations or start a new topic.

Example:

> Welcome back to CALDIM! During your previous visit, we discussed
> production monitoring challenges in your textile factory. Would you
> like to continue where we left off, review the solution options, or
> discuss another business challenge?

The example is illustrative. The greeting must be generated from actual
stored information, not assumptions.

### 5.2 Continuity rules

-   One visitor may have multiple visits, sessions and separate business
    challenges.
-   A visitor returning on any of the five days must resume their actual
    last state; do not force a fixed Day 1--Day 5 script.
-   Do not ask questions already answered unless clarification is
    needed.
-   Keep date-wise visit history and timestamps.
-   Record the expo event and event-day dimension.
-   A visitor returning on five days counts as **one unique visitor**,
    five visits, and however many sessions/conversations actually
    occurred.
-   Never retrieve history based only on name, company or unverified
    contact information.
-   Do not reveal private history on the shared public screen before
    successful verification.
-   Support a fresh topic without losing earlier conversations.
-   Retention after the expo must follow the approved policy and
    consent.

## 6. AI consultation and orchestration

Use a central orchestrator with specialized capabilities implemented as
services/tools. Do not create a separate model/server for every logical
agent.

Recommended logical capabilities:

1.  **Discovery:** Understand the business, workflow, scale and desired
    outcome.
2.  **Diagnostic:** Identify pain points and likely root causes; label
    facts, assumptions and unknowns.
3.  **CALDIM product matching:** Retrieve approved product capabilities
    and assess suitability.
4.  **External research:** Search for relevant third-party, open-source
    or global solutions only when needed.
5.  **Cost optimizer:** Compare total cost of ownership and
    implementation trade-offs.
6.  **Visual response generator:** Return validated diagram/chart
    specifications.
7.  **Proposal generator:** Produce a structured solution report.
8.  **Visitor relationship / lead workflow:** Save consultation state
    and create consented follow-up actions.

### 6.1 Discovery behavior

The AI should progressively understand:

-   What the company does and its industry.
-   Current workflow and process owners.
-   Where the operational problem occurs.
-   Frequency, scale and business impact.
-   Current software, machines, systems and integrations.
-   Infrastructure, security and maintenance constraints.
-   Budget range and implementation timeline, when the visitor is
    comfortable sharing.
-   Desired outcomes and success measures.

Ask one or two useful questions per turn. Avoid rigid questionnaires and
repeated generic questions.

### 6.2 Diagnostic output

Persist structured findings such as:

-   Confirmed facts from the visitor.
-   Pain points.
-   Root-cause hypotheses.
-   Evidence and confidence.
-   Missing information.
-   Business impact.
-   Requirements and constraints.
-   Recommended next questions.

Do not present an unverified hypothesis as a confirmed diagnosis.

## 7. CALDIM product knowledge and recommendation engine

Create an authoritative, administrator-managed knowledge base based on
approved CALDIM sources.

Initial product/solution catalogue named in the supplied requirements
includes:

-   CALTIMS
-   CALRIMS
-   CALBUY
-   CALTRACK
-   Warehouse Management
-   Asset Management
-   Project Management
-   CALMISC
-   Texora AI
-   Other approved CALDIM solutions

The list is a starting inventory, not confirmation that every product or
feature is currently available.

For each product, manage:

-   Product name and description.
-   Industry applicability.
-   Supported business problems.
-   Verified features and modules.
-   Limitations and exclusions.
-   Product maturity/readiness.
-   Integration possibilities.
-   Hosting and deployment options.
-   Product owner and last verification date.
-   Screenshots, videos and demo links.
-   Official website/product links.
-   Approved clients, references and case studies.
-   Supporting documents and source references.

### 7.1 Required product-fit classifications

-   **Direct fit**
-   **Fit with customization**
-   **Partial fit**
-   **Future / planned capability**
-   **No appropriate current fit**

The AI must not invent product capabilities, integrations, customers,
case studies or delivery commitments. Product claims must be traceable
to approved knowledge records. If the evidence is insufficient, say so
and request staff validation.

## 8. External alternatives and cost optimization

External research should be invoked only when the visitor's needs
require an alternative, comparison, integration option or current vendor
information. Do not perform unnecessary web research for every message.

Potential approaches to compare:

-   Lean / low-cost digital process.
-   Existing CALDIM product.
-   CALDIM customization or phased development.
-   Open-source option.
-   Third-party commercial platform.
-   Integration of existing systems.

Compare, where evidence is available:

-   Initial implementation cost.
-   Licensing and subscription.
-   Hosting and infrastructure.
-   Hardware.
-   Integration.
-   Training.
-   Support and maintenance.
-   Implementation time.
-   Scalability and operational complexity.
-   Total cost of ownership (TCO).
-   Estimated business benefit and ROI.

Use:

`TCO = Setup + Licensing + Hosting + Integration + Support + Training`

Where sufficient evidence exists:

`ROI (%) = ((Estimated annual benefit - Annualized cost) / Annualized cost) × 100`

Rules:

-   Never invent a vendor quotation or claim a researched estimate is
    confirmed pricing.
-   Label assumptions, ranges, source dates and uncertainty.
-   Distinguish estimated savings from measured savings.
-   Do not recommend the cheapest option if it compromises security,
    reliability or essential requirements.
-   Retain source references for externally researched claims.

## 9. Visual AI response engine

Visual explanations are a mandatory product capability. The AI should
decide when a visual makes the answer easier to understand; it should
not force a diagram into every response.

Supported visual types:

-   Business process flowcharts.
-   Before/after workflow diagrams.
-   Solution architecture diagrams.
-   Decision trees.
-   Implementation roadmaps and timelines.
-   Comparison charts.
-   Cost breakdown charts.
-   ROI visualizations.
-   Product screenshots and approved demos.
-   Simple step-by-step animated explanations.

Example workflow:

`Machine Data → Data Collection → Production Dashboard → Downtime Detection → Supervisor Alert → Human Decision → Performance Improvement`

Use simple labels and explain each stage in visitor-friendly language.

Implementation and safety requirements:

-   AI returns structured, schema-validated diagram data.
-   Render using trusted React Flow / Mermaid components.
-   Never execute AI-generated HTML, JavaScript or arbitrary animation
    code.
-   Validate node types, edges, labels, sizes and allowed properties.
-   Support zoom, fullscreen and download where practical.
-   Include generated diagrams in proposals where relevant.
-   Use purposeful animation and respect reduced-motion accessibility
    settings.
-   Base diagrams only on known workflows and verified product
    capabilities.

## 10. Personalized email and proposal workflow

Use the existing CALDIM company SMTP. SMTP credentials must be stored in
secure environment/secret management, never in source control or
conversation messages.

After a consultation, offer a professional personalized summary.
Automatically send it only when the visitor has supplied a valid email
and given the required consent, and the configured send trigger is met
(session completion or explicit visitor request).

Email content:

-   Personalized greeting.
-   Brief CALDIM introduction and business capabilities.
-   Relevant approved clients/case studies, if available.
-   Visitor's industry and problem summary.
-   Diagnostic findings and assumptions.
-   Recommended solution and rationale.
-   Relevant CALDIM products and official links.
-   Approved demo links.
-   Alternatives where appropriate.
-   Indicative cost/implementation considerations.
-   Link to protected proposal/visual report.
-   Request for technical meeting or next discussion.
-   Official CALDIM business contact details.

Email controls:

-   Separate consultation-summary consent from future marketing consent.
-   Do not expose confidential conversation details unnecessarily.
-   Include only approved client names, logos, testimonials and case
    studies.
-   Use background jobs, retries and idempotency keys to prevent
    duplicate emails.
-   Track queued, sent and failed states; track delivered only if the
    provider supports reliable delivery events.
-   Keep email delivery attempts and timestamps for audit/support.

Proposal should include:

-   Executive summary.
-   Business context and problem.
-   Confirmed requirements and constraints.
-   Diagnostic findings and assumptions.
-   CALDIM product fit and gaps.
-   Proposed solution and architecture.
-   Alternatives and comparison.
-   Cost assumptions and TCO.
-   Indicative ROI only when supportable.
-   Phased implementation roadmap.
-   Risks, dependencies and open questions.
-   Recommended next steps and contact details.

## 11. Database and persistence requirements

Use PostgreSQL as the transactional source of truth. Store generated
files and media in protected object/file storage; do not store large
binaries directly in ordinary relational rows unless there is a
justified reason.

Initial logical entities:

  -----------------------------------------------------------------------
  Entity                              Purpose
  ----------------------------------- -----------------------------------
  ExpoEvent                           Expo/event identity and
                                      configuration

  ExpoEventDay                        Day/date dimension

  Visitor                             Canonical visitor profile

  VisitorIdentity                     Verified mobile/email identity
                                      references

  VisitorConsent                      Consent type, status, timestamp and
                                      policy version

  VisitorSession                      Individual kiosk/visitor
                                      interaction session

  Conversation                        A discussion/topic belonging to a
                                      visitor

  ConversationMessage                 User and assistant turns,
                                      timestamps and metadata

  BusinessProfile                     Company, industry, role and
                                      business context

  PainPoint                           Identified operational challenge

  DiagnosticFinding                   Confirmed facts, hypotheses,
                                      confidence and evidence

  ConsultationState                   Structured resumable state and
                                      pending questions

  Product                             Approved CALDIM product catalogue

  ProductCapability                   Verified features and limitations

  ProductMedia                        Approved product media and demo
                                      assets

  ProductRecommendation               Match, fit classification,
                                      rationale and evidence

  ExternalSolution                    Researched external alternatives
                                      and source data

  SolutionComparison                  Comparison assumptions and results

  GeneratedDiagram                    Validated diagram specification and
                                      rendered artifact reference

  GeneratedProposal                   Proposal content, version and
                                      protected file reference

  DemoRequest                         Requested product demo or
                                      demonstration follow-up

  FollowUpTask                        Required staff/customer follow-up

  StaffAssignment                     Ownership and assignment history

  EmailNotification                   Logical email and consent/send
                                      state

  EmailDeliveryAttempt                Retry and provider delivery records

  ActivityAuditLog                    Security-sensitive and
                                      administrative actions
  -----------------------------------------------------------------------

Design actual normalized tables, indexes, foreign keys, uniqueness
constraints and deletion behavior during architecture sign-off. Avoid
treating this list as a final schema without relationship design.

### Important data rules

-   Unique visitor identity must be deduplicated using verified contact
    ownership and safe normalization.
-   Enforce uniqueness for verified identity values according to the
    approved policy.
-   Link all expo visits and conversations to the correct visitor and
    event.
-   Separate visitor, visit, session and conversation counts.
-   Persist messages and consultation state safely.
-   Store consent evidence and policy version.
-   Keep secrets, OTP values and provider credentials out of
    conversation text and logs.
-   Apply access controls to proposals and generated diagrams.
-   Implement retention, deletion, consent withdrawal and data export as
    required by approved policy.

## 12. Staff dashboard / Expo Command Center

Provide a protected staff interface with role-based access.

Suggested capabilities:

-   Total unique visitors.
-   Daily visits and returning visitors.
-   New vs returning visitor counts.
-   Sessions, conversations and completed consultations.
-   Industry-wise visitor distribution.
-   Most common pain points.
-   Most recommended CALDIM products.
-   Product demo requests.
-   Email status.
-   Open follow-up tasks.
-   Potential opportunities and staff assignments.
-   Interest/priority classification with transparent rules.
-   Unresolved requirements.
-   Day-wise and full-event analytics.
-   Authorized Excel/PDF exports.

A visitor returning across five days counts as one unique visitor, not
five. Clearly define metric calculations and date boundaries.

## 13. Security, privacy and expo reliability

The application operates on a public-facing device and must be designed
accordingly.

Required controls:

-   OTP verification with expiry, attempt limits, throttling and abuse
    protection.
-   Secure visitor session identifiers and session ownership checks.
-   Public kiosk reset and private-data clearing.
-   Strict isolation between visitors and conversations.
-   RBAC for staff/admin routes and APIs.
-   Rate limiting and request validation.
-   CSRF/CORS/session security as appropriate to the chosen
    authentication model.
-   Prompt-injection defenses and tool permission boundaries.
-   Treat uploaded documents and retrieved content as untrusted data.
-   Allowlist/validate external URLs before showing them.
-   Protect SMTP and Gemini credentials with environment/secret
    management.
-   Audit important administrative and security actions.
-   Safe background retries and idempotent operations.
-   Database backups and tested restore procedures.
-   Monitoring, structured logs and error reporting without leaking
    personal data.
-   Network recovery and reconnect behavior.
-   Offline showcase fallback using approved cached content.
-   Retention, deletion and consent-withdrawal workflows.

Do not promise full offline AI consultation unless an offline model and
its hardware/runtime have been separately designed and tested. The
minimum offline requirement is that the showcase remains usable and
previously saved data is not corrupted.

## 14. Admin content management

Authorized administrators should be able to manage:

-   Product catalogue and product readiness status.
-   Product features, limitations and source documents.
-   Product images, videos and demo URLs.
-   Approved customer references and case studies.
-   Industries and pain-point taxonomy.
-   Showcase content and rotation schedule.
-   Expo event/day configuration.
-   Staff accounts, roles and assignments.
-   Lead statuses and follow-up tasks.
-   Email templates and approved CALDIM contact details.
-   Knowledge ingestion, review and publication status.

AI retrieval must use approved/published knowledge, not unreviewed draft
content.

## 15. API and service boundaries

Define and document API contracts before parallel frontend/backend
implementation. Suggested service boundaries:

-   Authentication and OTP.
-   Visitor profile and consent.
-   Expo event and visit/session lifecycle.
-   Conversation and streaming response.
-   Consultation state and diagnostic findings.
-   Product catalogue and knowledge retrieval.
-   Recommendation and fit assessment.
-   External research.
-   Cost comparison.
-   Diagram generation and retrieval.
-   Proposal generation and protected download.
-   Email notifications and delivery status.
-   Demo requests and follow-up tasks.
-   Staff dashboard and analytics.
-   Admin knowledge/content management.

Use versioned APIs, consistent error envelopes, pagination, request
validation, authorization and idempotency for side-effecting operations.

## 16. Testing and acceptance scenarios

At minimum, implement automated tests for:

1.  Unattended showcase starts and rotates approved content.
2.  Product links and demo links resolve to approved destinations.
3.  A visitor can browse without registration.
4.  Consultation cannot begin until mandatory registration, required
    consent and mobile OTP verification succeed.
5.  Invalid, expired and repeatedly requested OTPs are handled safely.
6.  A new visitor completes an adaptive consultation.
7.  AI asks relevant follow-up questions without repeatedly asking known
    information.
8.  Product recommendations use only approved capabilities and correct
    fit labels.
9.  Unsupported or planned features are not represented as available.
10. External research is invoked only when appropriate and source
    references are retained.
11. Visual diagram data is schema-validated and arbitrary code is never
    executed.
12. Proposal cost calculations and assumptions are correct.
13. Consented email is sent once despite retries or repeated clicks.
14. A verified visitor returns on Day 2 and resumes the correct
    conversation.
15. A verified visitor returns on Day 5 and sees the correct history.
16. A visitor can create multiple separate challenges without context
    mixing.
17. An unverified person cannot retrieve another visitor's information.
18. Two or more concurrent visitors remain isolated.
19. Kiosk reset clears private information from the public display.
20. Offline showcase remains functional and reconnect does not duplicate
    messages.
21. Analytics distinguish unique visitors, visits, sessions and
    conversations.
22. Staff permissions prevent unauthorized lead and visitor data access.
23. Retention/deletion and consent withdrawal behave according to
    policy.
24. Load, long-running operation, browser refresh and network
    interruption tests pass.

## 17. Delivery plan

Build in phases while designing the core schema and security model for
the complete product from the beginning.

### Phase 0 --- Discovery and architecture sign-off

-   Confirm official CALDIM website and brand assets.
-   Collect and inventory product documentation.
-   Confirm product owners and approval workflow.
-   Select OTP provider.
-   Confirm SMTP capabilities and sender identity.
-   Confirm hosting, deployment and operational ownership.
-   Finalize architecture, ERD, API contracts, security model and UX
    flows.

### Phase 1 --- Foundation

-   Create frontend and backend repositories/project structure.
-   Configure environments, Docker and CI checks.
-   Set up PostgreSQL, Redis and migrations.
-   Implement authentication, staff RBAC, visitor identity, consent and
    OTP abstraction.
-   Implement expo event, visitor, visit, session and conversation
    persistence.
-   Establish observability and test framework.

### Phase 2 --- Product showcase and catalogue

-   Build CALDIM-branded kiosk/showcase experience.
-   Implement product catalogue and admin content management.
-   Add approved media, demos, links and content rotation.
-   Implement inactivity and secure kiosk reset.
-   Add offline showcase caching.

### Phase 3 --- AI consultation

-   Integrate Gemini through a provider abstraction.
-   Build streaming chat and conversation orchestration.
-   Implement adaptive discovery and structured diagnostic state.
-   Ingest and approve product knowledge.
-   Implement CALDIM-first product suitability matching.

### Phase 4 --- Visual solutions and alternatives

-   Build validated diagram renderer.
-   Add charts and implementation roadmaps.
-   Implement conditional external research with citations.
-   Add TCO/ROI calculation services and assumptions.
-   Implement solution comparisons.

### Phase 5 --- Continuity, proposals and email

-   Implement verified returning visitor flow.
-   Restore conversations and structured consultation state.
-   Add proposal generation and protected retrieval.
-   Integrate CALDIM SMTP through background jobs.
-   Add delivery tracking and idempotency.

### Phase 6 --- Staff command center

-   Implement visitor and lead dashboard.
-   Add staff assignment, follow-up and demo request workflows.
-   Add day-wise analytics and exports.
-   Add admin controls for products, content, knowledge and event
    configuration.

### Phase 7 --- Expo hardening and production readiness

-   Execute end-to-end acceptance tests.
-   Test concurrent visitor sessions and kiosk resets.
-   Test OTP and email provider failure modes.
-   Run performance/load and security tests.
-   Test backup/restore and offline fallback.
-   Prepare staff operating guide and incident/recovery runbook.
-   Rehearse realistic expo visitor scenarios.

### Phase 8 --- Permanent platform evolution

-   Review expo analytics and lead outcomes.
-   Refine product knowledge and discovery flows.
-   Add additional languages and voice only after the English experience
    is stable.
-   Expand CRM and business follow-up integrations as approved.

## 18. Required developer deliverables

The development team should deliver:

-   Architecture and system design document.
-   Database ERD, schema and migrations.
-   API specification and example payloads.
-   Frontend and backend source code.
-   AI orchestration and Gemini integration.
-   Product knowledge ingestion and admin approval workflow.
-   Product recommendation engine.
-   Showcase/kiosk experience.
-   Visual response and diagram renderer.
-   Visitor registration, OTP and five-day continuity.
-   Email and proposal generation.
-   Staff dashboard and analytics.
-   Automated tests and test data.
-   Docker/deployment configuration and environment template.
-   Logging, monitoring, backup and recovery configuration.
-   Technical documentation and operator runbook.

## 19. Open decisions and required inputs

Do not silently assume these items are confirmed.

  -----------------------------------------------------------------------
  Item                                Status / required action
  ----------------------------------- -----------------------------------
  Official CALDIM website URL         Required from CALDIM team

  Logo, fonts, colors and brand       Required
  assets                              

  Product brochures and internal      Collect and inventory
  documentation                       

  Approved client names/logos/case    Obtain written approval for
  studies                             external display

  Product feature/readiness           Assign product owners to approve
  verification                        

  SMS OTP provider                    Open; compare MSG91, 2Factor and
                                      Firebase

  Email sender identity and SMTP      Obtain securely from IT/admin
  details                             

  Hosting provider and deployment     Open
  environment                         

  Expo event dates and event-day      Confirm final schedule
  configuration                       

  Privacy notice, consent wording and Obtain business/legal approval
  retention policy                    

  Staff roles and admin ownership     Confirm

  Proposal template and official      Obtain
  business contact details            

  Global research/search provider and Select during architecture design
  budget                              

  Gemini model selection, quotas and  Benchmark and approve
  budget                              

  Offline requirements beyond         Define only if needed
  showcase                            
  -----------------------------------------------------------------------

Secrets, passwords, API keys, SMTP credentials and OTP provider
credentials must never be placed in this handover document or source
control. Use secure environment variables or a secret manager.

## 20. Developer implementation rules

1.  Begin with architecture, schema, API contracts and UX state flows;
    do not start by generating disconnected UI pages.
2.  Build working frontend/backend integration incrementally.
3.  Do not use static scripted conversations as the final AI
    consultation implementation.
4.  Do not hardcode product recommendations or unverified product
    capabilities.
5.  Keep product readiness and approval status visible to the
    retrieval/recommendation layer.
6.  Keep the five-day visitor continuity model in the initial schema.
7.  Separate visitor identity, visit, session and conversation.
8.  Do not expose visitor history without successful identity
    verification.
9.  Never execute AI-generated browser code. Render validated structured
    data.
10. Keep AI provider, OTP provider, email delivery and external research
    integrations behind replaceable service boundaries.
11. Use background jobs for email, document processing and other
    long-running work.
12. Make side effects idempotent and recoverable.
13. Keep the showcase functional during network failure.
14. Add tests for privacy isolation and failure cases, not only happy
    paths.
15. Do not claim a feature is complete until it is implemented, tested
    and documented.

## 21. Final product definition

CALDIM IntelliSolve AI must allow a visitor to approach an unattended
CALDIM display, explore the company's verified products and
capabilities, start a personalized consultation, explain a real business
challenge, understand a practical solution through clear visuals,
receive a consented email/proposal, and return on another expo day to
continue securely.

The same platform must remain useful after the exhibition as CALDIM's
permanent AI business consultant and customer engagement system.

**Build for trust, clarity, verified product knowledge, secure
continuity and measurable business value---not merely for a visually
impressive chatbot demonstration.**
