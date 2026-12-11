# J.A.R.V.I.S. Master Task Board

Updated: 11 December 2026 (Australia/Melbourne)

## Active wave

| Session | Task | Status | Acceptance evidence | Dependencies |
|---|---|---|---|---|
| 05 Reliability & Integrations (`01a264e6-ee77-79b1-aabf-ec28e8f5ccde`) | Worker leases, heartbeat, timeout, deduplicated dispatch, recovery supervisor, health reporting and recovery docs | Integrated into primary working tree; scoped worker slice verified | Primary checkout: 131 backend tests passed on disposable PostgreSQL 17/pgvector; 17 frontend tests and TypeScript passed. Session 04 reviewed exact final transport hashes. Migration remains unapplied in primary DB. | Separate whole-system stop controls and operational verification remain open; see Session 04 report |
| 02 NEXUS & Database (`01a264e6-e16a-7fd0-a143-255571c6bd17`) | Review pending worker-lease migration and memory-preservation evidence | Review, independent QA and Director integration complete; verifier fix is in the primary working tree | Migration file is unchanged and unapplied to the authoritative DB; backup verifier defect fixed; separate-instance recovery gap documented | Run isolated restoration evidence before memory-safety approval |
| 06 Testing & QA (`01a264e6-d7ff-7d43-a6fe-432a68313137`) | Establish current baseline and test reliability races | Initial QA and Session 05 candidate retest complete; evidence copied to `agents/06-qa.md` | QA candidate: 140 backend tests plus 6 loopback wire-gate probes. Primary integration: 131 backend tests, 17 frontend tests and TypeScript passed. Containers removed. | Continue coverage for broader spec and whole-system controls |

## Wave 2 (active)

- 04 Security & Governance (`01a264e8-b62c-7fb0-82f3-e918a212d31b`, `jarvis/security-governance`): worker-only review complete; first approval-candidate review found three high-severity blockers. Review of corrected candidate still required before integration.
- 01 Backend & Orchestration (`01a264e8-a1d2-7190-bdb0-417807537c83`, `jarvis/backend-orchestration`): corrected approval-dispatch candidate v2 prepared and tested in isolation; source changes and review handoff are not yet integrated in primary.
- 03 Frontend & HUD (`01a264e8-ac1c-7342-a8d6-05183b19cbe4`, `jarvis/frontend-hud`): HUD integrated; 26 frontend tests, typecheck and isolated-copy production build pass. Visual evidence and scope limits recorded in `agents/03-frontend.md`.
- 02 NEXUS & Database (`01a264e6-e16a-7fd0-a143-255571c6bd17`, `jarvis/nexus-memory`): approval migration review complete; schema/legacy preservation acceptable for isolated rehearsal. Confirmed MCP error receipt blocker and documented operational recovery caveats. No migration applied to primary DB.
- 06 Testing & QA (`01a264e6-d7ff-7d43-a6fe-432a68313137`, `jarvis/quality-assurance`): independent acceptance of original candidate completed; corrected v2 still needs independent QA. Director reran the v2 backend suite on a fresh ephemeral PostgreSQL/pgvector database: 157 passed.

## Rules

- This file is the shared handover channel because worktrees do not share uncommitted files automatically. Agents must report concise status in their own thread and update their individual progress note; Director transcribes accepted status here.
- Each worktree is isolated. Never assume another session sees newer changes until deliberately transferred or integrated.
- No migration is applied by Session 05. No specialist writes to the authoritative memory database.
- Preserve the current primary checkout; no reset, stash, clean, forced push or branch deletion.
- Integration is owned by Session 00 and requires independent review and verification.

## Findings requiring follow-up

- Session 02: migration `f1c0d2a84b63` is additive and has not been applied. Session 02 fixed the false-pass; five synthetic CLI tests and six independent QA checks passed. Session 00 copied the reviewed fix and tests into the primary checkout; all five tests pass there. Separate-instance restoration remains unverified; keep memory-safety gate open.
- Session 06 initial baseline: 119 backend tests, 17 frontend tests and frontend build passed. Four initial reliability regressions were corrected. Historical failing reservation-to-dispatch probe was later closed by the final header fence; see final QA probes and Session 04 scope review below.
- Approval-dispatch v2 patch `01fa565d780fc4105e4303b775d1efc63345e3fc6725427ad7972b2487c2347e` is still held outside primary pending fresh security sign-off. It pins workflow trigger revisions, treats explicit MCP error results as failures, and redacts credentials and echoes in run traces; 157 backend tests passed in both the implementing session and Director's fresh ephemeral PostgreSQL rerun, and the patch passes `git apply --check` against primary. Open controls still include scheduler/event occurrence deduplication, automatic workflow-tail recovery, target-side reconciliation, slow synchronous tool stop latency, and the reviewed broader workflow authority/scope concern. Migration `b7083d12ce94` passed isolated schema/legacy-row review; the separate-instance key-recovery and crash-inventory runbook caveats remain. Do not integrate or apply migrations to the authoritative database until corrected-candidate review is complete.
- Independent QA confirmed that duplicate scheduler/event delivery creates separate workflow runs and approvals, and approval of both duplicates can create two adapter effects. A completed approved step followed by a crash can leave the workflow tail pending; uncertain receipts remain unresolved even when synthetic target evidence is supplied, and no replay occurs. A synchronous admitted tool can delay stop acknowledgement until it settles. These are explicit gaps, not passing guarantees; see the QA session report.

## Security acceptance scope (Session 04)

Session 04 initially rejected callback revision `agents.py` 7d3e66e5 / `providers.py` fe7a831e: the reservation-to-transport gap allowed a provider call to begin after stop HTTP 200, and an unsynchronized settings write could clear a committed stop. Session 05's final candidate closed those worker-path races. Session 04's final review of `agents.py` 9d13d6f2 and `providers.py` f1a3f458 found no additional worker-only blocker for the pinned default HTTP/1.1 clients with a live PostgreSQL lock session through header write. QA's independent probes on that revision observed no post-stop handoff and one transport attempt per durable reservation. The primary checkout's backend suite and frontend checks also pass.

This is a scoped worker result, not whole-system emergency-stop sign-off. HTTP/2, cross-process and database-session-loss behavior remain unverified. A blocked header write can delay stop up to the provider timeout. Approval dispatch, scheduled/event workflow actions and automatic post-run extraction remain outside the worker gate; inherited approval idempotency and audit/privacy follow-ups are tracked in `agents/04-security.md`. The worker migration `f1c0d2a84b63` remains unapplied to the authoritative database.
