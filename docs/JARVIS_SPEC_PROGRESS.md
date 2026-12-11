# J.A.R.V.I.S. architecture specification progress

Tracks the 33 sections of the owner-provided `JARVIS_Complete_Architecture_and_NEXUS_Migration.md` against the
current codebase. “Partial” means some supporting code or UI exists; it does not mean the section's acceptance
criteria are met. This tracker is a delivery aid, not permission to change the authoritative memory store.

| Spec section | Status | Current evidence / remaining work |
|---|---|---|
| 1. Product Vision | Partial | J.A.R.V.I.S. is the visible product; the intended system-wide behaviors remain incomplete. |
| 2. Agent Roster | Partial | Eight primary identities exist; custom agents now have a reporting format and versioned lifecycle gates; role-specific permission policies and broad verified capabilities need more work. |
| 3. Agent Interaction and Collaboration | Partial | Central routing and bounded synchronous delegation exist; delegation now rejects broader project/memory/sensitive scope. Structured multi-agent plans, conflict resolution and durable collaboration records remain. |
| 4. Autonomy and Permission Model | Partial | Tool permissions and approvals exist; the tool gateway enforces record/project scope and sensitive-data policy. Agent model dispatch is fenced through request headers. Approval actions are revision-bound, reauthorized and claimed once per approval; autonomous event-derived target selection requires approval, and trigger data is encrypted with redacted public copies. Whole-system stop is still incomplete: duplicate event/schedule occurrences, workflow-tail recovery, target-side reconciliation, synchronous stop latency and post-run extraction controls remain. A separate policy engine and full L1/L2/L3 contract remain. |
| 5. Memory and Knowledge Architecture | Partial | Personal/shared/episodic memory, sources, embeddings and graph exist; task-scoped working memory, per-user ownership and broader retention controls remain. |
| 6. Application Interface | Partial | Session 03's reference-led Command Centre and eight color-coded agent workspaces are integrated, with Live Operations, System Intelligence, and Memory/Projects updates. The J.A.R.V.I.S. orb references are stored in `Interface Reference Images/`; playback now drives a subtle audio-level rotation/glow that respects reduced motion. Cross-agent context transfer, persistent handover audit and broader responsive acceptance remain. |
| 7. Technical Architecture | Partial | Existing FastAPI, React, PostgreSQL/pgvector, tool gateway and workflow services are retained. Worker claims, leases, heartbeat, timeout, supervisor recovery and health reporting are integrated in source; migrations `f1c0d2a84b63`, `b7083d12ce94` and `c8e24a0e6f31` remain unapplied to the authoritative database. Approval and workflow recovery boundaries and extraction isolation remain. |
| 8. Model Intelligence and Cost Management | Partial | Explainable difficulty lanes, configurable output caps/prices, run cost and optional budget ceilings exist. Every agent provider call has a durable attempt row with route reason, model, config fingerprint, usage, outcome and separate unverified state. Manual retries require revised request text and new evidence linked to the prior run. PostgreSQL transaction locking serializes agent-run budget checks and reservations, including in-flight calls. Task completion now requires a human-recorded verification against the current criteria and evidence; task runs alone do not pass it. Automated task-specific checks, evidence-driven Sonnet retry/Opus escalation, non-run LLM cost accounting, budget alerts, provider fallbacks and calibrated outcomes remain. |
| 9. Dynamic Agent Expansion | Partial | Custom agents now start proposed, paused and without access grants; scoped configuration, policy validation, a provider-backed no-tools/no-memory smoke run, version-bound approval, activation, suspension and retirement are enforced. This single-owner app has no separate administrator role; broad capability, security and reliability evaluations remain. |
| 10. Integrations and Tool Access | Partial | Integration and MCP registries, schemas, approvals and logs exist; coverage, idempotency contracts and runtime health need verification. |
| 11. Reliability and Failure Handling | Partial | Worker leases, heartbeats, deadlines, cross-process claims, supervised recovery, late-result fencing, worker health, emergency-stop transport admission and settings serialization are integrated. Primary checkout verification: 131 backend tests on a disposable PostgreSQL 17/pgvector database; QA candidate: 140 backend tests plus 6 loopback wire-gate probes. HTTP/2, cross-process/failure behavior and DB-session loss remain unverified; approvals and other autonomous dispatch paths still need their own stop/receipt controls. |
| 12. Observability and Auditability | Partial | Durable model-attempt rows and task-verification records now capture provider/model provenance, status, usage/cost estimates, human verifier, criteria snapshot, evidence and outcome. Request correlation, automated verification results, costs for non-agent-run LLM work and broader performance indicators remain. |
| 13. Privacy and Data Governance | Partial | Credential encryption/redaction and scoped agent tools exist; tenant isolation, data-at-rest encryption, retention/export/deletion and security review remain. |
| 14. Deployment Strategy | Partial | Local NEXUS development and PWA exist; cloud/local split, authenticated local agent and secure remote access remain. |
| 15. Implementation Roadmap | In progress | Foundation and core interface have advanced; emergency stop/resume covers part of Phase 5. Durable orchestration, governance, local execution and production gates remain. |
| 16. Initial Acceptance Criteria | Not complete | No broad end-to-end acceptance pass has been performed. |
| 17. Final Product Definition | In progress | Target identities and product boundary are established; autonomy and hybrid capabilities remain. |
| 18. Decisions Still Open | Pending owner input | Open product choices must be resolved before implementing features that depend on them. |
| 19. Agent Summoning and Interface Handover | Partial | Persistent text handover and activity log exist; transition animation/state, interruption handling and voice remain. |
| 20. NEXUS to JARVIS Transition Plan | Partial | Repository audit, protected backup, restore and representative read comparison exist. Cutover is not approved; a separate-host restore, off-device copy, broad reconciliation and rollback exercise remain. |
| 21. Laptop Access and Desktop Control | Not implemented | No authenticated local execution service; OS permissions, approvals and receipts must precede laptop access. |
| 22. Personal Intelligence and Proactive Assistance | Partial | Preferences and briefings use stored records; reliable routines, reminders and priority recommendations remain. |
| 23. Proactive Intelligence and Monitoring Engine | Partial | Scheduler, workflow triggers and notifications exist; reliable monitors, event-to-action policy and acceptance checks remain. |
| 24. Advanced Memory Intelligence | Partial | Metadata, provenance, hybrid retrieval and episodic records exist; contradiction handling, lifecycle policy and broader retrieval evaluation remain. |
| 25. Voice Interface and Conversational Runtime | Partial | Fish Audio TTS is wired with encrypted key storage, explicit enablement, per-agent model mapping, per-message playback, opt-in auto-speak, transient audio and audio-level hologram response. Live provider use awaits the user's API key. Speech input, wake-word, interrupt/barge-in and fuller turn-taking/privacy acceptance remain. |
| 26. Universal Integration Registry | Partial | Integration/MCP registries exist; registry contract, adapter coverage and capability validation remain. |
| 27. Multi-Device Continuity | Partial | Conversations persist and the PWA is responsive; device identity, handoff, offline queueing and reconnect behavior remain. |
| 28. Autonomous Project Management | Partial | Project/task workflows now gate completion on evidence-backed verification, preserve historical unverified completion as such, and surface unverified work in project health. Automated test/system checks, reliable cross-project coordination and release verification remain. |
| 29. Continuous Learning, Evaluation and Agent Quality | Not implemented | Run statistics exist, but evaluation records, quality scoring and controlled learning loop do not. |
| 30. Disaster Recovery, Resilience and Business Continuity | Partial | Encrypted local snapshot restored and row/file hashes reconciled. Key separation, off-device copies, RPO/RTO and isolated-host recovery remain. |
| 31. JARVIS Command Centre | Partial | Reference-led dashboard uses measured application state; emergency stop/resume is available under Settings → System. Unified cost/health and complete operations visibility remain. |
| 32. JARVIS Executive Intelligence | Partial | Research, planning and project insights exist; cross-project evidence, decision workflow and verified executive reporting remain. |
| 33. Implementation Priority and Delivery Sequence | In progress | Foundation work remains the active delivery stage; release gates are not met. |

