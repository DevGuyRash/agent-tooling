# What long sessions cost

26 December 2026 · [Main note](foundational-knowledge.md) · [Pairing costs](pairing-costs.md) · [What a handover leaves out](what-a-handover-leaves-out.md)

**A model keeps nothing between calls, so the host sends the whole conversation again each time.** A session therefore costs about its calls times its size, and a long one costs mostly repetition. A cache makes the repeated part cheaper. It doesn't make it free.

- **Whether a fresh start pays** depends on the size of the old conversation, the calls still to come, what has to be read again and whether the cache is still alive. [The calculation](#when-a-fresh-start-pays) can say "after four calls" or "never".
- **The best point to compact** depends mostly on what is left afterwards and on how fast the conversation grows. [No one limit fits](#where-to-compact).
- **Short sessions are different.** There new text decides, so reading less and starting fewer sessions helps more.
- **Cost is only half of it.** No source here compares the quality of long work after a fresh start with the same work continued.

The text says for each figure whether it was **measured** in session records, **calculated** from prices or by replaying records, or **reported** by a study or provider. The measured ones come from [one example](#one-example), which shows the size of the effects and sets no rule for others.

## When a fresh start pays

Count in cached tokens. *Ratio* is the price of a new token divided by the price of a cached one.

> calls still to come > (ratio × (new text at the start + what is read again) + handover + old size) ÷ (old size − size after the restart)

- **The size after the restart** includes what has been read again.
- **The handover** is output, so convert it at the output price. *Old size* stands above the line because the old session makes one more call to write it.
- **If the result is negative,** the new session would be as large as the old one, and a fresh start never pays.
- **Once the cache has expired,** the next call pays for the whole old conversation as new text. A fresh start is then cheaper from its first call, if its start and what it reads again are smaller than the old conversation. This needs a handover that exists, or enough on disk to start from. If the old session first has to come back to write one, both ways pay for that load.

The ratio differs by provider, model and kind of cache. At the prices listed in December 2026 it was 20 for [GPT-6.3 Astra](https://learn.chatgpt.com/docs/pricing). For [Claude Opus 5.5 and 5.6](https://platform.claude.com/docs/en/about-claude/pricing) it was 40 with a one-hour cache and 25 with a five-minute one. Results for those prices, with a one-hour cache and a handover of 1,500 tokens (calculated from start sizes measured in the example):

| Old conversation | GPT, starts at 17,000, reads 10,000 again | GPT, starts at 25,000, reads 35,000 again | Claude, reads 10,000 again | Claude, reads 40,000 again | Claude, reads 86,000 again |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 60,000 | 23 calls | never | never | never | never |
| 100,000 | 11 | 37 | 63 | never | never |
| 150,000 | 7 | 17 | 21 | 63 | never |
| 200,000 | 6 | 12 | 13 | 30 | 97 |
| 300,000 | 4 | 7 | 8 | 15 | 32 |
| 360,000 | 4 | 6 | 7 | 12 | 24 |

The Claude columns start at 66,000 tokens, of which 45,000 came from the cache.

## Where to compact

A low limit compacts often, and each time pays for the summary and for what has to be read again. A high limit carries more in every call. If work goes on for long, the two balance at about this size (calculated):

> size after compaction and reading again + √(2 × growth per call × cost of one compaction in cached tokens)

The cost of one compaction is the ratio times the text that is new afterwards, plus the summary as output.

- **What survives a compaction moves the point most.** With 47,000 tokens left and read again, a ratio of 20 and growth of 2,000 tokens a call, it lies near 115,000. With 129,000 left and a ratio of 40, it lies near 275,000.
- **Fast growth moves it up.** At 8,000 tokens a call, the same two cases give about 180,000 and 420,000. So heavy reading justifies a larger limit.
- **The curve is flat around the best point.** A limit somewhat off costs little, and one several times too high costs a lot.

## How long a cache lives

Providers promise a minimum or a setting, and the real life can be longer.

- **OpenAI** [promises](https://developers.openai.com/api/docs/guides/prompt-caching) 30 minutes for its current models in the API.
- **Claude Code** [requests one hour](https://code.claude.com/docs/en/prompt-caching.md) for the main conversation within a subscription's included usage, and five minutes for subagents unless that is changed. Compacting a session whose cache has expired processes the whole conversation again.
- **A changed model loses the cache.** A changed effort need not.

**To measure it,** take the calls from the session records, sort them by the pause before each one, and count how many found less than half of the earlier conversation in the cache. Leave out calls that follow a compaction or a change of model. In the example (measured):

| Pause | Up to 30 min | 30–60 | 60–90 | 90–120 | 2–4 h | 4–10 h | Over 10 h |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| GPT-6.2 and 6.3 | 0.1% | 6% | 12% | 12% | 54% | 72% | 100% |
| Claude, one-hour cache | 0–1% | 0.2% | 97% | 100% | 100% | 100% | 100% |

The GPT columns from 30 minutes on rest on 17 to 90 calls each.

## What to hand over

- **Summaries lose limits first.** In 44 real coding sessions, compaction dropped 36.8% of what the user had excluded and 35.9% of instructions on how to work, against 6.2% of the features asked for. A second judge ordered the first two the other way round and found more lost overall. Dropped rules were broken about twice as often, which could be chance. ([Salle et al., sections 6.12 and 6.13](https://arxiv.org/abs/2610.31778))
- **A handover saves the successor work.** Against the repository alone, notes or the full trace cut its prompt tokens by 42 to 63%. Notes raised the share of solved tasks reliably for only one of three small open models. ([Handoff debt](https://arxiv.org/abs/2606.02875))
- **Notes can also narrow the view.** On one of three hard tasks, a resumed session spent its first hour on the one open item in its notes and still passed the same tests six hours later. Fresh sessions read the notes and the manual, checked more widely and gained 10 to 20 tests within half an hour. In the other five comparisons the final scores were close. ([Lyu et al., section 5.1](https://arxiv.org/abs/2611.33893))
- **Finish a step first.** After a cut early in a coding task, 64.0% of tasks still succeeded, and 86.1% after a late one, when more of the progress had reached the repository. For search tasks it was the other way round. These histories were short, so the size of the difference does not carry over to long sessions. ([CompAct-Bench](https://arxiv.org/abs/2611.25673))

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

| Compact at | GPT, reads 14,000 / 40,000 again | Claude helpers of this project, about 115,000 left afterwards | The same, if 75,000 were left |
| ---: | ---: | ---: | ---: |
| 150,000 | 0.73 / 0.79 | 1.88 | 1.04 |
| 200,000 | 0.80 / 0.84 | 1.30 | 0.97 |
| 250,000 | 0.86 / 0.89 | 1.16 | 0.95 |
| 360,000 | 1.03 / 1.05 | 1.11 | 1.01 |

The real limit was 360,000, so the last row shows how far a replay is off. After a compaction, 33,000 tokens were left with GPT and 115,000 with Claude.

**A limit of about a million tokens was dearer.** Two long unattended GPT sessions, replayed at 360,000, cost 0.56 to 0.60 of what was paid, although they compact more often. Claude main sessions came to 0.69 to 0.86, depending on what is assumed to survive.

**Real restarts** (measured, against a calculated "had it gone on"): twelve restarts of a GPT session at 151,000 to 215,000 tokens had paid for themselves after 2 to 3 calls. If all that was read in the first ten calls counts as read again, it took 3 to 6, and once 14.

## Whether advice about this changes what agents do

Claude Opus 5.6 and Sonnet 5.6 at medium effort ran a simulated set of agent sessions that charged every call for the whole conversation (measured). The tasks were which of four sessions to continue, how to finish a large one with much work left, and how to make an allowance last.

**A short section in the `agent-orchestration` skill changed one choice.** The last round tested its final wording with a rule fixed beforehand. For the large session, eight runs for each model and version gave:

| Version | Started fresh | Simulated credits, mean | Agent's own cost, Opus / Sonnet |
| --- | ---: | ---: | ---: |
| No skill | 13 of 16 | 279 | $0.17 / $0.07 |
| Skill without the section | 10 of 16 | 316 | $0.23 / $0.09 |
| Skill with the section | 15 of 16 | 250 | $0.27 / $0.13 |

- **The gain over the skill without the section is narrow.** Such a difference in credits would arise by chance in about 4% of cases. Against no skill at all, in about 13%.
- **It has a price.** Over all three tasks the agents themselves cost about a fifth more with the section, 4 cents a run with Opus and 3 with Sonnet.
- **Two longer versions were cut.** They also covered handovers, waiting, news for a standing partner, allowances and start options. The first failed its rule, because nothing moved with both models. The second again changed only the fresh start. Agents already did the rest without being told, in tasks where the session records were easy to find.
- **Reviews and checks stayed.** All 80 runs of the last round met every requirement. Of 120 earlier ones 119 did, and the one miss came from a fault in the simulation that was then corrected.
- **The trials can't show real savings.** They cover one simulated situation for each choice, and the texts were revised between rounds.

## Where the evidence ends

- **The example is one person's work,** with one account for each provider. Other tools, start texts and habits give other sizes.
- **Replays assume the agent would have made the same calls** with less in view.
- **How a subscription counts an allowance is not published.** The credit rates OpenAI lists fitted one account's percentage within 4% in two weeks and scattered by about 20% over six. That is an observation and no documented rule. For Claude there was nothing to check the list prices against.
- **Quality is open:** whether work after a fresh start is as good as after going on, on the same tasks and judged blind.
- **Also open:** how much a good handover shortens what has to be read again, and whether effort or a cheaper model changes the number of calls.
