# Queue architecture: ARCH-01, ARCH-02, ARCH-03

## Status

Independent review correction: response product and quality validation now occurs before authoritative turn writes, queued snapshots use logical FIFO user/assistant relationships, and regeneration uses an inner rollback savepoint. Required intent/audit failures propagate. The synthetic long-transaction design and its stale-state/lease limitations are unchanged; these corrections do not constitute a staged pipeline.

Staged-orchestration continuation: queued prompt history and intent-message attribution now use the prepared snapshot, avoiding later queued messages in the current turn. The provider, most generation inputs and authoritative writes remain in the legacy long transaction. ARCH-01, ARCH-02 and ARCH-03 remain unaccepted; no after-change performance result exists.

Snapshot-discovery continuation: queued turns now pass the preflight snapshot to discovery planning. The resulting immutable discovery proposal is carried in a `StagedTurnResult` and applied in the existing legacy transaction. The carrier does not include the complete turn; the rest of generation still reads live ORM state and runs inside the long queue transaction. It does not implement a revalidating commit or fencing.

Critical-path continuation: discovery now has a read-only ORM preparation step, a zero-query `calculate_discovery` planner producing immutable proposals, and an explicit transactional application step. The legacy orchestrator invokes this sequence immediately; it is not yet snapshot-driven or fenced and the queue still holds its long transaction. See `CALSMART_MASTER_IMPLEMENTATION_TRACKER.md` for the continuation checkpoint. ARCH-01 and queue acceptance remain unmet.

ARCH-01A has an initial immutable snapshot, proposal contracts and a queue preflight, but is **not accepted**: full proposal coverage and equivalence to the legacy orchestrator's implicit context reads remain unproven. See `CALSMART_ARCH_01A_REPORT.md`. The preflight does not move provider calls outside the existing transaction or enforce stale-result rejection.

**Recovery continuation: ARCH-01 remains NOT MET.** Missing consultation state is now represented by an unsaved model during generation. Intent classification, visitor intent/category saves and the intent audit are deferred until a successful provider result, and those writes plus the existing post-generation function run in a nested atomic block. Direct callers use an unsaved user message for prompt history and persist it after successful generation. Mocked provider failure tests cover both existing and direct-caller user messages. An injected exception at the post-generation boundary rolls back classification and audit writes. These changes do not implement an immutable authorized snapshot, a staged result, independent discovery calculation, revalidation or an atomic assistant-message commit. Provider telemetry remains separate; discovery and optional visual persistence still contain broad exception handlers. The queue still holds its outer transaction over the provider call.

**ARCH-01 acceptance: NOT MET.** The continuation extracted the existing post-generation updates into `_persist_generated_turn`, but this is not an independent transactional persistence service: classification, audit and state creation still write before generation; the discovery extractor and other writes remain coupled to application; there is no typed snapshot/result, authorization/version revalidation, or atomic assistant-message-plus-business-state contract. The queue still calls the provider within its long transaction. Existing protections must remain in place until the full staged path and ownership protocol are implemented and verified.

**Incomplete; production NO-GO.** The context-value calculation has been extracted into `_build_turn_context`, and the Gemini invocation and fallback policy into `AIOrchestrator._generate_provider_response`. The provider method returns parsed output, an error and telemetry proposals without database reads or writes; `_persist_provider_telemetry` applies those proposals separately. Existing prompts, provider model policy, fallback and corrective-retry behavior remain in use. These helpers are not an authorized versioned snapshot or staged business commit. The queue still calls `process_turn` within the existing PostgreSQL transaction and therefore **still holds the conversation lock during Gemini calls**. No renewable lease, claim heartbeat or staged atomic business-state commit has been implemented in this increment.

This boundary is a first step, not a safe basis for removing the existing transaction. `process_turn` performs other writes before and after the extracted call. A lease only around the final message would allow an expired worker to persist consultation data, intent classifications, visitor state or other derived records. Gemini requests can repeat after an ambiguous failure or rollback; exactly-once external execution is not guaranteed.

## Trace of the current turn

| Operation | Current classification and location |
|---|---|
| User message and sequence | Immediate transaction: `ConversationQueueService.enqueue_message`, under the conversation row lock. Attachments are validated and stored as IDs. |
| Queue claim and worker ID | Immediate mutation inside the long queue transaction: `process_conversation_queue` and `_process_owned_conversation_queue`. The worker ID is not an independently renewable fencing token. |
| Consultation, visitor, conversation and history | Reads in `AIOrchestrator.process_turn`; `_build_turn_context` computes existing context values without database access. Missing consultation state and direct-caller messages are unsaved during provider execution and persisted after a successful result. |
| Attachment content and images | Reads from owned document rows and private files, after queue readiness checks. Expiry and deletion can change while a future short transaction is absent, so revalidation will be required before application. |
| Classifiers, knowledge retrieval and prompt construction | Primarily computation and reads. Classification, visitor intent/category, conversation intent and audit writes are deferred until after successful generation, but are not yet represented in a staged result. |
| Gemini calls and corrective retry | External side effects in `_generate_provider_response`; no database access in this extracted method. It returns proposed telemetry events. External calls can be duplicated if the worker fails. |
| Provider usage telemetry | Proposed events are applied by `_persist_provider_telemetry` after provider execution, currently inside the same long queue transaction. A rollback can still lose usage accounting; account-side usage must be reconciled. |
| Consultation state, title, recommendations, diagrams and comparisons | Immediate database writes later in `process_turn`; progressive `BusinessDiscoveryExtractor` also writes business fields and follow-up data. These are not yet staged or independently fenced. |
| Assistant response and queue completion | `ConversationQueueService._process_owned_conversation_queue` applies metadata, response and completion under the same long transaction. The transaction lock prevents competing compliant queue workers from committing simultaneously, but blocks concurrent enqueue and is not a renewable lease. |
| Regeneration | `regenerate_assistant_message` uses the same long transaction/lock and calls the same orchestrator. It must be included in any replacement. |
| Reports and session closure | Session closure and report worker are separate workflows. Pending report handling depends on queue state; a future lease design must define session closure and stale completion policy consistently. |

