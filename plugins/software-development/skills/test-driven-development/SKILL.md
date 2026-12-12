---
name: test-driven-development
description: "Use for TDD or a test-first change requested by the user or project. Excludes ordinary implementation, test-after coverage, unknown-cause diagnosis and behavior-preserving refactors."
---

# Test-Driven Development

This skill builds on the [Software Foundation](../software-foundation/SKILL.md) skill.

Use a failing example to drive an increment when test-first development is part of the assignment. The user’s working outcome sets the scope of the change.

Choose the smallest public boundary that exposes the missing behavior. For a command whose output is wrong, this may mean running the command. Use an expectation derived from its contract.

Run the example against the old behavior. Confirm it fails for the intended reason. A broken fixture, unavailable dependency or unrelated error cannot establish that signal.

Implement the behavior using the existing owner of the rule. Check the example and affected consumers. Preserve the signal through cleanup and check the complete outcome when several increments interact.

If working code already exists, retain it and test it as it stands. A controlled reversion or plausible incorrect variant can show whether the check detects the fault.

Read [test selection](references/test-selection.md) when choosing among characterization, unit, integration, contract, property, or end-to-end tests, or when doubles and nondeterminism could make the evidence misleading.
