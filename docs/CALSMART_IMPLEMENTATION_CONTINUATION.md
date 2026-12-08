# Calsmart implementation continuation

Resume point for the next engineering session. Evidence history: `CALSMART_MASTER_IMPLEMENTATION_TRACKER.md` (section "STG-05 through STG-13 continuation"). `CALSMART_FINAL_MASTER_SPECIFICATION.md` does not exist in this repository. Requirements come from the tracker, `CALSMART_STG_04_SPECIFICATION.md` and owner instructions.

## State at this checkpoint (2026-12-07)

Base: `master` HEAD `9954a1f`. All changes from this continuation are **uncommitted** in the working tree. Nothing was committed, pushed, merged or deployed.

| Checkpoint | Status |
|---|---|
| STG-01..04 planners | ACCEPTED (planner scope, earlier sessions) |
| STG-05 queue metadata / roadmap / title planner | ACCEPTED |
| STG-06 complete immutable result (`GeneratedTurn`) | ACCEPTED |
| STG-07 write-free generation | ACCEPTED |
| STG-08 coordinated commit-time revalidation | ACCEPTED |
| STG-09 atomic persistence | ACCEPTED (leased mode) |
| STG-10 queued / regeneration / direct parity | ACCEPTED |
| STG-11 renewable database-time leases | ACCEPTED |
| STG-12 stale-worker fencing | ACCEPTED |
| STG-13 queue performance (synthetic) | ACCEPTED (8.9–28.3 ms enqueue vs ~1,587 ms baseline; queue contention only, not AI latency) |
| STG-02A / STG-02B grounding | ACCEPTED (controlled boundary, `apps/ai/narrative_grounding.py`) |
| Reports/email (local), retention lifecycle, auth matrix, quota/accounting, voice defaults | ACCEPTED (local; real SMTP, live providers, devices external) |
| Per-visitor / per-session / global AI limits | ACCEPTED (atomic reservation ledger `AiQuotaReservation`, PostgreSQL concurrency tests); production values to be set by the owner |
| DATA-01 capability evidence | BLOCKED — EXTERNAL (administrator review of 56 records) |
| Browser | Chrome ×2 and Firefox pass with real `MediaRecorder`; WebKit passes in the Linux container on the unsupported-browser fallback only (no `MediaRecorder` in that build) |
| B1 shared Redis rate limiting | ACCEPTED (fail closed; readiness reports Redis) |
| B2 enforced CSP (nginx) | ACCEPTED (Chrome, Firefox, WebKit against the nginx build) |
| Quota acceptance / UI truthfulness | ACCEPTED (token budget now saved; unenforced fields labelled) |
| Open locally implementable defects | **None known** |
| Local software completion / external UAT | COMPLETE / READY |
| Production | **NO-GO** |

## New files and key changes

- `backend/apps/ai/queue_metadata_planning.py`: STG-05 planner.
- `backend/apps/ai/staged_generation.py`: `GeneratedTurn`, `StaleTurn`/`StaleAttachment`/`StaleContext`, `revalidate_snapshot_for_commit`.
- `backend/apps/ai/service.py`: `generate_staged_turn`, `persist_generated_turn`, `record_provider_usage`.
- `backend/apps/visitors/coordination.py`: shared visitor-context lock, used by consent and identity writers.
- `backend/apps/conversations/queue_service.py`: leased mode (`claim_head`, `renew_lease`, `fence`, `_LeaseHeartbeat`, `_execute_claim`, `_commit_generated`, `_regenerate_leased`). The legacy locked mode is unchanged.
- `backend/apps/conversations/migrations/0005_queuedmessage_lease_fencing.py`: additive.
- `backend/config/settings.py`: `QUEUE_EXECUTION_MODE` (default `leased`, rollback `locked`), `QUEUE_LEASE_SECONDS` (120), `QUEUE_HEARTBEAT_SECONDS` (lease/3). Also ignores `GEMINI_API_KEY` under `manage.py test`.
- `backend/apps/uploads/management/commands/cleanup_expired_documents.py`: `--dry-run` (the runbook already referenced it).
- Tests: `apps/ai/test_queue_metadata_planning.py`, `apps/ai/test_staged_generation.py`, `apps/conversations/test_queue_leases.py`, `apps/conversations/test_support.py` (leased test seam), `apps/uploads/test_cleanup_command.py`.

## Final closure additions (2026-12-06)

