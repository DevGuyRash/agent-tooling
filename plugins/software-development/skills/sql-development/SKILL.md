---
name: sql-development
description: >-
  Use for relational SQL: queries, schemas, constraints, indexes, transactions, isolation, migrations, or SQL embedded in host-language code. Excludes NoSQL and database administration without SQL effects.
---

# SQL Development

Read and apply [Software Foundation](../software-foundation/SKILL.md) once for this task.

SQL code keeps query meaning, data invariants, and transaction behavior in the repository's engine and version, which its schema, migrations, driver, and CI establish; a `.sql` extension establishes no dialect. When the engine or version is unknown, use portable SQL or the dialect the evidence best supports; for engine-specific behavior, consult that engine and version's primary documentation and name assumptions and unverified semantics.

- Choose deterministic ordering for stable pagination and output. Preserve intended peers in ranking windows. A tie-breaker inside `RANK()` can turn a shared rank into distinct ranks.
- Identify what one row represents before and after a join. When each event must count once, test both failure directions. Join one event to several matches, then give two events identical values except for their primary keys. Assert the exact count and total. A missing match can also drop a whole group.
- A null-rejecting filter in `WHERE` can discard an outer join’s unmatched rows. Distinguish conditions on which rows match from conditions on the final result.
- NULL is not empty, zero, false, or an absent row: account for three-valued logic in filters, checks, joins, and nullable `NOT IN` inputs.
- Compare with NULL predicates or a supported null-safe operator, never ordinary equality, and avoid relying on implicit casts, default collation, timezone, precision, identifier folding, NULL ordering, or empty-string behavior.
- Invariants the database should protect use keys, foreign keys, uniqueness, nullability, and checks the engine supports and enforces; types follow domain range, precision, temporal, collation, and storage semantics.
- Prefer set operations and bulk writes where they preserve the required effects and transaction boundaries.
- Judge index choices by the engine’s plan for representative data and parameters. A scan may be appropriate. Account for writes, storage and locking before adding an index.
- Destructive DML has a defined scope and an expected affected-row count before it runs; applied migrations stay as they are, and a destructive or irreversible change needs a recovery plan.
- A transaction covers the invariant it protects and no more, with isolation and locking chosen from the anomalies to prevent; account for autocommit, pooled state, savepoints, DDL, deadlocks, and retry safety.
- Values go through the driver's parameters; identifiers and fragments that parameters cannot carry are allowlisted and quoted; parameterization provides no authorization, tenant isolation, or least privilege.
- A canceled caller proves neither that the server stopped nor that a pooled session was reset: statement cancellation, result drainage, transaction outcome, and connection return are each handled.
- Never connect to an unknown database target or mutate one outside the task; checks run against the repository's configured test databases and CI, never an invented runner, and a performance claim keeps result correctness apart from optimizer evidence, resting on representative data volume, distribution, parameter types, and write and storage tradeoffs.

Read each reference that matches the task:

- [Query semantics](references/query-semantics.md): joins, aggregates, subqueries, set operations, windows, ordering, pagination, DML scope.
- [Schema and migrations](references/schema-and-migrations.md): constraints, schema design, backfills, compatibility windows, migration safety.
- [NULLs, types, and portability](references/nulls-types-and-portability.md): NULL, coercion, temporal data, precision, text comparison, identifiers, several engines.
- [Transactions and concurrency](references/transactions-and-concurrency.md): atomicity, isolation, locks, retries, idempotency.
- [Parameters and security](references/parameters-and-security.md): query construction, dynamic identifiers, privileges, tenant boundaries, sensitive data.
- [Plans and indexes](references/plans-and-indexes.md): choosing indexes, plans, statistics, parameter types, spills.
- [Verification](references/verification.md): designing new database checks, applying a migration, validating concurrent behavior, executing consequential DML, claiming behavior across engines or versions.
