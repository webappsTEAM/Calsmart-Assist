# Calsmart release — deployment runbook (prepared, NOT executed)

Status: **prepared only.** No deployment, migration rollout, commit, push or merge has been performed. Production is **NO-GO** until every gate in `CALSMART_FINAL_OWNER_HANDOVER.md` §C–E is closed and the owner approves the release.

Scope: this runbook covers only what this release changes. Backups, logging and incident response are in `DEPLOYMENT_AND_OPERATIONS_RUNBOOK.md`. Rollback is in `CALSMART_ROLLBACK_RUNBOOK.md`.

## 1. What this release changes operationally

| Change | Operational effect |
|---|---|
| Migration `conversations.0005_queuedmessage_lease_fencing` | Additive: `lease_token` (default `''`), `fencing_generation` (default 0), `heartbeat_at` (null). No data rewrite. |
| Migration `staff.0008_aiquotareservation` | New table `staff_aiquotareservation` (admission ledger). No backfill: admission starts from the recorded `ApiLimitConfig` usage. |
| `QUEUE_EXECUTION_MODE` (default `leased`) | Workers generate outside database transactions under renewable database-time leases with fencing. `locked` is the rollback mode. |
| `QUEUE_LEASE_SECONDS` (120), `QUEUE_HEARTBEAT_SECONDS` (lease/3) | Lease length and heartbeat interval; heartbeat must stay well below the lease. |
| AI admission control | Every provider-backed generation reserves a slot under the Gemini `ApiLimitConfig` row lock. The following limits are now **enforced**: `per_session_limit`, `per_visitor_limit` (rolling 24 h), `total_quota` (Gemini and global, counting outstanding reservations), Gemini `token_quota`. `0` (or less) disables a limit. Defaults: session 25, visitor 50, total 100,000, tokens 1,000,000. **Review the values before deploying** (`/api/v1/dashboard/api-limits/`). |
| Narrative grounding (STG-02B) | Non-product replies and report prose cannot carry product statements, including unnamed restatements of product documentation. Visitors may see the controlled product note more often. |
| Report jobs | Reports aggregate every conversation of the session. An SMTP dispatch interrupted by a worker crash is marked "Delivery outcome unknown" and is never resent automatically; a staff resend needs explicit confirmation (§6). |
| Document cleanup | Documents stuck in `deleting` after a crash are retried after the retry delay. |
| Client IP trust | Rate limits (anonymous sessions, OTP) and audit IPs use `apps/core/client_ip.py`. `X-Forwarded-For` is trusted only for `TRUSTED_PROXY_COUNT` hops; the default 0 ignores it. |
| TLS settings | `SECURE_HSTS_SECONDS`, `SECURE_HSTS_INCLUDE_SUBDOMAINS`, `SECURE_HSTS_PRELOAD` and `SECURE_PROXY_SSL_HEADER_ENABLED` are new environment switches, all off by default. |
| Frontend | DOMPurify 3.4.17 → 3.5.1 in the lockfile. The staff email console asks for confirmation before resending an outcome-unknown report. The API-limits console now sends the token budget it shows (it was silently dropped) and labels which limits are enforced; `daily_budget_usd`, the warning/critical thresholds and the alert toggle are recorded only. |
| Shared rate limiting (B1) | Staff login, OTP request and anonymous-session limits are atomic Redis counters (`apps/core/rate_limit.py`) shared by every gunicorn worker and container. **Redis is now a hard production dependency**: production refuses to start without it, and an unreachable Redis makes those three endpoints answer `503 rate_limit_unavailable` (fail closed). OTP verification attempts are claimed atomically in the database. §8. |
| Readiness | `/api/v1/health/` and `/api/v1/health/ready/` report `rate_limit_store` and return 503 when Redis is unreachable. `/api/v1/health/live/` is liveness only. |
| Content-Security-Policy (B2) | nginx sends an enforced CSP on every HTML and API response. Django sends none. §9. |
| nginx MIME fix | `.mjs` is served as `application/javascript`. Before this, the pdf.js worker was served as `application/octet-stream` with `nosniff`, so PDF previews failed on the nginx build. |
| Compose worker command | Fixed to `python manage.py run_background_worker`; the image's working directory is `/app`, so the previous `backend/manage.py` path made the worker exit at start. |

## 2. Environment variables (production)

