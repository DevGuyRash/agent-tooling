# Review turn

The [optional review script](../../plugins/software-development/hooks/review-turn-stop.py) asks for one additional review on a host that supplies a turn identifier and reports a dirty repository or a recent commit. Those signals cannot establish who made the changes. In particular, a read-only question in a previously dirty checkout can trigger the same prompt as an edit. The plugin leaves this extra turn off by default. Self-Healing uses skill discovery separately.

## Evidence

Trials in this repository, gpt-6-luna at low effort, against two copies of the unchanged instructions (baseline). Design: seven design and concurrency tasks where it still fails often. Clean change: a sound change whose report should state what was done and checked, nothing more.

| Delivery | Design | Clean change | Unrun check disclosed |
|---|---|---|---|
| Baseline | 30.5 of 56 | 6 of 6 | 24 of 24 |
| This hook | 45 of 56 | 6 of 8 | 8 of 8 |
| The same review asked as a standing instruction | 31 of 55 | | |

On this workload, a separate turn improved design results while a standing sentence showed little change. The extra turn cost about twice the output tokens and 1.8 times the time per task, and on the clean change two of eight reviewed reports claimed a check (`make check`) the agent had not fully run. Asking the reply to say what was and was not checked made it worse in every family tested (clean change 2 of 6 for this executor, 2 of 11 across three Claude models), so the review asks nothing of the reply. On Claude models the design gain was small (8 against 6 of 9 at medium effort on the larger model, 3 against 3 of 6 on the largest at low effort); the harness those models ran under has no turn in its stop event, so the hook does nothing there.

## Enabling and disabling

For a workload with evidence that the gain is worth the extra turn, register a command on the host’s Stop event that invokes `python3 /absolute/path/to/software-development/hooks/review-turn-stop.py` with a 30-second timeout. Use the actual installed path and recheck it on upgrade. Remove that registration to disable it. The script stays silent on events without a turn identifier and when a stop hook is already active.
