# Calsmart Assist — final owner handover (2026-12-07)

## Decisions

| Decision | Verdict |
|---|---|
| **LOCAL SOFTWARE COMPLETION** | **COMPLETE.** Every locally implementable requirement is implemented and verified, including the last two hardening items: B1, the shared Redis rate limit, and B2, the enforced CSP (§B). No known locally fixable defect remains open. |
| **EXTERNAL UAT READINESS** | **READY.** The build is ready for owner, external and staging UAT. The rebuilt backend and frontend images pass the full suites, the browser suites and the deployment checks. UAT itself (§C) has not been performed. |
| **PRODUCTION RELEASE** | **NO-GO.** External verification (§C), administrator data review (§D) and deployment prerequisites (§E) are outstanding. Production may not go live until every row in §C–E is closed and the owner approves. |

Nothing was committed, pushed, merged or deployed. No live provider quota was used, and no real email was sent. No production data was touched. Voice remains disabled by default. All changes are uncommitted on `master` (base `9954a1f`).

Detail documents:
- `CALSMART_FINAL_ARCHITECTURE.md`
- `CALSMART_FINAL_TEST_REPORT.md`
- `CALSMART_FINAL_SECURITY_REPORT.md`
- `CALSMART_DEPLOYMENT_RUNBOOK.md`
- `CALSMART_ROLLBACK_RUNBOOK.md`
- `CALSMART_VOICE_UAT_CHECKLIST.md`
- History: `CALSMART_MASTER_IMPLEMENTATION_TRACKER.md`

## A. Completed and verified

| Requirement | Status | Source | Test evidence | Limitation | Next action |
|---|---|---|---|---|---|
| STG-01..13 / ARCH-01..04 staged turn, leases, fencing | ACCEPTED | `service.py`, `staged_generation.py`, `queue_service.py`, planners | Matrices in the architecture doc; PostgreSQL P01–P07 | The benchmark is synthetic | — |
| Queue performance | ACCEPTED (synthetic) | leased queue | `test_p02`: 8.9–28.3 ms enqueue vs ~1,587 ms legacy | **Not** an AI latency improvement | Load test (E3) |
| STG-02A / 02B grounding | ACCEPTED (logic) | `capability_validation.py`, `narrative_grounding.py`, `report_ai_service.py` | 12 + 22 tests, mutation-checked | Production evidence awaits DATA-01 | D |
| Gemini admission and accounting | ACCEPTED | `provider_quota.py`, `AiQuotaReservation` | Q01–Q13, Q12b, PostgreSQL pq01–pq03 | In-flight calls can exceed `token_quota` by their own usage | Set values (D) |
| Quota acceptance check (Task 3) | ACCEPTED | `provider_quota.py`, `ManageLimitModal.tsx`, `CommandCenterApiUsage.tsx` | §B3 | `daily_budget_usd`, thresholds and the alert toggle are recorded only (documented, labelled in the UI) | — |
| Report / email workflow (mocked delivery) | ACCEPTED | `transcript_service.py` | W01–W11 | locmem only | Real SMTP (C) |
| Five-day retention | ACCEPTED | `uploads/lifecycle.py`, worker | T01–T10; dry run in the final container | — | — |
| Migrations 0005 / 0008 | ACCEPTED | additive | Isolated PostgreSQL reverse/reapply, M01 | Rollback rehearsal on staging pending | E4 |
| Authorization / session security | ACCEPTED (automated) | permissions, views | S01–S06, gate tests | Not a penetration test | C |
| Client-IP trust | ACCEPTED | `core/client_ip.py` | P01–P04; forged `X-Forwarded-For` ignored through the real nginx | Correct `TRUSTED_PROXY_COUNT` per topology | E1 |
| **B1 shared rate limiting** | ACCEPTED | `core/rate_limit.py` | `test_rate_limit_redis` (18 tests: B1 t01–t10, t12, OTP-verify race, readiness) on an isolated Redis; cross-worker live check (§B1) | Redis is a hard dependency (fails closed) | Provision Redis (E1) |
| **B2 enforced CSP** | ACCEPTED | `docker/nginx/nginx.conf` | `e2e/csp.nginx.ts` (B2 T01–T11) on Chrome, Firefox and WebKit against the nginx-served build; header-conflict and image checks (§B2) | `style-src 'unsafe-inline'` (Mermaid) | Verify the header on staging (C) |
| Readiness check | ACCEPTED | `config/urls.py` | Reports `rate_limit_store`; 503 while Redis is down | — | Wire the orchestrator to `/health/ready/` |
| TLS settings | ACCEPTED (config) | `settings.py` | `check --deploy` with the production env: only W005/W021 | W005/W021 are owner decisions (no automatic preload or subdomains) | E1 |
| Voice defaults | ACCEPTED | `apps/voice` | V01–V04; ffmpeg decode in the container | Device/provider UAT | C |
| Browser: Chrome desktop/mobile, Firefox; WebKit | ACCEPTED | `e2e/voice.pw.ts`, `e2e/csp.nginx.ts` | Voice 3 passed; CSP 16 + 8 passed | WebKit voice: fallback only; Safari recording unverified | C |
| Containers | ACCEPTED | `docker/`, `docker-compose.yml` | Final images rebuilt; offline suite 454 OK; live stack verified | Compose worker path bug fixed (§B4) | — |
| Dependencies | ACCEPTED | lockfiles | pip-audit clean; npm audit 0 | — | — |
| Full suites | PASS | — | SQLite 454 (25 skipped), PostgreSQL 454 (6 skipped), container 454 (32 skipped), all exit 0; skips explained in the test report | — | — |

