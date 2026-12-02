# Calsmart Assist — Developer Handover

**Product:** CALDIM IntelliSolve AI  
**Date:** 26 November 2026  
**Status:** Implementation pending; production NO-GO until release blockers are closed  
**Scope:** Original 15 audit findings + post-consultation email + temporary document storage.

## Developer instructions

- Work against the supplied archive revision; verify paths and line numbers against the current branch before editing. Record Git baseline and existing changes. Do not overwrite unrelated work.
- Reuse existing registration, OTP, session, proposal PDF/email, notifications, knowledge and upload infrastructure. Do not rebuild working modules without justification.
- No hardcoded credentials, fabricated metrics, visitor data, product claims, event branding or policy values in runtime logic. Legitimate enums, constants, test fixtures and safe configurable defaults are acceptable.
- Implement backend authorization and lifecycle rules before frontend presentation. All UI values must come from APIs or actual session state. Keep existing design language; no fake success messages.
- Use migrations for schema changes, environment-managed secrets and automated regression tests. Document deployment, rollback, configuration and operational ownership. Do not deploy until owner approval.

## 1. Baseline audit findings (source-derived)

The following preserves the original audit evidence and recommendations. The two new epics below are requested requirements, not independently verified source findings. Original section numbering is retained in this baseline excerpt.

> Review date: 26 November 2026 | Archive revision: d9e42c5290227081c47bd1923d4d8f2825563bda

## 1. Executive assessment

**Recommendation:** NO-GO for public production deployment with current defaults. The project has substantial implementation, but the default staff credential, misleading health metrics, OTP delivery handling and deterministic AI responses require correction. This is a targeted static review, not a certification or complete line-by-line audit. No code was changed; tests, live integrations and deployment were not executed.

**Basis:** uploaded ZIP (428 archive entries), README, development deliverables plan, backend routes/settings, selected application services, React components, Docker configuration and operational runbook. Priorities are reviewer-assigned: P0 = release blocker; P1 = important functional or operational gap; P2 = enhancement.

## 2. Existing functionality — avoid rebuilding

Implemented surfaces include product catalogue and showcase; anonymous sessions; email OTP and conversation restoration; consultation state and message queue; proposal PDF and email; QR entry and mobile uploads; staff visitor, lead, conversation, API usage, email and export screens; event configuration; knowledge upload and publication; consent history and anonymization service. Backend tests and backup/restore scripts are present. Presence of code does not establish successful end-to-end operation.

## 3. Security and identity gaps

### G01  Default administrative credential  |  P0

**Evidence:** backend/config/settings.py:22; frontend/src/services/api.ts:112–130; backend/apps/core/permissions.py:148–166.

**Gap / impact:** Frontend automatically supplies the same publicly readable default key accepted by the backend, including when no staff login occurred. Exposure depends on deployment configuration.

**Required action:** Remove client fallback and backend default, rotate any deployed key, use individual authenticated staff sessions and reject unauthenticated dashboard/knowledge requests. Test every staff route.

### G02  Role enforcement and accountability  |  P0

**Evidence:** backend/apps/staff/models.py:13, 36–44; backend/apps/core/permissions.py:148–166; backend/apps/staff/views.py:37 onward.

**Gap / impact:** Staff roles and assignments exist, but the shared permission grants staff or token holders access without differentiating sales, administrators or other staff roles. Shared tokens cannot reliably attribute actions.

**Required action:** Introduce per-user login, permission matrix, assignment scope, session revocation and actor-specific audit events; test cross-role and cross-assignment access.

### G03  Unsafe development defaults and OTP exposure  |  P0

**Evidence:** backend/config/settings.py:13–22, 125–134; backend/apps/visitors/otp_views.py:119–121, 165–175, 180–190, 219–229.

**Gap / impact:** DEBUG defaults on, permissive hosts/CORS are enabled in debug, OTP is logged/returned in debug and stored in email body/subject audit records.

**Required action:** Require explicit development mode; production startup must fail on unsafe settings. Redact OTP from persisted email logs and restrict log access; test that production never exposes OTP.

## 4. Visitor and consultation gaps

### G04  OTP delivery and mobile verification  |  P0

**Evidence:** backend/apps/visitors/otp_views.py:48–60, 115–229; plan §3.10.

**Gap / impact:** Email is dispatched but mobile branch has no SMS send in this handler. Response claims dispatch even after SMTP failure or for mobile. Returning identity is explicitly email-only, unlike original mobile OTP requirement.

**Required action:** Approve email-only policy or implement provider adapter and SMS delivery. Return accurate status, allow safe retry, measure actual provider outcomes and verify cooldown/rate limits.

