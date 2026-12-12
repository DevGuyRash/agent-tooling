---
name: systematic-debugging
description: "Diagnose and fix a bug or regression of unknown cause, including a sudden slowdown, hang, crash, flaky test or wrong result. Skip diagnosis when the cause is known."
---

# Systematic Debugging

Read and apply [Software Foundation](../software-foundation/SKILL.md) once for this task.

For ongoing harm, contain it within scope and preserve the evidence. Keep mitigation distinct from a fix.

Reproduce the failure under its real conditions before changing code when you can do so safely. Otherwise use the original evidence and identify the observation still missing. Preserve the diagnostic signal without recording private data.

Trace one failure beside a nearby success. Find the first difference that violates the contract. Choose a probe whose result would distinguish plausible explanations. For a regression with a reliable check, narrow the change between known good and bad versions. Keep interacting conditions together until you can separate their effects.

Can the state at the symptom legitimately occur? If so, handle it there. If it should be impossible, repair the producer and check other paths through it. A guard or default can hide lost data. Retry only when the failure can clear and repetition is safe.

When a fix fails, save the evidence and remove your unsupported changes. Confirm which build, input and configuration actually ran. Test the premise shared by failed attempts before trying another variation.

Replay the original failure and the neighboring success. For intermittent faults, report opportunities to fail and what remains uncertain. For a slowdown, verify recovery on the affected workload.

Read [difficult failures](references/difficult-failures.md) when reproduction depends on timing, load, the environment or several components, or when you cannot reproduce the problem.
