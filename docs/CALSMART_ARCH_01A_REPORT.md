# ARCH-01A snapshot and staged-result foundation

## Acceptance decision

Snapshot-discovery continuation: queued discovery inputs now come from the existing snapshot and the resulting proposal is represented in the staged-result contract. The complete generator still does not consume the snapshot; coherent reads and proposal coverage remain incomplete. ARCH-01A remains NOT ACCEPTED.

Critical-path continuation: no ARCH-01A acceptance is claimed. Discovery planning now has its own immutable input and proposals, but it currently loads those inputs from the ORM rather than consuming `TurnContextSnapshot`.

Master implementation continuation: regeneration snapshot preparation now checks that the assistant target resolves to the supplied user turn, including the existing legacy nearest-preceding-user fallback. Snapshot values now include identity and consent records, excluding OTP fields, and snapshot representations no longer print their contents. Implicit document eligibility is shared with legacy prompt retrieval and requires matching visitor ownership plus valid, ready, active and unexpired status. `SnapshotContractTests.test_t13_regeneration_rejects_an_unrelated_turn`, `test_t14_regeneration_supports_legacy_nearest_preceding_user`, `test_t15_identity_and_consent_changes_update_fingerprint_without_otp`, and `test_t16_implicit_documents_share_owner_and_validation_rules` cover these additions. Physical file availability, complete snapshot parity, coherent concurrent reads, full proposal coverage and snapshot-driven generation remain open. ARCH-01A is still not accepted.

**Not yet accepted.** A read-only snapshot and initial immutable proposal types are implemented and exercised by the queue preflight. The twelve dedicated tests pass. The initial result types do not yet represent every existing structured response and every discovery/consent operation, and snapshot coverage has not been proven equivalent to all data consumed by the legacy orchestrator (including its implicit attachment selection and retrieval). The legacy generator does not consume the snapshot. Those gaps prevent claiming a complete contract. ARCH-01 overall remains incomplete; production remains NO-GO and voice remains disabled.

## Contracts and changed files

`backend/apps/ai/turn_contracts.py` contains frozen snapshot dataclasses for session, conversation, visitor, consultation, message, attachment and the whole turn; nested values are converted to immutable tuples and primitive values. The staged result has typed intent, consultation, discovery, conversation, recommendation, visualization, comparison and telemetry proposals. `snapshot_fingerprint` and `assistant_reply` are required; proposals and deferred effects are conditional, and telemetry is a separate tuple. Constructor validation rejects mutable nested lists, dictionaries and ORM objects. The initial types are not a replacement for domain models and create no tables.

`backend/apps/conversations/queue_service.py` invokes `prepare_turn_snapshot` for an enqueued message with a session immediately before the existing orchestrator call. This is a transitional preflight: the result is not passed into generation, the original outer queue lock remains, and no staged mutations are applied. The preflight rejects closed sessions or invalid explicitly referenced attachments. Other legacy paths, including direct calls and regeneration, do not yet invoke it. `backend/apps/ai/test_turn_contracts.py` contains the dedicated tests. No migration was added.

## Authorization and version semantics

Preparation requires the session secret of an active, not-ended, not-cleared session. Conversation session and visitor must match, the conversation must be active, and the current message must be an active user message in that conversation. Explicit attachment IDs must be unique, owned by the same visitor and conversation, active, unexpired, valid and ready. The optional regeneration target must be an active assistant message in the same conversation and resolve to the specified user turn, using its explicit metadata or the legacy nearest-preceding-user fallback. The caller must protect the token; it is not stored in the snapshot.

The SHA-256 fingerprint covers copied session status, conversation identity and selected state, visitor fields, identity and consent records, optional consultation values, existing intent/discovery records, selected messages up to the current message, explicit and eligible implicit attachment values and optional regeneration target. Later user messages are excluded; conversation queue counters, processing flag and conversation `updated_at` are deliberately excluded. A future fenced persistence service must re-authorize and compare the relevant state under an appropriate transaction, check current time against attachment expiry, and address changes between the snapshot reads. A fingerprint alone does not enforce stale-state rejection. Preparation is multiple reads and is not a consistent database snapshot when called outside an appropriate transaction. It includes sensitive visitor and attachment content; do not log or expose snapshots or their fingerprints.

## Dedicated tests

All tests are in `SnapshotContractTests` in `backend/apps/ai/test_turn_contracts.py`; `python manage.py test apps.ai.test_turn_contracts` exited 0: 12 tests, 0 skips. Results cover the implemented behavior, with limits noted above.

| Requirement | Test | Result and limitation |
|---|---|---|
| T01 construction | `test_t01_complete_snapshot` | Pass; field presence, not full legacy-context equivalence |
| T02 absent state | `test_t02_missing_consultation` | Pass |
| T03 read-only | `test_t03_preparation_is_read_only` | Pass; checks SQL writes and missing state |
| T04 immutability | `test_t04_nested_immutability` | Pass; frozen fields, tuples and mutable input rejection |
| T05 concrete values | `test_t05_no_live_models_or_querysets` | Pass for constructed snapshot |
| T06 unauthorized | `test_t06_other_session_denied` | Pass |
| T07 invalid session | `test_t07_closed_session_denied` | Pass; inactive-session case |
| T08 attachments | `test_t08_attachment_ownership_and_expiry` | Pass for explicit IDs; implicit legacy attachment selection remains |
| T09 versions | `test_t09_fingerprint_context_and_later_message` | Pass for consultation creation and later enqueue; other change cases remain |
| T10 staged result | `test_t10_result_construction_does_not_write` | Pass; initial subset of proposal fields |
| T11 telemetry | `test_t11_telemetry_separate` | Pass; proposal construction only |
| T12 integration | `test_t12_queue_preflight_integration` | Pass with mocked orchestrator; no staged result is applied |

## Regression

Final full `python manage.py test` exited 0 on SQLite (177 tests, 10 skipped) and with `DATABASE_URL` pointing to isolated PostgreSQL 16 (177 tests, 5 skipped). `python manage.py check` and `python manage.py makemigrations --check --dry-run` exited 0. The PostgreSQL connection-closed log is from the existing simulated idle-timeout test. No live provider calls were used.

## Remaining dependencies

Complete proposal coverage and snapshot parity with actual prompt, attachment, discovery, identity and consent reads; establish regeneration target relationships and concurrent-read consistency; add broader version-change tests; integrate generation and a transactional, revalidating persistence service; then implement renewable leases and fencing. None of those guarantees follows from the new preflight.