### G05  Privacy request lifecycle  |  P1

**Evidence:** backend/apps/visitors/privacy.py:84–165; backend/config/urls.py; backend/apps/visitors/views.py:135–138, 346–349.

**Gap / impact:** Consent and anonymization logic exist, but no dedicated erasure request route was found in the route inventory; production execution/retention workflow is not established. Registration uses default-true fallbacks for some consent.

**Required action:** Expose authenticated consent and erasure workflow with explicit choices, retention policy, approval/audit and deletion across attachments and backups where appropriate.

### G06  Reliable background execution  |  P1

**Evidence:** backend/apps/conversations/queue_service.py:124–151, 172–189, 563–578; docker-compose.yml.

**Gap / impact:** Queue records persist, but the shown worker starts an in-process thread. Compose includes Redis but no standalone queue worker; restart durability and multi-process recovery are unverified.

**Required action:** Use a supervised worker with durable jobs, leases, retry/backoff, dead-letter handling and restart recovery tests. Avoid duplicate AI responses and charges.

## 5. AI and knowledge gaps

### G07  Hardcoded AI answers and market research  |  P1

**Evidence:** backend/apps/ai/service.py:2600 onward, 3128, 3284–3288, 3383.

**Gap / impact:** Keyword-triggered branches return scripted benchmarks and solution descriptions. Market benchmarking lists named products without live retrieval in that branch; fixed examples may be mistaken for verified findings.

**Required action:** Move verified claims to reviewed knowledge; use contextual retrieval and source-linked generation. Clearly label illustrative assumptions; implement approved search provider with source dates or explicitly report research unavailable.

### G08  Semantic retrieval and relevance  |  P1

**Evidence:** backend/apps/ai/service.py:380–445; plan §3.6.

**Gap / impact:** Published chunks are retrieved, but ranking in this path is keyword frequency with English stopwords; zero-match fallback selects the first four chunks. Embedding retrieval is not evidenced in this path.

**Required action:** Add indexed semantic/hybrid retrieval, relevance threshold, no-evidence response, document/chunk IDs and retrieval evaluation including Tamil and paraphrases.

### G09  Knowledge approval governance  |  P1

**Evidence:** backend/apps/knowledge/views.py:7–16, 33–83, 106–133; plan §3.6.

**Gap / impact:** Upload, chunks and status editing exist; patch accepts any valid status directly, including publication, under shared staff permission. Review separation and version-aware approval are not established by this route.

**Required action:** Enforce draft → review → approval → publication transitions, reviewer permissions, immutable revision history, re-indexing and conflict review. Verify required file-format and website ingestion support.

## 6. Hardcoded configuration and reporting

### H01  Misleading system diagnostics  |  P0

**Evidence:** backend/apps/staff/views.py:1450–1538.

**Gap / impact:** Database is always labeled SQLite/WAL despite PostgreSQL support; Gemini latency 240ms, SMTP latency 380ms and queue latency 12ms are literals. SMTP is always Connected and overall status always Healthy.

**Required action:** Measure real checks, report configured vs reachable, identify actual DB engine, aggregate degraded/error state; use timeouts and avoid exposing raw secrets.

### H02  Fabricated OTP telemetry  |  P1

**Evidence:** backend/apps/visitors/otp_views.py:195–203.

**Gap / impact:** Every usage log records 115ms and status 200 irrespective of provider outcome. Dashboard metrics can be inaccurate.

**Required action:** Measure elapsed time and provider result; distinguish requests, delivery failures and successful sends.

### H03  Catalogue URLs and categories  |  P1

**Evidence:** frontend/src/utils/productCatalog.ts:9–80; frontend/src/components/showcase/ProductShowcase.tsx:58–105; backend/apps/products/models.py:26.

**Gap / impact:** Fixed slug/URL and image maps, name heuristics and fixed category filters override or constrain data already available in the product model. TVS PED aliases map to asset management URL.

**Required action:** Use approved backend product URLs, media, aliases and category metadata first; retain only clearly labeled generic image fallback. Add product administration and publication UI if needed (public views are read-only).

## 7. Additional hardcoding and operational gaps

### H04  Event branding and kiosk timing  |  P1

**Evidence:** frontend/src/App.tsx:75–120, 453–454; ProductShowcase.tsx:296, 333, 782–783 (showcase directory); backend/config/settings.py:208–209; backend/apps/visitors/otp_views.py:131–153.

**Gap / impact:** Expo title/year and OTP branding are repeated; client idle timing 60s and countdown 15s do not consume backend settings. Permanent advisory mode needs configurable branding and timeout policy.

