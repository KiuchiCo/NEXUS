# Approval dispatch migration

`b7083d12ce94` follows Session 05's `f1c0d2a84b63` worker lease migration. It adds a workflow definition revision, a nullable revision on workflow runs, and approval fields for an encrypted action binding, deciding user and dispatch receipt. Existing workflows receive revision `1`. Historical workflow runs and approvals retain their existing data and receive null metadata.

`c8e24a0e6f31` follows `b7083d12ce94` and adds a nullable encrypted trigger payload. New event snapshots keep an API-safe redacted copy plus an encrypted source copy for workflow rendering; historical payload values are not rewritten. Event-derived target selections for tools/arguments, agents, integrations and project IDs require fresh approval. This separate revision also handles installations already stamped at `b7083d12ce94` before encrypted trigger storage was added. It checks the physical schema and preserves the column if a retained installation already has it from the short-lived combined candidate.

Deploy the migration before the corresponding application code after the Director's integration review. Existing pending approvals remain inspectable and rejectable. Dispatch requires a binding created by the candidate code. Existing pending approvals must be requested again for dispatch.

## Inspecting an interrupted dispatch

Use `GET /api/approvals/{id}` for the redacted resolved action and receipt, or `GET /api/approvals?status=approved&dispatch_state=needs_reconciliation` to list affected approvals. The deciding user's authenticated session may call `POST /api/approvals/{id}/dispatch` to resume a receipt that is still `ready`.

| Receipt | Meaning |
| --- | --- |
| `ready` | The decision was saved before any dispatch claim. An explicit resume rechecks current policy. |
| `dispatching` | A claim was committed. A persistent receipt in this state requires inspection because the process may have exited before recording the outcome. |
| `succeeded` | The handler returned a result and the outcome was recorded. |
| `failed` | The handler returned an explicit error result, including an MCP response with `is_error: true`. Workflow execution stops at that step. |
| `blocked` | Dispatch was denied before invoking the approved action. |
| `needs_reconciliation` | Dispatch may have happened before the error. Inspect the target and its audit evidence before requesting any new action. |

An emergency stop invalidates older bindings across resume. Approved and autonomous workflow actions check stop at dispatch. A synchronous action already admitted can delay stop acknowledgment until its transaction releases the shared execution lock. Deadline notifications and memory expiry archival retain their independent scheduler behavior. Workflow principal authority follows the persisted definition in the single-owner application. Manual, scheduled and event-triggered runs keep the definition revision selected for the occurrence. An edit before dispatch leaves a blocked run and requires a new occurrence.

Approval previews and agent transcripts redact recognizable structured secrets, credential-bearing URLs and known values echoed in later trace text. URL user and password components are both treated as secrets. Activity summaries/data are redacted before persistence, notification, logging and broadcast. Workflow-created task, memory, project-note and notification content is redacted before storage; event-derived prompts passed to agents use the redacted view. Exact tool action arguments are held in the encrypted binding. Existing traces are redacted when shown by the affected APIs. The migration leaves historical database text intact; this candidate does not retroactively scrub existing activity or workflow payload records.

The application encryption key (`NEXUS_SECRET_KEY`) is required to read trigger ciphertext and action bindings. Back up and retain it with database backups under separate access control. Changing or losing it makes the ciphertext unreadable; trigger dispatch then fails closed. Before migration, inspect the physical `workflow_runs` schema on any retained interim environment stamped at `b7083d12ce94`; export and verify any existing ciphertext before reconciling the Alembic revision. The `c8e24a0e6f31` downgrade to `b7083d12ce94` drops trigger ciphertext and preserves approval receipts. The next downgrade to `f1c0d2a84b63` also removes approval bindings, deciding-user references and receipt state. Quiesce trigger writers, export the relevant encrypted payloads and pending/ready approvals, and verify decryption with the matching key before either downgrade.

The durable claim applies to one approval. The scheduler and event listener can still create separate occurrences for duplicate delivery. If an approved step completes and the process stops before subsequent steps, its receipt and the workflow cursor remain available for review. Workflow continuation after that interruption requires operator review. External adapters can have their own retry behavior. Verification of an external effect requires evidence from the target.

## Downgrade

The downgrade removes the new binding, revision and receipt columns. Preserve approval evidence before rollback if any candidate actions have been dispatched. Quiesce dispatch while rolling the schema and application back together, and review pending approvals before resuming. The prior application does not enforce the candidate's one-time dispatch contract.
