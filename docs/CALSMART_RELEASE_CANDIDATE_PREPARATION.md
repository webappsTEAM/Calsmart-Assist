# Calsmart Assist — release candidate preparation (2026-12-07)

| Decision | Verdict |
|---|---|
| Local software completion | **ACCEPTED** |
| External UAT readiness | **READY** |
| Production release | **NO-GO**: owner actions, external gates and deployment prerequisites in §9–§12 |

This is preparation only. Nothing was committed, pushed, merged or deployed. No test suite was re-run, because no source file changed after the final verified run (§2). No live provider quota was used, and no email was sent. `VOICE_ENABLED` stays `false` by default.

Detail documents: `CALSMART_FINAL_OWNER_HANDOVER.md` (decisions, gates C/D/E), `CALSMART_FINAL_TEST_REPORT.md`, `CALSMART_FINAL_SECURITY_REPORT.md`, `CALSMART_DEPLOYMENT_RUNBOOK.md`, `CALSMART_ROLLBACK_RUNBOOK.md`, `CALSMART_MASTER_IMPLEMENTATION_TRACKER.md`.

## 1. Repository state

| Item | Value |
|---|---|
| Branch | `master` |
| HEAD | `9954a1fcdbb0451c7b1b3625168ed82a378aadfe` (`9954a1f`, 2026-12-06, message "hi") |
| Staged changes | none |
| Working tree | 35 modified tracked files, 37 new untracked files (including this report), 0 deleted |
| Diff size (tracked files) | 1,362 insertions, 244 deletions |

Git reports LF→CRLF conversion warnings for 5 files (`visual_comparison_planning.py`, `staff/views.py`, `cleanup_expired_documents.py`, `settings.py`, `e2e/voice.pw.ts`). They are cosmetic and do not affect behaviour.

## 2. Source matches the final verified state

The last source change (the readiness check in `config/urls.py` and `core/rate_limit.py`) came before the final backend image build, 2026-12-07 06:46 local time. The full SQLite and PostgreSQL suites finished after that, at 06:51 and later.

A modification-time check of every changed or new file outside `docs/` against the final backend image build log found none newer. The same check on `frontend/` files against the frontend image build log also found none newer. Only documentation changed afterwards.

The verified evidence therefore applies to this working tree unchanged:
- full backend suites: SQLite 454 tests (25 skipped), PostgreSQL 454 (6 skipped), final image offline 454 (32 skipped), all exit 0;
- CSP browser suites: Chrome + Firefox 16 passed, WebKit 8 passed;
- voice E2E 3 passed;
- Vitest 8, tsc, lint and build;
- `nginx -t`, `check`, `makemigrations --check` and `check --deploy`;
- npm audit and pip-audit clean.

See `CALSMART_FINAL_TEST_REPORT.md` §1–§2c.

Final local images (built on this workstation, not pushed): `calsmart-final-release` (backend, `sha256:89b9862a…`) and `calsmart-final-frontend`. Staging must rebuild from the committed tree, not reuse these.

## 3. File inventory

### 3.1 Modified (35)