**Required action:** Expose event/brand and kiosk settings via public config; use shared runtime values; use approved templates and dynamic year. Test anonymous and registered kiosk reset.

### H05  OTP policy and deployment defaults  |  P1

**Evidence:** backend/apps/visitors/otp_views.py:131–153, 207; backend/config/settings.py:182–209; docker-compose.yml:12–13, 41.

**Gap / impact:** Email claims five minutes regardless of configured expiry; registration cooldown uses literal 10. Compose supplies a known fallback DB password; README model label differs from settings default.

**Required action:** Derive OTP messaging from policy; require deployment secrets; document effective Gemini model and verify actual provider compatibility. SMTP host and dev URL defaults are acceptable when explicitly scoped.

### G10  Operational readiness and regression testing  |  P1

**Evidence:** backend/config/urls.py:55–61; docs/DEPLOYMENT_AND_OPERATIONS_RUNBOOK.md:102–148; scripts/{backup_db,verify_backup,restore_db}.py; frontend/package.json:9.

**Gap / impact:** Health endpoint is static; backup scripts and example cron exist but scheduled operation, protected storage and restore rehearsal are unverified. No frontend test files or test script found in the inspected frontend tree.

**Required action:** Separate liveness/readiness, set monitoring alerts and protected backups, run restore drill and add browser E2E for OTP, QR, chat, kiosk, staff access and exports.

## 8. Recommended implementation sequence

Gate A — security and truthful status

### G01–G04, H01. Remove default staff access, enforce identity and role checks, fix OTP delivery and replace fabricated health results. Verify negative authorization tests before public release.

Gate B — reliable consultation

### G05–G09, H02. Implement privacy operations, durable job processing, retrieval evaluation and controlled knowledge publication. Confirm user-approved research policy.

Gate C — configurable product experience

### H03–H05. Centralize catalogue, event branding and kiosk policy; validate dynamic admin settings and deployment configuration.

Gate D — production qualification

### G10. Run backend suite, frontend build/lint/E2E, PostgreSQL integration, multi-visitor isolation, five-day continuity and backup restore; document evidence and owner approval.

## 9. Validation and scope notes

This report identifies 15 actionable findings (10 feature/security gaps and 5 hardcoding findings, with H01–H05). Several overlap intentionally because security, configuration and user experience require separate acceptance checks. Fixed enum values, icons, CSS tokens, route names, seed records and legitimate test fixtures are not inherently defects and should not be removed indiscriminately.

The execution plan is the requirements baseline; some original requirements (mandatory registration and mobile OTP) may have been superseded by anonymous/QR and email-first access. Confirm these changes with the product owner rather than treating every divergence as a bug. No external research, dependency vulnerability scan, runtime penetration test or exhaustive hardcode inventory was performed. File references are relative to the archive root and line numbers identify reviewed evidence.

---

## 2. New epic E01 — Post-consultation email and transcript

**Goal:** After a registered visitor completes a consultation and logs out, automatically email their actual chat transcript to their verified email address, provided they have consented. No manual staff action is required.

**Trigger:** Explicit logout or End Consultation; inactivity timeout only if prior consent exists. Anonymous users and sessions without verified email or consent must not receive a report. Browser closure or network loss should be handled by server-side session expiry, not reliance on browser unload events.

### Implementation tickets

| ID | Priority | Deliverable |
|---|---|---|
| E01-01 | P0 | Verified recipient enforcement, explicit transcript consent, session ownership, immutable consent evidence |
| E01-02 | P1 | Idempotent session closure and durable transcript delivery job |
| E01-03 | P1 | Generate branded PDF containing actual visitor/assistant messages and optional clearly labeled AI summary |
| E01-04 | P1 | Configurable email/PDF template and dynamic session metadata |
| E01-05 | P1 | SMTP integration, bounded retry/backoff, terminal failures, staff delivery dashboard |
| E01-06 | P1 | Logout confirmation, inactivity closure, kiosk reset and privacy notice |

### Workflow and implementation contract