## Implemented across this continuation

- Close agent tool-gateway scope leaks in direct memory lookup, search, tasks, decisions and graph traversal.
- Add explicit per-agent sensitive-data opt-in, with a second global opt-in for external providers and document-level
  `allow_ai` enforcement.
- Persist queued agent work across a process restart; interrupted in-progress runs are marked failed rather than
  replayed because external side effects cannot yet be resumed safely.
- Add configurable token pricing, model-call output caps and persisted agent-run cost, with optional run/task/agent/global budget ceilings.
- Persist each agent provider call with routing/config provenance, usage, outcome and a distinct verification state; require evidence and a revised objective for manual retries.
- Gate project task completion on human-recorded evidence tied to the current acceptance criteria, while retaining imported historical completions as explicitly unverified.
- Add a persistent system emergency stop that blocks new runs, cancels queued/running runs and stops later run-loop steps; document that already executing provider/tool work cannot be recalled.
- Gate custom agent registration through versioned configuration, policy validation, an isolated provider smoke run, approval and activation; start with zero grants and revoke approval when configuration changes.

### Model cost accounting limits

Rates are explicitly configured by the owner under Settings → Model routing, keyed by provider ID and model ID;
no third-party price list is treated as current. Budget estimates reserve a configured maximum output and estimate
input tokens from UTF-8 payload size. A PostgreSQL transaction-scoped advisory lock serializes the budget check
and creation of an in-flight reservation; successful usage settles that reservation in the same transaction as
run totals. Failed or ambiguous provider requests retain their estimate as reserved spend for safety. Token
estimation remains approximate, actual charges on ambiguous calls cannot be reconciled automatically, and
extraction/intelligence/document-summary calls are not yet included. Restart recovery marks a stranded in-flight
attempt `unknown` and keeps its estimate reserved rather than assuming it incurred no charge. Defaults leave
budgets disabled.

