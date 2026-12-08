# Calsmart Assist — final test report (updated 2026-12-07)

The working tree is based on `master` `9954a1f` with uncommitted changes. Every result below was produced **after the last source change**; no earlier result is reused.

Test conditions:
- No live provider was called and no real email was sent. The fail-closed runner `config/test_runner.py` blocks non-loopback sockets and DNS and blanks all provider secrets. `apps.core.test_provider_guard` proves the block.
- Report email uses Django's in-memory (locmem) backend.
- Logs are in the session scratchpad and are not committed.

## 1. Results — final software completion run (2026-12-07)

Run after the last source change: the B1 rate limiter, the readiness check, the B2 nginx policy, the quota UI fixes and the compose worker path. Only documentation changed afterwards.

| Check | Command (from `backend` unless noted) | Exit | Result |
|---|---|---|---|
| Full backend, SQLite | `CALSMART_TEST_REDIS_URL=redis://127.0.0.1:56379/15 python manage.py test --noinput -v 2` | 0 | **454 tests, 25 skipped** |
| Full backend, PostgreSQL 16 | same, with `DATABASE_URL=postgresql://…@127.0.0.1:55432/calsmart` | 0 | **454 tests, 6 skipped** |
| B1 + core focus | `CALSMART_TEST_REDIS_URL=… python manage.py test apps.core.test_rate_limit_redis apps.core.tests` | 0 | 25 tests, 1 skipped (the PostgreSQL OTP race; it runs in the PostgreSQL full suite) |
| Final backend image | `docker build -f docker/Dockerfile.backend -t calsmart-final-release .` | 0 | image `sha256:89b9862a…` |
| Container suite, offline | `docker run --rm --network none … calsmart-final-release python manage.py test --noinput -v 2` | 0 | **454 tests, 32 skipped**; all 5 real-ffmpeg decode tests run and pass |
| Final frontend image | `docker build -f docker/Dockerfile.frontend -t calsmart-final-frontend .` | 0 | `nginx -t` ok in the image; CSP header and `.mjs` type verified; contains the corrected quota UI text |
| Live stack | final images + PostgreSQL + Redis + worker on an isolated network, nginx on 127.0.0.1:8088 | — | §1a |
| nginx | `docker run --rm --add-host backend:127.0.0.1 -v …/nginx.conf:/etc/nginx/nginx.conf:ro nginx:alpine nginx -t` | 0 | syntax ok |
| Django checks | `check`; `makemigrations --check --dry-run` | 0 / 0 | no issues; no changes |
| `check --deploy` (final image, production env, offline) | `DJANGO_ENV=production`, PostgreSQL URL, `REDIS_URL`, `SECURE_SSL_REDIRECT=True`, `SECURE_HSTS_SECONDS=31536000`, `SECURE_PROXY_SSL_HEADER_ENABLED=True` | 0 | W005 and W021 only (owner decisions: no automatic HSTS subdomains or preload) |
| Frontend unit | `npx vitest run` (frontend) | 0 | 2 files, 8 tests (6 voice + 2 new quota-modal tests) |
| Typecheck / lint / build | `npx tsc -b --noEmit`; `npx oxlint`; `npm run build` | 0 / 0 / 0 | lint warnings only (pre-existing hook-dependency and unused-symbol warnings), chunk-size warning |
| Voice browser E2E (Vite) | `MOZ_DISABLE_CONTENT_SANDBOX=1 npx playwright test --project=chrome-desktop --project=chrome-mobile-viewport --project=firefox-desktop` | 0 | 3 passed |
| **B2 CSP E2E, nginx build** | `MOZ_DISABLE_CONTENT_SANDBOX=1 npx playwright test -c playwright.nginx.config.ts --project=chrome-desktop --project=firefox-desktop` | 0 | **16 passed**, zero CSP violations |
| **B2 CSP E2E, WebKit** | Linux Playwright container on the stack network, `CALSMART_NGINX_URL=http://cvnginx`, `--project=webkit-desktop` | 0 | **8 passed**, zero CSP violations |
| Dependencies | `npm audit`; `python -m pip_audit -r requirements.txt` (isolated venv) | 0 / 0 | 0 vulnerabilities; no known vulnerabilities |

`MOZ_DISABLE_CONTENT_SANDBOX=1` is a Windows test-host workaround for Firefox content-process crashes. It is not a production setting.

