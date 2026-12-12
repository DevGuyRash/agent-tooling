---
name: refactoring
description: "Use when restructuring code without changing its behavior, or when reviewing such a change: splitting modules, giving duplicated rules one home, untangling dependencies, renames and moves. Excludes features, fixes, migrations, and tuning."
---

# Refactoring

This skill builds on the [Software Foundation](../software-foundation/SKILL.md) skill.

Refactoring changes internal structure while the behavior users, consumers, and operators rely on stays the same. Name that preservation boundary first: public APIs and supported call patterns; outputs, errors, exit status, ordering, and side effects; serialized data, persisted state, protocols, and generated artifacts; contractual timing, concurrency, and resource behavior; extension points and known consumers. Declared or relied-upon behavior stays, and so does a suspected bug, which you name rather than fix.

- Establish the existing public behavior before the move. When coverage leaves a material gap, use a characterization check or compare the same inputs against the original.
- Name the structural problem and the evidence of improvement: a removed dependency edge, one remaining home for a rule or fact, a narrower owner, duplicated decision logic gone. Line counts and a green suite do not show structural value.
- A home that replaces copies of a rule which have drifted apart keeps each consumer's current results; erasing a difference between the copies is a behavior change, not part of the refactor.
- Keep related moves coherent and independently reversible where practical. Check real consumers, including reflection, configuration, serialization and generated artifacts that refactoring tools may miss.
- When the result needs a changed public contract, a behavior fix, a performance target, or old and new representations side by side, it is no longer a refactor; treat it as what it has become.

Read [preservation surfaces](references/preservation-surfaces.md) when the boundary includes published interfaces, data, concurrency, process-wide state, or side effects.