| Area | Files |
|---|---|
| AI / staged turn / grounding / quota | `backend/apps/ai/service.py`, `backend/apps/ai/visual_comparison_planning.py` |
| Queue | `backend/apps/conversations/models.py`, `backend/apps/conversations/queue_service.py` |
| Reports / email | `backend/apps/notifications/report_ai_service.py`, `backend/apps/notifications/transcript_service.py` |
| Auth, sessions, OTP, privacy | `backend/apps/staff/auth_views.py`, `backend/apps/sessions_app/views.py`, `backend/apps/visitors/otp_views.py`, `backend/apps/visitors/privacy.py`, `backend/apps/visitors/views.py` |
| Staff / quota model and views | `backend/apps/staff/models.py`, `backend/apps/staff/views.py` |
| Retention | `backend/apps/uploads/lifecycle.py`, `backend/apps/uploads/management/commands/cleanup_expired_documents.py` |
| Expo | `backend/apps/expo/services.py` |
| Configuration | `backend/config/settings.py`, `backend/config/urls.py`, `backend/requirements.txt` (adds `redis>=5.0.0`) |
| Containers / edge | `docker-compose.yml` (proxy count, worker command path), `docker/nginx/nginx.conf` (CSP, `.mjs` MIME) |
| Existing tests | `backend/apps/conversations/test_queue_fencing.py`, `test_session_closure_race.py`, `tests.py`; `backend/apps/core/test_handover_gates.py`; `frontend/e2e/voice.pw.ts` |
| Frontend | `frontend/package-lock.json` (DOMPurify 3.5.1), `frontend/src/components/dashboard/CommandCenterApiUsage.tsx`, `CommandCenterEmails.tsx`, `ManageLimitModal.tsx`, `frontend/src/services/api.ts`, `frontend/src/types/index.ts` |
| Docs | `docs/CALSMART_FINAL_RELEASE_READINESS.md`, `docs/CALSMART_MASTER_IMPLEMENTATION_TRACKER.md`, `docs/CALSMART_VOICE_UAT_CHECKLIST.md` |

### 3.2 New (37)

| Area | Files |
|---|---|
| Application code | `backend/apps/ai/narrative_grounding.py`, `provider_quota.py`, `queue_metadata_planning.py`, `staged_generation.py`; `backend/apps/core/client_ip.py`, `rate_limit.py`; `backend/apps/visitors/coordination.py` |
| Migrations | `backend/apps/conversations/migrations/0005_queuedmessage_lease_fencing.py`, `backend/apps/staff/migrations/0008_aiquotareservation.py` |
| Test infrastructure (**required**: `settings.TEST_RUNNER` points to it) | `backend/config/test_runner.py`, `backend/apps/conversations/test_support.py` |
| Backend tests | `backend/apps/ai/test_narrative_grounding.py`, `test_provider_accounting.py`, `test_queue_metadata_planning.py`, `test_staged_generation.py`; `backend/apps/conversations/test_queue_leases.py`; `backend/apps/core/test_authorization_matrix.py`, `test_client_ip.py`, `test_provider_guard.py`, `test_rate_limit_redis.py`, `test_release_migrations.py`; `backend/apps/notifications/test_report_workflow.py`; `backend/apps/uploads/test_cleanup_command.py`, `test_retention_lifecycle.py`; `backend/apps/voice/test_voice_defaults.py` |
| Frontend tests | `frontend/e2e/csp.nginx.ts`, `frontend/playwright.nginx.config.ts`, `frontend/src/components/dashboard/ManageLimitModal.test.tsx` |
| Docs | `docs/CALSMART_DEPLOYMENT_RUNBOOK.md`, `CALSMART_FINAL_ARCHITECTURE.md`, `CALSMART_FINAL_OWNER_HANDOVER.md`, `CALSMART_FINAL_SECURITY_REPORT.md`, `CALSMART_FINAL_TEST_REPORT.md`, `CALSMART_IMPLEMENTATION_CONTINUATION.md`, `CALSMART_RELEASE_DEPLOYMENT_AND_ROLLBACK_RUNBOOK.md` (pointer), `CALSMART_ROLLBACK_RUNBOOK.md`, `CALSMART_RELEASE_CANDIDATE_PREPARATION.md` (this report) |

### 3.3 Deleted

None.

## 4. Database migrations

| Migration | Depends on | Operations | Data effect | Reversible |
|---|---|---|---|---|
| `conversations.0005_queuedmessage_lease_fencing` | `conversations.0004_queuedmessage_dead_lettered_at_and_more` | 3 × `AddField`: `lease_token` (default `''`), `fencing_generation` (default 0), `heartbeat_at` (null) | Additive; no rewrite of existing rows | Yes (`migrate conversations 0004` drops the columns) |
| `staff.0008_aiquotareservation` | `staff.0007_queueworkerheartbeat_kioskconfig_brand_name_and_more` | 1 × `CreateModel` `AiQuotaReservation` | New empty table; no backfill | Yes (`migrate staff 0007` drops the table and the admission history) |