The indirect `BusinessDiscoveryExtractor` path also creates and supersedes `ExtractedBusinessField` records, updates or creates `VisitorIdentity`, and can save visitor profile/category and conversation follow-up state. These mutations currently run from `_persist_generated_turn` with broad exception handling, and are not independently staged. A source search for `@receiver`, `pre_save`, `post_save` and `on_commit` under `backend/apps` found no explicit registrations or callbacks; this search alone does not prove that model methods or third-party code have no side effects.

## Changed files and migration

- `backend/apps/ai/service.py`: extracts context-value calculation and provider invocation, and separates telemetry proposals from persistence while retaining existing callers and transaction behavior.
- `backend/apps/ai/service.py` (ARCH-01 continuation): groups the existing post-generation consultation, recommendation, visualization and discovery updates in `_persist_generated_turn`; the same callers and outer transaction are retained.
- `backend/apps/ai/test_provider_boundary.py`: verifies mocked success and failure generation cannot access the database and that telemetry proposals update the existing usage records when explicitly applied.
- `docs/CALSMART_QUEUE_ARCHITECTURE_REPORT.md` and the main voice implementation report document this partial increment.

No migration was added in this increment. The existing worker schema and prior voice migrations are unchanged.

Baseline at the start of the ARCH-01 continuation: branch `master`, HEAD `b1fe575a5e6bea7528362b09f66330614a893596`, with pre-existing modified and untracked voice, queue, security, frontend and documentation files. `makemigrations --check --dry-run` reports no model changes; no new migration was introduced. The historical results above predate the continuation.

## Outstanding implementation and verification

Recovery acceptance audit: ARCH01-T01 (independent read-only preparation), T02 (full generation), T03 (classification staging), T04 (discovery staging), T05 (complete atomic application), T06 (complete rollback), T07 (stale snapshot), T08 (session closure), T09 (attachment expiration), T10 (regeneration), T11 (provider failure), T12 (telemetry separation), T13 (business behavior equivalence) and T14 (independent transaction boundary) are **not accepted**. `ProviderTelemetryTests.test_failed_provider_does_not_create_consultation_or_intent_records` covers a limited T11 case with an existing user message. `ProviderTelemetryTests.test_post_generation_failure_rolls_back_classification` covers a limited T06 case; neither test exercises a staged result, discovery failure or assistant-message rollback. Existing provider-boundary tests cover only the extracted Gemini helper, not the full generation phase.

Create an authorized immutable context snapshot and context version; move all pre/post-provider business writes into explicit proposals; execute all Gemini fallback/corrective calls outside application transactions; atomically claim and renew a database-time lease using a unique token or monotonic generation; and validate the token, lease, session, context and attachment state before one short commit of every proposed business write and the assistant message. Regeneration, retries, session closure, cancellation, telemetry and report dispatch must use compatible ownership rules. Design a durable, idempotent treatment for external side effects; do not assume that assistant-message deduplication fences the rest of the orchestrator.

Existing PostgreSQL tests cover the prior long-lock approach, not the requested lease architecture. There is no evidence yet for lease renewal, competing claims under the proposed design, stale intermediate-write rejection, process-kill recovery, or unlocked enqueue while Gemini runs. No before/after performance benchmark or connection-utilization measurement has been performed. Do not interpret the pure provider-boundary test as proof that the queue invokes it outside a transaction.

One local synthetic baseline on isolated PostgreSQL 16 used a mocked provider delayed by 1.5 seconds. The provider observed `connection.in_atomic_block == True`, and enqueueing a second message in the same conversation took 1.587 seconds. This single measurement illustrates the existing contention; it is not a production benchmark or an after-change comparison, and it consumed no provider quota.

Full backend regression after this increment: SQLite 162 tests passed with 10 skips; isolated PostgreSQL 16 162 tests passed with 5 skips. Django system checks and `makemigrations --check --dry-run` passed. These results verify existing behavior and the extracted boundary, not the outstanding lease requirements.

ARCH-01 continuation verification (working tree, no live provider): `python manage.py test` exited 0 on SQLite (162 tests, 10 skipped) and, with `DATABASE_URL` set to the isolated PostgreSQL 16 test instance, exited 0 (162 tests, 5 skipped). `python manage.py test apps.ai apps.conversations apps.voice` exited 0 (100 tests, 10 skipped on SQLite). `python manage.py check` and `python manage.py makemigrations --check --dry-run` exited 0. The PostgreSQL idle-timeout test intentionally logs a closed connection. No tests yet establish the requested staged-result, stale-snapshot, failure rollback or outside-transaction guarantees; ARCH-01 remains unaccepted.

Recovery continuation final-code verification: `python manage.py test` exited 0 on SQLite (165 tests, 10 skipped) and on isolated PostgreSQL 16 (165 tests, 5 skipped). `python manage.py test apps.ai.test_provider_boundary apps.ai` exited 0 (59 tests; overlapping labels run some tests twice). The system and migration checks exited 0, with no model changes detected. These regressions do not establish the outstanding architecture acceptance tests above.

## Rollback

Revert the reviewed provider-boundary changes and their tests using the normal change process if needed. There is no new schema migration to reverse. Keep voice disabled and do not deploy until the architecture, security and acceptance gates are closed.
