# Architecture Decisions

## ADR-001: Original NEXUS memory remains authoritative

Status: Accepted. The J.A.R.V.I.S. transition does not imply destructive cutover. Preserve existing memory identifiers, contents, timestamps, metadata, embeddings, provenance, ownership and graph relationships. A cutover needs explicit user approval after verified backup, isolated restoration, reconciliation, retrieval tests and independent integrity review.

## ADR-002: Specialist isolation and integration

Status: Accepted. Each specialist has a persistent Codex thread and isolated worktree based on the inspected dirty snapshot. Worktree changes are not shared automatically. The Director owns synchronization, conflict resolution, integration and review.

## ADR-003: Worker failures are uncertain, not replayable by default

Status: Proposed for Session 05/02/04 review. A timeout or expired lease must not cause automatic replay of work with possible external side effects. Mark already-started model attempts unknown and preserve reserved cost; retain durable evidence and require safe explicit retry semantics.

## ADR-004: Emergency-stop acceptance remains on hold during external dispatch handoff

Status: Open. Session 04's independent review found that the candidate can release its coordination lock before transport owns the request, allowing an HTTP 200 stop response while a provider call remains unsent and may start afterward. Session 04 also identified a race where a stale ordinary settings write can overwrite a committed stop. Session 05 is addressing these; require a cancellable/serialized transport handoff or truthful `stopping`/`unconfirmed` state with outstanding action IDs, and serialized settings writes. Validate cross-process and restart cases before accepting the guarantee. Unknown reservations remain held until receipt-based reconciliation. Broader pending approvals, workflows and after-run extraction require a separate whole-system stop audit.