These are the only two new migrations; `makemigrations --check` reports no further changes. Upgrade, reversal, reapplication and existing-row preservation (M01) were verified on isolated PostgreSQL 16. Workers must be stopped while migrating (deployment runbook §5).

## 5. Credential and sensitive-file scan

| Check | Result |
|---|---|
| Key formats in all 72 candidate files (Google `AIza…`, Groq `gsk_…`, `sk-…`, AWS `AKIA…`, GitHub `ghp_…`, Slack `xox…`, private-key blocks) | **None found** |
| Literal password/secret/token assignments outside tests and placeholders | **None found** |
| Sensitive file names among candidates (`.env`, keys, certificates, databases, logs, dumps) | **None** |
| Personal data | None. `support@caldimengg.in` appears as the existing default sender/support address (pre-existing company address) |
| Test-only credentials in candidates | Test fixtures only (e.g. staff passwords in test cases); the local test database password is not written into any candidate file |
| `.env`, `backend/.env` | Present locally, **git-ignored**, not candidates. They contain real provider keys; never add them |
| Tracked `.env.example` | All secret fields are placeholders or empty (checked without printing values) |
| `.env.production.example` | Placeholders only, but **git-ignored** (matches `.env.*`) and out of date (§7.2) |
| `docker-compose.yml` fallback `POSTGRES_PASSWORD:-caldim_secret` | Pre-existing (in HEAD). A known default: **production must set `POSTGRES_PASSWORD`** (owner action O9) |

## 6. Files that must not enter the release

All of the following are already excluded by `.gitignore` or `frontend/.gitignore`; none is a candidate:
- secrets: `.env`, `backend/.env`;
- local data: `backend/db.sqlite3`, `backend/media/`, `backend/private_media/`, `backups/`;
- logs: `backend/logs/`;
- environments and dependencies: `backend/venv/`, `frontend/node_modules/`;
- caches: `backend/.pytest_cache/`, every `__pycache__/`;
- generated output: `frontend/dist/`, `frontend/test-results/`;
- local agent settings: `.claude/`.

Also excluded, outside the repository: the session scratchpad (logs, scratch nginx config, audit venv) and the local Docker images `calsmart-final-*` and `calsmart-*-check`.

Rule for the commit: stage files **by explicit path** (§11), never `git add -A` or `git add .`.

## 7. Production environment variables

### 7.1 Required or decision-bearing (read by `backend/config/settings.py`)

