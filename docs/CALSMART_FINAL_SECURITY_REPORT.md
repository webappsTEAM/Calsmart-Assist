# Calsmart Assist — final security report (updated 2026-12-07)

**This is an engineering self-assessment backed by automated checks. It is not an independent penetration test.** No third party has tested the system, and no test ran against a deployed environment. An independent penetration test of staging is a mandatory external release gate.

## 1. Automated checks performed (local)

| Area | Evidence | Result |
|---|---|---|
| Visitor resource authorization | `apps.core.test_authorization_matrix` S01–S04: 10 visitor-scoped routes; anonymous, foreign-visitor and ended-session callers | Refused without leaking content or mutating state |
| Staff authorization | S05: 19 staff routes; anonymous, visitor, expired and revoked staff sessions. Role gates in `test_handover_gates` (sales, manager, admin) | Refused |
| Malformed tokens | S06 | Refused without server errors |
| Staff login brute force | `apps.core.test_client_ip` P05–P06 and `test_rate_limit_redis` t04/t05/t08: failed attempts limited per account and per client address (`STAFF_LOGIN_MAX_FAILURES`, default 10 per `STAFF_LOGIN_WINDOW_SECONDS` 900) in one Redis counter shared by every worker | 429 after the limit, even with the right password. Live: 10 × 401 then 429 across 3 gunicorn workers with forged `X-Forwarded-For` |
| Shared, atomic, fail-closed rate limits (B1) | `test_rate_limit_redis` (18 tests, isolated Redis); live stack | One Lua script per decision (no check-then-set race); multi-process overshoot impossible (25 of 100 admitted); Redis outage → 503, never unlimited; production refuses to start without Redis |
| OTP verification guessing | `test_rate_limit_redis` OTP tests, PostgreSQL race | Attempts claimed atomically; concurrent wrong guesses cannot exceed the cap |
| Content-Security-Policy (B2) | `e2e/csp.nginx.ts` on Chrome, Firefox, WebKit against the nginx build | Enforced; injected inline/external scripts and event handlers blocked; framing blocked; zero violations in real workflows |
| Client-IP spoofing | P01–P04: `X-Forwarded-For` trusted only for `TRUSTED_PROXY_COUNT` hops; affects the OTP and anonymous-session rate limits and audit IPs | Spoofed leftmost entries ignored. **Fixed in this closure:** previously the client-controlled leftmost entry keyed every rate limit |
| Provider and email isolation in tests | `apps.core.test_provider_guard` (9): Gemini, Groq, Google TTS, SMTP, generic sockets, DNS | All refused under the fail-closed runner |
| Prompt injection via documents | `test_handover_gates` gate C (injected document text); grounding boundary | Treated as data; product claims are not attributable outside evidence renderers |
| Product-claim integrity | `test_capability_validation`, `test_narrative_grounding` (22, mutation-tested) | See `CALSMART_FINAL_ARCHITECTURE.md` §5 |
| Data retention / deletion | `test_retention_lifecycle` T01–T10, `test_handover_gates` gate C | Physical deletion, scrubbing of extracted text, 410/403 access rejection |
| Duplicate report email | W09, W11 | Unknown outcomes never auto-resent; staff resend needs explicit, audited confirmation |
| Cost / abuse limits | `test_provider_accounting` (17, including PostgreSQL concurrency) | Session, visitor, global and token limits enforced atomically |
| Voice exposure | `test_voice_defaults` V01–V04 | Disabled by default; fails closed |
| Dependencies | `pip-audit` (isolated venv), `npm audit` | No known vulnerabilities; 0 (after DOMPurify 3.5.1) |
| Django deployment checks | `check --deploy` | Default env: W004 (HSTS) and W008 (SSL redirect). With the production TLS env (`CALSMART_DEPLOYMENT_RUNBOOK.md` §2): only W005 (HSTS subdomains) and W021 (preload), which are domain-owner decisions |
| Secrets | `.env` is gitignored; keys are never echoed; tests blank secrets; `GEMINI_API_KEY` is ignored under `manage.py test` | No secret in source or docs |
| Container | Final backend and frontend images rebuilt; offline suite 454 OK; nginx `-t` ok; the image contains no `.env`, venv or database (`.dockerignore`) | — |

## 2. Configuration security (verified by reading configuration)

- **Cookies:** `SESSION_COOKIE_SECURE` and `CSRF_COOKIE_SECURE` default to True when `DEBUG=False`; HttpOnly and `SameSite=Lax`. `X_FRAME_OPTIONS=DENY`, `nosniff`.
- **Hosts:** a wildcard or empty `ALLOWED_HOSTS` refuses to start in production.
- **nginx:** sends `Content-Security-Policy` (deployment runbook §9), `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy` and `Permissions-Policy` (`microphone=(self)`), and caps body sizes (30 MB uploads, 6 MB voice). Django sends no CSP, so there is no conflicting header. The only CSP relaxation is `style-src 'unsafe-inline'` (Mermaid/chart styles); scripts are `'self'` only, with no `unsafe-eval`.
- **Redis:** required in production; private network in compose; ACL user and `rediss://` required elsewhere (runbook §8). Keys hold SHA-256 digests, not identifiers.
- **Network exposure:** the backend container uses `expose` only, so nginx is its sole entry. Compose sets `TRUSTED_PROXY_COUNT=1`.
- **TLS:** nginx listens on 80 only, so TLS must terminate at nginx (443) or at an external load balancer. The deployment runbook §3 gives both topologies and the matching `SECURE_PROXY_SSL_HEADER_ENABLED` / `TRUSTED_PROXY_COUNT` values. HSTS is opt-in (`SECURE_HSTS_SECONDS`) and must be enabled only after HTTPS is verified end to end.

## 3. Known gaps

| Gap | Class | Detail / next action |
|---|---|---|
| ~~Rate-limit state is per process~~ | CLOSED (B1, 2026-12-07) | Redis-backed atomic counters; see the test report §2a |
| ~~No Content-Security-Policy header~~ | CLOSED (B2, 2026-12-07) | Enforced in nginx; see the test report §2b |
| `style-src 'unsafe-inline'` | Accepted residual risk | Allows injected CSS (not script). Markdown is sanitized with DOMPurify; removing it requires Mermaid changes |
| Quota UI overstated enforcement | CLOSED | Daily budget, thresholds and alert toggle are now labelled as recorded only; the token budget is now saved |
| Independent penetration test | C — external | Required on staging before release |
| Staging HTTPS, HSTS, header verification | C/E — external / deployment | Needs a staging host and certificate |
| Real SMTP security (SPF/DKIM/DMARC, TLS to relay) | C — external | Needs the approved mailbox and domain |

## 4. Not claimed

Not claimed: no live provider or real email was exercised; no physical device was tested; no load or denial-of-service resistance was tested; no independent security assessment took place.
