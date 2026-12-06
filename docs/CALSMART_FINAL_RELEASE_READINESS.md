# Calsmart final release readiness — master continuation

## Decision

STG-02A grounding continuation: product-consultation responses use controlled rendering and the report product feature list no longer backfills ungrounded capability names. General-intent generated narratives and report summaries are not yet fully grounded; the complete STG-02A acceptance suite and regression closure remain outstanding. STG-02 and ARCH-01 are not accepted. Product evidence in the local catalog requires administrator review. Production remains NO-GO. See `CALSMART_MASTER_IMPLEMENTATION_TRACKER.md` and `CALSMART_PRODUCT_CAPABILITY_EVIDENCE_REVIEW.md`.

Independent review correction: validation order, logical queued history, a regeneration savepoint and removal of unsupported chart defaults are implemented and tested. Full SQLite and isolated PostgreSQL suites each discovered 208 tests, with 10 and 5 skips respectively. Complete staged execution, coordinated snapshot revalidation, renewable leases and fencing remain unimplemented; production remains NO-GO.

Latest staged-orchestration continuation: queued prompt history and intent attribution use the current snapshot; full staged generation, atomic revalidation, renewable leases and fencing remain incomplete. SQLite and isolated PostgreSQL full suites passed with 189 discovered (10 and 5 skipped respectively). Production remains NO-GO.

Snapshot-discovery continuation: queued discovery planning now uses a snapshot and produces a typed proposal, but the full generator and commit are not staged or fenced. Production remains NO-GO.

Critical-path continuation: discovery extraction now calculates immutable proposals without database access and applies them transactionally through the existing orchestrator. The overall staged queue, renewable lease and fencing requirements remain incomplete; this is not a release candidate. See `CALSMART_MASTER_IMPLEMENTATION_TRACKER.md` for the current checkpoint and test evidence.

**Production NO-GO.** This continuation strengthens snapshot coverage, regeneration linkage and document ownership, but it does not complete the requested architecture or release candidate. ARCH-01A and overall ARCH-01 remain unaccepted; renewable leases and full fencing remain unimplemented. The actual queue still invokes the legacy generator inside a PostgreSQL transaction. Generation does not consume the immutable snapshot, and authoritative writes are not all staged or fenced. Assistant-message and business-state atomicity outside the legacy outer transaction is not established. Do not deploy or enable voice.

## This continuation

- `backend/apps/ai/turn_contracts.py`: validates regeneration target linkage to the requested turn (including legacy fallback), copies consent and identity state without OTP values, hides snapshot contents from default representations, and includes eligible implicit attachments.
- `backend/apps/ai/attachment_selection.py`: shared read-only eligibility for active, valid, ready, unexpired documents owned by the conversation visitor.
- `backend/apps/ai/service.py`: applies shared eligibility to implicit prompt document retrieval.
- `backend/apps/ai/test_turn_contracts.py`: tests cross-turn regeneration rejection, legacy fallback, identity/consent fingerprints, OTP exclusion, and implicit document ownership/validation.
- `docs/CALSMART_MASTER_IMPLEMENTATION_TRACKER.md`, `docs/CALSMART_ARCH_01A_REPORT.md`, and this report record implementation and limitations. The existing queue architecture and voice UAT reports remain relevant.

The working tree remains based on `master` HEAD `b1fe575a5e6bea7528362b09f66330614a893596`, with extensive prior modified and untracked files preserved. No migration was introduced in this continuation. The complete working-tree inventory is available from `git status --short`; its existing changes are not all attributable to this continuation.

## Verification on this working tree

- `python manage.py test apps.ai.test_turn_contracts apps.ai apps.uploads`: exit 0; 89 discovered, 0 skipped; overlapping labels run some tests twice.
- `python manage.py test` SQLite: exit 0; 181 discovered, 10 skipped.
- `python manage.py test` isolated PostgreSQL 16: exit 0; 181 discovered, 5 skipped. The connection-closed log is from the existing simulated idle-timeout case.
- `python manage.py check` and `python manage.py makemigrations --check --dry-run`: exit 0; no model changes.
- `npm test -- --run`: exit 0; 6 tests passed. `npm run lint`: exit 0 with warnings. `npm run build`: exit 0 with large-chunk warnings; includes TypeScript build.
- `MOZ_DISABLE_CONTENT_SANDBOX=1 npm run test:browser`: exit 1; Chromium desktop and mobile viewport and Firefox passed; WebKit failed to launch. The Firefox setting is a test-environment workaround, not an approved production configuration. Synthetic browser media is not physical-device evidence.
- `docker build -f docker/Dockerfile.backend -t calsmart-master-local-check .`: exit 0. `docker run --rm --entrypoint python -e DEBUG=True calsmart-master-local-check manage.py test apps.voice.test_ffmpeg`: exit 0; 5 tests. Nginx syntax test with the project configuration and a local test backend hostname: exit 0.

## Architecture and other release gates

The legacy queue lock, retries and FIFO handling remain as documented in `CALSMART_QUEUE_ARCHITECTURE_REPORT.md`; no lease migration or compatible-worker rollout has been designed or validated. The historical single local synthetic result was 1.587 seconds enqueue latency during a 1.5-second mocked provider delay; no after-change benchmark was performed. Never interpret it as production performance.

Authentication/session handling, five-day document retention, multi-conversation reports, quota operations and browser lifecycle remain partial as detailed in the master tracker and `CALSMART_VOICE_IMPLEMENTATION_REPORT.md`. The new implicit-selection eligibility closes one ownership/validation gap but does not establish physical-file availability, full retention behavior or prompt/snapshot equivalence. The full original bug register and previously recorded evidence are in the voice implementation report; this continuation does not claim every bug closed.

Provider quotas and terms, actual billing scope, physical microphone/speaker and mobile tests, staging HTTPS/security headers, load testing, release approval and rollback rehearsal require external access and owner participation. Do not use live provider quota without authorization; no real email or provider use was performed. See `CALSMART_VOICE_UAT_CHECKLIST.md` for Windows local setup and owner test cases. Deployment and migration rollout remain unapproved; do not blindly reverse migrations.