| Variable | Production value | Enforced at start |
|---|---|---|
| `DJANGO_ENV` | `production` | — |
| `DEBUG` | `False` | — |
| `SECRET_KEY` | long random value (secret store) | Yes: mandatory when not in debug |
| `ALLOWED_HOSTS` | real host names | Yes: wildcard or empty is refused |
| `CSRF_TRUSTED_ORIGINS`, `CORS_ALLOWED_ORIGINS` | `https://<host>` | — |
| `CORS_ALLOW_ALL_ORIGINS` | `False` | Yes: `True` is refused in production |
| `DATABASE_URL` | PostgreSQL | Yes: PostgreSQL is required in production |
| `REDIS_URL` | `redis://redis:6379/0` (compose) or `rediss://user:pass@…` | Yes: production refuses to start without Redis |
| `RATE_LIMIT_BACKEND` | unset (resolves to `redis`) | `local` is refused in production |
| `RATE_LIMIT_REDIS_URL`, `RATE_LIMIT_KEY_PREFIX`, `RATE_LIMIT_REDIS_TIMEOUT` | unset / `calsmart:rl` / `0.5` | — |
| `STAFF_LOGIN_MAX_FAILURES`, `STAFF_LOGIN_WINDOW_SECONDS` | 10 / 900 unless the owner decides otherwise | — |
| `TRUSTED_PROXY_COUNT` | `1` with the bundled nginx (set in compose); `2` behind an external load balancer | — |
| `SECURE_SSL_REDIRECT` | `True` once HTTPS is in front | — |
| `SECURE_PROXY_SSL_HEADER_ENABLED` | `True` only if the proxy overwrites `X-Forwarded-Proto` | — |
| `SECURE_HSTS_SECONDS` | start at 3600, raise to 31536000 after verification | — |
| `SECURE_HSTS_INCLUDE_SUBDOMAINS`, `SECURE_HSTS_PRELOAD` | `False` unless the domain owner decides otherwise | — |
| `SESSION_COOKIE_SECURE`, `CSRF_COOKIE_SECURE` | `True` (the default with `DEBUG=False`) | — |
| `QUEUE_EXECUTION_MODE`, `QUEUE_LEASE_SECONDS`, `QUEUE_HEARTBEAT_SECONDS` | `leased` / 120 / 40 on web and every worker | — |
| `BACKGROUND_WORKER_MODE` | `external` on the worker (set in compose) | — |
| `EMAIL_BACKEND`, `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_USE_TLS`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `DEFAULT_FROM_EMAIL` | approved mailbox (secret store) | — |
| `GEMINI_API_KEY`, `GEMINI_MODEL` | approved key (secret store) | — |
| `OTP_PROVIDER`, `OTP_SMS_PROVIDER`, `OTP_SMS_WEBHOOK_URL`, `OTP_EXPIRY_SECONDS`, `OTP_MAX_ATTEMPTS`, `OTP_RESEND_COOLDOWN_SECONDS` | owner decision | — |
| `VOICE_ENABLED` | unset / `false` | Voice remains off; `GROQ_API_KEY` alone does not enable it |
| `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB` (compose) | strong, unique values | **Not enforced**: the compose fallback is a known default (O9) |

Not environment variables: the OTP request limit (30 per 600 s), the anonymous-session limit (15 per 60 s) and the hourly active cap (30) are code defaults. Changing them needs a settings change and a rebuild. The deployment runbook §2 was corrected to say so, and its secret-key variable name was corrected from `DJANGO_SECRET_KEY` to `SECRET_KEY`.

### 7.2 Example-file gaps (documentation only; no runtime effect)

- `.env.example` (tracked) lacks the variables added by this release: `REDIS`/`RATE_LIMIT_*` (except `REDIS_URL`), `STAFF_LOGIN_*`, `TRUSTED_PROXY_COUNT`, `SECURE_HSTS_*`, `SECURE_PROXY_SSL_HEADER_ENABLED`, `QUEUE_EXECUTION_MODE`, `QUEUE_LEASE_SECONDS`, `QUEUE_HEARTBEAT_SECONDS` and `EMAIL_BACKEND`.
- `.env.production.example` is git-ignored. It also uses names the code does not read (`STAFF_ACCESS_TOKEN`, `OTP_COOLDOWN_SECONDS`, `OTP_EXPIRATION_SECONDS`, `SESSION_COOKIE_AGE`, `POSTGRES_HOST`/`PORT`, `APP_LOG_FILE`, `ERROR_LOG_FILE`, `LOG_LEVEL`) and misses `DJANGO_ENV`, `REDIS`-dependent settings, `TRUSTED_PROXY_COUNT`, `SECURE_*` and `VOICE_ENABLED`.
- Decision O10: either update `.env.example` with placeholder lines for the new variables before the commit, or rely on §7.1 and deployment runbook §2. Neither file was changed in this preparation.

## 8. Staging configuration checklist

Staging must mirror production topology and use **staging-only** credentials, database and mailbox.

