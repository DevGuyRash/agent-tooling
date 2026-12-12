---
name: refactoring
description: "Use when restructuring code without changing its behavior, or when reviewing such a change: splitting modules, giving duplicated rules one home, untangling dependencies, renames and moves. Excludes features, fixes, migrations, and tuning."
---

# Refactoring

Read and apply [Software Foundation](../software-foundation/SKILL.md) once for this task.

Keep the behavior real consumers rely on, including errors, ordering, side effects, stored formats and timing guarantees. Treat a suspected bug separately unless the assignment also asks for a fix.

- Identify the structural gain, such as a removed dependency or a single owner for a decision. A shorter file or a green suite alone cannot show it.
- Compare the same inputs before and after when existing coverage leaves a material gap. If copies have diverged, preserve each caller’s results until a change is agreed.
- Check the affected consumers, including reflection, configuration, serialization and generated artifacts that a rename tool could miss. Where old and new versions must coexist, plan for that transition.

Read [preservation surfaces](references/preservation-surfaces.md) when the boundary includes published interfaces, data, concurrency, process-wide state, or side effects.
