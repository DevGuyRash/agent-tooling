# Agentic Design & Evaluation

Write instructions other AI agents follow, coordinate their work, audit their behavior, compare alternatives with repeated blind trials, and heal what keeps going wrong from the evidence agents leave behind. The package works across hosts and models: its trial runtime starts agents through a launcher the agent writes for whatever command line it can run, holding it to a contract it probes, or leaves them to the host's own subagents, and its evidence gatherer reads any harness's session records from the places the agent names, without a reader per product.

| Entry | Use it for |
| --- | --- |
| [Prompt and Context Design](skills/prompt-context-design/SKILL.md) | Writing or revising prompts, skills, instruction files, session handoffs, and prompts for continuing or unattended work. |
| [Agent Orchestration](skills/agent-orchestration/SKILL.md) | Choosing a model or reasoning effort for solo or delegated work, briefing a peer, reconciling returns and checking the combined result. |
| [Skill Auditor](skills/skill-auditor/SKILL.md) | Tracing failures, unintended behavior and unnecessary work across the installed system, from discovery to use. |
| [Split Testing](skills/split-testing/SKILL.md) | Comparing complete alternatives, diagnosing interactions or making everyday choices. Use existing evidence or collect the observations the decision needs. |
| [Self-Healing](skills/self-healing/SKILL.md) | Recording material incidents during work and resolving recurring or serious failures within scope. Automatic use depends on skill selection. A direct session review can be requested separately. |
| [Foundational Knowledge](skills/foundational-knowledge/SKILL.md) | The research behind these choices and the authoring guidance, for large design sessions. |

## Choosing a workflow

Start with the work in front of you. When writing a standing instruction, try the decision it governs with only the delivered text. When sending work to a peer, give them what they need to make their own decision. When a result falls short, trace where the guidance stopped working. An audit can end with a diagnosis. A repair can lead to a comparison when the effect is uncertain.

For example, a reviewer needs the original observations to investigate a failed shipment independently. Including a filename that names the suspected cause can bias the review. If the assignment is to reproduce a measurement, the original procedure is part of the task. In both cases the coordinator checks what comes back against the request.

When a request passes through several agents, let the relevant original travel with it. For instance, a curator asks when a play first reached an audience. An intermediary needs a catalogue code for an import. The historian can supply the code exactly and still question the date or discover that the play had an earlier private performance. Check the import and what the curator learns separately.

Installation makes the skills available. Selection depends on the host and task. When a workflow is required, name it at the decision it governs. For example, “Before briefing another agent, apply `agent-orchestration` and `prompt-context-design`, even if you received the task from someone else.” Try that instruction on a fresh handoff and a request that should bypass both skills. [Skill Auditor](skills/skill-auditor/references/auditing.md) explains how to check the outcome and cost. No entry starts background work or grants permission to delegate.

The host controls which settings are available. The owner decides who may change them and when to pause. A recommendation can be useful even if the agent cannot apply it. On resumption, the owner’s answer and the active setting can differ.

For effort advice, describe what your check could miss, whether a second attempt is safe and what a mistake would cost. Ask “Where would you start, and what would change your recommendation?” For a specific model choice, the options on the intended account matter. A short pilot can miss rare failures, so treat a recommendation as a starting point. See [the comparisons and their limits](skills/foundational-knowledge/references/model-study-details.md#predicting-effort-on-unseen-work).

## Shared resources

These can be read directly, without invoking an entry: the [foundational knowledge](skills/foundational-knowledge/references/foundational-knowledge.md) (the research behind the package), [model observations](skills/foundational-knowledge/references/model-observations.md) (what happened on particular hosts and tasks), the [authoring guidance](skills/foundational-knowledge/references/governing-architecture.md) (what instructions written for another AI hold), the [portable skill format](skills/skill-auditor/references/open-standard.md), and [host delivery](skills/skill-auditor/references/host-contracts.md) (what each host actually loads).

The owner or host sets standing duties such as delivery authority. [A tested example](skills/prompt-context-design/references/standing-instructions.md) illustrates one owner’s choices. Installing the plugin grants none of those permissions.

## Evidence over reading

Whether an instruction helps is a question about behavior, and reading a text cannot settle it. The [trial runtime](skills/split-testing/references/trials.md) (`skills/split-testing/scripts/trial.py`, Python 3.9+ standard library) runs each alternative on each scenario several times in fresh, confined homes and working directories (bubblewrap on Linux), interleaves the order, applies deterministic checks on the resulting state and an optional blind judge, keeps every run's native record, and reports pass counts with intervals. Scenario checks are qualified against known-good and known-bad behavior before they are trusted, and judges against fixed reference outcomes, preferably with a judge from another model family than the executors; stored runs can be re-scored and re-judged when either changes, and a second stage can hand what one agent wrote to the agent that follows it.

The repository's own scenarios live in `evals/` at the repository root; each is a regression check for a concern agents have failed on.

## Self-healing tools

[`gather.py`](skills/self-healing/scripts/gather.py) renders local sessions as an index and transcripts. Naming a file or directory now skips discovery and workspace probes. Use `--records-only PLACE` to require a place and fresh output. To retain the previous discovery and `workspace.md` behavior for a named place, add `--with-context`. With no place the default still finds and renders recent stores, checks repositories and lists scheduled jobs. Reserve broad collection for authorized reviews. Treat output as private.

[Running a pass](skills/self-healing/references/running-passes.md) explains when a finding warrants intervention. The plugin installs no recurring job or automatic end-of-turn review.

## Installation

Install the complete plugin; the entries share resources and extracting one skill directory omits them. In a harness this repository's marketplace does not serve, place the skill directories side by side wherever that harness loads skills: they reach each other by relative paths, and their scripts need Python 3, git, and a POSIX shell. For this repository, run `scripts/install-all --include agentic-design-and-evaluation` from the repository root after publication to its canonical GitHub marketplace, omitting `--source` for normal installation. A fresh session picks up the installed catalog.

This package replaces the earlier `skill-auditor`, `split-testing`, and `friction-diagnostics` plugin identities. Friction Diagnostics stores (`.local/reports/friction/events.jsonl`) remain readable evidence, alongside whatever `gather.py` wrote.

## Limits

The package's structural tests cover metadata, resource resolution, the runtime, and the gatherer. Behavior claims come from trial runs: which model, how many runs, and which scenarios are part of each claim, and a result on one model family speaks for that family.