| Component | Checklist |
|---|---|
| Build | Build both images from the release commit (`docker compose build backend worker frontend`); record the commit hash and image digests; do not reuse workstation images |
| PostgreSQL 16 | Dedicated staging database; strong `POSTGRES_PASSWORD`; `DATABASE_URL` set; backup taken and **restore verified** before migrating; `migrate` applies exactly `conversations.0005` and `staff.0008`; `makemigrations --check` clean |
| Redis 7 | Private network only (no published port); `REDIS_URL` set; ACL user and `rediss://` if it is not on a private network; `redis-cli ping` healthy; Lua scripting permitted; memory/client monitoring in place |
| nginx | Final `docker/nginx/nginx.conf`; TLS topology chosen (runbook §3); `nginx -t` ok; HTTPS responses carry `Content-Security-Policy`, `X-Frame-Options DENY`, `nosniff`, `Referrer-Policy`, `Permissions-Policy`; `/assets/*.mjs` → `application/javascript`; only one CSP header (no CDN/LB duplicate) |
| Gunicorn (backend) | 3 workers (image default); `expose` only (no published port); `TRUSTED_PROXY_COUNT` matches the topology; readiness `/api/v1/health/ready/` 200 with database and `rate_limit_store` reachable; liveness `/api/v1/health/live/` |
| Background worker | Exactly one worker; `python manage.py run_background_worker` (fixed compose command); `QUEUE_EXECUTION_MODE` identical to web; log shows `Started CALDIM durable background worker`; heartbeat visible in the staff console |
| Document cleanup | Runs inside the worker every 300 s; `cleanup_expired_documents --dry-run` exit 0; a test upload expires after 120 h (or on a staging-shortened test) and is physically deleted |
| Report dispatch recovery | `recover_stale_report_jobs` runs each dispatch cycle; staff can see transcript jobs; the outcome-unknown resend asks for confirmation (runbook §6) |
| SMTP | Approved staging mailbox and sender; SPF/DKIM/DMARC for the sending domain; send only to owner-approved test recipients |
| AI providers | Staging Gemini key with an explicit quota budget approved by the owner; `ApiLimitConfig` (`gemini`, `global`) set to staging values before any live call; `VOICE_ENABLED=false` (Groq/TTS only during the separate, approved voice UAT) |
| Security settings | `DEBUG=False`, `DJANGO_ENV=production`, `SECURE_SSL_REDIRECT=True`, HSTS low (3600) initially, subdomains/preload off; `check --deploy` shows only W005/W021 |
| Accounts | Staff admin created with `seed_staff_user` and a password handled only by the owner; no shared credentials |
| Regression on staging | PostgreSQL suite from the release commit; `CALSMART_NGINX_URL=https://<staging-host> npx playwright test -c playwright.nginx.config.ts` (Chrome, Firefox, WebKit); voice E2E; health and rate-limit probes (runbook §8) |

## 9. External UAT checklist (every remaining gate)

Mark each item PASS / FAIL with evidence (date, tester, environment, screenshot or log reference).

### C — external verification

| Gate | Steps | Pass criterion |
|---|---|---|
| C1 Live Gemini | With the owner-approved budget: run representative consultations (product, general, report, charts/diagrams); watch `ApiUsageLog` and `AiQuotaReservation`; force a session-limit refusal with a low staging `per_session_limit` | Correct answers; grounding notes where expected; usage recorded; reservations settle (none stuck `reserved`); refusals show the controlled message without a provider call |
| C2 Real SMTP | Send OTP and consultation reports to approved test mailboxes; check headers; test a bounce address | Delivered; SPF/DKIM/DMARC pass; bounce recorded; no duplicate sends; outcome-unknown procedure rehearsed once |
| C3 Voice (separate approval) | `CALSMART_VOICE_UAT_CHECKLIST.md` on physical kiosk microphone/speaker, Chrome, Firefox, Safari macOS, Safari iOS/iPadOS; Groq STT and Google TTS with approved keys | All checklist rows pass; otherwise voice stays disabled (it remains off for release regardless until approved) |
| C4 Penetration test | Independent tester against staging: auth, session, IDOR, uploads, OTP and login brute force, CSP/XSS, headers, rate limits behind the real proxy | No open high/critical findings; medium findings triaged by the owner |
| C5 Staging HTTPS and headers | Certificate valid; HTTP redirects to HTTPS; HSTS present (low value first); CSP and the other headers present once; the CSP suite passes on staging | All pass; then raise HSTS to 31536000 |