One CSP E2E attempt failed (12 of 16), because an earlier manual probe had filled the anonymous-session active cap (a business rule) in the throwaway stack database. The tests were not changed. The isolated stack's sessions were cleared, and the rerun above passed.

### 1a. Live stack (final images, 3 gunicorn workers behind nginx)

| Probe | Result |
|---|---|
| Staff login: one account, 13 attempts, each with a different forged `X-Forwarded-For` | 10 × 401, then 3 × 429 (one shared counter across workers; forged headers ignored) |
| OTP request: 32 attempts, forged `X-Forwarded-For` | 30 accepted (404 unknown visitor), then 2 × 429 |
| Anonymous sessions | Database active-session cap answers 429 first, by design; the shared counter is covered by B1-T07 |
| Redis stopped | Staff login 503, OTP 503 `rate_limit_unavailable`, readiness 503 `rate_limit_store.reachable=false`, liveness 200, no tracebacks |
| Redis restarted | Login 401 (normal) and readiness 200, without restarting the backend |
| Worker | `Started CALDIM durable background worker`; a real chat turn completed through the queue (B2-T02) |
| Cleanup | `cleanup_expired_documents --dry-run` exit 0, nothing deleted |
| Settings in the container | `RATE_LIMIT_BACKEND=redis`, `RedisCache`, `VOICE_ENABLED=False`, `IS_PRODUCTION=True` |

## 2. Skipped tests (complete inventory)

**PostgreSQL run: 6 skipped.**

| Test | Reason | Release impact |
|---|---|---|
| `apps.voice.test_voice_defaults…test_v03_enabled_flag_on_non_postgresql_still_fails_closed` | Tests the non-PostgreSQL refusal path, which cannot occur on PostgreSQL | None: runs on SQLite and in the container |
| `apps.voice.test_ffmpeg.ActualDecodeTests` × 5 | ffmpeg is not installed on the Windows host | None: all 5 pass in the final container |

**SQLite run: 25 skipped.** All of them run and pass in the PostgreSQL run or in the container.

| Reason | Tests |
|---|---|
| PostgreSQL row locks and independent connections (11) | `test_provider_accounting` pq01–pq03; `test_queue_leases` p01–p07; `test_rate_limit_redis.PostgreSQLOtpVerificationRaceTests` |
| PostgreSQL row locks (5) | `test_queue_fencing` × 4; `test_queue_leases.PostgreSQLCoordinationLockTests` × 1 |
| PostgreSQL independent row locks (3) | `test_session_closure_race` × 3 |
| ffmpeg not on PATH (5) | `test_ffmpeg.ActualDecodeTests` × 5 |
| PostgreSQL row locking (1) | `apps.voice.tests.VoiceQuotaConcurrencyTests` |

**Container run: 32 skipped.** It has the same 20 PostgreSQL-only skips as SQLite (the container uses SQLite), plus 12 B1 Redis integration tests: there is no Redis inside the offline container (`--network none`). Those 12 run and pass in both host runs against the isolated Redis.

Production runs on PostgreSQL with Redis, so the PostgreSQL run with `CALSMART_TEST_REDIS_URL` is the authoritative one.

## 2a. B1 acceptance (`apps.core.test_rate_limit_redis`, isolated Redis on 127.0.0.1:56379 db 15)

The guard refuses any non-loopback Redis. Each test uses its own key prefix and deletes only its own keys.

| Test | Proves |
|---|---|
| t02/t03 processes | 4 processes × 4 threads × 10 attempts against a limit of 25 → exactly 25 admitted (private counters would admit 100) |
| t03 threads | 40 concurrent attempts against 7 → 7 |
| t08 expiry / TTL repair, multi-key, refund | Window expiry; a key without TTL is repaired; all-or-nothing across keys; refunds never go negative |
| hashed keys | No username, email or IP in Redis keys |
| t04 / t05 | Account and address login limits seen by another worker process |
| t08 reset | Successful login resets the account and refunds the address slot |
| t06 / t07 | OTP and anonymous-session limits shared across workers |
| t09 (×2) | Unreachable Redis: all three endpoints 503, no session created, nothing leaked; readiness 503 |
| readiness | Reachable Redis: readiness 200 with `rate_limit_store` |
| t10 | Forged `X-Forwarded-For` cannot reset the address limit |
| t01 / t12 | Production resolves to Redis and refuses to start without it or with `local`; development without Redis stays local |
| OTP verify | Attempts capped; the correct code is refused after the cap; on PostgreSQL, 8 concurrent wrong guesses → exactly the configured number are evaluated |

