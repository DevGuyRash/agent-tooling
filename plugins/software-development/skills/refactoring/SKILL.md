---
name: refactoring
description: "Clean up a diff or restructure code while preserving behavior, including after a feature or fix. Remove excess, consolidate shared rules, split responsibilities or review a refactor. Excludes the behavior change itself, migrations and tuning."
---

# Refactoring

Read and apply [Software Foundation](../software-foundation/SKILL.md) once for this task.

Keep the behavior real consumers rely on, including errors, ordering, side effects, stored formats and timing guarantees. Treat a suspected bug separately unless the assignment also asks for a fix.

For cleanup after a feature or fix, preserve the intended new behavior. Stay within the change. Ask what would be lost without each wrapper, fallback or comment. Remove narration and unused machinery. Keep boundary checks, explanations of non-obvious constraints and safety arguments. One caller can still need an ownership boundary.

- Identify the structural gain, such as a removed dependency or a single owner for a decision. A shorter file or a green suite alone cannot show it.
- Imagine the next change to a shared rule. Would someone need to remember to edit several implementations? Put that decision with its owner and check all callers with the same boundary case. Leave unrelated policies free to diverge.
- Compare the same inputs before and after when existing coverage leaves a material gap. If copies have diverged, preserve each caller’s results until a change is agreed.
- Check the affected consumers, including reflection, configuration, serialization and generated artifacts that a rename tool could miss. Where old and new versions must coexist, plan for that transition.

Read [preservation surfaces](references/preservation-surfaces.md) when the boundary includes published interfaces, data, concurrency, process-wide state, or side effects.
