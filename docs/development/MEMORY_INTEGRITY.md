# NEXUS Memory Integrity and Migration Safety

## Authority

The existing NEXUS memory source remains authoritative. No cutover is approved. Preserve every record and its identifiers, content, timestamps, metadata, embeddings, ownership, provenance, and knowledge-graph relationships.

## Current evidence

The repository contains migration and backup-related code in the current uncommitted tree. This registry does not claim that backups have been verified or that a production database was inspected. Session 02 must establish evidence without destructive writes and report the database identity/access path without exposing secrets.

## Safety gates

1. Inventory all memory stores, counts, identifiers, metadata and graph edges.
2. Verify encrypted backup and manifest, then restore into an isolated database.
3. Test migration against isolated data and reconcile before/after records and retrieval.
4. Independently verify integrity and document discrepancies.
5. Stop affected work on any discrepancy. Cutover requires explicit user approval.

## Session 02 review (11 December 2026)

- Reviewed pending additive worker-lease migration `f1c0d2a84b63`; Session 02 did not apply it or write to a production database.
- Session 02 independently compared the encrypted archive checksum and the 10 December post-restore source and restore manifests: they agree across 14 tables and 95 file entries, including 1,214 memories and 3,667 graph edges.
- The earlier pre-dump manifest differed in seven tables. The documented restore used the same PostgreSQL instance; recovery on a separate instance remains unverified.
- **Open integrity defect:** `scripts/verify_jarvis_backup.py` may return success even when restored rows differ. Do not treat that verifier's exit code as integrity proof; correct and retest in an isolated environment before relying on it.
- The ordinary pytest fixture drops the target schema. Use a separate disposable database for populated preservation rehearsals.


### Verifier fix integrated (11 December 2026)

Session 02 changed the CLI exit condition so a restored table mismatch produces a nonzero exit. Session 02’s five temporary synthetic CLI cases passed, then Session 06 independently passed all six synthetic cases including a changed source row/checksum and verified output omits private fixture values. Session 00 copied only the verifier and its new test file into the primary checkout. `TMPDIR=/private/tmp python3 -B -m unittest discover -s scripts/tests -p test_verify_jarvis_backup.py -v` passes all five tests in the primary checkout. The fix is now present in the primary working tree; separate-instance restoration remains unverified.
