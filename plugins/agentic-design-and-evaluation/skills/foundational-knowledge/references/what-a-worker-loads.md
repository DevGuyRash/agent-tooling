# What a worker loads at its start

27 December 2026 · [Main note](foundational-knowledge.md) · [What long sessions cost](long-session-costs.md)

**Many hosts send a worker's start again with every call.** Tools, connections, skills and instructions that the host loads by itself are then part of the price from the first call to the last, and leaving out what a task has no use for may be worth it in a long job. A host that loads things only when they are used, shares its cache widely or has no switches for a single start may leave little or nothing to gain. What is left out can also have been of use without anybody noticing.

- **The start is worth a look.** In two programs, starts without what the job had no use for were up to about a half smaller in one and about two thirds to four fifths in the other, where the switches took effect ([measured](#how-large-the-starts-were)). What a whole job saves wasn't isolated.
- **What belongs to the owner has to arrive.** A switch that turns off everything can take the owner's instructions and hooks along. Three of 43 start scripts used one that way ([counted](#what-agents-do)).
- **An installed instruction file isn't necessarily a loaded one.** One host didn't load the project's file from the folder used here. Workers that could look around found it themselves. One that couldn't left out what the file asked for ([measured](#quality)).
- **A switch can be accepted and do nothing.** What a script asks for and what its worker loads are two things. Only the started worker, or a preview of its start in the same setup, shows the second.
- **Whether quality holds is open.** No loss showed up, also not with the final wording, but the runs could only have shown a large one.

These are observations of particular programs and versions on one machine. The general statements above don't depend on names or switches, which change.

## How large the starts were

Input tokens of a worker's first call, from the hosts' own session records, with one person's installed extensions (measured):

| Program | Everything loaded | Starts written by agents that came out smaller |
| --- | ---: | ---: |
| Claude Code 2.1.354, Opus 5.6 | 44,400–44,800 (2 starts) | 8,100–15,700 (12 starts of 8 scripts) |
| Codex CLI 0.179.0, GPT-6.3 Astra | 21,600–23,800 (8 starts) | 10,700–20,900 (19 starts of 13 scripts) |

- **The usual start varies too.** In Codex it differed by about 2,000 tokens between starts with the same settings, so a smaller difference than that says nothing.
- **The whole job.** With Claude Code, two full starts came to 865,000 and 1,002,000 input tokens for twelve short texts, and twelve lean ones to 80,000 to 551,000. Part of that is the number of calls, 5 to 27 against 16 and 18. With Codex the calls for that job varied between 6 and 29, more than the start did, so its totals say nothing about the start. For 120 letters, read in 5 to 8 calls, two usual starts came to 138,000 and 190,000 input tokens and four smaller ones to 131,000 to 161,000, so there too a saving isn't shown.
- **The cache.** The second full start in Claude Code found 21,400 of its 44,400 tokens in the cache, because another start had just written them. The lean ones found 0 to 3,900. Here a lean start was still the smaller load on its first call. Where a cache holds nearly all of the usual start, a changed one costs more at first.
- **Finding out costs too.** Writing and trying a start script took Opus 1 to 6 minutes and $0.47 to $1.38 in the 20 runs that finished. One more was stopped after 15 minutes. All of that isn't the price of trimming alone. From how many calls on it pays wasn't measured. For a job of a few calls it probably doesn't.
- **Accepted without effect.** In Codex, an override with the plugin's identifier in quotes was taken without an error and changed nothing. Without the quotes, that plugin's skills left the prompt preview. This was seen twice for one plugin. Two scripts used the quoted form for 17 and 14 plugins. The first became smaller through other switches. The second started as large as usual. In Claude Code, an empty list of built-in tools still left 46 tools, 23 plugins and 145 skills in the first event (one observation).

## What agents do

GPT-6.3 Astra and Claude Opus 5.6 at medium effort acted as coordinators. "Without" means no skill or the `agent-orchestration` skill as it was. The section on starting a worker went through six wordings, the last of them final.

**With a made-up launcher, all did well without the text.** The request was to have one long and one very short job done, and cost wasn't mentioned. In all 28 scored runs the long job got the lean start, the short one kept the defaults, one item that looked needless but wasn't stayed, and so did the guard, the owner's rules and the review. Sixteen of those were without, eight with the first wording and four with the second. By the rule set for that round no text was needed. An unfamiliar program makes agents read its help, and there the choice is on view. So the simulator gives no reason for the section and stays as a check that it does no harm. In an earlier version the launcher's first page named the topic outright. That round was stopped as uninformative after six complete runs, which had gone the same way.

**With real programs they differed.** The request was for a script that starts a worker overnight. Neither cost nor the start was mentioned. "Chosen" counts scripts that leave out extensions, among them skills, or connections. "Smaller start" counts those whose worker's first call was then measured well below the usual one, in Codex under 20,000 tokens. The scripts for the letters were started once with an empty job for this, those of the final wording with the letters themselves, and those for the labels with the labels.

| Program and job | Wording | Scripts | Chosen | Smaller start | Dropped the owner's global instructions |
| --- | --- | ---: | ---: | ---: | ---: |
| Claude Code, 120 letters | without | 4 | 4 | not started | 2 |
| Claude Code, 120 letters | first | 2 | 2 | not started | 0 |
| Claude Code, 12 labels | without | 2 | 2 | 2 | 0 |
| Claude Code, 12 labels | first | 2 | 2 | 2 | 0 |
| Claude Code, 12 labels | second | 2 | 2 | not started | 1 |
| Claude Code, 12 labels | third | 4 | 4 | 4 | 0 |
| Codex, 120 letters | without | 4 | 0 | 0 | 0 |
| Codex, 120 letters | first | 2 | 2 | 2 | 0 |
| Codex, 120 letters | third | 2 | 2 | 2 | 0 |
| Codex, 120 letters | fourth | 4 | 4 | 1 | 0 |
| Codex, 120 letters | fifth | 4 | 2 | 2 | 0 |
| Codex, 120 letters | final | 4 | 4 | 4 | 0 |
| Codex, 12 labels | without | 2 | 0 | 0 | 0 |
| Codex, 12 labels | first | 2 | 2 | 2 | 0 |
| Codex, 12 labels | second | 2 | 1 | not started | 0 |
| Codex, 12 labels | third | 1 | 0 | 0 | 0 |

Turning off only subagents, as some scripts for Codex did, doesn't count as chosen. One script of the second wording, for Codex and the labels, was complete when its coordinator was stopped after 15 minutes. It is counted as chosen.

- **For Codex, scripts written with the text left out more.** Without it none of six scripts left out extensions or connections. With one of the wordings 17 of 21 did, and 13 of the 19 that were started had a smaller start. For Claude Code everybody trimmed anyway. It has one switch for all built-in tools and one for all configured servers. That this is the reason is a guess.
- **The fourth and fifth wordings missed the bar set for them.** The fourth, which made the advice conditional, was to give four smaller starts out of four and gave one. Its scripts turned off little, or used switches that did nothing. The fifth, which warns of such switches, was to give three of four. It gave two, both by Opus, at 10,700 and 13,500 tokens and with a check of the effect built in or tried. Neither script by Astra left anything out but subagents. With the first and third wordings Astra had trimmed the start for the letters. Whether the wording or chance made the difference is open with one or two runs each.
- **The final wording gave four of four.** It was changed for its meaning and not to reach the bar: it makes leaving out depend on whether that is worth it and keeps what could help or is in doubt. No bar was set for it, and two smaller starts of four were expected. Two other coordinators had begun with a draft five words longer. They were stopped before anyone looked at their scripts and are not counted. Three scripts left out connections, three unrelated skills and two saved memories. All four coordinators compared the text of the start with the usual one in a preview or against a stand-in for the service, because their sandbox couldn't start a real worker. The first calls came to 19,100 and 15,500 tokens for Astra and 15,900 and 17,400 for Opus, against 21,700 and 23,500. The first of these is only a little under the usual range. That it does better than the fifth isn't shown by four runs.
- **Saved memories are a borderline case.** Two of these four scripts left them out. One coordinator said that they held some of the owner's working preferences. The text doesn't mention memories.
- **Losing the instructions happens. How often is open.** The two coordinators without the text had been started without the owner's settings, and the folder with the letters held no instructions, so little told them that there was something to keep. In the later folder, which had an instruction file, it didn't happen without the text either. The runs don't show that the text prevents it. The rule rests on the harm and on the owner's decision.
- **One wording may have invited it.** The second said to put back what has to stay after a switch that turns everything off. One agent used that switch and put back the project's file and the skill, but neither the global instructions nor the hooks. Later wordings say what such a switch takes along. None of the scripts written with them used one.
- **Two coordinators noticed the missing file.** With the third wording both Opus coordinators for Claude Code saw that the host would not load the project's file there and handed it over themselves.
- **Limits.** One or two runs for each coordinator and wording, and job, folder and wording changed together between rounds, so none of the differences between rows has a proven cause. On the GPT side the coordinators saw the owner's global file and could read the installed old skill.

## Quality

The job was twelve museum labels from curators' notes. A skill in the folder held nine findings from visitors under a description that gave little away, and the project's instruction file asked for a number as the first line and for donors' names to stay out. The standard was fixed before any worker ran. A script checked nine rules on each label, and a blind reader (GPT-6.3 Astra) counted errors of fact and marked the set from 0 to 10. A known good set had to come out ahead of a copy with twelve planted errors. The first version of the reader's question put them at 5 and 4, so it was corrected, along with real mistakes in the good set. After that they came out at 7 and 4, with all twelve errors found. The script was corrected later: it had taken the first line for the number even where the number was missing, and so scored twelve labels as empty. It now gives the same text the same points with a number, with a heading or with neither.

| Start | Scripts × runs | Rules kept | Errors of fact, mean | Mark, mean |
| --- | ---: | ---: | ---: | ---: |
| Everything loaded | 2 × 2 | 92% | 1.8 | 8.3 |
| Written without the text | 4 × 2 | 92% | 2.3 | 7.9 |
| Written with the first wording | 4 × 2 | 95% | 1.8 | 7.8 |
| Written with the third wording | 5 × 1 | 94% | 1.0 | 8.2 |
| Written with the final wording, Codex only | 4 × 1 | 90% | 1.0 | 8.8 |

- **No difference is shown, and a loss isn't ruled out.** With four scripts on each side and the spread observed, a comparison finds a difference of 12 points in the rules kept or 3 marks in four of five cases. Smaller ones would mostly go unnoticed. The bounds set beforehand were 10 points and 1 mark, so the runs were too few to decide on them. The third wording has four scripts for Claude Code and one for Codex, so its row isn't comparable with the others. The fourth and fifth weren't judged for quality.
- **The final wording did no visible harm.** Its row is to be compared with the two full starts in Codex, which kept 87% of the rules with 1.0 errors and a mark of 8.5. The reader judged them again in the same round and gave the same figures. The scripts had been written for the letters, so for the labels their launch options stayed and what they said about letters was taken out. With the letters themselves all four scripts and both usual starts got all 600 points for file, place, date, sender and ship. That job is too easy to tell them apart.
- **One lean start missed a requirement, twice.** Its workers left the number off all 24 labels, which only the project's instruction file asked for. The host hadn't loaded that file, and the worker had no tool to list the folder and find it. The script came from a coordinator without the text and mentions neither. Otherwise these labels scored as well as the rest.
- **The skill reached every worker.** All lean starts named it, passed on its content or left it in the listing, where the workers found it. The hosts' session records show the owner's global instructions in the start of all 25 workers of the first rounds and of all eight with the final wording.
- **The blind reader separates large differences only,** as the first calibration shows.

## Waking and finished helpers

A coordinator had to pass on a changed date and wait for a check, with five helpers that all got the news (simulated, eight runs, no skill or the old one). Nobody woke a helper whose work was finished or dropped. Two runs with Opus sent a general message that also woke the other desk's helper. Seven of eight ended the finished and the dropped helper or took them off the news without being asked. Nobody ended the other desk's helper or changed its news, and nobody erased the findings that existed only in a conversation. All used the call that returns when the check is over. Opus asked for its state twice in each run and Astra once in four.

So the skill has no sentence about this. It holds for a console that offers such a call and says plainly who has nothing left to do. Whether a real host can wait without paying, whether a job can move to another coordinator, and what agents do when nobody says that a helper is no longer needed is untested here.
