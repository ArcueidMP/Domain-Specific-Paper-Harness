# Current Status
## Current milestone

Reduce the codebase before a structural refactor. Cloud deployment code, the
unused public Demo, tests that restated configuration files, and checks that
only re-verified the program's own values have been removed.

## Completed capabilities

Multi-topic arXiv discovery, grounded analysis, historical comparison,
graph/trend/lineage/report publication, resumable topic-scoped execution, and
the read-only API and web interface.

## Verification

Ruff, Pyright, unit, contract, PostgreSQL integration, migration, and frontend
checks pass. For the integration scenarios shared by both versions, the stored
rows are identical before and after the cleanup.

## Deployment

None. The Google Cloud and Supabase deployment used until late 2026 is retired.
The project runs locally.

## Current blockers

None.

## Next milestone

A structural refactor. Its scope is not decided yet.
