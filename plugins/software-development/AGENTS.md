# Software Development Plugin Authoring Contract

These rules apply only under `plugins/software-development/`.

The public catalog is the skill directories listed in this plugin's README and enforced by its contract test. Keep them independently retrievable; do not add an umbrella skill, router skill, hook, agent, command, MCP server, LSP, CI template, Git wrapper, bundled language server, or shared runtime reference.

Put decisions shared across languages in `software-foundation`. Keep that entry self-contained. Open every specialist with one relative link to it and tell the reader to apply it once per task. Keep a specialist's essential safeguards in its entry. A specialist earns its space by changing a decision in that domain. Show where an apparently reasonable implementation would fail, or what evidence would settle the choice.

Use the directory's lowercase slug as the `name` in `SKILL.md`. Match the title-cased H1 and the display name in `agents/openai.yaml`.

Describe when the skill applies and which similar request belongs elsewhere.

Link each reference directly from its `SKILL.md` with a reason to open it. Keep references independent of one another.

Ship host metadata, `evals/trigger-prompts.json` and `evals/evals.json` for each skill. Preserve the named regression probes and their fixtures. Check selection, exclusion and composition separately from the observable result. To test whether wording helps, watch the recipient act with and without it. Reading a file or quoting its advice cannot establish that it helped.

Repository conventions, supported versions, public contracts, build wrappers, and configured tools take precedence over generic guidance. Do not require the newest runtime, arbitrary code-size thresholds, blanket design patterns, universal coverage, or proof-of-process transcripts.

Keep execution inside skills limited to `skills/rust-panic-audit/scripts/panic_audit.py`. The [optional review script](MAINTAINERS.md#context-exceptions) stays outside the skills and unregistered. Keep maintainer tests and evaluation fixtures out of runtime resources. Document evidence for any new runtime exception in `MAINTAINERS.md` before release.
