# Software Development

`software-development` v2.11.0 provides 27 skills for writing, changing, reviewing, and revising code in any language. One shared foundation supports focused language and engineering skills. The Rust panic-audit runner provides a bounded static check.

## How the plugin works

The user, host and repository set delivery authority and required checks. This package grants no permissions and requires no particular personal prompt. [ADR 0001](../../docs/software-development/adr/0001-domain-only-skill-bodies.md) describes the split. An [example for standing instructions](../agentic-design-and-evaluation/skills/prompt-context-design/references/standing-instructions.md) illustrates one owner’s choices.

[Software Foundation](skills/software-foundation/SKILL.md) covers shared design and verification decisions. Apply it once across a task. Pick the method for the question and the language skill for the implementation. Open a reference when its condition applies.

## How an agent assembles the set for a task

1. The host may list names alone or include descriptions within its listing budget. A description names the work the skill fits and its nearest exclusion.
2. Use the languages and specialists whose contracts the change affects. Embedded SQL brings in `sql-development` alongside its host language.
3. Choose methods by the decision involved. Start an unexplained slowdown with `systematic-debugging`. Use `performance-engineering` to make something faster or evaluate a claim, even when no target was supplied. A request to diagnose a regression and then beat an earlier baseline needs both. Apply `concurrency-engineering` when work overlaps and its lifecycle matters.
4. Verify the combined behavior at the boundary the caller relies on. A single integration test may expose several failures that isolated tests of each component miss.

Use `test-driven-development` for requested or project-required test-first work, `refactoring` for restructuring that keeps behavior, `behavior-preserving-migration` for moving consumers without breaking them and `trunk-based-development` for slicing work into small merges. Routine Git operations and conceptual questions need none of these skills.

## Catalog

For a review, start with [Software Foundation](skills/software-foundation/SKILL.md) and the contracts the change touches. For example, if a report loses rows, check what the command prints for two records with the same local number in different regions. A passing helper test may miss that collision. If the change also adds a new cache, check what requires it. Use [Refactoring](skills/refactoring/SKILL.md) for requested cleanup. Keep the boundary checks and the reasons for surprising behavior.

Foundation:

- `software-foundation`

Language skills:

- `rust-development`, `python-development`, `javascript-development`
- `typescript-development`, `go-development`, `java-development`
- `kotlin-development`, `csharp-development`, `c-development`
- `cpp-development`, `swift-development`, `ruby-development`
- `php-development`, `shell-development`, `sql-development`

Engineering-method skills:

- `test-driven-development`, `systematic-debugging`, `refactoring`
- `performance-engineering`, `trunk-based-development`
- `behavior-preserving-migration`, `concurrency-engineering`

Focused specialists:

- `nodejs-development`
- `async-rust`, `unsafe-rust`, `rust-panic-audit`

Each harness exposes the skills its own way, through its skill picker or by invoking a skill by name, such as `rust-development`. Any harness that loads Agent Skills uses them as they are: place the skill directories side by side wherever it loads skills, since every skill reaches `software-foundation` by a relative path.

Select the skills that cover the actual risks. For a known Python export failure, verify the command a user runs. Add test-driven development if the project or user specifies that order. If the cause is unknown, use systematic debugging. Check the integrated outcome even when each specialist’s own component works.

## Migration from the retired plugins

This is a clean identity cutover. With your harness's plugin commands, remove the retired `rust-development` and `gitops-workflow` packages and add `software-development` from the agent-tooling marketplace, then start a fresh task or restart the harness so the cached skill inventory changes.

`scripts/install-all` installs the new catalog entry but intentionally does not uninstall already installed legacy packages.

## Verification

From the repository root:

```text
python3 -m unittest discover plugins/software-development/tests
python3 scripts/plugin_port.py validate plugins/software-development --host <each host it publishes for>
just audit-plugins software-development
```

Maintainer acceptance, context budgets, and exception policy are documented in `MAINTAINERS.md`. Skill-specific trigger and task fixtures are canonical under each skill's `evals/` directory; cross-skill routing cases are under `evals/`.

## Optional review turn

The plugin does not register an automatic end-of-turn review. The existing script is available for an explicit opt-in on hosts with turn identifiers. [Review evidence and setup](../../docs/software-development/review-turn.md) describes the workload trade-off and limitations.
