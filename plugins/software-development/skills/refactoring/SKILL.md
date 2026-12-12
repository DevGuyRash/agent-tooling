---
name: refactoring
description: "Clean up a diff or restructure code without changing behavior. Covers removing excess, consolidating duplicated rules, splitting and moving code, and reviewing refactors. Excludes features, fixes, migrations and tuning."
---

# Refactoring

Read and apply [Software Foundation](../software-foundation/SKILL.md) once for this task.

Keep the behavior real consumers rely on, including errors, ordering, side effects, stored formats and timing guarantees. Treat a suspected bug separately unless the assignment also asks for a fix.

For cleanup, stay inside the requested change. Ask what would be lost without a new wrapper, fallback or comment. Remove narration and unused machinery. Keep boundary checks, comments explaining a constraint a later edit could break, and evidence that an unsafe operation is sound. One caller can still need an ownership boundary.

- Identify the structural gain, such as a removed dependency or a single owner for a decision. A shorter file or a green suite alone cannot show it.
- Compare the same inputs before and after when existing coverage leaves a material gap. If copies have diverged, preserve each caller’s results until a change is agreed.
- Check the affected consumers, including reflection, configuration, serialization and generated artifacts that a rename tool could miss. Where old and new versions must coexist, plan for that transition.

Read [preservation surfaces](references/preservation-surfaces.md) when the boundary includes published interfaces, data, concurrency, process-wide state, or side effects.
