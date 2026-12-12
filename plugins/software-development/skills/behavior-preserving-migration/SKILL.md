---
name: behavior-preserving-migration
description: "Use when an API, schema, data store, dependency, runtime, implementation language, service, or architecture moves to a new form while its consumers keep working: compatibility windows, backfills, cutover, and rollback. Excludes local refactors."
---

# Behavior-Preserving Migration

Read and apply [Software Foundation](../software-foundation/SKILL.md) once for this task.

Establish what must remain true for existing readers, writers and operators throughout the move. Include real dependencies on undocumented behavior. A suspected bug deserves investigation before changing its observable effects. Separate intended changes from preservation claims.

Choose a cutover compatible with availability and recovery needs. A small offline move may need only a verified copy and switch. When old and new versions coexist, check each supported pairing, including old readers after new writes. Add compatibility before moving dependents.

- When replacing a runtime, exercise the shipped target without the old implementation available. A wrapper can preserve output while retaining the dependency the move was meant to remove. Keep intentional bridges during staged cutover.
- Identify the authoritative copy for each mutable fact. If separate writes can partially succeed, account for ordering, retries, lag, conflicts and reconciliation.
- Compare source and target through consumers, including errors, ordering, side effects and data invariants. Equal row counts can hide wrong values. Check affected operational limits and identify consumers the comparison cannot exercise.
- Before an irreversible step, establish authorization, verified backup or reconstruction, the point of no return and the forward recovery path. Preserve the state needed for any promised rollback.
- For staged changes, advance on evidence from each cohort. Repair or roll back a failed stage. Check where traffic and writes actually land after cutover.
- Keep adapters and temporary flags until dependents have moved and the rollback window closes. Identify who owns removal and any cleanup still pending.

Read [transition patterns](references/transition-patterns.md) when choosing expand-and-contract, an adapter, strangler routing, shadow comparison, backfill, dual reads or writes, staged traffic, or an offline cutover.