### D — administrator data and configuration

| Gate | Steps | Pass criterion |
|---|---|---|
| D1 DATA-01 | Administrator reviews the 56 capability records (`CALSMART_PRODUCT_CAPABILITY_EVIDENCE_REVIEW.md`) and approves, corrects or rejects each | Every record has a recorded decision; only approved evidence is customer-visible |
| D2 AI quota values | Owner sets `total_quota`, `token_quota`, `per_session_limit` and `per_visitor_limit` for `gemini` and `global` | Values recorded in the release record and applied in production before go-live |
| D3 Rate-limit values | Owner confirms `STAFF_LOGIN_MAX_FAILURES`/`WINDOW` and the code-default OTP/anonymous limits for the kiosk network (many visitors share one public IP) | Confirmed, or a settings change requested before the commit |

### E — deployment prerequisites

| Gate | Steps | Pass criterion |
|---|---|---|
| E1 TLS, proxy and Redis | Choose TLS at nginx or at a load balancer; set `SECURE_*` and `TRUSTED_PROXY_COUNT` accordingly; provision production Redis (private or `rediss://` + ACL) | `check --deploy` W005/W021 only; forged `X-Forwarded-For` ignored behind the real proxy; readiness reports Redis |
| E2 Backup and restore | PostgreSQL dump plus the `backend_media` volume; restore into an empty instance; verify row counts and that a document opens | Restore verified and timed; procedure signed off |
| E3 Staging run and load test | §8 regression on staging; a load test at expected expo concurrency (kiosks × visitors) | All pass; latency and error rates within owner targets; no Redis or database saturation |
| E4 Rollback rehearsal | Rollback runbook A (mode switch), C (image rollback without schema reversal), D (restore), E (CSP report-only switch, Redis outage) | Each rehearsed on staging with a recorded result |
| E5 Coordinated worker rollout | Stop every worker, migrate, start web, start one `leased` worker | No mixed `locked`/`leased` workers; queue drains |
| E6 Owner release approval | Owner reviews §12 and every gate above | Written approval; voice stays off |

## 10. Rollback and database backup checklist

Before deployment:
- [ ] Record the currently deployed commit and image digests (rollback target).
- [ ] Stop all queue workers.
- [ ] `pg_dump` (custom format) of the production database, named with date and commit; checksum recorded.
- [ ] Archive the `backend_media` volume (documents and reports) at the same time.
- [ ] Restore both into an empty staging instance and verify (row counts, open one document, a staff login) — **mandatory**, not optional.
- [ ] Store backups off-host with access restricted to operators.
- [ ] Note that Redis needs no backup (losing it only resets rate-limit windows and the cache).

Rollback paths (smallest first; detail in `CALSMART_ROLLBACK_RUNBOOK.md`):

| Trigger | Path | Schema change |
|---|---|---|
| Queue lease problems | A: `QUEUE_EXECUTION_MODE=locked` on web and all workers, restart together | None |
| AI limits refusing legitimate traffic | B: raise or disable the `ApiLimitConfig` value; never delete `AiQuotaReservation` rows | None |
| Application defect | C: redeploy previous images; additive migrations may stay | None normally; reversal (`migrate staff 0007`, `migrate conversations 0004`) only with owner approval |
| CSP breaks a page | E: switch the header to `Content-Security-Policy-Report-Only` in nginx, redeploy the frontend only | None |
| Redis outage | E: restore Redis; never set `RATE_LIMIT_BACKEND=local` in production | None |
| Data corruption | D: restore the verified backup (loses writes after it) with owner approval | Restore |

