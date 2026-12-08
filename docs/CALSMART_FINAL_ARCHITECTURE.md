# Calsmart Assist — final architecture (STG-01..13, ARCH-01..04)

Base `master` `9954a1f`; all changes are uncommitted. This document consolidates the acceptance matrices; the detailed history is in `CALSMART_MASTER_IMPLEMENTATION_TRACKER.md`, and the queue design in `CALSMART_QUEUE_ARCHITECTURE_REPORT.md`.

## 1. Turn pipeline

```
enqueue (short txn, FIFO sequence)                          [visitor request returns]
  └─ worker: claim_head  — conditional UPDATE, DB NOW(), token + generation, lease = NOW()+120 s
       ├─ provider_admission.reserve  — Gemini ApiLimitConfig row lock; session/visitor/global/token limits
       ├─ generate_staged_turn       — reads only; NO open transaction; provider call here
       │     (heartbeat thread renews the lease on its own autocommit connection)
       ├─ record_provider_usage      — own transaction (survives business rollback / lease loss)
       ├─ admission.settle           — settled / released (provably no call) / uncertain
       └─ _commit_generated          — ONE transaction:
             fence(token, generation, processing, unexpired DB-time lease)
             revalidate_snapshot_for_commit (session → visitor → consultation/documents locks, fingerprint)
             persist_generated_turn: intent/audit, visual/financial, consultation, recommendation,
             discovery, identity/consent, title/roadmap/metadata, assistant message, queue completion
```

**The provider call happens outside any transaction.** `test_p01` (PostgreSQL) asserts `connection.in_atomic_block is False` during the call. While the provider is blocked, another connection acquires `SELECT … FOR UPDATE NOWAIT` on the conversation row.

`QUEUE_EXECUTION_MODE=locked` keeps the legacy single-transaction path as the rollback mode.

## 2. STG matrix

| ID | Requirement | Source | Evidence | Status |
|---|---|---|---|---|
| STG-01 | Consultation mutation planner (pure, immutable proposal) | `apps/ai/consultation_planning.py` | `test_consultation_planning` (5) | ACCEPTED |
| STG-02A | Product capability claims only from approved evidence | `apps/ai/capability_validation.py`, `render_product_consultation` | `test_capability_validation` (12), `test_visual_grounding`, g14–g15 | ACCEPTED (logic); production data blocked by DATA-01 |
| STG-02B | Narrative and report grounding on every non-product channel | `apps/ai/narrative_grounding.py`, `report_ai_service.py` | `test_narrative_grounding` (22), mutation checks | ACCEPTED (logic) |
| STG-03 | Intent and audit mutation planner | `apps/ai/intent_planning.py` | `test_intent_planning` (6) | ACCEPTED |
| STG-04 | Visualization, comparison and financial proposals; no unsupported numbers | `visual_comparison_planning.py`, `financial_adapters.py` | `test_visual_comparison_planning` (13), `test_financial_provenance` (7), `test_financial_adapters`, `test_visual_grounding` (11); STG04-T01–T18 matrix in the tracker | ACCEPTED |
| STG-05 | Queue metadata, roadmap and title planner | `queue_metadata_planning.py` | `test_queue_metadata_planning` (12) | ACCEPTED |
| STG-06 | Complete immutable `GeneratedTurn` | `staged_generation.py` | t02, t07 | ACCEPTED |
| STG-07 | Write-free generation (0 INSERT/UPDATE/DELETE) | `service.py::generate_staged_turn` | t01, t03, t05, t08 | ACCEPTED |
| STG-08 | Commit-time revalidation under the coordinated lock protocol | `revalidate_snapshot_for_commit`, `apps/visitors/coordination.py` | t10–t13, t16–t21, `PostgreSQLCoordinationLockTests` | ACCEPTED |
| STG-09 | All authoritative writes in one fenced transaction; usage outside it | `queue_service._commit_generated` | `test_l05`, `test_p06`, E05, E07 | ACCEPTED |
| STG-10 | Direct / queued / regeneration parity | `service.py`, `queue_service.py` | t14, t15, L09, E03 | ACCEPTED |
| STG-11 | DB-time renewable leases, independently visible heartbeat | `claim_head`, `_LeaseHeartbeat` | L02, L06, P03 | ACCEPTED |
| STG-12 | Fencing, stale-worker recovery, no stale overwrite | `fence`, `LeaseLost` | L03, L04, L07, L08, P04, P05, E02 | ACCEPTED |
| STG-13 | Later enqueue not blocked by an in-flight provider call | leased queue | P01, P02 | ACCEPTED (synthetic) |

## 3. ARCH matrix

| ID | Requirement | Satisfied by | Status |
|---|---|---|---|
| ARCH-01 | Staged turn: snapshot → write-free generation → revalidating atomic persistence (01A snapshots, 01B discovery, 01C–G staging/generation/persistence/integration) | STG-01..10 | ACCEPTED |
| ARCH-02 | Renewable, independently visible ownership instead of the long row lock | STG-11 | ACCEPTED |
| ARCH-03 | Fencing of every authoritative write; stale workers write nothing | STG-12 | ACCEPTED |
| ARCH-04 | Queue performance: enqueue not serialized behind the provider | STG-13 | ACCEPTED (synthetic; see §4) |

