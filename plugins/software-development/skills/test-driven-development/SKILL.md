---
name: test-driven-development
description: "Use for TDD or a test-first change requested by the user or project. Excludes ordinary implementation, test-after coverage, unknown-cause diagnosis and behavior-preserving refactors."
---

# Test-Driven Development

Read and apply [Software Foundation](../software-foundation/SKILL.md) once for this task.

Use a failing example to drive an increment when test-first development is part of the assignment. The user’s working outcome sets the scope of the change.

Choose a boundary that exposes the missing behavior. For a CLI import that loses data between parsing and storage, run the command and inspect the stored result. A parser test alone can pass through that defect.

Run the example against the old behavior. Confirm it fails for the intended reason. A broken fixture, unavailable dependency or unrelated error cannot establish that signal.

Implement the behavior using the existing owner of the rule. Check the example and affected consumers. Preserve the signal through cleanup and check the complete outcome when several increments interact.

If working code already exists, retain it and test it as it stands. A controlled reversion or plausible incorrect variant can show whether the check detects the fault.

Read [test selection](references/test-selection.md) when choosing among characterization, unit, integration, contract, property, or end-to-end tests, or when doubles and nondeterminism could make the evidence misleading.
