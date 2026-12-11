# Requirements Matrix

The complete version 2.1 specification is authoritative: `/Users/Business/Downloads/JARVIS_Complete_Architecture_and_NEXUS_Migration (1).md` (10 December 2026). All 33 sections remain in scope. This matrix tracks initial ownership; refine acceptance criteria only by citing the original section and wording.

| Specification area | Owner | Initial evidence / gate |
|---|---|---|
| 2, 3, 7, 8, 9, 28, 32: orchestration and agent runtime | 01 | Audit and dependency map, then staged implementation |
| 4, 13, security requirements in 20, 21, 26, 27 | 04 | Independent security review; no destructive tests |
| 5, 20, 24, database requirements in 30 | 02 | Memory inventory, migration safety, isolated restoration/reconciliation evidence |
| 6, 19, 31, frontend requirements in 25, 27 | 03 | HUD/reference audit and truthful operational state |
| 10, 11, 12, 14, 21, 22, 23, 25, 26, 27, 30 | 05 | Durable worker reliability and integrations, with focused recovery evidence |
| 15, 16, 29, 33 and acceptance criteria throughout | 06 | Independent current baseline, regressions and coverage gaps |

Cross-cutting invariants: original memory authority and preservation; least privilege; approvals for consequential actions; durable auditability; no unsupported operational claims; no production cutover without explicit user approval.

## Voice configuration input

The user selected Fish Audio for TTS and provided per-agent model IDs. Record and apply them when voice runtime implementation is activated; see [VOICE_CONFIGURATION.md](VOICE_CONFIGURATION.md). This mapping is configuration input only; TTS is not yet implemented or verified. SENTRY and D.U.M.-E. have no supplied ID and must not be assigned invented values.
