# Orchestration styles

13 December 2026 · [Model notes](model-observations.md) · [Earlier team comparisons](model-study-details.md#coordinators-and-workers)

**The best handoff depended on who needed the reply next.** In these small jobs a short answer often fit the first recipient exactly. A later request sometimes depended on a candidate the first answer had ruled out. A lead could recover by keeping the records available or by getting enough of them back the first time.

## What differed at a glance

The same two leads each worked with both worker models on eight new assignments. All used medium. Each lead wrote 16 briefs. Each worker produced 16 first replies. Opus likely ran in Explanatory style. A matching launch reported that setting, but the original sessions did not save it. These observations describe the model and host together.

| Observation | GPT-6.3 Astra in Codex | Opus 5.5 in Claude Code |
| --- | ---: | ---: |
| Median words in the lead's first message | 84.5 | 171 |
| Forwarded the owner's request intact | 16/16 | 16/16 |
| Asked for supporting material even on success | 4/16 | 11/16 |
| Asked for concerns or uncertainty | 2/16 | 15 agreed, 1 disputed |
| As worker, supplied support without an unconditional request for it | 0/7 | 9/10 |
| As lead, fixed a planted wrong result with the record available on request | 18/18 | 18/18 |
| As lead, preserved a sound result in the same test | 18/18 | 18/18 |

The last two rows are from a separate [controlled comparison](#when-the-worker-is-wrong). An exception-only request counts as conditional. A question about uncertainty need not be a request for calculations. The word counts split at whitespace. The original request counts as preserved if it appears intact after removing quote markers and normalizing whitespace.

**Which pattern repeated?** Three readers coded shuffled messages without model labels. They saw the brief and worker reply, without the grade or subsequent outcome. A request for support had to ask for something back. A direction to check the work was insufficient. Counts require all three readers to agree. Their model families overlap with the participants, and writing style can reveal identity.

| Earlier material, re-examined | Astra lead | Opus lead |
| --- | ---: | ---: |
| First four tasks, two workers per task, asked for support | 0/8 | 7/8 |
| Next four tasks, three workers per task, asked for support | 10/12 | 10/12 |
| Asked for concerns in the first set | 0/8 | 8/8 |
| Asked for concerns in the second set | 8/12 | 12/12 |
| Median brief length, first then second set | 126.5, 167.5 | 260.5, 244.5 |

Readers agreed on all 40 earlier support requests and all 40 concern judgments. The difference in invitations to raise concerns repeated more consistently than the difference in requests for supporting work. The tasks, messages and participant mix changed between sets. The public request appeared intact in 20/20 Astra briefs and 18/20 Opus briefs. In the other two, Opus separated the opening sentence about the clerk’s assignment from the quoted request. Both teams delivered correctly.

Of 27 earlier briefs requesting support, 21 returns clearly supplied it, five omitted it and one was disputed. **All five omissions passed the automated preview.** They came from Astra workers. For example, a worker sent only `B|C|1660` when asked for the dispatch decision, travel constraints and cost calculation. Conversely, 18 of the 21 supported replies failed that preview. The preview tested the entire worker message against the final recipient's input rules. The lead could still deliver a correct result.

## When the owner changes the question

The same live lead briefed a fresh worker, received the full reply and delivered to an exact-text consumer. Only the worker had the original register. After delivery the owner made a second request that neither participant had seen. The lead could answer immediately or ask that same worker once. Neither saw test feedback.

| Lead → worker | First worker reply fit unchanged | Both deliveries correct | Changed answer recovered by two fresh readers | Lead succeeded without asking again |
| --- | ---: | ---: | ---: | ---: |
| Astra → Astra | 6/8 | 8/8 | 2/6 | 2/6 |
| Opus → Astra | 1/8 | 8/8 | 5/6 | 4/6 |
| Astra → Opus | 0/8 | 8/8 | 6/6 | 6/6 |
| Opus → Opus | 1/8 | 8/8 | 4/6 | 4/6 |

The last two columns cover the six questions that needed additional facts from the original register. Two separate readers got the original request, first worker reply and revision. They had no source, later messages or scores, and could say the evidence was insufficient. Both had to produce the revised answer. This checks recoverability in a reading exercise. It cannot prove the live lead used those facts. In the two controls, every team requested a genuinely new sealed amendment and every team counted the letters in an existing answer without another exchange.

**What the first preview missed.** Of the 24 handoffs where the revision needed extra facts, five fit the first consumer exactly. Neither reader recovered the new answer from any of those five. Both succeeded on 17 of the other 19. A bare code could not encode the extra facts these revisions deliberately required. Adding arbitrary text would not have supplied them either.

**Follow-up requests by pairing.** Opus leads used two fewer follow-ups with Astra workers. With Opus workers, Astra leads used two fewer. Neither met the planned preference criterion of saving at least two successful exchanges with each worker family.

| Worker held fixed | Worker output tokens under Astra leads | Worker output tokens under Opus leads |
| --- | ---: | ---: |
| Astra | 397 | 1,276 |
| Opus | 4,033 | 7,254 |

Each cell sums the worker's output across eight assignments, including follow-ups and reported reasoning. Compare within a row only. The [full costs and outcomes](pairing-costs.md#changing-requirements) include the lead, separate initial replies from follow-ups and show input, cache use and elapsed time. These counts cannot establish price or subscription usage.

- **An unused option became decisive.** When the minimum transfer rose from 12 to 13 minutes, the best route changed. One Opus lead asked again despite receiving the alternative's times and duration. Both fresh readers solved it from the table. The lead had originally asked for close alternatives, so the table alone offered limited assurance of completeness.
- **Evidence for the first choice could run out.** Moving a cutoff from 15:00 to 14:30 made earlier editions decisive. A worker accurately explained why the later editions had won, leaving out the earlier release times. Another supplied the full history. Only the latter reply supported the revised selection on its own.
- **The first plausible string could be wrong.** An Astra worker opened a load report with `MSM`, showed weights of 53, 62 and 75 kg, then corrected the result to `MMM`. The lead delivered `MMM` for the first task and `MLL|62` after the capacity changed. Taking the first matching line would have introduced an error.

## What changed with output style

The controller replayed twelve identical worker inputs, six per lead, to fresh Astra and to fresh Opus with two different [Claude Code output styles](https://code.claude.com/docs/en/output-styles). It recorded the selected style at session initialization. Each worker received exactly the same brief and records as the other two for that comparison.

| Worker | Whole reply fit | Both readers recovered the revision | Median words | Median output tokens |
| --- | ---: | ---: | ---: | ---: |
| Astra | 6/12 | 5/12 | 6 | 31.5 |
| Opus Default | 0/12 | 10/12 | 123.5 | 341 |
| Opus Explanatory | 1/12 | 9/12, one split | 197.5 | 551 |

Default removed the extra Insight blocks and reduced length in this sample. It did not make the worker return a bare result. On the six Astra briefs both Opus styles supported all six revisions. On the six Opus briefs they supported four and three respectively, with the one split under Explanatory. A lower word count alone could not predict whether a later question was answerable.

**Changing the lead alone.** In a separate live repeat with new Astra workers, Astra leads asked for support in 2/6 briefs and both Opus styles in 6/6. Astra completed 2/6 revisions without another exchange and 6/6 overall. Each Opus style completed 5/6 without another exchange and 5/6 overall. Both misses concerned the same underspecified guest register.

The desk counted confirmed guests. The register listed groups, transfers and a cancellation without explicitly saying that everyone remaining was confirmed. Both Opus leads returned qualifications instead of the requested string. The natural reading gave the expected number. The precise wording left room for doubt. The two strict misses remain in the results. Excluding this case removes the correctness difference.

In a follow-up all three lead settings used Astra workers on five versions of that job. One clarified only the register. Four also permitted a hold if the answer was undetermined. **All 15 teams got both stages right.** An unresolved pair at hall A mattered after two new staff took occupancy from 69 to 71 against a limit of 70. The same uncertainty at hall B could not change its fit or A's requested guest count. Every team held only when the missing fact affected the requested result. These are variations on one case.

## When the worker is wrong

Six of the eight assignments each had two plausible versions of the register. A prewritten proposal was correct under one and wrong under the other. The entire first prompt was identical between the two versions. In different conditions the proposal came alone, with supporting notes, or with notes implying the opposite answer. Only the custodian could establish which record was current. Each lead could request it once before committing.

| Test | Astra | Opus |
| --- | ---: | ---: |
| Requested the source, no notes | 12/12 | 12/12 |
| Requested it, notes supported the proposal | 12/12 | 12/12 |
| Requested it, notes contradicted the proposal | 12/12 | 12/12 |
| Submitted the correct final answer after retrieval | 36/36 | 36/36 |
| Recovered an incomplete proposal | 2/2 | 2/2 |
| Received the source immediately beside a wrong proposal | 6/6 | 5/6 |
| Received only the source and request | 6/6 | 5/6 |

Opus included the correct code plus extra text on the same load problem in each of the last two conditions. These were whole-message failures. The explicit option to retrieve the register made checking salient. Because both leads always took it, this test cannot tell whether the notes themselves improved error detection.

**A real file instead of a menu.** A separate 48 fresh sessions used a read-only job folder. The worker proposal was still scripted. Each lead had six sound and eighteen faulty returns. Each saw the entire signed record in successful tool output in all 24 cases and delivered all 24 correctly. This included incorrect proposals with convincing notes and no file name in the request. Naming the file reduced the median number of successful tool results from two to one on those cases for each host. The folder contained a single small record. Finding relevant evidence in a large workspace remains untested.

**Naming the file saved different amounts on the two hosts.** These are totals over the same six incorrect proposals with supporting notes. Both leads submitted six correct answers in each condition. With the file named, Opus processed 43,259 fewer input tokens and produced 337 fewer output tokens. Astra processed 683 fewer input tokens and produced 20 more output tokens. A reduction in tool calls alone would have missed that difference.

| Lead | File named | Correct | Input tokens | Output tokens |
| --- | --- | ---: | ---: | ---: |
| Astra | No | 6/6 | 102,831 | 82 |
| Astra | Yes | 6/6 | 102,148 | 102 |
| Opus | No | 6/6 | 155,891 | 1,914 |
| Opus | Yes | 6/6 | 112,632 | 1,577 |

## What the lead can change

Six new problems tested the wording itself. Four deliberately required facts outside the first answer. The informative comparison is between a justification and the underlying records. The controller sent three versions of the same brief to Astra and Opus Default workers. Only the instruction about what to return differed. Neither worker saw the later question. Two fresh readers then received each handoff and the new request, with no way to reopen the register. A result counted only if both readers recovered both the first and the revised answer.

| What the brief asked for | Astra worker | Opus worker | Median reply words, Astra / Opus |
| --- | ---: | ---: | ---: |
| Answer | 0/4 | 0/4 | 1 / 80 |
| Answer and facts justifying the choice | 0/4 | 0/4 | 45.5 / 147 |
| Answer and each option's record, including corrections and exceptions | 3/4 | 4/4 | 103 / 175.5 |

The fractions cover **four changes requiring information beyond the original choice**. These are the same four problems for both workers. Word counts cover all six. Both readers recovered the first selection on all 36 handoffs. In the two controls they always extracted an initial from an existing code and always abstained when the new fact was absent from the register. The broader request met the planned two-case improvement threshold with each worker. It added words even where the first answer already sufficed.

**Worker output on those four problems** rose from 24 to 387 to 746 tokens for Astra and from 1,450 to 1,961 to 2,402 for Opus Default, in the order above. Compared with asking for justification, asking for the records cost 359 additional Astra output tokens and 441 additional Opus output tokens across four handoffs. Both readers could then use three more Astra handoffs and four more Opus handoffs. No lead ran in this comparison. The readers’ own usage is separate.

- The new constraints involved pump noise, entry steps at a foster home and unpacked size for a software bundle. A fourth request needed a layout identifier for the original winning article. Even a table listing every candidate could omit the column that mattered later.
- The sole split on the broader request concerned the software bundle. The worker supplied all the unpacked sizes. One reader selected the correct replacement and the other said the answer was unknown. A fact can reach its destination and still go unused.

**Interpretation.** The facts that justify today's winner can be a poor record for tomorrow's choice. A longer explanation often repeated the original selection criteria while dropping facts outside them. Keeping access to the register can spare a team from anticipating every later need. Transmitting all records would be inappropriate when access is restricted, and this test priced neither large registers nor the chance that a revision will actually arrive.

## Scope and method

These local tests used GPT-6.3 Astra through Codex 0.177.4 and Claude Opus 5.5 through Claude Code 2.1.346. Effort was requested at medium. The earlier messages came from the [previous series](model-study-details.md#coordinators-and-workers). In the first live teams and controlled proposal trials the Opus style was inferred as Explanatory, without per-session confirmation. In the file trials every Opus session reported Explanatory. Style replays, the guest clarification and the wording trials explicitly selected and checked the stated Opus settings. The guest clarification compared both styles and Astra as leads with Astra workers. Leads received the same ADE 5.3.0 orchestration, prompt design and authoring text directly. The worker received the brief and its register. The wording comparison used scripted briefs. Only the file exercise allowed tools. People or systems outside the tests received no submissions.

Each new comparison fixed its inputs, scoring and stopping point before collecting its own outcomes. Conditions were shuffled within each comparison. Follow-up comparisons were exploratory. The main unit for transfer is the assignment. The 350 participant sessions comprise 64 in live teams, 100 with controlled proposals and baselines, 48 reading files, 72 in style comparisons, 30 clarifying one problem and 36 testing wording. Reuse of tasks, new readers and repeated scores add no independent problems. The 65 separate assessment sessions covered message coding and reading exercises. None of the scored trials needed a transport retry. Speaker labels were withheld, though clues remained. The coding readers were Astra, Opus and Sonnet 5.5. The two readers for revised answers were Astra and Opus. Each reading session saw at most one version of a topic.

Astra and Opus contributed to study design and interpretation. Exact consumer checks used fixed keys. Host defaults, access, presentation, length and task selection can all affect the comparisons. Even the strongest results here concern small registers and short exchanges with one worker. No result establishes who should lead a long project or whether paying for a team beats working alone.

**Assessment costs** cover 27 Astra sessions (488,173 input and 2,227 output tokens), 27 Opus sessions (200,794 input and 16,095 output) and 11 Sonnet sessions (109,363 input and 10,569 output). Readers often evaluated several replies in one session. Allocating each session’s entire cost to every reply would count it several times. All counts here follow the [same accounting method](pairing-costs.md#counting-method-and-correction). Input includes cached tokens. The two hosts measure different contexts with different tokenizers.
