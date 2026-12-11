# J.A.R.V.I.S. Development Team Registry

Updated: 11 December 2026 (Australia/Melbourne)

All six Codex specialist threads are being created under the local `NEXUS -> J.A.R.V.I.S.` project. The shared product specification is `/Users/Business/Downloads/JARVIS_Complete_Architecture_and_NEXUS_Migration (1).md` (version 2.1, 10 December 2026). The current repository has substantial uncommitted work; specialist worktrees are based on that snapshot to preserve it. Each specialist has an isolated worktree and branch. The Director integrates reviewed work.

| Session | Requested model / effort | Actual model / effort | Assignment | Status | Thread ID | Branch and worktree |
|---|---|---|---|---|---|---|
| 00 - JARVIS Development Director | GPT-6.2 Astra / High | GPT-6 Luna / Medium | Architecture, coordination, integration, independent review | Active | `01a25e4d-55c5-7fb1-91b4-235718e39bc2` | `main` — `/Users/Business/NEXUS` |
| 01 - Backend & Orchestration | GPT-6.2 Sol / High | GPT-6.2 Sol / High | Sections 2, 3, 7, 8, 9, 28, 32 | Approval dispatch integrity implementation and tests in progress | `01a264e8-a1d2-7190-bdb0-417807537c83` | `jarvis/backend-orchestration` — `/Users/Business/.codex/worktrees/6d62/NEXUS` |
| 02 - NEXUS & Database | GPT-6.2 Astra / High | GPT-6.2 Astra / High | Sections 5, 20, 24 and Section 30 database requirements | Verifier fix integrated and reverified | `01a264e6-e16a-7fd0-a143-255571c6bd17` | `jarvis/nexus-memory` — `/Users/Business/.codex/worktrees/d549/NEXUS` |
| 03 - Frontend & HUD | GPT-6.2 Sol / Medium | GPT-6.2 Sol / Medium | Sections 6, 19, 31 and frontend requirements in 25, 27 | HUD integrated; 26 tests, typecheck, build and isolated browser checks passed | `01a264e8-ac1c-7342-a8d6-05183b19cbe4` | `jarvis/frontend-hud` — `/Users/Business/.codex/worktrees/521e/NEXUS` |
| 04 - Security & Governance | GPT-6.2 Astra / High | GPT-6.2 Astra / High | Section 4, Section 13, security requirements in 20, 21, 26, 27 | Worker-only review complete; approval slice criteria delivered; candidate review pending | `01a264e8-b62c-7fb0-82f3-e918a212d31b` | `jarvis/security-governance` — `/Users/Business/.codex/worktrees/19c1/NEXUS` |
| 05 - Reliability & Integrations | GPT-6.2 Sol / High | GPT-6.2 Sol / High | Sections 10, 11, 12, 14, 21, 22, 23, 25, 26, 27, 30 | Worker reliability integrated and verified; follow-up paths remain open | `01a264e6-ee77-79b1-aabf-ec28e8f5ccde` | `codex/jarvis-worker-reliability` — `/Users/Business/.codex/worktrees/ec19/NEXUS` |
| 06 - Testing & Quality Assurance | GPT-6.2 Sol / Medium | GPT-6.2 Sol / Medium | Sections 15, 16, 29, 33 and acceptance criteria throughout | Reliability candidate reverified; approval acceptance plan ready for next candidate | `01a264e6-d7ff-7d43-a6fe-432a68313137` | `jarvis/quality-assurance` — `/Users/Business/.codex/worktrees/7fca/NEXUS` |

Installed Codex Desktop: `26.1201.41126` (production channel, build `33981`); configured updater reports `26.1209.21633` (build `38623`) available. Codex CLI: `0.174.0-alpha.17`. No update was installed. Codex supports the requested GPT-6.2 Astra/Sol identifiers and reasoning levels for new threads. The existing Director thread cannot be reconfigured by the available thread-management tools; manually switch it to GPT-6.2 Astra with High reasoning in the Codex model picker if desired. Do not confuse development models with J.A.R.V.I.S. runtime model routing.

All sessions must preserve original NEXUS memory records, IDs, timestamps, metadata, embeddings, provenance, ownership and relationships. The existing NEXUS memory source remains authoritative; no destructive operations or cutover are approved.