## 4. Benchmark (ARCH-04 / STG-13)

| Measurement | Value |
|---|---|
| Legacy locked mode, same-conversation enqueue during a 1.5 s mocked provider call | ~1,587 ms (single historical run) |
| Leased mode, same measurement (`test_p02`, PostgreSQL 16, loopback Docker, Windows 11) | 8.9–28.3 ms across eight runs (final full PostgreSQL run: 22.2 ms) |

This measures queue-lock contention only. **It is not an AI latency improvement:** provider latency, total response time and production load are unchanged and unmeasured. It must not be extrapolated.

## 5. Grounding boundary (STG-02B)

Product statements may come only from the controlled product renderer (product route) or from the validated product section of a report. Every other customer-visible unit is a general-guidance channel. Three independent layers protect it; each is covered by a mutation check.

| Layer | What it does | Mutation evidence |
|---|---|---|
| Evidence isolation | Product evidence (catalog, capabilities, knowledge) goes into the model prompt **only** on the product route. General, business and technical intents receive a vendor-neutral instruction instead. | Disabled → g19 fails (3 subtests) |
| Lexical trigger | Known product names of any status, CAL-prefixed brands, the company name outside fixed referrals and negated disclaimers, and first-person offerings. | Disabled → 14 failures + 2 errors |
| Evidence restatement | A unit that repeats product documentation without naming it: ≥ 4 shared content words, ≥ 60% coverage of one evidence text, **and** ≥ 2 shared adjacent content-word pairs (phrasing, not shared domain vocabulary). | Overlap disabled → g17, g20 fail. Phrase requirement removed → g21 and two general-advice regressions fail |

Unsafe units are discarded whole, never name-stripped. Replies keep the reference-free prefix and then add the controlled note. Report items that equal the visitor's own words are kept.

Channels: direct reply, queued reply, regeneration, offline fallback, follow-up chips, recommendations, nested `context_state`, roadmap, comparison text, conversation title, visualization text, AI report prose, deterministic fallback report, historical summaries. Email bodies are template-only.

## 6. Provider admission and accounting

`apps/ai/provider_quota.py` and the `AiQuotaReservation` ledger (`staff.0008`):

- **Reserve** before generation under the Gemini `ApiLimitConfig` row lock (`select_for_update`, leased mode). The ledger enforces:
  - per-session limit;
  - per-visitor limit (rolling 24 h);
  - global request quota: recorded usage plus `reserved` and `uncertain` reservations;
  - token quota.
- **Settle** after usage is recorded:
  - `settled`: a provider call was made;
  - `released`: no provider call was provably made;
  - `uncertain`: an exception or unknown outcome. These are never refunded.
- Usage (`ApiUsageLog`, `used_requests`, `used_tokens`) is recorded per provider call, including each corrective quality retry. It is written in its own transaction, so it survives business rollback and lease loss.
- Known limitation: token use is known only after a call, so concurrent in-flight calls can exceed `token_quota` by their own usage.
- In the legacy `locked` rollback mode, admission runs inside the caller's transaction without the row lock: best effort.

## 7. Edge security: rate limiting and CSP (2026-12-07)

```
browser ──HTTPS──> [TLS: nginx or LB] ──> nginx (CSP, security headers, SPA, /api proxy)
                                              │  X-Forwarded-For (+1 hop)
                                              v
                                 gunicorn × 3 (Django) ──> PostgreSQL
                                              │
                                              └──> Redis: rate-limit counters + Django cache
                                 worker (queue, reports, cleanup) ──> PostgreSQL
```

- **Rate limiting** (`apps/core/rate_limit.py`): `consume(keys, limit, window)` runs one Lua script that checks every key and increments all of them only if all are under the limit, so there is no check-then-set race between workers or containers. The window starts at the first hit; a key without expiry is repaired. Keys are `calsmart:rl:<scope>:sha256(identifier)`. `refund` never goes below zero; `reset` deletes.
  - Scopes: `staff_login:account`, `staff_login:address`, `otp_request:address`, `anonymous_session:address`. Addresses come from `core/client_ip.py` (`TRUSTED_PROXY_COUNT`).
  - Failure: any Redis error or timeout (0.5 s) raises `RateLimitUnavailable` → 503 `rate_limit_unavailable`. Readiness reports `rate_limit_store`.
  - Configuration: production requires Redis (`ImproperlyConfigured` otherwise). Tests always use the in-process backend unless the isolated-Redis B1 suite opts in.
- **OTP verification** claims an attempt with a conditional database update before the code is compared, so concurrent guesses cannot exceed the cap.
- **CSP** is set only by nginx (runbook §9). Scripts and workers are same-origin bundles (pdf.js worker served as `.mjs` JavaScript); styles allow `'unsafe-inline'` for Mermaid and charts; `blob:` is allowed for images and media only.
- **Quota truthfulness:** the admin console sends every limit it shows. `daily_budget_usd`, warning/critical thresholds and `alerts_enabled` are stored and displayed but are not enforced and trigger nothing; the UI says so. Enforcement is in `provider_quota.py` (§6).
