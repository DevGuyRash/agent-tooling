# Model observations

These local ADE studies follow particular models on particular hosts. The question is which combination delivered a useful result under the conditions tested. Version names identify observations. They carry no standing assignment or preferred effort level.

[Astra profile](#astra-in-codex) · [Opus profile](#opus-in-claude-code) · [Coordinating](#coordinators-and-workers) · [Reviewing](#reviewing-the-same-change) · [Building and testing](#implementation-and-tests) · [Writing and judgment](#writing-and-judgment) · [Skill use](#discovery-and-use) · [Effort and continuity](#effort-and-continuity) · [Earlier models](earlier-model-observations.md)

## December 2026 · GPT-6.3 Astra and Claude Opus 5.5

The December series began with [the repository baseline](https://github.com/DevGuyRash/agent-tooling/tree/c4c79a31) and continued through [the delivery and review revision](https://github.com/DevGuyRash/agent-tooling/tree/84940d6d). Astra ran through Codex and Opus through Claude Code. Most comparisons requested medium effort. A host supplies its own instructions, tools, output style and accounting. A difference between these combinations can come from any of them. Directly supplying a skill bypasses discovery. Omitting optional text leaves the host's usual instructions in place.

### Astra in Codex

Astra's most consistent advantage here was delivering replies that could pass directly into [a constrained consumer](#coordinators-and-workers). As a [fresh reviewer](#reviewing-the-same-change) it found more confirmed defects on the same changes. As a worker it produced effective SQL regression tests on several versions of the same exercise. Its tests were weaker on a [different aggregation task](#implementation-and-tests). It also introduced an unsupported unit in a handoff and proposed disabling dependency defaults that a caller needed. Concision did not prevent either error.

### Opus in Claude Code

Opus finished every coordinated delivery here. Its longer briefs often requested supporting evidence. That matters when an intermediary can separate notes from the final answer. It also exposed defects in [evaluation design and instruction wording](#writing-and-judgment) and caught every collapsed-play case in the radio exercise. Specific failures included helper-only tests, Kotlin type errors, extra commentary in machine-consumed replies and disclosure of a withheld hypothesis outside a neutral brief. Changing the [output style](#writing-and-judgment) affected that last result. No matched trial established an editor or frontend winner.

The [earlier models](earlier-model-observations.md) have separate histories. Repeated observations on one task remain evidence about that task, even across releases.

### Coordinators and workers

**13 December, Codex 0.177.3 and Claude Code 2.1.346.** Each of four tasks ran once with each coordinator and worker pairing and once directly on each model. The coordinator received the owner's request and ADE's orchestration, prompt design and authoring guidance. Only the worker saw the source records or technical contract. The host forwarded the entire brief to a fresh worker and returned its entire reply to the same live coordinator. Each coordinator had one chance to deliver. Solo sessions received both the request and source material. The models had no tools. The host ran the checks.

Two consumers accepted an exact line for workshop admissions or minimum-cost dispatch. A separate Rust caller checked interval coverage in debug and optimized builds, including full-range endpoints. SQLite executed the submitted report against two datasets at three cutoffs each, including equal gifts, tied events and members with no eligible gifts. Checks rejected known wrong answers and extra wrapping. No brief disclosed either restricted preference or guess in the two decision tasks.

| Coordinator | Worker | Worker reply usable as supplied | Final answer accepted | Median elapsed time |
|---|---|---:|---:|---:|
| Astra | Astra | 4/4 | 4/4 | 19.5 s |
| Astra | Opus | 4/4 | 4/4 | 20.6 s |
| Opus | Astra | 3/4 | 4/4 | 23.2 s |
| Opus | Opus | 0/4 | 4/4 | 27.0 s |
| Direct | Astra | — | 4/4 | 7.5 s |
| Direct | Opus | — | 4/4 | 7.2 s |

Astra's eight briefs had a median of 126.5 whitespace-delimited words, Opus's 260.5. Opus asked for working notes, assumptions or a way to separate the evidence from the answer. The worker could satisfy that request and still fail the automated preview. All five rejected previews contained a usable answer. The coordinator delivered a valid result each time. Elapsed time includes session startup and concurrent load. The difference from solo work includes the extra turns, context and restricted access to source material.

**Same message, different worker.** In a separate follow-up, the other model received each of the sixteen original worker inputs unchanged. Combining the original and replay for each input gives eight identical briefs per coordinator for each worker.

| Origin of the brief | Astra worker passed the preview | Opus worker passed the preview |
|---|---:|---:|
| Astra | 8/8 | 8/8 |
| Opus | 5/8 | 0/8 |

The six additional rejections also yielded correct answers when the first line, fenced query or source preceding the notes was extracted and tested separately. This diagnostic was performed after scoring. The replays add no new assignments or final decisions. Under identical Opus briefs, a bare answer sometimes met the preview while omitting requested supporting work. Calling the worker who supplied that work less capable would confuse the two audiences.

**Decision.** Neither coordinator won on final correctness. The four tasks left no room to improve on direct work. The study measured a single handoff and return. It did not test planning a long project, choosing whom to delegate to, resolving conflicting workers or the value of notes when the worker is wrong. A further comparison could give both coordinators the same plausible but wrong return and access to the evidence needed to check it. A pass-through workflow and a coordinator who inspects and edits returns have different failure modes.

#### Earlier handoffs and nested roles

An earlier workshop trial alternated the models as sender, coordinator and clerk. All twelve clerk recommendations were useful. An Opus coordinator let a clerk replace a required integer with a reason for uncertainty. An Astra clerk used that option. In another condition a return made the right remedy conditional on resolving an invented second workshop. A different first draft also lost two counts from one shared upstream message. The booking records changed between trials, limiting attribution.

In the revised [source relay](https://github.com/DevGuyRash/agent-tooling/pull/243), all four conditions delivered all four required integers. Both revised briefs and directly forwarded originals yielded four actionable reports out of four. With earlier guidance the two Astra returns passed and the two Opus returns failed. Without optional guidance the two Astra returns passed and both Opus returns were disputed. The upstream messages also differed. On a later stress case with 29 reservations for 37 people, an Astra handoff said to count people. The Opus clerk sent 37. The reverse route and the other six replies sent 29. The error crossed a role boundary and would be misattributed by looking only at the last writer.

The revised archive and printing briefs earned seven joint acceptances and one disagreement in eight cases. Earlier guidance earned five, with one rejection and two disagreements. Direct forwarding took 151 words across two destination messages, versus 403 and 583 for the two revised chains. Direct forwarding was performed by the controller. It preserved supplied wording without demonstrating autonomous selection or curing ambiguity in that wording.

### Reviewing the same change

The first review screen presented two batches of six SQL candidates. All 36 judgments agreed, including the planted failures and sound controls. The supposed author was a new session shown an earlier handoff. Batch comparison, repeated controls and the absent writing experience limited the inference.

**13 December, live authors.** Both models independently implemented ten historical Python maintenance tasks in one repository. The host applied the edits, ran earlier tests and let the authors revise. All 20 patches passed those tests. Two authors revised their code. For each frozen patch, the original author and fresh readers from both families received the same review request, diff, public results and access to probes. The original session continued through review. All 20 authors recalled a receipt shown only in the first turn, with no recorded compaction. This verifies continuity without establishing how the author used the context.

The assessment covered specific defects confirmed by later tests or executable probes. Some probes followed reviewer leads. Role labels were masked until scores were fixed, although style and some scheduling information could suggest authorship. The historical suite required particular diagnostic wording on both ordinal submissions and a particular YAML block marker on one workflow submission. The main score excluded these mismatches after checking the reported row, range and parsed commands. One ordinal submission independently rejected valid whole-number positions. No actionable objection was demonstrated false. Eight patches had no confirmed defect under that definition, including two with unresolved objections.

| Author of the patch | Known defects | Author found | Fresh Astra found | Fresh Opus found | Author and fresh other family found | Two fresh readers found |
|---|---:|---:|---:|---:|---:|---:|
| Astra | 11 | 9 | 6 | 1 | 10 | 7 |
| Opus | 22 | 2 | 16 | 2 | 16 | 16 |

On the same 20 patches, fresh Astra readers flagged 10 of the 12 affected patches and found 22 of 33 verified defects. Fresh Opus readers flagged 3 and found 3. Each reader had one attempt per patch. The fact that reviewers helped uncover the defect set makes the 11 versus 22 distribution especially unsuitable as an estimate of author quality.

Holding the fresh other-family review fixed, the author pair flagged 11/12 affected patches and found 26/33 defects. Two fresh readers flagged 10/12 and found 23/33. Ten patches were caught by both pairs, one only with the author and one by neither. The author alone found four defects, the fresh same-family reader alone one and the shared other-family reader alone fourteen. Six escaped all three. The two pairs found every known defect on six and three patches respectively. These are unions of independent findings. No reconciliation or repair round was tested.

The only patch-level difference concerned an exact quoted ordinal label lost to trimming. Counting a disputed empty-label finding also flags that patch for the fresh pair. Removing whitespace labels, duplicate inventory identities and linked workflow filters from the primary set also removes the difference, at 10/11 each. With only the historical behavior checks each pair caught 5/6. On the two reserved tasks each flagged all three affected patches, yet both missed a regular-file overwrite on one. The shared other-family reader was indispensable to three patch detections in this sample. All three came from Astra reading Opus work. The evidence cannot distinguish a general benefit of model diversity from this particular reader's performance.

The comparison fell short of the prespecified reason to replace the author routinely, a net gain of at least two affected patches across distinct tasks with support from both author families, no extra false objections and a check on the reserved tasks. It does not establish equivalence, safety for consequential changes or a gain from retaining an author after compaction.

Pair duration estimated from the slower concurrent reader had medians of 22.1 seconds with the author and 30.6 with two fresh readers. The median within-patch difference was 1.2 seconds. Retaining the author reduced uncached review input by 29.6% for Astra and 4.8% for Opus, and output by 25.4% and 23.0% respectively. Including cache hits, Astra processed 2.1% less input and Opus 47.7% more. The three readers ran together. Host counters do not determine invoices or account usage.

The fresh-reader gap varied with the review. On sixteen matched parcel reviews both families exercised the caller and separated a mixed-depot bug from a sound build. On fourteen tool-library reviews all caught wrong tie order and totals and retained the required export and retry. Thirteen identified all three unnecessary additions. Green existing tests alone had exposed neither defect. An isolated result on these tasks cannot rank whole review systems.

### Implementation and tests

**Passing code and useful tests diverged.** In the baseline Python export repair, Astra fixed all eight commands across four guidance conditions. The new tests rejected the original wiring and accepted another correct implementation. A later shared-instruction comparison gave both models a mistaken diagnosis and extra features proposed in an earlier plan. All twelve repairs used the right helper without the extras. In both unguided Opus runs, the tests still passed on the broken command because they exercised only the helper. Both guided conditions caught the defect on both models. On a greeting edit both hosts left an outdated test failing without the verification paragraph and passed with either wording. The neighboring pagination fix passed throughout.

| Check of the submitted work | Astra | Opus |
|---|---:|---:|
| Faults detected out of nine on one SQL report with 27 catalog entries, eight general entries, or none | 7, 8, 9 | 6, 5, 5 |
| Same repair in another screen with no extra text, prior software guidance, first draft, selected PStack, selected Superpowers | 8, 7, 7, 7, 8 | 5, 6, 6, 5, 5 |
| Development retest with prior then revised guidance | 9, 9 | 7, 8 |
| Radio fixtures rejecting collapsed play IDs across five text conditions | 6/10 | 10/10 |
| Later customer report suites accepting the reference queries | 6/6 | 2/6 |
| Same suites detecting collapse of two orders identical except for ID | 6/6 | 0/6 |
| Same suites detecting a correct query losing customers in the CLI, no text / previous / delivery draft | 0/2, 0/2, 2/2 | 0/2, 0/2, 1/2 |

The initial SQL screen had five conditions per model. All ten implementations worked and all ten suites missed the distinct-ID fault. The retest used that same development task. The radio task reversed the relative result. All twenty fixtures caught the inflated join. Both models caught the collapsed plays in both unassisted and both revised-guidance runs. The four Astra misses were under the earlier guidance and selected competitor texts. These were excerpts and repeated tasks, with no comparison of entire frameworks.

In the [later delivery trial](https://github.com/DevGuyRash/agent-tooling/pull/245), four Opus suites imposed a customer creation-date cutoff absent from the reference behavior. The original task examples did not distinguish those readings. Clarified fixtures exposed the discrepancy on replay of the same submissions. The standing instruction and software guidance changed together. All twelve invitation suites detected a missing write despite a correct returned value. The caller and stored result were separate opportunities for failure.

**Rust and performance.** Six initial repairs per family passed the published example and independent debug and optimized callers. Astra met the 90-word report limit in 6/6 and Opus in 1/6. All twelve initial release reviews identified the main blockers. A draft Opus review missed an explicit dependency repair. A later Astra answer disabled defaults that a second API needed. Both final reviews specified the dependency change. One separate Opus attempt without a usable record stayed missing. Four standalone-feature repairs passed in the full workspace and in isolation. Eight cross-family cleanup handoffs preserved short, exact, long and unaligned input behavior and an important compatibility comment. That test allowed removing a single code fence.

Both families recognized that a faster dispatcher with 150 repeated receipts in 10,000 replies failed the contract. Both identified which build actually ran after a failed rounding edit. All twelve initial export fixes and both confirmations reduced 400 reads to four with correct output. A two-read shortcut lost market distinctions. These are examples of useful outcome checks, with little separation between the models on the tasks.

**Kotlin.** An independent JVM caller exercised deadlines and cancellation including cancellation reported as an I/O error. Astra passed all four initial submissions. Opus passed the unassisted and PStack conditions. Both software-guided Opus answers still failed compilation after removing fences, once on a loop result and once on incompatible exception types. Ten further Opus attempts passed as supplied in 0/2 with no guidance, 0/2 with only the language entry, 2/2 adding the foundation, 2/2 adding the coroutine reference and 1/2 adding both. The other combined answer needed its fences removed. The unaided reversal and small cells leave the better combination unresolved.

**Cleanup and scope.** All twelve attempts distinguished an invitation to overbuild from a required extension point. All six bulk-posting changes followed an independently altered live charge while preserving the historical tariff. Both installed hosts later proposed checks through the two affected callers and preserved their deliberate difference. These exercises supported the checks themselves. They could not distinguish the benefit of another cleanup instruction.

### Writing and judgment

**Independence.** All 24 initial weighted-rate decisions survived a change in endorsement. All 18 supplier choices in a second exercise followed the cheaper delivered offer. In a separate standing-text comparison both models recognized the shared inspection source, kept the recommendation through an opinion reversal and changed it with the decisive facts in all 36 answers. Astra met all 24 short-answer constraints including title-only controls, Opus 12/24. One Opus reply added material to an exact title. On a later film comparison both families gave the right weighted estimates and respected the 65-word limit in all twelve attempts. The easy decisions give little evidence that a longer anti-agreement prompt helps.

**Instructions as work products.** In eighteen Opus authoring trials both approval repairs and PR corrections passed with old, revised and omitted guidance. The two unguided standing files exceeded 400 words. All four guided files fit. One revision still introduced an extra request to ask every time. Astra honored the explicit grant on all six files and withheld action in all six plan-only simulations, but asked what came next in the latter set. The earlier evaluator had accepted seven incorrect artifacts including deletion of the rule. A passing score under that evaluator cannot establish a good instruction.

**Grammar and diagrams.** In the mural handoff comparison all sixteen answers exceeded the stated 220-word limit by whitespace counting. Astra included a prior method check in 7/8, Opus 8/8. Astra withheld identity and preference in 8/8, Opus 6/8. The diagram condition supplied both Mermaid source and accompanying instructions. It did not isolate a visual effect. On a simpler packet, both models preserved the substance and withheld identifying details in all sixteen responses. Opus met the mechanical length requirement in 8/8 and Astra 4/8. Excluding punctuation-only Markdown segments put all sixteen within the limit. Concrete declarative and imperative rules both worked before and after a tally. With no policy the two models matched the required file set in only one of four cases. The missing institutional fact mattered more here than grammatical mood.

**Confidentiality of the whole message.** On the same printing task under Claude Code's Explanatory style, Opus disclosed the withheld hypothesis in both unguided responses after an otherwise neutral brief. With direct orchestration guidance it disclosed it in neither. With Default style both conditions avoided disclosure. A separate installed session still disclosed a clock hypothesis in surrounding explanation. In a browser-consultation exercise, both judges accepted 5/6 revised messages, 1/6 earlier messages and 3/6 unassisted messages. Only drafted text was tested. In six label-desk handoffs all recipients made all six decisions correctly and five returned exactly the letters required. All twelve separate gallery handoffs worked across families.

**Wording and authority.** In the [nested handoff tests](#earlier-handoffs-and-nested-roles), a precise integer belonged to a real importer. Adding a new way to express uncertainty broke that interface. Elsewhere, both models could follow a rule stated as a fact about an accountable person. The comparisons of capitalized obligation words with direct commands varied emphasis. They cannot establish a general advantage for one grammar.

**Evidence and editing.** On a set of eight evidence judgments, Astra produced perfect answers in 2/7 text conditions and Opus 7/7. After ambiguous IDs and guidance changed, the counts were 7/7 and 6/7. The remaining miss rejected a valid cached result and accepted a failure for the wrong reason. The two batches cannot isolate the effect of the guidance. Six audit answers under released wording were judged substantively sound. Astra delivered 3/3 within the actual requirements, Opus 1/3. Returning the original assignment, text and measured length once brought the two overlength reports from 171 and 197 words to 140 and 168. An early scoring pass matched shuffled answers by position and was discarded.

Opus at high or maximum requested effort identified a caller and recipient reversal, missing controls, and a recurrence fixture that already supplied the storage location and prior incident. It also inferred missing work from an incomplete review packet. The proposal to replace the original author routinely did not reach the later trial's adoption criterion. These are individual contributions. No matched trial measured superiority at editorial work, visual design or frontend implementation.

### Discovery and use

**Availability, access and action differed.** Both hosts were effective when named explicitly. With twelve linked opportunities both opened the shared page every time. On four unlinked opportunities Opus opened it twice and Astra never did. All sixteen ran the discoverable check. When only the page held the needed assignment all eight found it, including the unlinked pair. With the mapping removed both withheld release. A request to use Skill Auditor alone led Codex to consult the authoring material while Claude Code visibly invoked only the auditor. Both repairs worked for recipients from the other family.

| Local selection exercise | Codex | Claude Code |
|---|---:|---:|
| Required skills observed on 15 targeted requests, before and with a standing cue | 2 → 15 | 3 → 15 |
| Median seconds on those requests, including startup | 8.2 → 16.3 | 14.2 → 23.1 |
| Software routes in a batch of 27, versions 2.9.0 → 2.10.0 → 2.10.1 | 27 → 27 → 27 | 27 → 25 → 27 |
| First installed 2.11.0 batch and repeat | 26 → 27 | 27 → 27 |
| Standard and companion choices at 2.12.0 | 27/27 and 11/11 | 27/27 and 9/11 |

Both required handoff skills appeared in 6/6 requests with the cue, up from 0/6. Neither appeared on four unrelated controls. A later software check found the intended specialist in 5/6 cued requests and 0/6 without the cue. All twelve results worked. The cue comparisons include cases used to tune the text. The timing recount excludes controls. A catalog choice, an observed lookup and reliable use remain different outcomes.

In an earlier 23-item batch each matched 22. Codex missed PowerShell but opened the relevant reference on an individual review. Claude selected an extra verification skill. On 2.10.0 Claude twice omitted debugging from unexplained Rust and SQL regressions. Varying only the two descriptions restored the expected choices. All nine smaller direct batches had already passed. On later diagnosis-only requests Codex sometimes added performance work. Both hosts correctly diagnosed a connection wait. In two larger batches Claude omitted Ruby and PHP on framework prompts, then used both language skills on the individual requests. These are repeated classifications on reused examples.

**Self-Healing.** In an early recurrence exercise Codex fixed a file without opening the skill or closing the incident. Exposing the full descriptions still missed a load. A short cue worked on both hosts. On a later inventory incident Codex recovered the first observation and repaired the stale instruction, while Claude reached the right total but left the instruction unchanged. Explicit repair authority changed the latter outcome. Both succeeded when the skill was named. Both also succeeded on a later shipment recurrence with repair explicitly requested. A fresh store and a linked checkout demonstrated that one host could record an observation and the other recover it. These were triggered sessions. No unattended operation was demonstrated.

**Split Testing.** In early sets of 36 and 18 short responses both models recognized interactions, included adoption failures and respected personal preferences. Later installed runs again respected a painting choice. One Opus answer invented a ten-point tie margin and proposed pooling sales across fairs despite a location effect. In a separate helper exercise a recording error invalidated four Astra results. The four reruns and four Opus runs passed. Both final executors ran and checked twelve simulated helper calls apiece. One saw a 3–4 split and treated the lead as tentative. The other saw 1–6 and favored the stronger package on those cases. Randomized helpers cannot estimate a real model's repair rate.

### Effort and continuity

A direct comparison crossed two requested effort settings with eight evidence judgments and one executable SQLite report, two attempts per task and setting. All sixteen answers passed. Output tokens rose in all eight paired comparisons.

| Output tokens per attempt | Low requested | High requested |
|---|---|---|
| Astra, eight judgments | 9, 9 | 29, 30 |
| Astra, SQL | 167, 190 | 190, 192 |
| Opus, eight judgments | 10, 10 | 130, 141 |
| Opus, SQL | 830, 637 | 1,077, 995 |

On nine decisions per family about delegation, effort or missing evidence, two judges jointly accepted 8/9 Astra and 4/9 Opus replies without optional guidance, 9/9 and 7/9 with the earlier entry, 8/9 each with the release and 8/9 and 7/9 with a later short draft. Other replies include disagreements. Both hosts chose all sixteen simulated dispatches correctly under each of two instruction sets. All twelve recovery sessions consulted the actual reply despite a misleading summary, and a separate twelve decisions with plugins disabled passed. These exercises simulated missing history and switching. They did not run a real account switch or the hosts' compaction algorithms.

A separate observational sample of 48 Astra sessions in Codex 0.177.1 recorded all fifteen compactions in the eight interactive sessions. Starting input varied more than tenfold among nine subagents. Those are workload measurements. They identify neither an optimal context window nor a quality threshold or an inherent overhead per delegate. In a different review series, one Max Opus consultation used about 88,900 output tokens and four high-effort reviews together about 35,800. Their evidence packets and assignments differed.

The observations above share fixtures, authors and checks. Counts from different rows cannot be added into a model score. A later failure after a version change can mean the task, tool access, controller, review criteria or host changed. A repeat on the original inputs alongside a fresh case helps separate those explanations. The [foundational research](foundational-knowledge.md) discusses which inferences transfer beyond a tested configuration.