## B. Completed in this closure (2026-12-07)

### B1 — distributed, atomic, fail-closed rate limiting

- `apps/core/rate_limit.py`: an atomic Redis Lua check-and-increment across several keys (all or nothing), with a window set on first use, TTL repair, a refund that never goes below zero, and hashed keys.
- Used by staff login (per account and per address; a success resets the account and refunds the address), OTP request (per address) and anonymous session creation (per address, after the database active-session cap).
- OTP verification now claims an attempt atomically in the database (`otp_attempts < max` conditional update) before checking the code.
- Production refuses to start without Redis, and `RATE_LIMIT_BACKEND=local` is refused in production. An unreachable Redis gives `503 rate_limit_unavailable` (never unlimited), and readiness reports it.
- `CACHES` uses Redis when `REDIS_URL` is set. `redis>=5.0.0` was added to `requirements.txt`.
- Live check against the rebuilt image, through nginx and 3 gunicorn workers:
  - one account with 13 different forged `X-Forwarded-For` values gave 10 × 401, then 429;
  - OTP gave 30 accepted, then 429;
  - with Redis stopped, login and OTP returned 503 and readiness 503;
  - after Redis restarted they recovered with no restart needed.

### B2 — enforced Content-Security-Policy

- Report-only phase first, against the nginx-served production build. The violations found were inline styles from Mermaid and charts, `blob:` images (document preview) and `blob:` media (audio). There were no script, eval, connect, font or worker violations.
- The report-only phase also exposed a real production defect: nginx served `.mjs` as `application/octet-stream` with `nosniff`, so the pdf.js worker failed and PDF previews broke. Fixed with `types { application/javascript mjs; }`.
- Enforced policy (nginx only; Django sends none):
  ```
  default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' blob:; font-src 'self'; connect-src 'self'; media-src 'self' blob:; worker-src 'self'; frame-src 'none'; object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'
  ```
  The only relaxation is `style-src 'unsafe-inline'`, documented in deployment runbook §9.
- Verified on Chrome, Firefox and WebKit with zero violations across the real app workflows:
  - a real chat turn through the worker;
  - charts, Mermaid diagrams and sanitized Markdown;
  - blob audio;
  - upload, authenticated preview, PDF preview and download.

  Injected inline scripts, `onerror` handlers and external scripts are blocked, and framing is blocked.

### B3 — quota acceptance check