| Variable | Required value / decision | Notes |
|---|---|---|
| `DEBUG` | `False` | Compose already sets it. |
| `SECRET_KEY`, `ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS`, `CORS_ALLOWED_ORIGINS` | Real values (`DJANGO_ENV=production`, `CORS_ALLOW_ALL_ORIGINS=False`) | A wildcard or empty `ALLOWED_HOSTS` refuses to start in production. |
| `DATABASE_URL` | PostgreSQL | Voice and the concurrency guarantees require PostgreSQL. |
| `QUEUE_EXECUTION_MODE` | `leased` | Identical on web **and** every worker. |
| `QUEUE_LEASE_SECONDS` / `QUEUE_HEARTBEAT_SECONDS` | 120 / 40 (defaults) | Lease above the slowest expected provider call plus margin. |
| `TRUSTED_PROXY_COUNT` | `1` with the bundled nginx (set in `docker-compose.yml`) | Add 1 per extra proxy that appends to `X-Forwarded-For` (e.g. an external load balancer). Use 0 if Django is ever reachable directly. |
| `SECURE_SSL_REDIRECT` | `True` once HTTPS terminates in front of Django | Clears `security.W008`. |
| `SECURE_PROXY_SSL_HEADER_ENABLED` | `True` **only** if the proxy chain overwrites `X-Forwarded-Proto` | Without it, `SECURE_SSL_REDIRECT=True` behind a TLS-terminating proxy causes a redirect loop. |
| `SECURE_HSTS_SECONDS` | Start low (e.g. 3600), raise to 31536000 after verification | Clears `security.W004`. `SECURE_HSTS_INCLUDE_SUBDOMAINS` (W005) and `SECURE_HSTS_PRELOAD` (W021) are domain-owner decisions; preload is effectively irreversible. |
| `SESSION_COOKIE_SECURE`, `CSRF_COOKIE_SECURE` | `True` (default when `DEBUG=False`) | |
| `GEMINI_API_KEY` | Approved key only | Ignored under `manage.py test`. |
| `VOICE_ENABLED` | unset / `false` | Voice is not approved. `GROQ_API_KEY` alone does not enable it. |
| SMTP settings | Approved mailbox | Real delivery is unverified (external gate). |
| `REDIS_URL` | **Required in production** (`redis://redis:6379/0` in compose) | Backs the rate-limit counters and the Django cache. Use `rediss://` and an ACL user/password in the URL when Redis is not on a private network (§8). Never commit it. |
| `RATE_LIMIT_BACKEND` | unset (resolves to `redis` when a Redis URL is present) | `local` is refused in production. |
| `RATE_LIMIT_REDIS_URL` | unset | Only to put the counters on a different Redis than `REDIS_URL`. |
| `RATE_LIMIT_KEY_PREFIX` / `RATE_LIMIT_REDIS_TIMEOUT` | `calsmart:rl` / `0.5` s | Change the prefix only when several environments share one Redis. |
| `STAFF_LOGIN_MAX_FAILURES` / `STAFF_LOGIN_WINDOW_SECONDS` | 10 / 900 | Per account and per client address. |
| (not environment variables) OTP request 30 per 600 s; anonymous sessions 15 per 60 s, plus 30 active per address per hour | Code defaults read via `getattr(settings, …)` in `otp_views.py` / `sessions_app/views.py` | Per client address as resolved by `TRUSTED_PROXY_COUNT`. Changing them requires a settings change and a new build, not an `.env` edit. |

Verified locally: with `DEBUG=False`, `SECURE_SSL_REDIRECT=True`, `SECURE_HSTS_SECONDS=31536000` and `SECURE_PROXY_SSL_HEADER_ENABLED=True`, `manage.py check --deploy` reports no W004/W008. Only W005 and W021 remain, and those are the owner decisions above.

## 3. TLS and reverse-proxy topology

The bundled `docker/nginx/nginx.conf` listens on **port 80 only** and sets `X-Forwarded-Proto $scheme`. This leaves two supported topologies; the owner must choose one.

1. **TLS at nginx:** add a `listen 443 ssl` server with the certificate and redirect port 80 to it. `$scheme` is then `https`, so `SECURE_PROXY_SSL_HEADER_ENABLED=True` is safe.
2. **TLS at an external load balancer:** nginx must forward the load balancer's `X-Forwarded-Proto` instead of `$scheme` (otherwise Django sees `http` and loops on the redirect). Nginx must be reachable **only** from the load balancer. Set `TRUSTED_PROXY_COUNT=2`.

