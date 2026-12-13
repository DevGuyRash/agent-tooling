# Model observations

13 December 2026 · GPT-6.3 Astra in Codex, Claude Opus 5.5 and Sonnet 5.5 in Claude Code. These are local comparisons. Each result includes the host, its instructions and the available tools. Effort means the setting requested. Effort labels need not be equivalent across models.

## Starting points for reasoning effort

These recommendations are judgments from the [matched trials](model-study-details.md#effort-and-continuity). A task description alone cannot establish the cheapest successful setting. Repeated, representative results on the current deployment carry more weight. After a [one-page pilot](model-study-details.md#predicting-effort-on-unseen-work), all three advisers made costlier choices than fixed medium on unseen pages under the study’s penalty. Two low-effort replies contained the right final codes but failed whole-response checks.

| Model | Suggested starting point | What could change the choice |
| --- | --- | --- |
| Astra 6.3 | Medium for implementation and coordination. Low for a bounded task with a reliable check and a cheap retry. | High is a reasonable trial for a subtle, costly review. It caught a crash others missed, though an earlier medium run matched its total. |
| Opus 5.5 | Medium for independent critique and coordination. Low is worth testing on repeatable work with a strict acceptance check. | High is plausible for difficult design critiques based on individual contributions, without a matched win. The patch comparison showed no consistent gain. In the [calendar exercise](model-study-details.md#calendar-implementations-and-reviews) even the high-effort reply needed its code fence removed. |
| Sonnet 5.5 | Medium for bounded coordination. I would test low only where a rejected reply is cheap to catch and retry. | Two low-effort replies failed whole-page import. For difficult review, high found more in one small sample but still missed most known defects. |

The four-task live teams ran only at medium. There is no matched basis here for selecting a setting above high or transferring labels to other models.

## Coordinators and workers

All nine coordinator and worker pairings at medium delivered all four final answers in a [live comparison](model-study-details.md#three-models-in-live-teams). Solo runs at medium also passed and finished sooner. Only 17/36 worker replies worked verbatim. Some coordinators requested separate evidence and successfully extracted the answer. Sonnet’s teams passed 8/12 previews, Astra’s 5/12 and Opus’s 4/12. As workers, Astra passed 10/12, Sonnet 4/12 and Opus 3/12. An [earlier comparison](model-study-details.md#coordinators-and-workers) had different handoff results. The distinction matters when a tool consumes a worker’s entire message.

## Reviewing the same change

On [20 Python patches](model-study-details.md#fresh-reviews-and-effort), fresh Astra, Opus and Sonnet at medium recognized 22, 3 and 2 of the 33 previously verified defects. Earlier reviewers helped discover many of them. On the six grounded in historical checks alone the counts were 4, 3 and 0. With Astra and Opus, the author plus a fresh opposite-family reader and the two fresh readers each caught five of those six. Fresh Astra with Sonnet caught four, Opus with Sonnet three. [Calendar reviewers](model-study-details.md#calendar-implementations-and-reviews) from all three models supplied working examples for all four planted faults. Review assignments and required independence still come from the owner.

## Effort and continuity

On six selected patches Astra found 5, 7 and 10 of 16 defects at low, medium and high. An earlier medium run also found 10, missing a crash that high caught. The same six patches yielded 2, 3 and 2 for Opus and 0, 1 and 3 for Sonnet. Higher effort sometimes cost more for the same accepted answer. [Measurements and limits](model-study-details.md#effort-and-continuity) include solo work, revision after new evidence and context recovery. No matched result here establishes a benefit above high.

[Model profiles and methods](model-study-details.md) · [Implementation and tests](model-study-details.md#implementation-and-tests) · [Writing and judgment](model-study-details.md#writing-and-judgment) · [Skill use](model-study-details.md#discovery-and-use) · [Earlier versions](earlier-model-observations.md)