After any rollback, check readiness, the queue state, any stuck `reserved` reservations, and the worker log.

## 11. Proposed release commit (NOT created)

Branch: create a release branch from `master`, for example `release/calsmart-rc1`, rather than committing on `master` directly. Stage by explicit path only:

```
git switch -c release/calsmart-rc1
git add backend/apps/ai/service.py backend/apps/ai/visual_comparison_planning.py backend/apps/ai/narrative_grounding.py backend/apps/ai/provider_quota.py backend/apps/ai/queue_metadata_planning.py backend/apps/ai/staged_generation.py backend/apps/ai/test_narrative_grounding.py backend/apps/ai/test_provider_accounting.py backend/apps/ai/test_queue_metadata_planning.py backend/apps/ai/test_staged_generation.py
git add backend/apps/conversations/models.py backend/apps/conversations/queue_service.py backend/apps/conversations/migrations/0005_queuedmessage_lease_fencing.py backend/apps/conversations/test_queue_fencing.py backend/apps/conversations/test_session_closure_race.py backend/apps/conversations/tests.py backend/apps/conversations/test_queue_leases.py backend/apps/conversations/test_support.py
git add backend/apps/core/client_ip.py backend/apps/core/rate_limit.py backend/apps/core/test_authorization_matrix.py backend/apps/core/test_client_ip.py backend/apps/core/test_provider_guard.py backend/apps/core/test_rate_limit_redis.py backend/apps/core/test_release_migrations.py backend/apps/core/test_handover_gates.py
git add backend/apps/expo/services.py backend/apps/notifications/report_ai_service.py backend/apps/notifications/transcript_service.py backend/apps/notifications/test_report_workflow.py backend/apps/sessions_app/views.py
git add backend/apps/staff/auth_views.py backend/apps/staff/models.py backend/apps/staff/views.py backend/apps/staff/migrations/0008_aiquotareservation.py
git add backend/apps/uploads/lifecycle.py backend/apps/uploads/management/commands/cleanup_expired_documents.py backend/apps/uploads/test_cleanup_command.py backend/apps/uploads/test_retention_lifecycle.py
git add backend/apps/visitors/otp_views.py backend/apps/visitors/privacy.py backend/apps/visitors/views.py backend/apps/visitors/coordination.py backend/apps/voice/test_voice_defaults.py
git add backend/config/settings.py backend/config/urls.py backend/config/test_runner.py backend/requirements.txt docker-compose.yml docker/nginx/nginx.conf
git add frontend/package-lock.json frontend/e2e/voice.pw.ts frontend/e2e/csp.nginx.ts frontend/playwright.nginx.config.ts frontend/src/components/dashboard/CommandCenterApiUsage.tsx frontend/src/components/dashboard/CommandCenterEmails.tsx frontend/src/components/dashboard/ManageLimitModal.tsx frontend/src/components/dashboard/ManageLimitModal.test.tsx frontend/src/services/api.ts frontend/src/types/index.ts
git add docs/CALSMART_FINAL_RELEASE_READINESS.md docs/CALSMART_MASTER_IMPLEMENTATION_TRACKER.md docs/CALSMART_VOICE_UAT_CHECKLIST.md docs/CALSMART_DEPLOYMENT_RUNBOOK.md docs/CALSMART_FINAL_ARCHITECTURE.md docs/CALSMART_FINAL_OWNER_HANDOVER.md docs/CALSMART_FINAL_SECURITY_REPORT.md docs/CALSMART_FINAL_TEST_REPORT.md docs/CALSMART_IMPLEMENTATION_CONTINUATION.md docs/CALSMART_RELEASE_DEPLOYMENT_AND_ROLLBACK_RUNBOOK.md docs/CALSMART_ROLLBACK_RUNBOOK.md docs/CALSMART_RELEASE_CANDIDATE_PREPARATION.md
git status --short          # expect: nothing left unstaged except intentionally excluded files; no .env, dist, logs, media, venv
git diff --cached --stat    # expect 72 files
```