1. Registration collects visitor details and verifies email through the existing OTP flow. Capture explicit report-delivery consent (not preselected) and record its timestamp and version. Keep consultation access independent of email consent.
2. Persist messages against the correct consultation session. Retrieve only visitor-visible user/assistant messages in chronological order; exclude system prompts, internal tool output, secrets and other visitors' records.
3. On logout, atomically close the session and persist a durable outbox/job when eligible. Unique session/report-type key prevents duplicate jobs. Handle queued or in-flight AI answers using an explicit finalization policy; indicate omitted pending answers if necessary.
4. Immediately clear kiosk state and credentials; do not wait for PDF generation or SMTP. Return truthful queued/not-requested status, not 'sent'. Inactivity closure uses the same service and previously recorded consent.
5. Worker rechecks eligibility, builds the PDF from the finalized transcript and renders a template using approved branding and real data. Include visitor name, company if supplied, session date, actual duration, questions/answers, optional summary and recommendations supported by the conversation. Never fabricate recommendations. Escape HTML and sanitize file names.
6. Send only to the verified address associated with the closed session, never an arbitrary client-supplied recipient. Do not attach original uploaded documents by default. Include the document retention notice and actual expiry dates where applicable. Warn that the email copy cannot be recalled by later file deletion.
7. Track queued, processing, sent (provider accepted), failed, retry scheduled and bounced only when provider evidence exists. Retry transient failures with bounded backoff; handle uncertain SMTP outcomes without claiming exactly-once delivery. Staff resend must be authorized and audited. Do not log message bodies or sensitive attachments unnecessarily.

### Suggested data/API design (validate against current models)

- Extend session or consent records with report consent, verified recipient reference, consent time/version and closure reason/time. Add delivery/outbox record with session ID, unique idempotency key, status, attempt count, next attempt, provider message ID, sanitized error, sent time. Define retention for report files and delivery metadata separately.
- Extend existing session closure endpoint rather than introduce competing logout routes. Accept explicit consent choice where appropriate; derive recipient and session ownership server-side. Staff delivery status and retry endpoints require role checks. Names and routes are proposals, not verified existing API contracts.
- Inspect `backend/apps/sessions_app/`, `backend/apps/notifications/`, `backend/apps/conversations/`, `frontend/src/App.tsx`, `frontend/src/services/api.ts` and the consultation chat component. Confirm actual paths in repository; reuse existing PDF/email services and the durable worker from G06.

### UI / copy

Logout dialog: **End your consultation?** Show masked verified email; unchecked consent option “Email me my complete consultation report” unless already explicitly opted in. Actions: Send Report & Logout / Logout / Continue Consultation. For queued delivery: “Your consultation report has been queued for delivery.” On shared kiosks, clear chat, upload references, browser/session caches and identity on logout.

Email subject template: `Your consultation report — {{brand_name}}`. Body: thank visitor, provide actual session metadata, explain attached transcript, include document retention notice and configured support details. PDF attachment filename derived from session identifier/date, without unnecessary PII.

### Acceptance tests

- Verified consenting visitor receives one report with the exact session messages; two visitors never receive each other's data.
- Unverified, anonymous and non-consenting visitors receive no report. Consent withdrawal before dispatch cancels the queued job where possible.
- Repeated/concurrent logout and timeout produce one logical job. Worker crash/restart recovers durable jobs. SMTP failure does not block logout; retries and final failure are visible.
- Empty conversation, pending AI response, long transcript, Unicode/Tamil text and PDF generation failure handled gracefully.
- Kiosk reset occurs even if delivery fails; no previous visitor information is accessible.

## 3. New epic E02 — Temporary document storage and automatic deletion

**Goal:** Every visitor-uploaded document is private temporary storage, with automatic expiry five days (120 hours) after successful upload. Show the policy before upload and actual expiry afterward. This applies to visitor documents, not staff-published knowledge documents unless separately approved.

| ID | Priority | Deliverable |
|---|---|---|
| E02-01 | P0 | Temporary/private upload storage, owner/session binding, upload validation and malware scanning |
| E02-02 | P0 | Server-side five-day expiration and denial of expired access |
| E02-03 | P0 | Durable scheduled cleanup of original and derived data, retry and alerting |
| E02-04 | P0 | Visible pre-upload notice, per-file expiry and privacy enforcement |
| E02-05 | P1 | Authorized manual deletion and deletion audit |
| E02-06 | P1 | Configurable retention policy defaulting to five days; changes audited and reflected in UI |

### Storage and data model

Proposed metadata: `document_id`, `visitor_id` (nullable for anonymous sessions if supported), `session_id`, `original_filename`, `storage_key`, `content_type`, `size_bytes`, `uploaded_at`, `expires_at`, `storage_type`, `status`, `deleted_at`, `deletion_attempts`, `last_deletion_error`, `retention_policy_version`. Use UTC timestamps and derive display times in visitor timezone. Store expiry at upload completion using the effective server policy; do not reset it on logout, download or reopening. Retention changes apply to new uploads by default; never silently extend existing expiry.

Private object storage or protected filesystem; no publicly guessable URLs. Authorize upload/list/read/analysis/delete by visitor/session ownership and staff role where needed. Short-lived signed URLs must never outlive document expiry. Validate file size, type and content, reject dangerous archives or malformed inputs, quarantine pending scans, and keep untrusted document text separate from AI instructions. Do not expose storage credentials to frontend.

