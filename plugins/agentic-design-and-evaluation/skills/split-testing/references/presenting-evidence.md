# Presenting evidence

Use a report when the reader needs to inspect, decide from or revisit the evidence. A short answer can suffice.

## What the reader needs

Open with the question and what the evidence supports. Put any qualification that changes the meaning of a decision in its headline. Explain the alternatives, criteria and scope in the [story](../assets/visuals/catalog.md#the-story). If different choices suit different situations, say when each applies.

Write for someone new to the subject. Draw the background, purpose, questions, rule, alternatives, case descriptions and limits from the records. Quote the decider only when you have their words. Explain the contents of any source the reader cannot open. For each section, say what the evidence shows here, with the figures and units that matter.

Choose views that let the reader check the claim. For example, use [counted marks](../assets/visuals/catalog.md#units) for a small sample, a [text comparison](../assets/visuals/catalog.md#diff) to show what changed, or [proportional bars](../assets/visuals/catalog.md#bars) to compare shares when totals differ. Keep the denominators visible. If rounding hides a difference that matters, show the underlying values where the reader can see them even in print. A [leading figure](../assets/visuals/catalog.md#figures) can emphasize one measure when the others explain it. See the [catalog](../assets/visuals/catalog.md) for other views and their limits.

Keep failures, missing observations, ties, vetoes and invalid runs distinct. Show the parts beside a pooled result when differences in coverage could change the interpretation. Separate exploratory findings from fresh confirmation. Preserve the original measures and source identities. Use only justified scores, weights, rankings and intervals. Check what aggregation, order, color or collapsed details might hide. Let words or marks carry every important color distinction.

## Build the report

Use Python 3.9 or newer. Replace `<skills-file-root>` with the split-testing skill directory. Keep the working files and original evidence with the comparison.

| Evidence | Input to `assets/visuals/report.py` |
| --- | --- |
| Trial | Export with `python3 "<skills-file-root>/scripts/trial.py" report RUN_DIR --out trial.json`. Use `--trial trial.json`. The trial views include setup differences, case criteria, results, invalid runs and cost. |
| Other comparison | Use `--data comparison.json`, `--csv table.csv` or both. A [CSV](../assets/visuals/catalog.md#csv) holds one observation per row with `alternative`, `metric` and `value` columns. [Comparison data](../assets/visuals/catalog.md#comparison-data) can also describe alternatives, groups, metrics, criteria, aggregates, rankings and preferences. |
| Custom report | Use `--spec spec.json`. Include the story, sections, readings and blocks in that specification. |
| Related reports | Use `--collection collection.json`. Check each member first. Name the reports, themes and useful pairs in the [collection](../assets/visuals/catalog.md#collection-data). Readers can open each report, compare whole reports or pin individual views across reports. |

Keep each piece of evidence in its source report. For a comparison that readers will want to revisit, pin its two views, open **Side by side** and share the pair link with the file. Check that the measures have compatible units, cases and baselines before drawing a conclusion.

For a trial or comparison without an existing narrative, start with `--skeleton narrative.json` and the chosen input. Complete the narrative using the recorded IDs. Identify identical setups, give readable labels and explain the decision against its rule. Keep priorities and weights with the decider. To show a trial through the general comparison views, use `--trial trial.json --general` with a comparison narrative. The `--trial` skeleton uses the trial format and cannot be generated with `--general`.

For example, the first command below creates a starter file. Finish the narrative before running the other two.

```sh
python3 "<skills-file-root>/assets/visuals/report.py" --data comparison.json --skeleton narrative.json
python3 "<skills-file-root>/assets/visuals/report.py" --data comparison.json --narrative narrative.json --check
python3 "<skills-file-root>/assets/visuals/report.py" --data comparison.json --narrative narrative.json --output report.html
```

## Check the standalone file

Run `--check` with the same inputs you use to write the report. A successful build alone can still produce a page with warnings. Check the analysis separately against the original observations.

Open the finished HTML from an unrelated directory with the network off. Follow a consequential claim to its record. Check exact text, values, units, missing observations and uncertainty. Where a message contains formatting, compare the rendered result with its source. Try keyboard navigation and a narrow window. If the report will be printed, check the last column and figures on paper. See [packaging](../assets/visuals/PACKAGING.md), [Mermaid](mermaid-diagrams.md) and [visual verification](qualifying-visuals.md) as needed.
