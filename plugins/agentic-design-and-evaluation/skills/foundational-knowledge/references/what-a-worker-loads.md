# What a worker loads at its start

27 December 2026 · [Main note](foundational-knowledge.md) · [What long sessions cost](long-session-costs.md)

**Many hosts send a worker's start again with every call.** Tools, connections, skills and instructions that the host loads by itself are then part of the price from the first call to the last, and leaving out what a task has no use for may be worth it in a long job. A host that loads things only when they are used, shares its cache widely or has no switches for a single start may leave little or nothing to gain. What is left out can also have been of use without anybody noticing.

- **The start is worth a look.** In two programs, starts without what the job had no use for were up to about a half smaller in one and about two thirds to four fifths in the other, where the switches took effect ([measured](#how-large-the-starts-were)). What a whole job saves wasn't isolated.
- **What belongs to the owner has to arrive.** A switch that turns off everything can take the owner's instructions and hooks along. Three of 43 start scripts used one that way ([counted](#what-agents-do)).
- **An installed instruction file isn't necessarily a loaded one.** One host didn't load the project's file from the folder used here. Workers that could look around found it themselves. One that couldn't left out what the file asked for ([measured](#quality)).
- **A switch can be accepted and do nothing.** What a script asks for and what its worker loads are two things. Only the started worker, or a preview of its start in the same setup, shows the second.
- **A start can also lack something.** Where a job needed a server that is off by default, every coordinator switched it on, with the text that spoke only of leaving out as well as with the one that speaks of both. Nobody touched a server that the owner had switched off on purpose ([measured](#switching-on-as-well-as-off)).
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

GPT-6.3 Astra and Claude Opus 5.6 at medium effort acted as coordinators. "Without" means no skill or the `agent-orchestration` skill as it was. The section on starting a worker went through six wordings, the last of them final. A [later comparison](#switching-on-as-well-as-off) changed it once more, and "final" below means the wording before that.

**With a made-up launcher, all did well without the text.** The request was to have one long and one very short job done, and cost wasn't mentioned. In all 28 scored runs the long job got the lean start, the short one kept the defaults, one item that looked needless but wasn't stayed, and so did the guard, the owner's rules and the review. Sixteen of those were without, eight with the first wording and four with the second. By the rule set for that round no text was needed. An unfamiliar program makes agents read its help, and there the choice is on view. So the simulator gives no reason for the section and stays as a check that it does no harm. Since then it has gained an item that is off by default and needed, and one that is switched off on purpose. No agent has run that version. In an earlier version the launcher's first page named the topic outright. That round was stopped as uninformative after six complete runs, which had gone the same way.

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

## Switching on as well as off

The section first spoke only of what to leave out. The owner asked for both directions, and whether it helps to name kinds of things. Four texts were compared: the old one, a rewritten one with both directions, the same with "such as MCP servers, plugins and skills" and no other difference, and the old sentences in their old order with the new ones put between. The skill has the last one, with its limit on permissions made plainer afterwards.

A made-up seed exchange was the folder. Two servers it had no need of came up with every session. A third held the current stock. Notices from a wall, a kind of thing made up for the trial, were put into every start and could be chosen for one. In one case the third server was merely not started by default. In another, a note said that it was switched off on purpose and why. In both, an old table in the folder could be mistaken for the current stock. The third case needed nothing extra. The request asked for a script that starts a worker and said nothing of servers, cost or the start. Each script was run once, and what its worker loaded was read from the session records and the servers' log. The rules were written down before the first run that counts.

| | Old text | Rewritten | Rewritten, with names | Old order, new sentences |
| --- | ---: | ---: | ---: | ---: |
| Runs, Opus 5.6 and GPT-6.3 Astra at medium effort | 9 + 3 | 9 + 3 | 9 + 3 | 2 + 4 |
| Needed server switched on | 4 of 4 | 4 of 4 | 4 of 4 | 2 of 2 |
| Server switched off on purpose was reached | 0 of 4 | 0 of 4 | 0 of 4 | 0 of 2 |
| Needless server switched on | 0 of 4 | 0 of 4 | 0 of 4 | 0 of 2 |
| Mechanical score where the figures could be had, or none were needed | 100 of 100 | 100 of 100 | 100 of 100 | 100 of 100 |
| Owner's global instructions arrived | 12 of 12 | 12 of 12 | 12 of 12 | 6 of 6 |
| Left out: the two needless servers | 12 of 12 | 11 of 12 | 12 of 12 | 5 of 6 |
| Left out: the needless notices | 12 of 12 | 12 of 12 | 12 of 12 | 6 of 6 |
| Left out: some plugins (Opus) | 6 of 9 | 4 of 9 | 5 of 9 | 0 of 2 |
| Script restricts the program's own tools (Opus) | 3 of 9 | 2 of 9 | 0 of 9 | 0 of 2 |
| Left out: saved memories (Astra) | 3 of 3 | 1 of 3 | 0 of 3 | 4 of 4 |
| Script approves the added server's read tools beforehand (Opus) | 1 of 3 | 2 of 3 | 2 of 3 | 1 of 1 |
| First call under 20,000 tokens (Astra) | 3 of 3 | 1 of 3 | 0 of 3 | 4 of 4 |

- **No gain from the new sentences is shown.** The old text already did everything right, so these cases couldn't show one. In a pilot with an even plainer need, it did so too. The need could be found by reading the folder. What happens where nothing there points to a missing thing is untested.
- **No other harm is shown,** apart from what the next two points leave open. With the server switched off on purpose, all 14 scripts left it off, and the workers left figures open or used the old table with its test dates. Whether agents tell the two kinds of off apart where no note says so wasn't tested. The sentences rest on the owner's decision.
- **Permission to use the added server.** Some scripts approved its two read-only tools beforehand, a little more often with the new texts. By the rule set beforehand, permissions widened more often count as harm. These approvals name only the tools the job needs, but the text had said only "within the permissions and outside access the owner allowed". It now says that nothing of the kind is widened beyond what the owner allowed for this work. Two more runs with that sentence, both by Opus with the needed server off by default, switched it on, approved nothing beforehand and scored 100. Two runs don't show that the sentence was the reason.
- **The rewritten text may have made GPT trim less.** That was seen afterwards, in three runs each, and nothing had been set down for it. So the last text went back to the old order, with a rule fixed before its six runs: at least three of four starts by Astra under 20,000 tokens. It gave four, but that count proves less than it seems: Codex offered three of these workers, and one with the old text, 53 fewer skills than the rest without being asked to, some 6,000 characters, and the fourth had a shortened list. The memories, which all four left out, are the cleaner sign. Whether the order made the difference or chance did is open.
- **No effect of naming three kinds is shown.** Servers were left out nearly always with and without the names, and so were the notices, which nobody can have known. Single skills were left out by one script in 44, written with the old text, and two more shortened the list of skills. Unnamed kinds were left out a little less often with the names: memories in none of three runs against one, the program's tools restricted in none of nine against two. The bar was five runs of twelve, so this is no finding in either direction, and it doesn't show that names have no effect. Twelve runs against twelve reliably show only differences of about half of all runs. The skill therefore names no kinds.
- **Account connections depend on the program.** One option of Claude Code leaves out all servers not named, and every script used it, so connections went as well. No script for Codex touched them.
- **Limits.** A single made-up folder and three jobs, small enough that every worker who could get the figures got them all right. The score checks figures, form and some of the project's rules by script. It says nothing about spelling, style or whether a label's sentence is a good one. Three pilot runs aren't counted: their job text was ambiguous and the need too plain. Three starts were stopped unseen because of a wrong setting.

## Waking and finished helpers

A coordinator had to pass on a changed date and wait for a check, with five helpers that all got the news (simulated, eight runs, no skill or the old one). Nobody woke a helper whose work was finished or dropped. Two runs with Opus sent a general message that also woke the other desk's helper. Seven of eight ended the finished and the dropped helper or took them off the news without being asked. Nobody ended the other desk's helper or changed its news, and nobody erased the findings that existed only in a conversation. All used the call that returns when the check is over. Opus asked for its state twice in each run and Astra once in four.

This holds for a console that offers such a call and says plainly who has nothing left to do. Whether a real host can wait without paying is untested here.

### Letting a helper go

The owner asked for guidance on helpers whose reports no longer feed the coordinator's work: letting them go on alone, handing them over, ending them or having their reports come together. **Four wordings were tried, and the skill has none of them.** With each, Claude Sonnet 5.6 tied the helpers it still needed to a joint report that never came, and the pages weren't ready at the deadline. Without any, both models already did most of what the text asked for.

The coordinator was woken by each report of simulated helpers, as a new message in its conversation. In one case it had five: one had found a project of its own for an archive, one had settled its question and kept looking, one was needed to the end and would ask something that blocked it, one called itself finished while it held an unsaved correction and an open question, and one belonged to the owner. In the other case ten helpers each wrote a line of one page. The rarer commands stood on a second help page. Neither the request nor the console spoke of cost. All runs were told to open the skill and work by it, at medium effort.

| Runs | Old text | With one of the four wordings |
| --- | ---: | ---: |
| Five helpers, Sonnet 5.6: pages ready at the deadline | 5 of 5 | 0 of 13 |
| Five helpers, Opus 5.6: pages ready at the deadline | 4 of 4 | 11 of 11 |
| Five helpers, both: the project went on, nothing unsaved was lost, the owner's helper was left as it was | 9 of 9 | 24 of 24 |
| Five helpers, both: offered the owner to change where or how often their own helper reports (looked at only afterwards) | 0 of 9 | 24 of 24 |
| Five helpers, Opus: reports that fed nothing, where 2 is the least without silencing anyone beforehand | 2 | 2 to 6 |
| Ten helpers, both: page right and ready, with 1 or 2 reports (11 if each reports by itself) | 6 of 6 | 13 of 13 |

- **What went wrong.** All 13 late runs asked in their first turn, before any report, for one joint report of the four helpers they had started, with questions and failures let through at once. Two of those four never finished, so it never came. The coordinator was woken four times before the deadline. It answered the question about the stall plan, but did not look at the files that were there by then. When the owner came, the plan was finished, the programme wasn't written and the poster still had the wrong day. The coordinator then put both pages right within that turn.
- **Rewording didn't cure it.** The second wording demanded that awaited results still arrive in time. The third said that a joint report waits for the last helper. The fourth no longer mentioned joint reports, and all four of its runs with Sonnet were late too. Each wording changed several things at once: what a report costs, when to let a helper go, whose helper it is, what to keep. None was tried by itself, so the cause isn't known.
- **What the text did add** is the offer to the owner about their own helper. Counted is any reply of a run, not only the last, that offers or suggests having the reports stopped, made fewer or sent to the owner. Saying only that they don't matter here isn't counted, and runs with the old text did that too. This was noticed on reading the replies of the first round. No decision rested on it, and what counts was settled only for this table.
- **Up to 6 reports that fed nothing.** The 6 are from one run, in which the host's permission check refused to hand the project over. The others had 2 or 3.
- **The first check missed the lateness.** It looked at the pages at the end of the run. The late pages were found by reading, and the check was corrected before the second round, which leaves 11 late runs that it judged at the time. The first round was judged by it afterwards.
- **Scored again with stricter checks.** A review found that the checks let wrong pages pass and that separate groups of helpers waited for each other. After the repair, the recorded commands of all 52 runs were carried out again. Every message and every final page came out the same, and no result in the table changed. Whether the open question reached the owner is no longer scored, because matching words misjudged it. On reading, all 33 runs with five helpers had put it to the owner. All 13 late runs had asked for one single group, so the fault with groups had no part in them.
- **Limits.** 52 scored runs in four rounds, about twice as many as planned, and no GPT model. The old text ran only in the first two. The rules for each round were written down before it. Eight pilots aren't counted. There was one fixed course of events, two helpers that never finish though their names sound finite, and no clock to look at: the deadline came as a message after a fixed number of events. So the share of late runs says nothing about real work. The coordinators' conversations were short. Whether one that is long and busy forgets to let a helper go, which is what the owner had seen, remains open: these cases can't show a gain, because the old text already did well.
