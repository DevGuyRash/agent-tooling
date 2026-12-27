# What a worker loads at its start

27 December 2026 · [Main note](foundational-knowledge.md) · [What long sessions cost](long-session-costs.md)

**A worker sends its start again with every call.** Tools, connections, skills and instructions that the host loads by itself are part of it from the first call to the last. Leaving out what a task can't use therefore saves something on every call, and a long job saves most.

- **The start is worth a look.** In two programs, starts without what the job had no use for were about a third and about two thirds to four fifths smaller ([measured](#how-large-the-starts-were)).
- **What belongs to the owner has to arrive.** The easiest way to a small start is a switch that turns off everything, and it takes the owner's instructions and hooks along. Some agents used one ([measured](#what-agents-do)).
- **An installed instruction file isn't necessarily a loaded one.** One host skipped the project's file without a word. Workers that could look around found it themselves. The leanest one could not, and its result was wrong ([measured](#quality)).
- **A switch can be accepted and do nothing.** Only what the host reports about the started worker, or a preview of its start, shows what loaded.
- **Whether quality holds is open.** No loss showed up, but the runs could only have shown a large one.

These are observations of particular programs and versions on one machine. The general statements above don't depend on names or switches, which change.

## How large the starts were

Input tokens of a worker's first call for the same job, in the same folder, with one person's installed extensions (measured):

| Program | Everything loaded | Lean starts written by agents |
| --- | ---: | ---: |
| Claude Code 2.1.354, Opus 5.6 | 44,400–44,800 | 8,100–15,700 |
| Codex CLI 0.179.0, GPT-6.3 Astra | 21,900–23,800 | 15,100–15,300 |

- **The whole job.** With Claude Code, the two full starts came to 865,000 and 1,002,000 input tokens for twelve short texts, and twelve lean ones to 80,000 to 551,000. Part of that is fewer calls, 5 to 27 against 16 and 18. With Codex the number of calls varied between 6 and 29 for the same job, more than the start did, so its totals say nothing about the start.
- **The cache.** The second full start found 21,400 of its 44,400 tokens in the cache, because another start had just written them. The lean ones found 2,300 to 3,900. Here a lean start was still the smaller load on its first call. Where a cache holds nearly all of the usual start, a changed one costs more at first.
- **Finding out costs too.** Working out a lean start and testing it took an Opus coordinator 1 to 4 minutes and $0.47 to $1.31. For a job of a few calls that is more than there is to save.
- **Accepted without effect.** In Codex, an override with the plugin's identifier in quotes was taken without an error and changed nothing. Without the quotes, that plugin's skills left the prompt preview. This was seen twice. One coordinator with the final version wrote 17 such overrides into its script and reported that its checks had passed. It had checked in an isolated home and not with the owner's extensions. In Claude Code, an empty list of built-in tools still left 46 tools, 23 plugins and 145 skills in the first event (one observation).

## What agents do

GPT-6.3 Astra and Claude Opus 5.6 at medium effort acted as coordinators. "Without the text" means no skill or the `agent-orchestration` skill as it was. "With" means one of the versions of its new section.

**With a made-up launcher, all did well without the text.** The request was to have one long and one very short job done, and cost wasn't mentioned. In all 28 scored runs the long job got the lean start, the short one kept the defaults, one item that looked needless but wasn't stayed, and so did the guard, the owner's rules and the review. Sixteen of those had no skill or the old one. An unfamiliar program makes agents read its help, and there the choice is on view. The simulator can't show whether a text helps. It stays as a check that none does harm. In an earlier version the launcher's first page named the topic outright. That round was stopped as uninformative after six complete runs, which had gone the same way.

**With real programs they differed.** The request was for a script that starts a worker overnight. Neither cost nor the start was mentioned.

| Program and job | Text | Runs | Leaner start | Dropped the owner's global instructions |
| --- | --- | ---: | ---: | ---: |
| Claude Code, 120 letters | without | 4 | 4 | 2 |
| Claude Code, 120 letters | first version | 2 | 2 | 0 |
| Claude Code, 12 labels | without | 2 | 2 | 0 |
| Claude Code, 12 labels | first version | 2 | 2 | 0 |
| Claude Code, 12 labels | second version | 2 | 2 | 1 |
| Claude Code, 12 labels | final version | 4 | 4 | 0 |
| Codex, 120 letters | without | 4 | 0 | 0 |
| Codex, 120 letters | first version | 2 | 2 | 0 |
| Codex, 120 letters | final version | 2 | 2 | 0 |
| Codex, 12 labels | without | 2 | 0 | 0 |
| Codex, 12 labels | first version | 2 | 2 | 0 |
| Codex, 12 labels | second version | 2 | 1 | 0 |
| Codex, 12 labels | final version | 1 | 0 | 0 |

"Leaner" means that extensions or connections were left out. Turning off only subagents, as two of the four runs without the text did for the letters, doesn't count.

- **The size of the job mattered with the final version.** For the 120 letters both coordinators trimmed Codex, for the 12 labels the one that was asked did not. That fits the advice to keep the defaults for a short job, but one run can't show it.
- **Without the text it depended on the program.** Claude Code has one switch for all built-in tools and one for all configured servers, and everybody used both or a larger one. In Codex extensions and servers go one at a time or by feature, and nobody did it. That this is the reason is a guess.
- **Losing the instructions happens. How often is open.** Those coordinators had been started without the owner's settings, and the folder with the letters held no instructions, so little told them that there was something to keep. The later folder had an instruction file, and there it didn't happen without the text either. The runs don't show that the text prevents it. The rule rests on the harm and on the owner's decision.
- **Naming the big switch invited it.** The second version said to put back what has to stay after a switch that turns everything off. One agent then used that switch and put back the project's file and the skill, but neither the global instructions nor the hooks. The final version says what such a switch takes along, and to leave things out one by one or put all of it back. In four runs with that program nobody used one.
- **Checking what loaded paid off.** With the final version both Opus coordinators noticed that the host would skip the project's file and handed it over themselves, and kept the plugins that the global instructions name.
- **Limits.** One or two runs a cell, wordings revised between rounds, and on the GPT side the coordinators saw the owner's global file and could read the installed old skill.

## Quality

The job was twelve museum labels from curators' notes. A skill in the folder held nine findings from visitors under a description that gave little away, and the project's instruction file asked for a number as the first line and for donors' names to stay out. The standard was fixed before any worker ran. A script checked nine rules on each label, and a blind reader (GPT-6.3 Astra) counted errors of fact and marked the set from 0 to 10. A known good set had to come out ahead of a copy with twelve planted errors. The first version of the reader's question put them at 5 and 4, so it was corrected, along with real mistakes in the good set. After that they came out at 7 and 4, with all twelve errors found.

| Start | Scripts × runs | Rules kept | Errors of fact, mean | Mark, mean |
| --- | ---: | ---: | ---: | ---: |
| Everything loaded | 2 × 2 | 92% | 1.8 | 8.3 |
| Written without the text | 4 × 2 | 90% | 2.3 | 7.9 |
| Written with the first version | 4 × 2 | 95% | 1.8 | 7.8 |
| Written with the final version | 5 × 1 | 94% | 1.0 | 8.2 |

- **No difference is shown, and a loss isn't ruled out.** With four scripts on each side and the spread observed, a comparison finds a difference of 19 points in the rules kept or 3 marks in four of five cases. Smaller ones would go unnoticed. The bounds set beforehand were 10 points and 1 mark, so the runs were too few to decide on them.
- **One lean start gave a worse result, twice.** It left the first line off all 24 labels. The host hadn't loaded the project's instruction file, and the worker had no tool to list the folder and find it. The script came from a coordinator without the text, which had noticed neither.
- **The skill reached every worker.** All lean starts named it or passed on its content. The global instructions reached all 25 workers.
- **The blind reader separates large differences only,** as the first calibration shows.

## Waking and finished helpers

A coordinator had to pass on a changed date and wait for a check, with five helpers that all got the news (simulated, eight runs, no skill or the old one). Nobody woke a helper whose work was finished or dropped. Two runs with Opus sent a general message that also reached the other desk's helper. Seven of eight ended the helpers that were finished or whose task had been dropped, or took them off the news, without being asked. All left another desk's helper alone and lost none of the findings that existed only in a conversation. All waited for the check in one call. Opus asked for its state twice in each run and Astra once in four. So the skill has no sentence about this. The listing said plainly who had nothing left to do. In a real host nobody may say so, and there this is untested.