New: `apps/ai/narrative_grounding.py`; tests `apps/ai/test_narrative_grounding.py`, `apps/ai/test_provider_accounting.py`, `apps/notifications/test_report_workflow.py`, `apps/uploads/test_retention_lifecycle.py`, `apps/core/test_authorization_matrix.py`, `apps/voice/test_voice_defaults.py`; `docs/CALSMART_RELEASE_DEPLOYMENT_AND_ROLLBACK_RUNBOOK.md`. Changed: `apps/ai/service.py` (general-narrative boundary, quota fail-closed, token and retry accounting), `apps/ai/visual_comparison_planning.py` (shared detector), `apps/notifications/report_ai_service.py` (report prose grounding, session aggregation), `apps/notifications/transcript_service.py` (session scope, in-flight SMTP marker, outcome-unknown recovery), `apps/uploads/lifecycle.py` (stale `deleting` recovery), `frontend/package-lock.json` (DOMPurify 3.5.1). All remaining items need external access, administrator data or owner authorization; see `CALSMART_FINAL_RELEASE_READINESS.md`.

## Final acceptance additions (2026-12-06)

New:
- `apps/ai/provider_quota.py` and `staff.0008_aiquotareservation`: atomic admission.
- `apps/core/client_ip.py`: trusted-proxy client IP.
- Tests: `apps/core/test_client_ip.py`, `apps/core/test_release_migrations.py`.
- Docs: `CALSMART_FINAL_OWNER_HANDOVER.md`, `CALSMART_FINAL_ARCHITECTURE.md`, `CALSMART_FINAL_TEST_REPORT.md`, `CALSMART_FINAL_SECURITY_REPORT.md`, `CALSMART_DEPLOYMENT_RUNBOOK.md`, `CALSMART_ROLLBACK_RUNBOOK.md`. The combined runbook is now a pointer.

Changed:
- `narrative_grounding.py`: phrase-level evidence restatement.
- `service.py` / `queue_service.py`: admission wrapping.
- `staff/views.py` and the email console: confirmed resend of outcome-unknown jobs.
- `staff/auth_views.py`: login failure limit.
- `sessions_app/views.py`, `visitors/otp_views.py`: trusted client IP.
- `settings.py`: HSTS, proxy SSL header and `TRUSTED_PROXY_COUNT`.
- `docker-compose.yml`: `TRUSTED_PROXY_COUNT=1`.
- `e2e/voice.pw.ts`: logs the recording capability.

~~Resume here: B1, then B2~~ — done 2026-12-07.

## Final software completion additions (2026-12-07)

See the tracker section "Final software completion: B1, B2 and release closure" for the file list and evidence.

**Resume here:** there is no local engineering work outstanding. Next steps are the external and owner gates in `CALSMART_FINAL_OWNER_HANDOVER.md` §C–E: staging with TLS and Redis, then UAT, a penetration test, DATA-01 review, quota values, a verified backup/restore, a rollback rehearsal and owner approval. To rerun the B1 suite, start an isolated loopback Redis and set `CALSMART_TEST_REDIS_URL=redis://127.0.0.1:<port>/15`. To rerun B2, serve `frontend/dist` with `docker/nginx/nginx.conf` and run `npx playwright test -c playwright.nginx.config.ts` (`CALSMART_NGINX_URL` selects the host).

## Earlier next-work list (completed items noted in the tracker)

1. **STG-02B narrative grounding:** design a controlled representation for general-intent replies and report prose. Product statements should come only from validated evidence, with general advice kept as non-product text. Then build the STG02A-T01–T16 matrix. Heuristic name-stripping alone must not be accepted.
2. **Auth/security closure audit:** session token handling on every conversation, upload, report and voice endpoint; staff authorization; rate limits.
3. **Leased-mode rollout plan:** deploy all workers together. Running `locked` and `leased` workers at the same time is unsupported because locked workers do not honour lease tokens. Roll back by setting `QUEUE_EXECUTION_MODE=locked` and restarting the workers. Migration 0005 can stay in place either way.
4. Reduce conservative `StaleContext` retries caused by feedback edits on earlier answers, if owner UAT shows them, by excluding feedback-only metadata from the fingerprint.

## Owner / external dependencies

Administrator review of capability evidence (DATA-01); approved voice providers and physical devices; staging HTTPS, security headers and load test; release approval; rollback rehearsal. Restrictions remain: no live provider quota, real email, production data, commits, pushes, merges or deployments. Voice stays disabled by default.