### Lifecycle and cleanup

1. Display the temporary storage notice before upload. Persist file and metadata only on successful validation; clean orphaned objects after partial failures.
2. AI analysis accesses only authorized, non-expired files. Record all derived artifacts: extracted text, OCR output, chunks/embeddings, thumbnails, cached copies, temporary processing files and external AI-provider file IDs if used.
3. Logout resets kiosk state but does not extend or shorten the five-day policy. Original files are not emailed by default.
4. At `expires_at`, deny new downloads, analysis and link issuance even if the cleanup worker is delayed. Cancel or safely terminate in-flight processing and prevent recreation of expired artifacts.
5. Run supervised scheduled cleanup at a documented cadence (proposed every five minutes); claim expired records safely across workers. Remove originals and all tracked derived copies, revoke access, retry failures with backoff and alert operators on overdue jobs. Mark deleted only after confirmed cleanup; audit metadata must not include document content.
6. Define deletion for provider copies, object versions, replicas and backups. If physical deletion within five days cannot be guaranteed for any storage or backup layer, disclose the actual retention and obtain owner approval before promising five-day deletion. Prefer storage architecture that meets the policy; ensure restores do not resurrect expired documents.
7. Manual deletion follows the same lifecycle and permission checks. Keep report/transcript retention separate: user-visible chat may include document-derived content, and already delivered emails cannot be revoked. Agree on redaction and retention policy before release.

### UI / copy

Before upload: “Your uploaded documents are stored temporarily and will be automatically deleted 5 days after upload.” Use effective policy value from API, not literal UI text. Show filename, actual size, scan/upload status, Temporary storage label, absolute expiry date/time, remaining duration and authorized delete action. Show Expired / Deleting / Deleted / Deletion failed where appropriate; never claim deletion before confirmed. Admin settings expose retention period default 5 days, manual deletion policy and audit visibility; required privacy notice and cleanup cannot be disabled while promising temporary storage. Policy changes require authorization and audit.

### Acceptance tests

- Fake-clock tests at upload time, 119h59m and 120h; access denied exactly at expiry, regardless of worker status. Test UTC/timezone and restart handling.
- Two visitors and anonymous sessions cannot read, analyze or delete another session's uploads. Expired signed URLs fail.
- Worker removes original, derivatives and provider references, handles partial failure and retry, is idempotent across concurrent workers, and does not delete active or staff knowledge files.
- Failed upload/scan leaves no accessible orphan; manual deletion revokes access immediately. Backup restore cannot reactivate expired data.
- UI shows actual server expiry and countdown, never fabricated timestamps. Email notice matches policy and contains no original file unless separately authorized.

## 4. Integrated delivery sequence

| Gate | Scope | Exit criteria |
|---|---|---|
| A | G01–G04, H01, E01-01 | No default credential, role/ownership enforcement, accurate OTP and real diagnostics; consent tests pass |
| B | G05, G06, E02-01–04 | Durable worker, privacy workflow, private uploads, expiry denial and deletion tests pass |
| C | E01-02–06, E02-05–06 | Verified transcript delivery, configurable templates, admin status, manual deletion and kiosk integration pass |
| D | G07–G09, H02–H05 | Grounded AI, governed knowledge, actual telemetry and dynamic catalogue/configuration |
| E | G10 and all regression tests | Full production qualification, security/dependency review, restore rehearsal and owner sign-off |

## 5. Definition of done / handback

- Provide changed-file inventory, migration list, configuration reference (no secrets), API contracts and screenshots of actual UI.
- Record backend unit/integration results, frontend build/lint/browser E2E, PostgreSQL tests, worker restart/concurrency tests, delivery failure tests and five-day simulated expiry tests. Include commands, exit codes and unresolved failures; do not describe unrun tests as passing.
- Demonstrate end-to-end registered visitor login → upload → consultation → logout → email queued → delivered → kiosk reset → expiry → physical deletion, plus anonymous/non-consenting cases and two-visitor isolation.
- Supply operational runbook for worker/scheduler, SMTP, alerting, retention, backups, retry, rollback and incident response. Explicitly record any provider/backup exceptions.
- Obtain owner decisions on mobile OTP policy, anonymous uploads, retention customization limits, transcript/report retention and research provider. Default to five-day visitor document policy; do not introduce unapproved retention extensions.
- Production remains NO-GO until P0 findings and privacy/security release requirements are verified and accepted. No code modification, runtime testing or deployment was performed in preparing this handover.