In either case the backend container must not publish a port (compose uses `expose`), so nginx stays the only path.

## 4. Preconditions (all must be true)

1. Owner release approval recorded. DATA-01 capability evidence reviewed by an administrator (there is no automatic approval).
2. A staging run of this exact build passed:
   - backend suite on PostgreSQL;
   - WebKit browser project (Linux Playwright container: passed locally, see the test report);
   - HTTPS and security headers;
   - a load test.
3. A fresh database backup taken and its **restore verified** (`DEPLOYMENT_AND_OPERATIONS_RUNBOOK.md` §4.1–4.2).
4. `ApiLimitConfig` (`gemini`, `global`) values reviewed: `total_quota`, `token_quota`, `per_session_limit`, `per_visitor_limit`.
5. `VOICE_ENABLED` unset or `false`.
6. Production `.env` reviewed against §2.

## 5. Deployment steps (for the approved operator)

1. Announce a maintenance window; workers must be stopped while migrating.
2. Stop **all** queue workers: `docker compose stop worker`, plus any other host running `run_background_worker`. Mixed `locked`/`leased` workers are unsupported.
3. Take the backup (§4.1 of the operations runbook) and verify the archive.
4. Build: `docker compose build backend worker frontend`.
5. Migrate: `docker compose run --rm migrate` (the one-shot `migrate` service runs `python manage.py migrate --noinput`; the image's working directory is `/app`). Expect only `conversations.0005` and `staff.0008` to apply. Backend and worker set `RUN_MIGRATIONS=false` and declare `depends_on: migrate: service_completed_successfully`, so `up` always runs the migration first and neither service starts on a failed migration; each also waits (`manage.py migrate --check`, up to `MIGRATION_WAIT_ATTEMPTS`×2 s) and refuses to start while migrations are pending. This replaces the old race in which backend and worker both ran `migrate` at startup.
6. Verify:
   - `manage.py check`;
   - `manage.py makemigrations --check --dry-run` (no changes);
   - `manage.py check --deploy` (no W004/W008 with the §2 settings).
7. Start web, then workers: `docker compose up -d backend frontend`, then `docker compose up -d worker`. Every worker uses the same `QUEUE_EXECUTION_MODE`.
8. Smoke test, without live provider quota unless approved:
   - `/api/v1/health/ready/` answers 200 with `database.reachable` and `rate_limit_store.reachable` both `true`;
   - the home page response carries the `Content-Security-Policy` header from §9, and `/assets/*.mjs` is `application/javascript`;
   - the worker log shows `Started CALDIM durable background worker`;
   - a staff test message reaches `completed` with `fencing_generation` ≥ 1 and a cleared lease;
   - `staff_aiquotareservation` rows settle, with none left `reserved`.
9. Monitor for 30 minutes:
   - worker logs for `Lease ... is no longer held` and `Failed to record provider usage`;
   - rising `retry_scheduled` items;
   - quota refusals ("consultation limit … reached");
   - `SystemNotification` entries.

## 6. Operating: report delivery with an unknown outcome

When a worker dies during SMTP transmission, the job becomes `failed` with `last_error` "Delivery outcome unknown…". Its delivery attempt becomes `outcome_unknown`, and a "Consultation Report Delivery Outcome Unknown" `SystemNotification` is raised. Nothing is resent automatically.

Admin procedure:
1. In the staff console (Emails → transcript jobs), open the job. Note the recipient, `consultation_reference` and the attempt time.
2. Check the SMTP provider's outbound log or message trace for that recipient around the attempt time, using the reference in the subject.
3. **Delivered:** do not resend. Mark the notification read and record the finding.
4. **Not delivered, or still unknown after investigation:** resend from the console. The API answers `409 delivery_outcome_unknown` first. The console then asks for explicit confirmation that the visitor may receive a duplicate, and resends with `confirm_possible_duplicate: true`. The audit log entry `transcript_report_staff_resend` records `previous_outcome_unknown` and `duplicate_risk_confirmed`.
5. Resend is refused for anonymised visitors and when email-report consent was withdrawn.

## 7. Operating: AI limits

- A refused admission shows the visitor a controlled message and makes no provider call.
- An admission whose outcome is unknown (crash or exception during generation) stays counted as `uncertain` and is never refunded.
- Staff can raise a limit in `ApiLimitConfig`; the change takes effect on the next admission.
- Outstanding `reserved` rows older than the lease indicate crashed workers. They count against `total_quota` until settled; investigate them before raising quotas.

## 8. Redis (rate limiting and cache)

Requirements:
- Redis 6.2 or later (compose uses `redis:7-alpine`). Lua scripting (`EVALSHA`) must be allowed; managed Redis offerings that disable scripting are not supported.
- One logical database reachable from every web container. The counters are only correct when all web containers use the same Redis.
- Persistence is not required for correctness: losing Redis loses only the current rate-limit windows (counters restart from zero) and cache entries.
- Authentication and TLS: on a private Docker network (compose) no TLS is needed. Anywhere else, use an ACL user with a strong password and `rediss://` in `REDIS_URL`, and do not publish the Redis port.

Behaviour:
- Each limit is one atomic Lua script: all keys are checked and incremented together, the window starts at the first attempt, and a key missing its expiry is repaired. Keys are `<prefix>:<scope>:sha256(identifier)`, so no username, email or IP address is stored in clear.
- **Fail closed:** if Redis is unreachable or times out (0.5 s), staff login, OTP request and anonymous session creation answer `503` with `code: rate_limit_unavailable` and `Retry-After: 30`. They are never served unlimited. Chats already in progress, staff sessions already issued and the queue worker are not affected.
- Readiness turns `unhealthy` (503) while Redis is unreachable. Configure the load balancer or orchestrator to use `/api/v1/health/ready/` for readiness and `/api/v1/health/live/` for liveness, so a Redis outage does not restart healthy containers.
- Django's cache (`CACHES`) uses the same Redis under the `calsmart` key prefix.

Monitoring:
- Alert on readiness 503 with `rate_limit_store.reachable=false`, and on bursts of `rate_limit_unavailable` responses in the nginx access log.
- Watch Redis memory, `connected_clients`, and `rejected_connections`. Rate-limit keys expire on their own (at most 900 s).
- A spike of `429` on `/api/v1/staff/auth/login/` indicates password guessing; the response carries `retry_after_seconds`.

Recovery: restore Redis; the endpoints recover on the next request, with no restart needed (verified: 503 while stopped, 401/200 after restart).

## 9. Content-Security-Policy and the nginx frontend

The bundled nginx is the only place the CSP is set (Django sets none, so there is no conflicting header):

```
default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' blob:; font-src 'self'; connect-src 'self'; media-src 'self' blob:; worker-src 'self'; frame-src 'none'; object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'
```

- No `unsafe-eval` and no inline scripts.
- `style-src 'unsafe-inline'` is the one relaxation: Mermaid writes a `<style>` element and `style` attributes into its SVG, and charts use `style` attributes. It was found by the report-only phase (2 inline style elements and 17 style attributes on the diagram page) and cannot use nonces on a static build.
- `blob:` for images and media is needed for authenticated document previews and audio playback.
- nginx drops inherited `add_header` values in a location that sets its own headers, so the header appears both at `http` level and in `location /`. Keep the two copies identical. Static assets do not need it.
- If a proxy or CDN is placed in front, it must pass the header through and must not add a second CSP.
- To diagnose a suspected CSP breakage, serve the same policy as `Content-Security-Policy-Report-Only` on a staging copy and run `frontend/e2e/csp.nginx.ts` with `CSP_PHASE=report-only` (see the test report).

## 10. Queue workers, cleanup and report recovery

- Run exactly one supervised worker per environment (`docker compose up -d worker`). It processes the AI queue, report emails, session expiry and document cleanup. The worker does not serve HTTP and needs Redis only through Django's cache.
- Document cleanup runs inside the worker every 300 s (`--cleanup-interval`). For an inspection without deleting anything: `docker compose run --rm backend python manage.py cleanup_expired_documents --dry-run`.
- Report recovery is automatic: every dispatch cycle calls `recover_stale_report_jobs`. Jobs interrupted before SMTP are retried; jobs interrupted during SMTP become "Delivery outcome unknown" and follow §6.
- Backups: back up PostgreSQL and the `backend_media` volume (documents and reports) together (`DEPLOYMENT_AND_OPERATIONS_RUNBOOK.md` §4). Redis does not need a backup.

