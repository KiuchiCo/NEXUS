# Dependency Register

| ID | Dependency | Owner(s) | State / rule |
|---|---|---|---|
| D-01 | Session 05 worker lease schema migration | 05 produces; 02 reviews | Pending; additive migration remains unapplied until independently reviewed and explicitly scheduled |
| D-02 | Reliability implementation test coverage | 05 and 06 | 06 works from its isolated snapshot and reports findings; changes need deliberate synchronization |
| D-03 | Reliability security review | 05 and 04 | Wave 2; 04 must inspect exact candidate diff |
| D-04 | Existing dirty working tree | 00 | Common initial snapshot; preserve all existing work and record any drift |
| D-05 | Product specification | All | Read full 33-section Markdown before implementation; referenced file is in Downloads |
| D-06 | Interface references | 03 | Use `Interface Reference Images/` in the project; no fabricated operational data |
