# Session 05 — Reliability & Integrations

Updated 11 December 2026 (Australia/Melbourne).

## Wave 1 candidate

Worktree `/Users/Business/.codex/worktrees/ec19/NEXUS`, branch `codex/jarvis-worker-reliability`, base `7f48d81`. The candidate is an incremental patch over the worktree snapshot, which includes uncommitted J.A.R.V.I.S. changes. The branch ref identifies the worktree and base commit. The code and test patch passes `git apply --check --whitespace=error` on the Director's current checkout. The Director's checkout has its own progress-note placeholder and newer board entries. Sync this recovery note and the Session 05 board row separately.

- PostgreSQL claims a queued run once. Each process deduplicates submissions and has four worker slots. The supervisor checks for persisted work every 10 seconds, even with the workflow scheduler disabled. A transaction-scoped PostgreSQL advisory lock serializes sweeps across processes. Another API process can sweep after a process stops.
- Workers renew 45-second leases every 10 seconds. The run timeout defaults to 900 seconds and starts at claim. The deadline and lease use PostgreSQL time. The earlier bound determines whether the run timed out or lost its lease. Running rows with lease fields missing are treated as abandoned after a 90-second legacy grace period from their start or creation time. An earlier run deadline still applies.
- The worker and supervisor use the same terminal transitions. A lost lease ends the run as `failed` with a recovery reason. A deadline ends it as `timed_out`. Active descendants are cancelled and anybody holding an old lease is fenced from recording a model result. Unsettled provider attempts become `unknown` and keep their estimated costs reserved. Only unclaimed top-level runs can be dispatched by recovery.
- A successful emergency-stop response fences new worker model requests. Workers recheck after reserving cost. The HTTP transport revalidates under the same PostgreSQL lock and holds it through the request header write. The worker releases it before streaming the request body or awaiting a provider response. Lease-owned model calls use a single client transport attempt per durable reservation. The model attempt records the reservation. The `model_handoff` run step records entry into the guarded header write and links to the attempt ID. It can include a proxy CONNECT. Routine agent settings updates, stop and resume serialize through the same database lock.
- Authenticated `GET /api/system/status` reports queue depth, oldest queued time, running and live lease counts, recoverable runs, recent timeouts, process-local pool occupancy, and supervisor state. `GET /api/system/diagnostics` surfaces degraded execution. `GET /api/health` remains process liveness.

## Recovery procedure

1. Open System diagnostics and inspect the supervisor state and time of its latest check. Check queued age, local worker occupancy, and the difference between running jobs and live leases.
2. Open the agent run and its model attempts, tool executions, and descendants. Use the activity reason to distinguish a lost lease, a hard deadline, cancellation, or emergency stop.
3. Reconcile each possibly executed action against a provider or integration receipt and the target's current state before using the evidence-based retry endpoint. Supply new input and the observed failure evidence. For an uncertain model call, compare the reserved estimate with provider usage or billing. Preserve the reservation until reconciliation.
4. If recovery checks remain stale, inspect API process logs and database connectivity. An API process with a healthy database connection can resume sweeps. Protect any potentially executing legacy jobs during deployment by draining old binaries before starting lease-aware workers.

A Python thread cannot interrupt an in-flight provider or tool call. A blocked call can occupy a process slot after its run is terminal. Stop waits for a header write already in progress or an admitted tool transaction that holds the execution lock. The reviewed HTTP clients use a 300-second operation timeout, so a stalled write can delay the stop response. Per-request evidence depends on a live PostgreSQL lock session through the header write. If that session disappears during a write, a worker socket can outlive the lock and the provider outcome requires reconciliation. A local handoff records transport entry and may precede a partial write. Provider receipts or billing are the evidence for remote acceptance or cost. The reconciler preserves uncertainty and never automatically replays that run. A restart frees process-local slots and the remaining durable queue is eligible for dispatch. The recovery check timestamp and slot counts are local to the API process that served the request. PostgreSQL run and lease counts are shared.

## Migration and review

Session 02 reviewed `f1c0d2a84b63` as additive and identified null leases on pre-existing running rows. The revision is unchanged (SHA-256 `0f84a2a6a7b16a450f6bc8fbdba47e8e34dc04026eca6e3aa570c60ae34af437`). Move it through the Director's migration gate after review, isolated rehearsal, and a drain of old workers. The original NEXUS memory store remains authoritative.

Session 04 found no remaining worker-only blocker for the pinned default HTTP/1.1 transports and a live PostgreSQL admission-lock session. It independently verified that both transports wrote headers inside the guard, released it before body and response I/O, and released it exactly once on write failure. The in-memory checks covered HTTPCore 1.0.9 and Anthropic's HTTPCore2 2.16.2. HTTP/2 and database-session-loss cases remain unverified. The approval queue, independent workflow dispatch and completed-run memory extraction need a separate whole-system stop review. Session 06 reproduced a reservation-to-adapter gap in an earlier candidate. The updated regression pauses before adapter admission and again before the transport admission, and checks for zero provider calls alongside the cancelled run and its unknown reserved attempt.

## Verification

The disposable PostgreSQL 17 + pgvector database was named `nexus_test_s05`. The local `jarvis05_schema` pytest plugin used ORM metadata to create test tables. PostgreSQL supplied both the lease clock and the transaction locks. The migration was left unapplied and the authoritative database was outside this test setup.

| Command | Result |
|---|---|
| `python -m pytest -p jarvis05_schema -q backend/tests` | 131 passed in 10.06 s |
| `python -m pytest -p jarvis05_schema -q /private/tmp/jarvis05-qa` | 9 passed in 1.80 s, including Session 06's unmodified stop-before-dispatch probe. The copied in-flight fixture paused after admission and the expiry assertion used the database clock. |
| `npm run test && npm run typecheck` | 17 frontend tests passed and TypeScript passed in the temporary frontend copy. |
| `graphify update .` | Rebuilt 1,844 nodes and 6,524 edges. The code graph can be regenerated after integration. |
| `git diff --check` | Passed. |

The pytest runs used the existing NEXUS backend virtual environment with `/private/tmp` and the candidate's `backend/` on `PYTHONPATH`. The default repository fixture drops its target schema. Point it at a disposable instance with `NEXUS_TEST_DATABASE_URL`. The Director owns the integration and any migration rehearsal.

## Future voice runtime

The user selected Fish Audio for text-to-speech. The [voice configuration reference](../VOICE_CONFIGURATION.md) in the Director's checkout records these assignments.

| Agent | Fish Audio model ID |
|---|---|
| J.A.R.V.I.S. | `14129c3e320149449d6bada6862f7338` |
| VISION | `14129c3e320149449d6bada6862f7338` |
| E.D.I.T.H. | `f6e34c10ebb942b0bd20f69ce502af6c` |
| F.R.I.D.A.Y. | `52f96bd908cd4509b3c98fd8cee40d6d` |
| K.A.R.E.N. | `3af3aace1a9e4b728ace53d0ffb67992` |
| ULTRON | `80b49b8aebaa4ada87b19ff5ac94122b` |
| SENTRY | Pending |
| D.U.M.-E. | Pending |

J.A.R.V.I.S. and VISION intentionally share a model ID. TTS implementation remains future voice-runtime work.
