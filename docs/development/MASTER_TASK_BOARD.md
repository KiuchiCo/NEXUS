# J.A.R.V.I.S. Master Task Board

Updated: 12 December 2026 (Australia/Melbourne)

## Active wave

| Session | Task | Status | Acceptance evidence | Dependencies |
|---|---|---|---|---|
| 05 Reliability & Integrations (`01a264e6-ee77-79b1-aabf-ec28e8f5ccde`) | Worker leases, heartbeat, timeout, deduplicated dispatch, recovery supervisor, health reporting and recovery docs | Integrated into primary working tree; scoped worker slice verified | Primary checkout: 131 backend tests passed on disposable PostgreSQL 17/pgvector; 17 frontend tests and TypeScript passed. Session 04 reviewed exact final transport hashes. Migration remains unapplied in primary DB. | Separate whole-system stop controls and operational verification remain open; see Session 04 report |
| 02 NEXUS & Database (`01a264e6-e16a-7fd0-a143-255571c6bd17`) | Review migration safety and memory preservation | Worker and approval migration reviews complete; independent populated restore still open | `f1c0d2a84b63`, `b7083d12ce94`, `c8e24a0e6f31` reviewed on disposable PostgreSQL; all remain unapplied to authoritative DB | Separate-instance backup restore and key recovery before memory-safety approval |
| 06 Testing & QA (`01a264e6-d7ff-7d43-a6fe-432a68313137`) | Establish current baseline and test reliability races | Initial QA and Session 05 candidate retest complete; evidence copied to `agents/06-qa.md` | QA candidate: 140 backend tests plus 6 loopback wire-gate probes. Primary integration: 131 backend tests, 17 frontend tests and TypeScript passed. Containers removed. | Continue coverage for broader spec and whole-system controls |

## Wave 2 (active)

- 04 Security & Governance (`01a264e8-b62c-7fb0-82f3-e918a212d31b`, `jarvis/security-governance`): worker and per-approval dispatch reviews complete; bounded trigger duplication, recovery, uncertain-effect and stop-latency gaps remain.
- 01 Backend & Orchestration (`01a264e8-a1d2-7190-bdb0-417807537c83`, `jarvis/backend-orchestration`): approval-dispatch changes integrated in primary working tree; security and focused QA accepted the scoped per-approval path.
- 03 Frontend & HUD (`01a264e8-ac1c-7342-a8d6-05183b19cbe4`, `jarvis/frontend-hud`): HUD integrated; 26 frontend tests, typecheck and isolated-copy production build pass. Visual evidence and scope limits recorded in `agents/03-frontend.md`.
- 02 NEXUS & Database (`01a264e6-e16a-7fd0-a143-255571c6bd17`, `jarvis/nexus-memory`): final successor migration review passed both known physical schema shapes on disposable PostgreSQL 17; populated backup restoration and key recovery remain open. No migration applied to primary DB.
- 06 Testing & QA (`01a264e6-d7ff-7d43-a6fe-432a68313137`, `jarvis/quality-assurance`): focused final candidate acceptance passed 59 checks including control-collision probes; the earlier v2 broad suite passed 157 backend tests, but final corrective snapshot has not had a full-suite rerun.

## Rules

- This file is the shared handover channel because worktrees do not share uncommitted files automatically. Agents must report concise status in their own thread and update their individual progress note; Director transcribes accepted status here.
- Each worktree is isolated. Never assume another session sees newer changes until deliberately transferred or integrated.
- No migration is applied by Session 05. No specialist writes to the authoritative memory database.
- Preserve the current primary checkout; no reset, stash, clean, forced push or branch deletion.
- Integration is owned by Session 00 and requires independent review and verification.

## Findings requiring follow-up

- Session 02: migration `f1c0d2a84b63` is additive and has not been applied. Session 02 fixed the false-pass; five synthetic CLI tests and six independent QA checks passed. Session 00 copied the reviewed fix and tests into the primary checkout; all five tests pass there. Separate-instance restoration remains unverified; keep memory-safety gate open.
- Session 06 initial baseline: 119 backend tests, 17 frontend tests and frontend build passed. Four initial reliability regressions were corrected. Historical failing reservation-to-dispatch probe was later closed by the final header fence; see final QA probes and Session 04 scope review below.
- Approval-dispatch v2 is integrated in the current working tree. Independent review found and drove fixes for mixed-case/username-only URL credentials, trigger-value echoes in failed runs and workflow record writes, activity notification/broadcast redaction, malformed serialized audit events, unreadable-trigger recovery and safe preservation of authorized control values. New workflow trigger payloads store a redacted API-visible copy plus encrypted source payload, and event-derived tool/agent/integration/project targets require fresh approval. Security accepts the per-approval dispatch path with bounded limitations. QA passed 59 focused checks and the final collision probes; the earlier candidate baseline passed 157 backend tests plus 27 independent checks. Migration `b7083d12ce94` is restored unchanged and `c8e24a0e6f31` separately adds trigger ciphertext. Session 02 re-reviewed both known schema shapes successfully; both migrations remain unapplied. Occurrence deduplication, automatic workflow-tail recovery, target-side reconciliation and synchronous action stop latency remain limitations; separate-instance key recovery and crash-inventory runbooks also remain open. Keep the authoritative database untouched.
- Independent QA confirmed that duplicate scheduler/event delivery creates separate workflow runs and approvals, and approval of both duplicates can create two adapter effects. A completed approved step followed by a crash can leave the workflow tail pending; uncertain receipts remain unresolved even when synthetic target evidence is supplied, and no replay occurs. A synchronous admitted tool can delay stop acknowledgement until it settles. These are explicit gaps, not passing guarantees; see the QA session report.
- Fish Audio TTS now has encrypted key storage, per-agent model mapping, explicit enablement, per-message playback, opt-in auto-speak and playback-level HUD motion. Frontend TypeScript and Python syntax checks pass. Live provider verification awaits the user's Fish API key. Microphone input/wake-word and barge-in remain open; J.A.R.V.I.S. and VISION share the supplied model ID, while SENTRY/D.U.M-E. voice IDs are still unspecified.

## Security acceptance scope (Session 04)

Session 04 initially rejected callback revision `agents.py` 7d3e66e5 / `providers.py` fe7a831e: the reservation-to-transport gap allowed a provider call to begin after stop HTTP 200, and an unsynchronized settings write could clear a committed stop. Session 05's final candidate closed those worker-path races. Session 04's final review of `agents.py` 9d13d6f2 and `providers.py` f1a3f458 found no additional worker-only blocker for the pinned default HTTP/1.1 clients with a live PostgreSQL lock session through header write. QA's independent probes on that revision observed no post-stop handoff and one transport attempt per durable reservation. The primary checkout's backend suite and frontend checks also pass.

This is a scoped worker result, not whole-system emergency-stop sign-off. HTTP/2, cross-process and database-session-loss behavior remain unverified. A blocked header write can delay stop up to the provider timeout. Approval dispatch, scheduled/event workflow actions and automatic post-run extraction remain outside the worker gate; inherited approval idempotency and audit/privacy follow-ups are tracked in `agents/04-security.md`. The worker migration `f1c0d2a84b63` remains unapplied to the authoritative database.