Mutation evidence (earlier in this closure): non-atomic variants of the Lua script and the OTP claim were killed by t02/t03 and the PostgreSQL OTP race.

## 2b. B2 acceptance (`frontend/e2e/csp.nginx.ts`, `playwright.nginx.config.ts`)

| Test | Chrome | Firefox | WebKit |
|---|---|---|---|
| T01 header: `default-src`/`script-src 'self'`, `object-src 'none'`, `base-uri`, `frame-ancestors 'none'`, `form-action`; no `unsafe-eval`, no script `unsafe-inline`; `X-Frame-Options DENY`; no report-only header | pass | pass | pass |
| T02/T03/T06 app load and a real chat turn through the worker | 0 violations | 0 | 0 |
| T04/T05/T06 charts, Mermaid, sanitized Markdown (raw HTML not executed) | 0 violations | 0 | 0 |
| T07/T08 injected inline script, `onerror` handler and external script all blocked (`script-src-elem` violation observed) | pass | pass | pass |
| T09 framing blocked, with a positive control proving the probe detects a mounted app | pass | pass | pass |
| T10 blob audio playback | 0 violations | 0 | 0 |
| T11 upload, authenticated blob preview, download | 0 violations | 0 | 0 |
| T11 PDF preview through pdf.js worker (`.mjs`) | 0 violations | 0 | 0 |

Additional checks:
- Exactly one CSP header on HTML and API responses; the backend itself sends none.
- `.mjs` is served as `application/javascript` with `nosniff`.
- The final frontend image serves the same policy.
- Report-only phase (`CSP_PHASE=report-only`, strict policy) on Chrome and Firefox found:
  - 2 inline `<style>` elements and 17 `style` attributes (Mermaid and charts);
  - `blob:` media;
  - `blob:` images;
  - the `.mjs` MIME defect.

  Nothing else was found.

## 2c. Acceptance ID map (owner prompt B1-T01..T12, B2-T01..T13)

| ID | Evidence | Result |
|---|---|---|
| B1-T01 production uses shared Redis cache | `test_b1_t01_production_uses_shared_redis_cache_and_limits`; final container settings (`RATE_LIMIT_BACKEND=redis`, `RedisCache`) | PASS |
| B1-T02 independent processes share counters | `test_b1_t02_t03_independent_processes_…` (4 processes) | PASS |
| B1-T03 concurrency cannot bypass threshold | t02/t03 processes and threads (exactly 25 of 160; 7 of 40) | PASS |
| B1-T04 account login limit across workers | `test_b1_t04_…`; live: 10 × 401 then 429 through 3 gunicorn workers | PASS |
| B1-T05 address limit across workers | `test_b1_t05_…` | PASS |
| B1-T06 OTP limits across workers | `test_b1_t06_…`; live: 30 then 429; OTP verify attempt race (PostgreSQL) | PASS |
| B1-T07 anonymous-session limits across workers | `test_b1_t07_…` | PASS |
| B1-T08 expiry and reset | t08 expiry/TTL repair, multi-key/refund, successful-login reset | PASS |
| B1-T09 Redis unavailable is not unlimited | t09 endpoints 503 + readiness 503; live stop/start of Redis | PASS |
| B1-T10 forged `X-Forwarded-For` | `test_b1_t10_…`; P01–P04; live forged headers ignored | PASS |
| B1-T11 existing authentication/authorization regressions | Full SQLite and PostgreSQL suites (454 each, exit 0) including `test_authorization_matrix` S01–S06, `test_client_ip` P01–P06, `test_handover_gates`, `apps.staff` | PASS |
| B1-T12 development/test compatibility | `test_b1_t12_development_without_redis_stays_local`; suites run without Redis (B1 integration tests skip with a stated reason) | PASS |
| B2-T01 enforced header on nginx build | T01 on Chrome, Firefox, WebKit; final frontend image | PASS |
| B2-T02 app loads | T02/T03/T06 | PASS |
| B2-T03 auth and chat workflows | T02/T03/T06 (session start, real chat turn via worker); voice E2E; full backend suites | PASS |
| B2-T04 charts | T04/T05/T06 | PASS |
| B2-T05 Mermaid diagrams | T04/T05/T06 | PASS |
| B2-T06 Markdown and sanitized content | T04/T05/T06 (raw HTML not executed) | PASS |
| B2-T07 inline script blocked | T07/T08 (inline script and `onerror`) | PASS |
| B2-T08 external script blocked | T07/T08 (`scripts.example.test`) | PASS |
| B2-T09 framing blocked | T09 with positive control; `frame-ancestors 'none'` + `X-Frame-Options DENY` | PASS |
| B2-T10 audio and blob URLs | T10 | PASS |
| B2-T11 upload and download | T11 (upload, authenticated preview, download) and T11 PDF | PASS |
| B2-T12 no unexplained violations | Every workflow test asserts `violations=[]` on all three browsers; the only report-only findings are the explained ones in §2b | PASS |
| B2-T13 security and frontend regressions | Vitest 8, tsc, oxlint, build, voice E2E 3, full backend suites, `check --deploy`, audits (§1) | PASS |

