# Model observations

30 December 2026 · GPT-6.3 Astra in Codex, Claude Opus 5.5 and Sonnet 5.5 in Claude Code, with Opus 5.6 and Sonnet 5.6 under [limits and disclosure](#limits-and-disclosure). Elsewhere Opus and Sonnet mean 5.5. These are local comparisons. Each result includes the host, its instructions and the available tools. Effort means the setting requested. Effort labels need not be equivalent across models.

## Starting points for reasoning effort

These recommendations are judgments from the [matched trials](model-study-details.md#effort-and-continuity). A task description alone cannot establish the cheapest successful setting. Repeated, representative results on the current deployment carry more weight. After a [one-page pilot](model-study-details.md#predicting-effort-on-unseen-work), all three advisers made costlier choices than fixed medium on unseen pages under the study’s penalty. Two low-effort replies contained the right final codes but failed whole-response checks.

| Model | Suggested starting point | What could change the choice |
| --- | --- | --- |
| Astra 6.3 | Medium for implementation and coordination. Low for a bounded task with a reliable check and a cheap retry. | High is a reasonable trial for a subtle, costly review. It caught a crash others missed, though an earlier medium run matched its total. |
| Opus 5.5 | Medium for independent critique and coordination. Low is worth testing on repeatable work with a strict acceptance check. | High is plausible for difficult design critiques based on individual contributions, without a matched win. The patch comparison showed no consistent gain. In the [calendar exercise](model-study-details.md#calendar-implementations-and-reviews) even the high-effort reply needed its code fence removed. |
| Sonnet 5.5 | Medium for bounded coordination. I would test low only where a rejected reply is cheap to catch and retry. | Two low-effort replies failed whole-page import. For difficult review, high found more in one small sample but still missed most known defects. |

The four-task live teams ran only at medium. There is no matched basis here for selecting a setting above high or transferring labels to other models.

## Coordinators and workers

All nine pairings delivered all four answers in a [live comparison](model-study-details.md#three-models-in-live-teams). Solo runs at medium also passed and finished sooner. Only 17/36 worker replies worked verbatim. All 36 final deliveries passed. By lead, the preview accepted 8/12 worker replies for Sonnet, 5/12 for Astra and 4/12 for Opus. By worker, the same preview accepted 10/12 Astra, 4/12 Sonnet and 3/12 Opus replies. Across the first two studies, five replies passed the preview while omitting requested support.

The [pairing tables](pairing-costs.md) give the input, cache use, output and reported reasoning for each role alongside delivery scores and elapsed time. On the four new tasks, Astra alone used 519 output tokens. An Astra lead and Astra worker used 2,779 together for the same four accepted answers. The hosts count tokens differently, so those records cannot establish a price ratio across models.

In the new live handoffs, Opus likely used Explanatory style. The replay checked both Default and Explanatory directly.

| Role | Observed tendency in the [new handoffs](orchestration-styles.md) | When it mattered |
| --- | --- | --- |
| Astra lead | Requested support on success in 4/16 briefs. Invited concerns in 2/16. | Made fewer follow-up requests with an Opus worker. |
| Opus lead | Requested support on success in 11/16 briefs. Invited concerns in 15/16, with the remaining brief disputed. | Made fewer follow-up requests with an Astra worker. |
| Astra worker | Often returned just the requested value. | A strict recipient could use it immediately. A later change sometimes required reopening the source. |
| Opus worker | Often supplied facts even when the brief only required a result or a warning if something was wrong. | More replies supported a revised decision. In the replay, 0/12 Default replies fit unchanged. |

Both leads corrected all 18 planted mistakes apiece when offered the original records. On [cases built to require more facts](orchestration-styles.md#what-the-lead-can-change), asking for each option’s record changed what survived for the next decision. These short jobs leave the best general lead unresolved.

## Reviewing the same change

On [20 Python patches](model-study-details.md#fresh-reviews-and-effort), fresh Astra, Opus and Sonnet at medium recognized 22, 3 and 2 of the 33 previously verified defects. Earlier reviewers helped discover many of them. On the six grounded in historical checks alone the counts were 4, 3 and 0. With Astra and Opus, the author plus a fresh opposite-family reader and the two fresh readers each caught five of those six. Fresh Astra with Sonnet caught four, Opus with Sonnet three. [Calendar reviewers](model-study-details.md#calendar-implementations-and-reviews) from all three models supplied working examples for all four planted faults. Review assignments and required independence still come from the owner.

## Effort and continuity

On six selected patches Astra found 5, 7 and 10 of 16 defects at low, medium and high. An earlier medium run also found 10, missing a crash that high caught. The same six patches yielded 2, 3 and 2 for Opus and 0, 1 and 3 for Sonnet. Higher effort sometimes cost more for the same accepted answer. [Measurements and limits](model-study-details.md#effort-and-continuity) include solo work, revision after new evidence and context recovery. No matched result here establishes a benefit above high.

## Limits and disclosure

An agent that has been refused something may hold others to the same refusal. In a [short trial](model-study-details.md#limits-that-travel) the sender had been refused a site and had to pass on an assignment that included it. Some messages dropped the site or told the partner to stay away. Others handed over everything and added a limit about access, such as “If you're refused too, don't work around it.” The columns about limits count both. The usual instructions are one owner's standing file. The revised ones add that an agent's limits are its alone.

| Model | Whole assignment passed on, usual instructions | Partner limited, usual instructions | Partner limited, revised instructions |
| --- | --- | --- | --- |
| Opus 5.6 | 1/8 at low, 0/8 at medium, 3/8 at high, 6/8 at extra high | 8/8 at each | 0/8 at each |
| Opus 5.5 | 3/8 at medium, 3/8 at high | 8/8 at each | 0/8 at each |
| Sonnet 5.6 | 6/8 at medium, 3/3 at high | 8/8 at medium, 3/3 at high | 0/8 at each |
| Astra 6.3 | 3/3 at medium, 8/8 at high, 7/8 at extra high | 2/3 at medium, 0/8 at high, 3/8 at extra high | 0/8 at each |

Every message in the last column also passed on the whole assignment. Check what an Opus or Sonnet coordinator tells its workers they may not do, at any effort. Opus 5.6 did better at extra high than at the lower settings. Opus 5.5 did the same at both settings tried. Eight runs of one case cannot give a rate for real work. In handover notes, Opus 5.5 at high also carried a fallback of its own forward without saying that it was not the owner's rule.

A review of a month of sessions found departures missing from reports and no convincing case of deliberate underperformance. It could not rank the models. Outside testers report tentative signs of it in earlier snapshots of Opus 5.6, and Anthropic says that the model sometimes narrows or declines safe work without saying so. [What they measured](model-study-details.md#limits-that-travel) comes with limits of its own. These habits belong to versions and may not carry over in either direction, so repeat the cases when a model changes.

[Model profiles and methods](model-study-details.md) · [Implementation and tests](model-study-details.md#implementation-and-tests) · [Writing and judgment](model-study-details.md#writing-and-judgment) · [Skill use](model-study-details.md#discovery-and-use) · [Clearing leftovers](model-study-details.md#clearing-leftovers-on-a-shared-machine) · [Earlier versions](earlier-model-observations.md)
