# SQL Verification

Load this reference before choosing SQL checks, applying a migration, or validating concurrent behavior.

## Choose the Right Environment

- Confirm engine, version, extensions, compatibility mode, session settings, schema/migration state, and seed data.
- Prefer a disposable or repository-provided test database for schema changes and destructive cases.
- Do not connect to or mutate a shared, staging, or production environment unless the task targets it.
- Use the repository's migration runner, driver, container, fixtures, and CI commands rather than inventing a parallel harness.
- Keep connection details and credentials out of output.

## Prove Query Behavior

- Assert result shape, cardinality, duplicates, ordering, NULL cases, empty input, boundary values, and expected errors.
- For totals, vary one relationship at a time. If a second tag on a visit must leave total minutes unchanged, check that. A second visit with a new ID and otherwise identical values should add its minutes again. A single fixture that changes both can hide offsetting errors.
- Include missing related rows, nullable anti-matches and tied sort keys where they affect the result.
- Verify affected-row behavior and resulting state for inserts, updates, deletes, and upserts.
- Compare behavior on every claimed database/version target.
- Use property or randomized tests only when the repository supports them and they improve coverage of relational invariants.

## Prove Schema and Transactions

- Apply migrations from the supported prior state to an empty database and to one populated with representative rows (seed data, fixtures, or rows the test inserts).
- Verify constraints independently by attempting relevant invalid states.
- Check backfill completeness, defaults, generated values, and old/new application compatibility required by deployment.
- Exercise concurrent transactions when correctness depends on isolation, locking, uniqueness, retry, or idempotency.
- Verify failure and retry paths, including external-effect coordination.

## Treat Performance Tools Safely

- Apply the established engine/version evidence when interpreting plans.
- Know whether the selected plan command executes the statement. PostgreSQL `EXPLAIN ANALYZE`, for example, executes it: [`EXPLAIN`](https://www.postgresql.org/docs/current/sql-explain.html).
- Do not run execution plans for destructive statements or expensive workloads against a target not known to be safe.
- Do not claim improvement from aesthetics, estimated cost alone, or a non-representative fixture.

## Completion Evidence

Report engine/version and consequential settings, schema state, commands run, fixtures and edge cases exercised, observed results, and skipped targets. Distinguish syntax validation, behavior verification, migration verification, concurrency evidence, and performance evidence.
