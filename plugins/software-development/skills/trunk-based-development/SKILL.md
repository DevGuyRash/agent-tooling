---
name: trunk-based-development
description: Use when integration strategy needs mergeable slices, short branches, safe incomplete work, or divergence recovery. Excludes routine Git/PR operations, CI, releases, and governance.
---

# Trunk-Based Development

Read and apply [Software Foundation](../software-foundation/SKILL.md) once for this task.

Plan changes that can reach a healthy trunk independently. Follow the repository’s integration path, including review, signatures, required checks and merge queues. An integration plan gives no permission to push, merge or deploy.

Each increment serves a reviewable purpose and keeps the normal build, tests and deployment viable. Order dependent changes so deployed and in-flight consumers keep working. Frequency is a consequence of useful small increments. Splitting every file into a separate change can break the build.

Use the least transitional machinery that keeps incomplete work safe. A compatible seam or additive schema may suffice. Give a necessary flag an owner and a removal condition.

Before reslicing or updating a diverged branch, preserve uncommitted work and check dependencies against current trunk. Verify the integrated state and its checks. When trunk breaks, repair forward if the correction is clear, revert if dependents permit it or contain the damage until one is safe.

Read [small-batch patterns](references/small-batch-patterns.md) when a feature, refactor, or migration looks too large to merge safely in one short-lived line of work.