Proposed commit message:

```
Calsmart Assist release candidate 1 (staging/UAT only; production NO-GO)

Staged AI turn pipeline and leased queue:
- write-free staged generation, commit-time revalidation, atomic fenced
  persistence, renewable database-time leases with stale-worker fencing
  (QUEUE_EXECUTION_MODE=leased; locked is the rollback mode)
- migration conversations.0005 (additive lease/fencing columns)

Grounding and reports:
- controlled narrative and report grounding boundary
- reports aggregate every session conversation; outcome-unknown SMTP
  dispatches are never auto-resent and need audited staff confirmation

Provider admission and accounting:
- atomic per-session, per-visitor, global and token limits with an
  admission ledger (migration staff.0008 AiQuotaReservation)
- admin UI saves the token budget and labels unenforced fields
  (daily budget, thresholds, alert toggle, SMTP/OTP rows) as recorded only

Security:
- shared, atomic, fail-closed Redis rate limits for staff login, OTP
  request and anonymous sessions; production requires Redis; readiness
  reports the rate-limit store
- atomic OTP verification attempt claim
- trusted-proxy client IP (TRUSTED_PROXY_COUNT); HSTS / proxy SSL header
  switches (off by default)
- enforced Content-Security-Policy in nginx; .mjs served as JavaScript
  (fixes pdf.js previews on the nginx build)

Retention and operations:
- five-day document lifecycle with stale-deletion recovery and dry run
- compose worker command path fixed (python manage.py run_background_worker)

Tests and docs:
- fail-closed test runner, acceptance suites (B1 Redis, B2 CSP browser,
  quota, queue leases, grounding, reports, retention, authorization)
- final handover, test, security, architecture, deployment and rollback docs

Verified locally: SQLite/PostgreSQL 454 tests each, container 454 (offline),
Chrome/Firefox/WebKit CSP suites, voice E2E, check --deploy, audits clean.
VOICE_ENABLED remains false by default. Not deployed.

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
```

The previous four commits on `master` include the message "hi". The owner may want the release commit or tag to be the reference point for staging (O2).

## 12. Outstanding owner approvals and actions

| # | Owner action | Blocks |
|---|---|---|
| O1 | Authorize creating the release branch and commit (§11), and say whether to push it | Staging build from a known commit |
| O2 | Choose the release reference (branch name, tag such as `calsmart-rc1`) | Traceability |
| O3 | Provide the staging environment: host, DNS, certificate, PostgreSQL, Redis, secret store | E1, E3, C5 |
| O4 | Approve a capped Gemini budget for staging UAT and set staging `ApiLimitConfig` values | C1 |
| O5 | Approve a staging mailbox, sender domain records and test recipients | C2 |
| O6 | Decide whether voice UAT happens now (separate approval, devices, Groq/Google keys); otherwise voice stays off | C3 |
| O7 | Commission the independent penetration test | C4 |
| O8 | Assign the administrator for DATA-01 and confirm production quota and rate-limit values | D1–D3 |
| O9 | Set a strong production `POSTGRES_PASSWORD` (the compose fallback is a known default) and keep every secret only in the secret store | E1 |
| O10 | Decide whether `.env.example` gets placeholder lines for the new variables before the commit (§7.2) | Documentation completeness |
| O11 | Decide HSTS includeSubDomains/preload (domain owner); default off | C5 |
| O12 | Approve the backup/restore procedure, the rollback rehearsal and the maintenance window | E2, E4, E5 |
| O13 | Give the final written production release approval after C, D and E are closed | E6 / production |

Optional housekeeping (not a release item): earlier sessions left five local Docker images (`calsmart-*-check`, about 7.6 GB). The C: drive has about 5 GB free. Delete them only if the owner wishes.