## 3. WebKit (Linux Playwright container)

Exact command (PowerShell; `<src>` is a copy of `frontend` without `node_modules`):

```
docker run --rm --ipc=host -v "<src>:/src:ro" mcr.microsoft.com/playwright:v1.65.2-noble bash -lc "mkdir -p /work && cp -r /src/. /work && cd /work && npm ci --no-audit --no-fund >/tmp/npm.log 2>&1; echo npm_ci_exit=$?; npx playwright test --project=webkit-desktop --reporter=list; echo playwright_exit=$?"
```

Result:
- `npm_ci_exit=0`; `1 passed`; `playwright_exit=0`.
- Logged capability: `media-recording: unsupported-fallback {"secure":true,"getUserMedia":"function","mediaRecorder":"undefined"}`.

Interpretation:
- Playwright's Linux WebKit build has no `MediaRecorder`, so the **unsupported-browser fallback** was verified:
  - the fallback message is shown;
  - the typed draft is preserved;
  - there are zero transcription and zero send calls;
  - normal sending still works.
- **Recording support in WebKit/Safari is not verified.** It needs a Mac and an iPhone/iPad (owner UAT, `CALSMART_VOICE_UAT_CHECKLIST.md`).
- On the Windows host, WebKit cannot launch because Windows Code Integrity blocks the unsigned Playwright DLLs (`0xC0E90002`). The policy was not disabled.
- No failures; no skips.
- Synthetic media is not physical microphone/speaker evidence.

## 4. Acceptance suites added or extended in this closure

| Suite | Tests | Mutation evidence |
|---|---|---|
| `apps.ai.test_narrative_grounding` | 22 (g01–g21, r01–r04) | Boundary off → 14 failures + 2 errors; overlap off → g17, g20, g21 fail; phrase requirement off → g21 + 2 adaptive-advice tests fail; isolation off → g19 fails |
| `apps.ai.test_provider_accounting` | 17 (Q01–Q13, Q12b, pq01–pq03) | No row lock → 11 vs 3 and 8 vs 4 admitted (PostgreSQL); uncertain not counted → Q12b fails |
| `apps.notifications.test_report_workflow` | 11 (W01–W11) | Outcome-unknown resend gate removed → W11 fails |
| `apps.uploads.test_retention_lifecycle` | 10 (T01–T10) | — |
| `apps.core.test_authorization_matrix` | 6 (S01–S06) | — |
| `apps.core.test_client_ip` | 6 (P01–P06) | Leftmost-XFF trust restored → P02 and P04 fail; login limit removed → P05 fails |
| `apps.core.test_release_migrations` | 1 (M01) | — |
| `apps.voice.test_voice_defaults` | 4 (V01–V04) | — |

Every mutation was reverted, and the reversion was confirmed before the final runs.

## 5. Regressions found and fixed during closure

The evidence-overlap grounding layer truncated generic payroll and overtime advice (`AdaptiveOrchestrationAndSuggestionsTests` test_a and test_b). Short keyword-style product descriptions shared domain vocabulary with general guidance. The fix requires restated phrasing: at least 2 shared adjacent content-word pairs. The tests were not changed. g21 pins the case.

## 6. Benchmark

STG-13 (`test_p02`): the same-conversation enqueue while the first turn's mocked provider is blocked took 22.2 ms in the final run. The range across eight runs is 8.9–28.3 ms; the historical locked-mode figure is ~1,587 ms. This measures queue-lock contention only; **it is not an AI latency improvement** (see `CALSMART_FINAL_ARCHITECTURE.md` §4).