| Limit | Enforced? | Evidence |
|---|---|---|
| Global request quota (`global` and `gemini` `total_quota`) | Yes, with in-flight and uncertain reservations counted | Q-series, pq01–pq03 |
| Per visitor (rolling 24 h), per session | Yes (Gemini row) | Q-series |
| Token quota | Yes (Gemini row); in-flight calls can overshoot by their own usage | Q-series |
| Concurrency | Yes: admission under the row lock (PostgreSQL) | pq01–pq03 |
| Retries / regenerations | Each counts as a generation | Q-series |
| Unknown outcomes | Counted as `uncertain`, never refunded | Q12b |
| Rollback (no provider call) | Released | Q-series |
| Ownership loss (fenced worker) | Lease fencing; no duplicate persistence | queue lease tests |

Defects found and fixed:
- The API-limits modal showed an editable "Token Budget" field but never sent it, so an admin's token limit was silently discarded. It is now sent; unit test added.
- Several UI texts implied enforcement that does not exist:
  - a "Daily Budget: active spend auditing";
  - warning and critical alerts that "auto-trigger";
  - "Email & dashboard alert notifications";
  - "enforceable" SMTP and OTP quotas.

  They now state the truth: `daily_budget_usd`, the thresholds and the alert toggle are recorded only, and SMTP/OTP rows are monitoring only (those endpoints are protected by the B1 rate limits). This is deliberately unsupported, not implemented: there is no spend metering or alert delivery in this release.

### B4 — container defects found during the rebuild

- `docker-compose.yml` started the worker with `python backend/manage.py`, but the image's working directory is `/app`, so the worker would exit at start. Fixed to `python manage.py run_background_worker` and verified running.
- The deployment runbook's migrate command had the same wrong path. Fixed.

## C. External verification (cannot be performed locally) — production gates

| Gate | Status | Next action |
|---|---|---|
| C1 Live Gemini behaviour and quota values under real traffic | NOT VERIFIED | Authorized quota test on staging |
| C2 Real SMTP delivery, bounces, SPF/DKIM/DMARC | NOT VERIFIED | Approved mailbox on staging |
| C3 Physical microphone/speaker, Groq STT, Google TTS, Safari/iOS recording | NOT VERIFIED | `CALSMART_VOICE_UAT_CHECKLIST.md` (voice stays off until then) |
| C4 Independent penetration test | NOT PERFORMED | Third-party test on staging |
| C5 Staging HTTPS, HSTS and header verification (CSP, frame, nosniff) through the real TLS topology | NOT PERFORMED | After E1 |

## D. Administrator data and configuration

| Gate | Status | Next action |
|---|---|---|
| D1 DATA-01: 56 local capability records | NOT REVIEWED | Administrator review (`CALSMART_PRODUCT_CAPABILITY_EVIDENCE_REVIEW.md`). There is no automatic approval, by design |
| D2 `ApiLimitConfig` production values (defaults: session 25, visitor 50, total 100,000, tokens 1,000,000) | NOT CONFIRMED | Owner sets them |
| D3 Rate-limit values for the kiosk network: `STAFF_LOGIN_*` (environment) and the OTP/anonymous-session limits (code defaults; a change needs a build) | NOT CONFIRMED | Owner confirms (deployment runbook §2) |

## E. Deployment prerequisites

| Gate | Item | Next action |
|---|---|---|
| E1 | TLS topology and certificate; `SECURE_*` env; `TRUSTED_PROXY_COUNT`; production Redis (auth/TLS if not on a private network) | Deployment runbook §2, §3, §8 |
| E2 | Backup with verified restore (PostgreSQL plus `backend_media`) | Operations runbook §4 |
| E3 | Staging run of this exact build (PostgreSQL suite, browsers, CSP suite, load test) | Staging |
| E4 | Rollback rehearsal A/C/D/E | Rollback runbook |
| E5 | Coordinated worker rollout (all `leased`) | Deployment runbook §5 |
| E6 | Owner release approval; voice stays off | Owner |
