# Operations Runbook

This runbook covers running Domain-Specific Paper Harness on your own machine.
Commands assume the repository root and a Linux shell; the README lists the
PowerShell equivalents. Never place secret values in source, command arguments,
logs, or generated artifacts.

## Safety rules

- Run Alembic explicitly. The API never migrates at startup.
- Run the Daily pipeline through the CLI, never through FastAPI.
- Keep the API and GROBID on loopback. The API has no sign-in of its own.
- Back up the database before a migration, and keep backups out of Git.

## Backup and restore

Write a custom-format archive of the local database:

```bash
mkdir -p ~/paper-harness-backups
docker compose exec -T db pg_dump -U paper_harness -d paper_harness -Fc > ~/paper-harness-backups/paper-harness.dump
```

Restore it into a separate database and compare table counts before relying on
it. Never restore over the original database as a test:

```bash
docker compose exec -T db createdb -U paper_harness paper_harness_restore
docker compose exec -T db pg_restore -U paper_harness -d paper_harness_restore < ~/paper-harness-backups/paper-harness.dump
```

## Migration

Stop the API and any Daily run first, because each application version requires
its exact Alembic head:

```bash
uv run --frozen --python 3.13.13 alembic upgrade head
uv run --frozen --python 3.13.13 alembic current --check-heads
```

The expected current revision is `0009_identifier_lookup`. Downgrade guards
refuse to discard incomplete discovery or diagnostics without the declared
recovery procedure; prefer fixing forward once new records exist.

## Daily runs

Set the configuration described in the README, then run one topic:

```bash
uv run --frozen --python 3.13.13 --extra specter2 paper-harness-daily run-pipeline \
  --topic-config configs/topics/broad-llm-agents.yaml
```

To resume a failed, unpublished `NORMAL` pipeline, run the same topic again with
its original date and without `--reprocess`:

```bash
uv run --frozen --python 3.13.13 --extra specter2 paper-harness-daily run-pipeline \
  --topic-config configs/topics/broad-llm-agents.yaml --logical-date YYYY-MM-DD
```

The existing pipeline identity and completed ingestion/analysis stages are
reused. Failed publication staging is rebuilt from valid persisted inputs;
unfinished historical enrichment may run again. A terminal successful
publication remains immutable.

Add `--reprocess` to create a fresh publication revision for the same date. A
successful revision becomes the public result for that topic/date; prior
revisions remain available for audit. The reprocess baseline is the widest
terminal revision for that same topic and date, so retrying failed analyses does
not replace a full report with only the previously failed remainder.

Verify all of the following from database and API reads:

- one terminal Daily pipeline execution exists;
- every selected paper with usable source metadata appears in the Daily report;
- source-analysis failures are marked `ANALYSIS_UNAVAILABLE` and optional
  enrichment gaps use their explicit neutral availability states;
- the report state matches item outcomes;
- report, graph, trend, and lineage records exist where the corpus supports
  them;
- evidence points to valid paper versions and claims;
- model, prompt, analysis scope, source, and verification provenance persist;
- the Web/API returns the same persisted result; and
- logs contain no secrets, paper text, full prompts, or full model responses.

If the result is `PARTIAL`, confirm the report honestly lists each core
metadata/analysis failure and still includes its usable metadata card. Optional
enrichment failures do not change a publication to `PARTIAL`. If no relevant paper exists, confirm `COMPLETE / NO_UPDATE` for the
current logical date. `FAILED` is reserved for the documented system-level
fatal boundaries or an atomic publication transaction failure.

## Failure handling

Daily OAI discovery has a 900-second invocation budget and a 100-page budget.
`discovery.max_results` limits a metadata batch, while the completed harvest may
contain more papers. `ARXIV_DISCOVERY_INCOMPLETE` leaves its fixed-window
checkpoint and pending IDs in PostgreSQL without advancing the topic cursor.
Resume it with the same topic and logical date, and keep the topic definition
unchanged while resuming. A new logical date is a different execution, not a
resume of that checkpoint. Expired tokens are handled by bounded idempotent
replay of the affected day/category.

To resume a failed REPROCESS execution, pass `--reprocess --logical-date
YYYY-MM-DD --resume-execution-id UUID`, where the UUID is the existing run's
`pipeline_execution_id` from the Runs API. `--reprocess` without that UUID
creates a new revision. The topic, logical date, and analysis scope must match
the saved execution.

Published graph, trend, and lineage failures appear in the report's
`enrichment_failures` field and the report UI. Inspect their stable code and
scope instead of treating them as insufficient data or counting them as core
analysis failures. Their details are not model input.

For `ARXIV_UNAVAILABLE`, inspect whether the exhausted operation returned HTTP
429 or timed out. OAI-PMH, Atom metadata, PDF downloads, and retries share one
database-coordinated request slot across topics, with a three-second gap. The
request timeout is 60 seconds and the operation budget is at most 240 seconds
with two transient retries; a caller can impose a shorter deadline.

- Global configuration, authentication, migration, database, and publication
  failures stop the run. Candidate schema or domain failures stay scoped to the
  narrowest identifiable item or provider operation and produce `PARTIAL` when
  at least one selected paper completes.
- Retry only the same transient operation for timeouts and HTTP
  429/500/502/503, within the centralized bounds.
- Never switch providers, parsers, databases, models, or analysis modes after a
  failure.
- A failed unpublished product attempt may discard its run-owned staging and
  replan from current valid persisted inputs. Published artifacts remain
  immutable.
- A publication transaction failure leaves the run failed and publishes
  nothing.