### Model attempt and retry limits

Each agent provider call is stored before dispatch, so interrupted calls become visible as `unknown`; successful
responses remain `unverified` until a future evidence-based verifier is implemented. Infrastructure/provider
errors and budget/pricing blocks receive distinct attempt outcomes. Manual retry now requires changed request text
plus evidence and records the source run. This does not yet implement automated Sonnet retry or Opus escalation;
the system must not infer task success from a model response or the run's `completed` execution state.

Task completion now has a separate authenticated verification record. A user must record passed/failed outcome and
evidence against a snapshot of the current criteria; a linked agent run must belong to the task and be complete.
Passing evidence is consumed once when moving the task to done. Direct API/tool status changes cannot bypass the
gate. Pre-existing completed tasks are backfilled as `unverified`, retained for history, and excluded from verified
project progress until checked. This is human review evidence; automatic criterion-specific test execution remains.

The additive migrations through `e73a91d2c640` are applied to the local NEXUS database. The latest full backend suite
passed after adding lifecycle gates (119 passed); frontend TypeScript compilation, Python compilation, Graphify refresh,
and `git diff --check` also passed. The isolated lifecycle smoke test checks a live provider response, reporting format,
and absence of memory/tool access; it is not the broader capability, security or reliability evaluation required before
production readiness. This is implementation evidence for changed surfaces, not acceptance evidence for all 33 sections.

Emergency stop/resume is stored in the existing agent settings row and exposed through authenticated system endpoints
and Settings → System. Queued and running run records are marked cancelled. A synchronous provider or tool call already
in progress may finish; the run loop checks cancellation before processing a provider response and before each next
tool call. This is cooperative cancellation, not a hard process or operating-system kill.

## Release boundary

The original NEXUS database remains authoritative. No memory conversion, deletion or store cutover is part of this
work without a separately verified migration and explicit owner approval. Features that require device control,
external integrations, production deployment or sensitive data sharing remain bounded by their corresponding
permission and review gates.

Fish Audio TTS implementation now exists; its live provider path awaits the user's API key. The user specified voice model IDs for J.A.R.V.I.S., VISION, E.D.I.T.H., F.R.I.D.A.Y., K.A.R.E.N. and ULTRON; see `docs/development/VOICE_CONFIGURATION.md`. SENTRY and D.U.M.-E. IDs remain unspecified. Speech input, wake-word and interruption controls remain open.
