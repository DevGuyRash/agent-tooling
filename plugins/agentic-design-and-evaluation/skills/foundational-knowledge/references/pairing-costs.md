# Pairing costs and outcomes

13 December 2026 · [Model observations](model-observations.md#coordinators-and-workers) · [Handoff study](orchestration-styles.md) · [Earlier teams](model-study-details.md#coordinators-and-workers) · [Review costs](model-study-details.md#reviewing-the-same-change)

**Fewer follow-ups did not always save output tokens.** Across eight assignments, an Opus lead went back to an Astra worker three times. An Astra lead went back five times. The Astra workers with Opus leads processed 28,699 fewer input tokens but produced 879 more output tokens. Both pairings delivered all eight originals and revisions. With Opus workers, the Astra lead used fewer exchanges and less worker output.

In the live comparisons, **input and output are token totals for all assignments in a row**, including follow-ups. Time is the median for one assignment, including startup under varying load. “Worker reply fit” means the original reply worked unchanged at the final destination. The lead could extract a correct answer from a longer reply. “Asked again” counts assignments with a second request to the worker.

One role at a time gives the clearest comparison. The same worker on the same host under two leads has a common counter. Codex and Claude Code use different context, tokenization and accounting. Their figures cannot establish a relative price, bill or share of a subscription limit. [Counting method and correction](#counting-method-and-correction) · [Cached input and reasoning](#cached-input-and-reasoning)

## Changing requirements

[Eight assignments per pairing](orchestration-styles.md#when-the-owner-changes-the-question), each with a second request. GPT-6.3 Astra ran in Codex 0.177.4 and Claude Opus 5.5 in Claude Code 2.1.346, both at medium. The initial Opus style was likely Explanatory.

| Lead → worker | Worker reply fit | Both deliveries passed | Asked again | Median time | Lead in | Lead out | Worker in | Worker out |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Astra → Astra | 6/8 | 8/8 | 5/8 | 20.3 s | 493,772 | 1,596 | 197,350 | 397 |
| Astra → Opus | 0/8 | 8/8 | 1/8 | 17.7 s | 428,755 | 1,093 | 27,810 | 4,033 |
| Opus → Astra | 1/8 | 8/8 | 3/8 | 19.4 s | 174,097 | 6,435 | 168,651 | 1,276 |
| Opus → Opus | 1/8 | 8/8 | 3/8 | 25.4 s | 179,951 | 6,255 | 36,759 | 7,254 |

The next table splits worker output at the first delivery. The first two columns of counts cover all eight jobs. The last two cover only the six revisions that required additional facts. Two fresh readers each had to recover the new answer without further access to the worker. The lead could still ask again even when both readers succeeded.

| Lead → worker | First replies, tokens | Follow-ups, tokens | Both readers succeeded | Lead succeeded without asking again |
| --- | ---: | ---: | ---: | ---: |
| Astra → Astra | 318 | 79 | 2/6 | 2/6 |
| Astra → Opus | 3,755 | 278 | 6/6 | 6/6 |
| Opus → Astra | 1,085 | 191 | 5/6 | 4/6 |
| Opus → Opus | 5,861 | 1,393 | 4/6 | 4/6 |

## Repeating the lead comparison

Each lead had a fresh Astra worker. In the [six repeated cases](orchestration-styles.md#what-changed-with-output-style), each Opus setting missed the same revision about an ambiguous guest register. The five clarifications that followed were versions of that one problem. They allowed different answers and had no worker preview score.

| Lead → worker | Worker reply fit | Both deliveries passed | Asked again | Median time | Lead in | Lead out | Worker in | Worker out |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Astra → Astra | 4/6 | 6/6 | 4/6 | 20.7 s | 375,083 | 1,314 | 152,068 | 368 |
| Opus Default → Astra | 0/6 | 5/6 | 1/6 | 19.8 s | 117,389 | 6,507 | 107,394 | 1,440 |
| Opus Explanatory → Astra | 0/6 | 5/6 | 1/6 | 21.7 s | 124,433 | 6,119 | 107,171 | 1,490 |

**Five clarifications per lead**

| Lead → worker | Worker reply fit | Both deliveries passed | Asked again | Median time | Lead in | Lead out | Worker in | Worker out |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Astra → Astra | — | 5/5 | 4/5 | 22.9 s | 325,143 | 1,178 | 137,221 | 773 |
| Opus Default → Astra | — | 5/5 | 1/5 | 18.6 s | 95,993 | 3,469 | 91,757 | 803 |
| Opus Explanatory → Astra | — | 5/5 | 1/5 | 21.4 s | 103,584 | 4,210 | 92,081 | 821 |

## One handoff

These earlier live studies used Codex 0.177.3 and Claude Code 2.1.346. Both roles ran at medium. Each pairing had four assignments within each study. The tasks differed between studies.

**[First four assignments](model-study-details.md#coordinators-and-workers)**

| Lead → worker | Worker reply fit | Final delivery passed | Median time | Lead in | Lead out | Worker in | Worker out |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Astra → Astra | 4/4 | 4/4 | 19.5 s | 174,464 | 954 | 80,712 | 373 |
| Astra → Opus | 4/4 | 4/4 | 20.6 s | 175,007 | 1,075 | 13,154 | 2,754 |
| Opus → Astra | 3/4 | 4/4 | 23.2 s | 49,337 | 3,724 | 81,310 | 739 |
| Opus → Opus | 0/4 | 4/4 | 27.0 s | 53,076 | 4,196 | 14,282 | 6,181 |

**[Four new assignments with Sonnet 5.5 included](model-study-details.md#three-models-in-live-teams)**

| Lead → worker | Worker reply fit | Final delivery passed | Median time | Lead in | Lead out | Worker in | Worker out |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Astra → Astra | 3/4 | 4/4 | 27.0 s | 135,593 | 1,184 | 61,279 | 1,595 |
| Astra → Opus | 0/4 | 4/4 | 37.3 s | 138,607 | 1,313 | 13,750 | 9,353 |
| Astra → Sonnet | 2/4 | 4/4 | 26.3 s | 136,620 | 1,168 | 13,357 | 6,243 |
| Opus → Astra | 3/4 | 4/4 | 23.2 s | 49,440 | 4,409 | 61,821 | 1,009 |
| Opus → Opus | 0/4 | 4/4 | 32.5 s | 53,568 | 4,467 | 14,313 | 9,364 |
| Opus → Sonnet | 1/4 | 4/4 | 27.1 s | 51,654 | 4,274 | 14,076 | 6,814 |
| Sonnet → Astra | 4/4 | 4/4 | 18.3 s | 48,367 | 3,964 | 61,426 | 684 |
| Sonnet → Opus | 3/4 | 4/4 | 20.3 s | 49,328 | 4,048 | 13,827 | 5,237 |
| Sonnet → Sonnet | 1/4 | 4/4 | 18.4 s | 50,154 | 4,157 | 13,678 | 4,808 |

**Direct controls** received both inputs. At medium, each model passed all four new assignments alone. For example, the same four jobs used 519 Astra output tokens alone and 2,779 across two Astra roles. The extra sessions bought no gain in accepted answers here. They might matter where a single participant lacks access to both inputs.

| Study | Solo model | Effort | Delivered | Median time | Input | Cache read | Cache written | Output | Reasoning |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| First | Astra | medium | 4/4 | 7.5 s | 80,420 | 13,056 | 0 | 373 | 75 |
| First | Opus | medium | 4/4 | 7.2 s | 12,847 | 6,880 | 5,959 | 2,327 | 1,204 |
| Three models | Astra | low | 4/4 | 8.3 s | 60,931 | 0 | 0 | 478 | 77 |
| Three models | Astra | medium | 4/4 | 8.1 s | 60,919 | 26,112 | 0 | 519 | 101 |
| Three models | Astra | high | 4/4 | 9.4 s | 60,917 | 0 | 0 | 1,105 | 644 |
| Three models | Opus | low | 3/4 | 5.1 s | 13,130 | 8,371 | 4,751 | 1,397 | 612 |
| Three models | Opus | medium | 4/4 | 7.0 s | 13,131 | 9,835 | 3,288 | 2,258 | 1,593 |
| Three models | Opus | high | 4/4 | 8.8 s | 13,132 | 8,344 | 4,780 | 3,755 | 2,724 |
| Three models | Sonnet | low | 4/4 | 5.5 s | 12,838 | 7,934 | 4,896 | 2,811 | 2,050 |
| Three models | Sonnet | medium | 4/4 | 5.6 s | 12,838 | 8,862 | 3,968 | 2,776 | 2,112 |
| Three models | Sonnet | high | 4/4 | 6.1 s | 12,842 | 8,842 | 3,992 | 3,482 | 2,745 |

## Replayed briefs

Only a worker ran. The lead label identifies who wrote the stored message. The first study sent each original brief to the other worker. Those four additional responses per pairing complement the four live responses above. The [style replay](orchestration-styles.md#what-changed-with-output-style) sent the same six briefs per lead to each worker setting. Its two readers independently tried to recover a revised answer. Neither replay produced another live team delivery.

| Study | Brief → worker | Reply fit | Both readers succeeded | Median time | Input | Cache read | Cache written | Output | Reasoning |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| First | Astra → Astra | 4/4 | — | 5.5 s | 80,627 | 13,056 | 0 | 374 | 72 |
| First | Astra → Opus | 4/4 | — | 8.4 s | 13,230 | 6,880 | 6,342 | 3,042 | 1,476 |
| First | Opus → Astra | 2/4 | — | 8.1 s | 81,431 | 26,112 | 0 | 866 | 122 |
| First | Opus → Opus | 0/4 | — | 16.9 s | 14,074 | 6,880 | 7,186 | 6,579 | 1,902 |
| Style | Astra → Astra | 4/6 | 2/6 | 6.2 s | 90,792 | 26,112 | 0 | 317 | 63 |
| Style | Astra → Opus Default | 0/6 | 6/6 | 4.7 s | 16,473 | 10,266 | 6,195 | 1,716 | 269 |
| Style | Astra → Opus Explanatory | 0/6 | 6/6 | 6.4 s | 18,479 | 13,565 | 4,902 | 2,987 | 465 |
| Style | Opus → Astra | 2/6 | 3/6 | 6.1 s | 91,257 | 52,224 | 0 | 373 | 43 |
| Style | Opus → Opus Default | 0/6 | 4/6 | 7.0 s | 17,150 | 10,266 | 6,872 | 3,312 | 1,186 |
| Style | Opus → Opus Explanatory | 1/6 | 3/6 | 9.0 s | 19,153 | 14,240 | 4,901 | 4,246 | 1,299 |

## Effort in both roles

In the [scheduling trial](model-study-details.md#effort-and-continuity), each worker solved one original problem. Each lead setting saw each saved answer once with a changed requirement. All nine worker answers recommended the same sets. They were reused, so one worker session served nine lead sessions. These data describe one problem and cannot separate the value of the worker settings.

Each cell gives **lead output tokens for one decision**. Columns name the worker and its requested effort. A cross marks the one rejected delivery. All 81 decisions picked the correct sets. Sonnet at low put one set in the wrong order. All nine workers had recommended the same sets, so the error provides no evidence against the worker.

| Lead ↓ · Worker → | Astra low | Astra medium | Astra high | Opus low | Opus medium | Opus high | Sonnet low | Sonnet medium | Sonnet high | Delivered |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Astra low | 94 | 92 | 101 | 84 | 88 | 84 | 82 | 95 | 87 | 9/9 |
| Astra medium | 91 | 98 | 92 | 134 | 109 | 120 | 109 | 129 | 109 | 9/9 |
| Astra high | 179 | 218 | 221 | 198 | 248 | 219 | 220 | 210 | 189 | 9/9 |
| Opus low | 775 | 765 | 735 | 920 | 951 | 847 | 828 | 941 | 758 | 9/9 |
| Opus medium | 902 | 1,147 | 985 | 1,169 | 1,175 | 1,096 | 905 | 1,176 | 998 | 9/9 |
| Opus high | 1,149 | 1,321 | 1,428 | 1,159 | 1,101 | 1,120 | 1,134 | 1,328 | 1,201 | 9/9 |
| Sonnet low | 998 ✗ | 1,172 | 1,447 | 1,128 | 1,236 | 1,161 | 1,192 | 1,329 | 1,220 | 8/9 |
| Sonnet medium | 1,190 | 1,222 | 1,238 | 1,252 | 1,392 | 1,374 | 1,367 | 1,334 | 1,297 | 9/9 |
| Sonnet high | 1,640 | 1,438 | 1,970 | 1,610 | 1,804 | 1,546 | 1,801 | 1,501 | 1,664 | 9/9 |

The first two numeric columns are single runs at the named setting. Each lead median covers the nine returns in its row above. All nine worker recommendations and all nine solo deliveries passed.

| Model and effort | Worker out | Solo out | Median lead in | Median lead out | Median lead time |
| --- | ---: | ---: | ---: | ---: | ---: |
| Astra low | 69 | 100 | 15,336 | 88 | 7.8 s |
| Astra medium | 74 | 156 | 15,336 | 109 | 8.3 s |
| Astra high | 136 | 184 | 15,334 | 218 | 9.7 s |
| Opus low | 804 | 786 | 3,423 | 828 | 11.2 s |
| Opus medium | 1,034 | 963 | 3,424 | 1,096 | 13.8 s |
| Opus high | 1,294 | 1,080 | 3,424 | 1,159 | 15.4 s |
| Sonnet low | 1,290 | 1,128 | 3,352 | 1,192 | 11.6 s |
| Sonnet medium | 1,210 | 1,263 | 3,351 | 1,297 | 12.1 s |
| Sonnet high | 1,648 | 1,627 | 3,352 | 1,640 | 14.8 s |

## Cached input and reasoning

The following counts are already represented in the input and output above. A cache read or write counts within input. Reasoning is the host’s reasoning or thinking counter. The reported output stays intact. A zero records what the host reported. It cannot establish that no internal reasoning occurred.

| Study | Lead → worker | Lead read | Lead written | Lead reasoning | Worker read | Worker written | Worker reasoning |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Revisions | Astra → Astra | 368,512 | 0 | 30 | 88,320 | 0 | 65 |
| Revisions | Astra → Opus | 298,112 | 0 | 29 | 15,904 | 11,888 | 588 |
| Revisions | Opus → Astra | 144,532 | 29,511 | 2,893 | 84,864 | 0 | 58 |
| Revisions | Opus → Opus | 146,972 | 32,925 | 3,305 | 22,299 | 14,438 | 1,915 |
| Lead style | Astra → Astra | 284,288 | 0 | 13 | 86,528 | 0 | 53 |
| Lead style | Opus Default → Astra | 87,019 | 30,306 | 3,381 | 34,944 | 0 | 37 |
| Lead style | Opus Explanatory → Astra | 110,860 | 13,535 | 3,429 | 28,288 | 0 | 60 |
| Clarification | Astra → Astra | 272,768 | 0 | 78 | 112,768 | 0 | 209 |
| Clarification | Opus Default → Astra | 85,174 | 10,765 | 1,630 | 54,400 | 0 | 161 |
| Clarification | Opus Explanatory → Astra | 89,927 | 13,625 | 2,022 | 54,400 | 0 | 140 |
| First | Astra → Astra | 87,040 | 0 | 6 | 13,056 | 0 | 74 |
| First | Astra → Opus | 86,912 | 0 | 9 | 6,880 | 6,266 | 1,433 |
| First | Opus → Astra | 35,662 | 13,659 | 1,408 | 26,112 | 0 | 83 |
| First | Opus → Opus | 35,742 | 17,318 | 1,362 | 6,880 | 7,394 | 1,724 |
| Three models | Astra → Astra | 80,384 | 0 | 13 | 39,168 | 0 | 462 |
| Three models | Astra → Opus | 67,328 | 0 | 19 | 6,880 | 6,862 | 3,463 |
| Three models | Astra → Sonnet | 93,440 | 0 | 17 | 6,576 | 6,773 | 3,223 |
| Three models | Opus → Astra | 38,616 | 10,808 | 1,760 | 26,112 | 0 | 169 |
| Three models | Opus → Opus | 35,627 | 17,925 | 1,548 | 6,880 | 7,425 | 3,671 |
| Three models | Opus → Sonnet | 38,640 | 12,998 | 1,806 | 6,576 | 7,492 | 3,275 |
| Three models | Sonnet → Astra | 31,843 | 16,508 | 1,908 | 13,056 | 0 | 180 |
| Three models | Sonnet → Opus | 38,117 | 11,195 | 1,639 | 6,880 | 6,939 | 3,071 |
| Three models | Sonnet → Sonnet | 41,154 | 8,984 | 2,061 | 6,576 | 7,094 | 2,230 |

## Counting method and correction

The records cover 117 live two-person assignments, 44 direct controls, 52 worker replays and 99 individual scheduling sessions. That is 429 distinct participant sessions and 659 turns. The summaries exclude planning, assessments, tool probes and other studies. The original records had one attempt per job and no participant tool calls or compactions.

Codex supplied the last usage record for each turn. Its input already includes cached reads. Claude Code supplied a running total per model in each session. The last snapshot gives the session total. Subtracting the previous snapshot gives the next turn’s increment. Claude input combines ordinary input, cache creation and cache reads once. Early streamed message counters can omit most of the output.

**Correction to the archived three-model summary.** The old calculation added both snapshots for each of 24 Opus or Sonnet leads. In one Opus session the counter rose from 602 after the brief to 911 after delivery. That session used 911 output tokens. The old sum gave 1,513. The duplicated first turns added 7,867 Opus and 7,802 Sonnet tokens. The twelve Opus leads used 13,150 output tokens and the twelve Sonnet leads used 12,169. The four-task preview and delivery scores, elapsed times, single-turn workers and solo controls are unchanged.
