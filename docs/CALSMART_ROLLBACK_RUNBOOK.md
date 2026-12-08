# Calsmart release — rollback runbook (prepared, NOT rehearsed)

Status: **prepared only; rollback rehearsal NOT performed** (it requires staging). Deployment is described in `CALSMART_DEPLOYMENT_RUNBOOK.md`. Backup and restore mechanics are in `DEPLOYMENT_AND_OPERATIONS_RUNBOOK.md` §4.

Choose the smallest rollback that resolves the problem.

## Triggers

- Queue items stuck in `processing` beyond 3 × `QUEUE_LEASE_SECONDS`.
- Repeated `LeaseLost` / "Lease ... is no longer held" for healthy workers.
- An enqueue latency regression.
- Unexpected quota refusals: limits configured too low, or `reserved` rows piling up.
- Staff-reported spikes of the controlled product note. These are grounding false positives: a content issue, not a data issue.
- Anything that corrupts data. For that, go to C.

## A. Queue behaviour problem (preferred; no schema change)

1. Stop all workers.
2. Set `QUEUE_EXECUTION_MODE=locked` on web and on every worker, then restart them together.
3. Migration `conversations.0005` stays in place: the locked mode ignores the lease columns.
4. Items left `processing` with a lease are recovered by the worker's stale-lease recovery (`recover_stale_leases` clears `lease_token`).

Note: in `locked` mode, admission control still enforces the limits, but best-effort, without the row lock (`apps/ai/provider_quota.py`).

## B. AI limits refusing legitimate traffic (no deploy needed)

Raise or disable the relevant `ApiLimitConfig` value (`per_session_limit`, `per_visitor_limit`, `total_quota`, `token_quota`; `0` disables a limit). It takes effect on the next admission. Do not delete `AiQuotaReservation` rows: they are the audit of admitted generations.

## C. Application rollback to the previous build

1. Stop the workers and deploy the previous images.
2. Both migrations are additive. The previous code ignores the new columns and the new table, so **schema reversal is normally not needed**.
3. Only if required, and with owner approval:
   - `manage.py migrate staff 0007` drops `staff_aiquotareservation` (the admission history is lost);
   - `manage.py migrate conversations 0004` drops the three lease columns.
   
   Do not reverse other apps' migrations blindly.
4. Verified locally:
   - fresh migrate, reverse of both migrations, and reapply on an isolated PostgreSQL 16 database;
   - `apps.core.test_release_migrations` M01 shows that rows written at the previous schema (a pending queue item, configured `ApiLimitConfig` values) survive forward migration with safe defaults, and survive the reverse migration.

## E. CSP or Redis problems (no schema change)

**CSP breaks a page:**
1. Confirm in the browser console (`Refused to …` messages) which directive blocks what.
2. Fastest mitigation: in `docker/nginx/nginx.conf`, rename both `Content-Security-Policy` headers to `Content-Security-Policy-Report-Only` (same value), rebuild or redeploy only the frontend image, and verify the header. This keeps reporting while removing enforcement. Keep both copies (http level and `location /`) identical.
3. Fix the policy narrowly, rerun `frontend/e2e/csp.nginx.ts` against staging, and restore enforcement. Never add `unsafe-eval` or script `unsafe-inline` as a fix.
4. The previous frontend image (no CSP) is a valid image rollback; note that it also lacks the `.mjs` MIME fix, so PDF previews will fail with it.

**Redis unavailable:** staff login, OTP request and new anonymous sessions answer 503 by design; there is nothing to roll back. Restore Redis (no app restart needed). Do not switch `RATE_LIMIT_BACKEND` to `local` in production: it is refused at start, because per-process counters multiply every limit by the worker count.

**Previous build without Redis:** an image rollback to the build before B1 works without Redis (it used per-process counters). Redis can stay running; it is harmless to the old build.

## D. Data restore

Only for data corruption, using the verified backup (operations runbook §4.3). Requires owner approval. A restore loses everything written after the backup, including consultations and report jobs.

## Rehearsal record

| Rehearsal | Environment | Result |
|---|---|---|
| A — mode switch | staging | NOT PERFORMED |
| C — image rollback, no schema reversal | staging | NOT PERFORMED |
| C — schema reversal | isolated local PostgreSQL 16 | PASSED (migrate, reverse, reapply; M01 data preservation) |
| D — restore | staging | NOT PERFORMED |
| E — CSP / Redis rollback | staging | NOT PERFORMED (Redis outage and recovery verified on the local stack) |
