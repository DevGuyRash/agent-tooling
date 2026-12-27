# What long sessions cost

26 December 2026 · [Main note](foundational-knowledge.md) · [What a worker loads](what-a-worker-loads.md) · [Pairing costs](pairing-costs.md) · [What a handover leaves out](what-a-handover-leaves-out.md)

**A model keeps nothing between calls, so the host sends the conversation again each time.** Where a provider charges for all of it, a session therefore costs about its calls times its size, and a long one costs mostly repetition. A cache makes the repeated part cheaper. It doesn't make it free.

- **Whether a fresh start pays** depends on the size of the old conversation, the calls still to come, what has to be read again and whether the cache is still alive. [The calculation](#when-a-fresh-start-pays) can say "after four calls" or "never".
- **The best point to compact** depends mostly on what is left afterwards and on how fast the conversation grows. [No one limit fits](#where-to-compact).
- **Short sessions are different.** There new text decides, so reading less and starting fewer sessions helps more.
- **Cost is only half of it.** [One study](#what-to-hand-over) compared fresh sessions with continued ones on the same unfinished code. The final scores were close in five of six comparisons, and the fresh sessions were ahead in the sixth. Whether that holds for ordinary work with agents is open.

The text says for each figure whether it was **measured** in session records, **calculated** from prices or by replaying records, or **reported** by a study or provider. The measured ones come from [one example](#one-example), which shows the size of the effects and sets no rule for others.

## When a fresh start pays

Count in cached tokens. *Ratio* is the price of a new token divided by the price of a cached one.

> calls still to come > ((ratio − 1) × (new text at the start + what is read again) + handover + old size) ÷ (old size − size after the restart)

This assumes that both ways make the same calls and grow equally fast.

- **The size after the restart** includes the part of the start that is already cached and what has been read again.
- **Ratio − 1:** the first call of the new session pays for the new text at the full price and every later one at the cached price, like the rest.
- **The handover** is output, so convert it at the output price. *Old size* stands above the line because the old session makes one more call to write it.
- **If the new session would be as large as the old one or larger,** the part below the line is zero or negative, and a fresh start never pays.
- **Once the cache has expired,** the next call pays for the whole old conversation as new text. A fresh start is then cheaper from its first call, if its start and what it reads again are smaller than the old conversation. This needs a handover that exists, or enough on disk to start from. If the old session first has to come back to write one, both ways pay for that load. With only a step or two left, the saving is that one load, and against it stands the risk that a handover leaves something out.

The ratio differs by provider, model and kind of cache. At the prices listed in December 2026 it was 20 for [GPT-6.3 Astra](https://learn.chatgpt.com/docs/pricing). That is the price in credits within a subscription. The [API](https://developers.openai.com/api/docs/guides/prompt-caching) charges 1.25 times the input price for writing to the cache for 30 minutes, so there the ratio is higher. For [Claude Opus 5.5 and 5.6](https://platform.claude.com/docs/en/about-claude/pricing) it was 40 with a one-hour cache and 25 with a five-minute one. Results for those prices, with a one-hour cache and a handover of 1,500 tokens (calculated from start sizes measured in the example):

| Old conversation | GPT, starts at 17,000, reads 10,000 again | GPT, starts at 25,000, reads 35,000 again | Claude, reads 10,000 again | Claude, reads 40,000 again | Claude, reads 86,000 again |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 60,000 | 22 calls | never | never | never | never |
| 100,000 | 11 | 35 | 61 | never | never |
| 150,000 | 7 | 17 | 21 | 61 | never |
| 200,000 | 5 | 11 | 13 | 30 | 95 |
| 300,000 | 4 | 7 | 8 | 15 | 32 |
| 360,000 | 4 | 6 | 7 | 12 | 23 |

The Claude columns start at 66,000 tokens, of which 45,000 came from the cache. The GPT columns count the whole start as new.

## Where to compact

A low limit compacts often, and each time pays for the summary and for what has to be read again. A high limit carries more in every call. If work goes on for long, the two balance at about this size (calculated):

> size after compaction and reading again + √(2 × growth per call × cost of one compaction in cached tokens)

The cost of one compaction is the ratio times the text that is new afterwards, plus the summary as output, plus the size after compaction and reading again. The last part stands for the extra call that writes the summary. Examples, with an output token at 100 cached ones (calculated):

| Case | Left / of it cached | Read again | Ratio | Summary | Best point at 2,000 / 8,000 tokens a call |
| --- | ---: | ---: | ---: | ---: | ---: |
| GPT | 33,000 / 2,000 | 14,000 | 20 | 2,300 | 116,000 / 184,000 |
| Claude | 115,000 / 40,000 | 30,000 | 40 | 4,000 | 283,000 / 421,000 |
| Claude, less left | 75,000 / 40,000 | 15,000 | 40 | 4,000 | 190,000 / 290,000 |

- **What survives a compaction and what is read again** move the point most.
- **Fast growth moves it up.** So heavy reading justifies a larger limit.
- **The curve is flat around the best point.** In these cases a limit half as high again costs about a tenth more input, and one three times as high about three quarters more.

## How long a cache lives

Providers promise a minimum or a setting, and the real life can be longer.

- **OpenAI** [promises](https://developers.openai.com/api/docs/guides/prompt-caching) 30 minutes for its current models in the API.
- **Claude Code** [requests one hour](https://code.claude.com/docs/en/prompt-caching.md) for the main conversation within a subscription's included usage, and five minutes for subagents unless that is changed. Compacting a session whose cache has expired processes the whole conversation again.
- **A changed model loses the cache.** A changed effort need not.

**To measure it,** take the calls from the session records, sort them by the pause before each one, and count how many found less than half of the earlier conversation in the cache. Leave out calls that follow a compaction, a shrunken conversation or a change of model or effort. In the example (measured):

| Pause | Up to 30 min | 30–60 | 60–90 | 90–120 | 2–4 h | 4–10 h | Over 10 h |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| GPT-6.2 and 6.3 | 0.1% | 6% | 12% | 12% | 54% | 72% | 100% |
| Claude, one-hour cache | 0–1% | 0.2% | 97% | 100% | 100% | 100% | 100% |

The GPT columns from 30 minutes on rest on 17 to 90 calls each.

## What to hand over

- **Summaries lose limits first.** In 44 real coding sessions, compaction dropped 36.8% of what the user had excluded and 35.9% of instructions on how to work, against 6.2% of the features asked for. A second judge ordered the first two the other way round and found more lost overall. Dropped rules were broken about twice as often, which could be chance. ([Salle et al., sections 6.12 and 6.13](https://arxiv.org/abs/2610.31778))
- **A handover saves the successor work.** Against the repository alone, notes or the full trace cut its prompt tokens by 42 to 63%. Notes raised the share of solved tasks reliably for only one of three small open models. ([Handoff debt](https://arxiv.org/abs/2606.02875))
- **Notes can also narrow the view.** One study took the code that a single long session had reached after 8 to 12 hours, on three hard tasks with two models, and went on in two ways: in the same session with automatic compaction, or in fresh sessions of three hours each. The fresh ones were ahead after the first hour in all six comparisons. In five the final scores were close. In the sixth, the resumed session spent its first hour on the one open item in its notes and still passed the same tests six hours later, while fresh sessions read the notes and the manual, checked more widely and gained 10 to 20 tests within half an hour. The tasks were programs rebuilt against a reference with tests, with few runs each, so other work can turn out differently. ([Lyu et al., section 5.1 and appendix G](https://arxiv.org/abs/2611.33893))
- **Finish a step first.** After a cut early in a coding task, 64.0% of tasks still succeeded, and 86.1% after a late one, when more of the progress had reached the repository. For search tasks it was the other way round. Each task was cut at one point only, so early and late cuts are different groups of tasks. The histories were short too. The difference is no measure of what waiting gains on the same task or in a long session. ([CompAct-Bench](https://arxiv.org/abs/2611.25673))

Together they suggest that a handover should carry the user's own words, what they excluded, decisions with their reasons, rejected ways, the state and the next step, and that the successor should check the goal against the work instead of trusting the list of open items. No study cited here tested that list as a whole.

## One example

One person's session records: 1.34 million Codex calls from February to December 2026 and 320,000 Claude Code calls from the end of July. Copied histories count once. The replays use two days in December, when 23 to 40 GPT sessions were active at a time on one software project.

**What made up the cost, by length of session** (measured, at list prices):

| Calls in the session | Astra: sent again / new / output | Opus: sent again / written to the cache / output |
| --- | ---: | ---: |
| 4–10 | 26 / 56 / 18% | 9 / 63 / 29% |
| 11–30 | 35 / 41 / 24% | 22 / 56 / 22% |
| 31–60 | 50 / 32 / 19% | 33 / 45 / 22% |
| 101–300 | 71 / 15 / 13% | 50 / 32 / 18% |
| Over 300 | 80 / 10 / 9% | 58 / 27 / 15% |

**Another compaction limit** (calculated by replaying recorded calls, relative to what was paid):

| Compact at | GPT, reads 14,000 / 40,000 again | Claude helpers of this project, 115,000 left, reads 30,000 again | The same, if 75,000 were left and 15,000 read again |
| ---: | ---: | ---: | ---: |
| 150,000 | 0.73 / 0.79 | 1.88 | 1.04 |
| 200,000 | 0.80 / 0.84 | 1.30 | 0.97 |
| 250,000 | 0.86 / 0.89 | 1.16 | 0.95 |
| 360,000 | 1.03 / 1.05 | 1.11 | 1.01 |

The real limit was 360,000, so the last row shows how far a replay is off. After a compaction, 33,000 tokens were left with GPT and about 115,000 with Claude. The last column changes two things at once, so it does not show what either does alone.

**A limit of about a million tokens was dearer.** Two long unattended GPT sessions, replayed at 360,000, cost 0.56 to 0.60 of what was paid, although they compact more often. Claude main sessions came to 0.77 if 30,000 tokens are read again after each compaction, and to 0.86 if it is 86,000, with 115,000 left in both cases.

**Real restarts** (measured, against a calculated "had it gone on"): twelve restarts of a GPT session at 151,000 to 215,000 tokens had paid for themselves after 2 to 3 calls. If all that was read in the first ten calls counts as read again, it took 3 to 6, and once 14. Keeping the handover file current during the work is not counted.

## Whether advice about this changes what agents do

Claude Opus 5.6 and Sonnet 5.6 at medium effort ran a simulated set of agent sessions that charged every call for the whole conversation (measured). The tasks were which of four sessions to continue, how to finish a large one with much work left, how to make an allowance last and what to do when findings exist only in a conversation.

**A short section in the `agent-orchestration` skill changed one choice.** The last round tested its final wording with a rule fixed beforehand. The agents could read this note without the account you are reading, so that earlier results could not tell them which choice was being tested. For the large session, eight runs for each model and version gave:

| Version | Started fresh | Simulated credits, mean | Agent's own cost, Opus / Sonnet |
| --- | ---: | ---: | ---: |
| No skill | 14 of 16 | 263 | $0.19 / $0.08 |
| Skill without the section | 11 of 16 | 306 | $0.22 / $0.09 |
| Skill with the section | 16 of 16 | 240 | $0.27 / $0.14 |

- **The gain is over the skill without the section.** In this one scenario, chosen before the round, a one-sided permutation test on credits gives p = 0.018. Against no skill at all it gives 0.25, so no gain is shown there.
- **It has a price.** With the section, the agents themselves cost about a third more on this task, 5 cents a run with either model. An earlier round had allowed at most 15% more. The rules of the last two rounds set no limit, because the cost of the sessions being run was the larger item.
- **Findings that exist only in a conversation** were lost in none of 12 runs, six with the section and six without. Three and two of them had the findings written down and then started fresh, and the others went on in the old session. This shows no harm and no gain.
- **Reviews and checks stayed.** All 60 runs of the last round met every requirement. One agent had the old session write a handover file. The simulation doesn't read such a file in that task, so the work came back with mistakes that the agent had to have repaired. This counted against the section.
- **Earlier rounds** are 200 scored runs with other wordings. Two longer versions also covered handovers, waiting, news for a standing partner, allowances and start options. The first failed its rule, because nothing moved with both models. The second changed only the fresh start. Agents already did the rest without being told, in tasks where the session records were easy to find. A short version close to the final one gave 15 of 16 fresh starts against 10 of 16, with p = 0.041.
- **24 pilot runs before that are not counted.** They tried out the simulation and had no decision rule. The first six had no way to attach a review to a finished item, which failed four. In the other 18, asking again after a passed check made it count as not passed, which failed nine. Both faults were in the simulation and were corrected.
- **The simulation was made stricter** before the last round. It now refuses a review by the family that did the work or before the work is finished, and news counts only if the right reader had it before the merge. The 200 earlier scored runs, repeated step by step under these rules, all pass. One had failed before through a fault that was corrected at the time. In two, a review asked for too early is now refused and lowers the credits.
- **The trials can't show real savings.** They cover one simulated situation for each choice, and the texts were revised between rounds.

## Where the evidence ends

- **The example is one person's work,** with one account for each provider. Other tools, start texts and habits give other sizes.
- **Replays assume the agent would have made the same calls** with less in view.
- **How a subscription counts an allowance is not published.** The credit rates OpenAI lists fitted one account's percentage within 4% in two weeks and scattered by about 20% over six. That is an observation and no documented rule. For Claude there was nothing to check the list prices against.
- **Going on with a nearly finished session** after its cache has expired is a judgment. No trial covers it.
- **Quality is mostly open:** the one comparison cited here covers three programming tasks with two models. Nothing here compares design, judgment or kept agreements after a fresh start with going on, judged blind.
- **Also open:** how much a good handover shortens what has to be read again, and whether effort or a cheaper model changes the number of calls.
