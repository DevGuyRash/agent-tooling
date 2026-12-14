# Visual Library Catalog

A report is one offline HTML file. Its **specification** gives a title and a sequence of sections. Each section holds **blocks**, the individual views a reader can inspect and compare. Assemble the views the question needs in any order. A block can appear more than once.

Choose the entry point that fits your evidence.

- **A trial.** `trial.py report RUN_DIR --out trial.json` writes the data. `report.py --skeleton narrative.json --trial trial.json` starts a narrative, `report.py --check --trial trial.json --narrative narrative.json` lists its problems, and `report.py --trial trial.json --narrative narrative.json --output report.html` composes the default trial report from it ([Trial composition](#trial-composition)); `--general` draws the same trial through the [comparison views](#from-a-trial) instead. This is the quickest faithful path.
- **A comparison of any alternatives.** `report.py --data comparison.json [--csv table.csv] [--narrative narrative.json] --output report.html` composes a report from [comparison data](#comparisons-of-any-alternatives): options, ads, designs, directions with alternatives inside them, rated, measured, counted, ranked or judged head to head.
- **A specification.** `report.py --spec spec.json [--trial trial.json] [--data comparison.json | --csv table.csv] [--collection collection.json] --output report.html` renders a specification you write, mixing trial, comparison, collection and general blocks.
- **A collection.** `report.py --collection collection.json --output collection.html` bundles trials, comparisons and authored specifications with one copy of the reader. Open a member on its own or compare two members. Each keeps its own evidence and decision. [Pin two views](#the-reader) to put any two pieces of evidence together without preparing another page.

[PACKAGING.md](PACKAGING.md) covers these commands, custom compositions and checking a report before delivery. [examples/](examples/) holds a fictional trial (`fictional-trial.json`, written by `make_fictional_trial.py`), a narrative for it (`fictional-narrative.json`), a specification that uses every general block and layout (`showcase-spec.json`), the [five comparisons](#comparisons-of-any-alternatives), each with a narrative that tells its whole story (from a sandwich to research directions), and a [collection](#collections-of-reports) of the trial and four of the comparisons (`collection.json`); `python3 examples/assemble-previews.py --output DIR` renders all of them as nine pages, one of them the bare trial with no narrative, which its input check refuses for want of a story.

## Specification

| Field | Type | Meaning |
| --- | --- | --- |
| `title` | string, required | The report's heading. |
| `sections` | array, required | `{title, blocks, label?, id?, lead?, reading?}`, numbered 01, 02, … in order. `label` is the section-index entry (default `title`); `lead` is text under the heading; `reading` is what its views show for this data ([The story](#the-story)); `id` is kept when it starts with a letter and holds only letters, digits, `_`, `.`, `:` or `-`, otherwise one is derived from the title. |
| `story` | object, required | [Background, decision criteria and scope](#the-story) for a reader new to the work. |
| `kicker` | string | Optional short line above the title. |
| `summary` | text | Paragraphs under the title. |
| `meta` | `[{label, value}]` | Facts under the summary. |
| `arms` | `[{id, label?, note?}]` | Identity order and readable labels ([Arm identity](#arm-identity-and-run-marks)). |
| `cases` | `{id: label}` | Readable labels for trial cases, and for comparison cases the comparison does not label. |
| `trial` | object | The `trial.py report` JSON that trial blocks and the run drawer read; `report.py --trial` fills it when the specification has none. |
| `comparison` | object | [Comparison data](#comparison-data) that the comparison views read; `report.py --data` or `--csv` fills it when the specification has none. |
| `footer` | string | Optional closing line. |
| `collection` | object | A [collection of reports](#collection-data) that the collection views and the reader read; `report.py --collection` fills it when the specification has none. |
| `problems` | `[Problem]` | Input issues from the composition or caller. [Input checks](#input-checks) still run independently. |

The title, summary and facts in `meta` open the page. A trial or comparison places the decision and its qualifications together near the top. A collection opens with an overview. Keep each decision attached to the report that made it.

Write prose as a string with blank lines between paragraphs or as a list of paragraphs. Use a single string for a verdict's `rule` or a comparison's `decision_rule`. Prose supports inline Markdown, including emphasis and code. HTML tags display as text. Use [excerpts](#excerpts) for recorded messages whose formatting or exact wording matters.

**Blocks.** Write each view as `{type, ...fields}`. Use `title` and `description` to identify the evidence, `read` (`{shows?, how?, says?}`) for [the interpretation](#the-story) and `note` for a closing line where the view accepts them. A stable, distinct `id` lets links keep pointing at a view when you reorder the report. Use a letter followed by letters, digits, periods, underscores, hyphens or colons. A view can appear several times, including twice in one section. Each occurrence gets its own controls and address.

## The story

Every report is read by someone who has never heard of the work: a stakeholder handed the page, a reviewer months later, or the reader of a collection. So every report, whatever its subject and however it was made, carries its **story**, and every view says what it shows, how to read it and what this data says. The checkers refuse a report that leaves any of these out: `report.py --check` exits 1 and the page lists them in its input check, so an author cannot hand over half a story without being told.

Set `story` in the specification, trial or comparison narrative, or [collection](#collection-data). It follows the opening decision or overview. A custom report with no opening decision can lead with the story.

| Story field | Meaning |
| --- | --- |
| `background` | Text, required: what a reader new to the work needs first. Name every alternative in plain words, and say why the question matters. |
| `intent` | Text, required: what the person deciding wanted. Quote their words where they were recorded; where they were not, say what the work set out to decide, never an invented quote. |
| `questions` | Strings, required, at least one, none blank: the questions or theories being tested. |
| `rule` | Text: how the decision was to be made, in plain words. Required for every narrative and for a specification with a `verdict` block; a collection has none of its own. Where the trial's plan or the comparison records a `decision_rule` that only points at a file ("see ../README.md"), the verdict shows this rule in its place, and the checks refuse a narrative that states none. |
| `covers`, `notCovered` | Text, both required: what the report covers and what it does not, including what a reader might wrongly assume it shows. |
| `alternatives` | `{id: text}`: each alternative in plain words, what it is and how it differs. Required for every alternative the report draws, from every source of data it uses: every arm that ran in its trial or that its pairwise judgments name, every alternative of its comparison, every alternative a `decision-matrix` draws (those it lists, else its comparison's, else those its cells name), of a comparison any block carries in its own `data` (in a specification's sections, a narrative's extra `sections` or its `append`ed blocks alike), every arm a block's own rows, series, items or columns name (a `ladder` row's `arm`, a `matrix` column with `arm: true`), and a specification's own `arms`. |
| `cases` | `{id: text}`: each case, why it exists and what it checks for. Required for every case the report draws, from the same sources: every case that ran or that a trial's pairwise judgments name, every case a comparison declares or its observations, totals, judgments and rankings name, every case a block names, and a specification's own `cases`. In a trial report each case's dossier shows this description in place of the scenario file's own notes, which were written for the scenario's authors. |
| `glossary` | `[{term, meaning}]`: words a newcomer may not know, such as "95% interval". |

A part given but saying nothing is refused like a missing one: empty or blank (`background: []`, `notCovered: ["  "]`), or not words at all (`intent: 0`, `covers: false`), and a question that is blank or not text; a `rule` the report does not require is checked the same way when given.

The library supplies the description of each view (`read.shows`) and how to interpret it (`read.how`). Override either when the defaults would mislead. A blank override keeps the default. Write `read.says` or the section's `reading` to say what the observations support.

- In a trial or comparison narrative, `readings: {sectionId: text}` gives the interpretation for each section shown. The checks require one for every section the composition shows for the data: for a trial `setup`, `cases` and `runs` always, `arms` with several arms and a valid run, `failures` when a valid run failed, `checks` when the composition draws its table of checks (several arms with a check every recorded run gives as true or false, or a judge's verdict; one arm with a measure besides a case's required checks), `pairwise` with pairwise results, `cost` when a valid run records time, commands, tokens or cost, `invalid` when a run is invalid, and `grid` when `include` names it; for a comparison `compared`, `results`, `differences` (two alternatives, a baseline or an `identical` group, with a metric), `groups`, `cases` (more than one case declared or named by the data, with a metric), `judgments`, `decision` (with criteria) and `observations`, each under the condition the composition draws it. A trial's `arms` is also required with one arm whose cases pair with variants, where the composition draws "Variants against base cases". A narrative's own extra `sections` follow the specification rule, and every view it `append`s to a composed section carries its own `read.says`, since the section's reading speaks for the composition's views.
- In a specification, a section holding one view (any block but `text`, `callout`, `list`, `facts` and `verdict`; a `diagram` is a view) needs a `reading` or the view's `read.says`; a section holding several needs a `read.says` on each, so one paragraph cannot stand for views it does not describe.
- In a collection, `readings` covers `glance` and `reports` always, `shifts` when a member has trial data or a comparison metric, `timeline` when a member follows another or two members are dated (their own `date`, or the day a trial's runs began), `cost-gain` when a trial member's change from its reference carries the trial's own cost difference, and `matchups` when the collection names pairs or follow-ups; each theme needs a `summary` saying what its reports set out to decide and how they relate.

A story, reading, theme summary, decision text or verdict rule that sends the reader to a file the report does not include is an error: a referral ("see", "refer to", "per", "according to", "consult", "as described in", "set out in", "details are in", or a sentence opening "Read", "Open" or "Check") followed by a path (`../README.md`, `runs/x/notes.txt`, `/home/me/plan.md`) or a document's file name (`notes.md`, `plan.pdf`). Say what the reader needs from it in the report itself. Naming a file as the subject of the work, with or without a path ("we compared docs/README.md with docs/guide.md", "a typo in README.md"), script names (`trial.py`), counts (`29/29`) and web links are not referrals. Records the report quotes word for word (a prompt, an instruction text, a judge's question, a run's output, where a run's record lives) are shown as recorded. `report.py --skeleton` writes every part as an empty placeholder, every alternative and case id to describe, and a reading for each section the data shows, so `--check` lists exactly what is left to write.

Keep a verdict’s conditions, limits and reasons to reconsider it distinct. A reader should be able to tell where the decision applies and which new observation could change it.

## Input checks

`validateSpec(spec, {trial?, comparison?, collection?})`, `validateNarrative(narrative, trial?)`, `validateComparison(comparison, narrative?)` and `validateCollection(collection)` return problems, each `{level, where, message, hint?}` with `where` naming the place in the input, such as `narrative.decision.verdict`. The page lists them in an "Input check" panel above the first section (an error opens the list; warnings alone leave it folded under a one-line summary; eight show, the rest sit behind a disclosure), and `report.py --check` prints the same problems without a browser ([PACKAGING.md](PACKAGING.md#checking-a-report-before-delivery)), except that it reports a registered block type as unknown. A specification the library composed in memory (`trialReport`, `comparisonReport`, `collectionReport`) is checked as written every time, its story, sections and data included, edited or not, beside the problems its inputs (its narrative among them) had; only its own sections, while still as it built them, keep one reading for their views; a specification read from JSON is checked as written, whatever its own `problems` field says, and the page shows such a field's problems beside the checks' own. Two reports set side by side (`compareReport`) carry a story and readings of their own and pass the same checks. Each kind of data a report reads (a trial, a comparison, a collection and its members, a narrative) has one check in each checker, run however the data enters: carried in the specification, supplied beside it (`validateSpec`'s second argument, `report.py --trial`, `--data`, `--collection`), carried by a view as its own `data` (in a specification or in a narrative's added views), a collection member's file, or a composed report; the same input finds the same problems on every path, each placed where the input sits. Every identifier the views group or label by must be text with something in it that starts with no `$` (kept for notes) and has no whitespace at either end (one explicit set in both checkers: ASCII space and tab, line breaks, and all Unicode whitespace such as no-break and em spaces and the byte-order mark), so every view compares ids exactly as written, never trimmed; this holds for ids written as keys too (a plan's arms, a pairwise judgment's name and its cases): a trial run's arm and scenario (and its job, when given), a plan scenario's name and a pairwise judgment's arms; a comparison's alternative, case, metric and judgment ids (a case left out or blank is evidence naming no case); a collection's report and theme ids. A malformed one is refused at its place, and no later check reads the record it belongs to. Text is blank, for every check and every view alike, when it is made of that same whitespace set alone: a reading, a story part, a question, a description, a title or a text view's text made only of spaces, tabs, line breaks, no-break or em spaces or a byte-order mark is refused as saying nothing, and the page shows nothing of it. Some block fields accept numbers as labels or sources. For example, a diff side labelled `2025` with source `101` displays both numbers. Identifiers and required story text still need strings. A narrative's readings are resolved one way for the composition and the checks: a section's reading is the first key naming it (its own id or another name it answers to, such as `plan` for `setup`), and a second key naming the same section is refused, naming both keys, so the checks assess exactly the reading the page shows. So is a missing field a view relies on: a trial's `runs`; a run's `arm`, `scenario` and `passed` (true, false, or null for no verdict); a plan scenario's `name`; a pairwise judgment's `arms` (exactly two different arms the trial ran or its plan lists), `overall` and `scenarios`; a comparison's `alternatives` and `metrics`; an alternative's, case's and theme's `id`; a metric's `id` and `kind`; an observation's and a total's `alternative` and `metric` (a total also its `k` and `n`, `mean` or `counts`, by kind); a judgment's `a` and `b`; a ranking's `order`; a collection's `members`; a member's `id` and its one trial, comparison or specification; a pair's `a` and `b`. The pairwise view draws exactly the judgments the checks accept. Every keyed map in data (pairwise judgments, a judgment's counts by case, a plan's arms, a run's checks and usage, a total's level counts, an alternative's attributes, a criterion's scores, a narrative's or story's records) is listed one way by the checks and the views alike: a key starting with `$` is a note, read by neither. A trial run must name its scenario as text: one whose scenario is left out, null, empty, only spaces or not text is refused, with the run's place (`trial.runs[3].scenario`: "a trial run must name its scenario"), since `trial.py` always names each run's scenario. Checks against the trial's arms, cases, checks and pairwise keys run only when trial data is present, checks against a comparison's alternatives, metrics and cases only when comparison data is present (a block with its own `data` is checked against it), checks against a collection's report and theme ids only when a collection is present, and a value close to a valid one gets a "did you mean" hint. A collection's check includes each member's narrative checked against the member's data as its standalone report would check it, each problem under the member's place, such as `collection.members[3].narrative.decision.verdict`.

| Level | Input |
| --- | --- |
| error | Input that would break a view or make it misread, or leave a newcomer without the story: a missing story or story part, an alternative or case the story does not describe, a section shown with no reading of its views, a theme with no summary, a story or reading that points at a file the report does not include ([The story](#the-story)); a wrong type, a missing or empty required field, an unknown block type, a verdict word outside the five, an arm, case, check, pairwise key or cost measure the data does not have, more passes than valid runs, a trial block with no trial data. In a narrative only: arms called `identical` whose recorded settings differ, an unknown section id in `include`, `exclude`, `append` or `after`, a `threshold` outside −1 to 1. In a comparison: an alternative, metric or baseline id it does not have, a repeated alternative, case or metric id, a value that does not fit its metric's kind, a count without `n` or with more successes than trials, an ordinal value or a `counts` key outside the levels (or text values with no levels), `k` above `n`, a `lo` above `hi`, an aggregate missing what its kind needs, a judgment against itself or with a winner outside the pair, an alternative placed twice in a ranking, a rate `threshold` outside 0–1, a comparison block with no comparison data; in a collection, a missing `members` list, a report id that links cannot carry or that repeats an earlier one, a `follows`, pair or block naming a report the collection lacks, a report following itself, a member with both or neither of `trial` and `comparison` or with data of the wrong shape, a pair of a report with itself, a collection block with no collection; in a comparison narrative, a criterion with no `metric`, `scores` or cells, a negative weight. |
| warning | Input the report does not use as written: an unknown field, a label for an arm or case the trial lacks, a repeated section id in a specification, table cells beyond the columns, matrix cells, bar segments or trend stages that match nothing, a misspelled option word that falls back to its default (`tone`, `sort`, `by`, `pairs`, `orient` and `center` on most blocks). In a narrative only: a repeated arm entry, a decision `rule` (the plan's is quoted), a section left out by `include` or `exclude` that `after` or `append` names. In a comparison: a case named in the data but missing from a non-empty `cases` list (shown by its id), a metric with no data, `levels` on a non-ordinal metric or `n` on a non-count one, more than one `primary` metric, a judgment naming a metric of another kind, an `identical` group of fewer than two; in a collection, a theme the collection does not define, a repeated theme id, a member `date` that is not a date by the rule under Collection data, an index design `layouts` does not know; in a comparison narrative, only some criteria carrying a weight, a `decision.rule` (the data's `decision_rule` is quoted). |

`report.py --check --trial T --general [--narrative N]` checks the narrative (none counts as `{}`) against the comparison the page derives from the trial, with the same conversion as [`fromTrial`](#from-a-trial). The arms and cases the checks accept are those in the plan or the runs, while the composition uses only those that ran: a label or `baseline` naming a planned arm with no runs passes the check and is not used.

## Trial blocks

Trial views draw on `trial`. A verdict, headline figures and views supplied with their own counts or settings can stand alone. An invalid run (`passed: null`) has no verdict. It contributes to the invalid count and stays outside the pass and failure counts. Select a run to open its [record](#the-run-drawer).

Automatic pairing uses the recorded work. A variant extends the follow-up turns of one unambiguous base that ran with the same prompt, judge, judge role, required checks, artifact and scoring conditions. Use explicit pairs to compare other cases. A standalone [contrast](#contrast) can also compare cases by a name suffix.

### verdict

The decision belongs to the author. Show its label, headline, qualifications, checks and rule together. If the author supplied no decision, the reader can still inspect the rule and the counts it names.

| Field | Meaning |
| --- | --- |
| `verdict` | `adopt`, `reject`, `inconclusive`, `mixed` or `none`. The reader ignores case and treats any other value as no decision. |
| `label` | The author’s wording for the decision. |
| `headline` | The decision in one sentence (required). |
| `detail` | Text under the headline. |
| `conditions`, `limits`, `changes` | String lists headed "The decision holds when", "What this evidence does not show", "What would change the decision". |
| `rule` | The decision rule, quoted and labelled "fixed before results"; pass only a rule that was. |
| `checks` | `[{label, observed, threshold?, met?, group?}]`; `met` true reads met, false not met, null or left out not evaluated. Ungrouped checks are the rule's terms that decide the verdict and come first; checks with a `group` follow, each group under its own subheading in the order first named. |
| `mentions` | Case or arm ids the rule names, with verdict `none` only: each is listed with its passed and valid counts (per arm when several ran, with its variants), headed "Named in the rule". When it names some cases, the cases it does not name are pooled into one entry ("The other N cases together", or "The one case the rule does not name, ID" when one is left; their variants apart). A note says the counts are counts only and the report does not apply the rule. |
| `pairs` | `[{base, variant, label?, note?}]`: a named base case also shows its variant's counts. |
| `alert` | `{text, href?, link?}`: a notice under the headline; `href` is a section anchor such as `#invalid`. |

Limit: the decision is shown as written; nothing is computed from or checked against the data, and `mentions` adds counts, never a reading of them.

### figures

Give each headline figure a label and a value in `items: [{value, label, note?, tone?}]`. Use `neutral`, `pass`, `fail`, `warn` or `invalid` for `tone`. Keep the units in the label or note. A missing value and a measured zero convey different results.

### ladder

Pass rate per arm: a point at passed over valid runs, its 95% Wilson interval, the fraction and rate, a chip counting invalid runs, and an `n = …` chip below five valid runs, on a fixed 0–100% axis. A row whose valid runs come from more than one case shows plain pooled counts instead (“3/6 across 2 cases”, a bar for the share passed, no rate and no interval): runs on one case repeat that case rather than sample new cases, so an interval over all of them would overstate certainty, and each case's own interval is in `cases` and `tapestry`. A trial's arm whose `arms[id].interval` the runtime gives as null gets no interval either.

| Field | Meaning |
| --- | --- |
| `rows` | `[{arm, k, n, invalid?, note?, cases?}]` to draw your own counts (`case` in place of `arm` with `by: "case"`). Omitted, runs are tallied from the trial. Your own counts get an interval only where how they were sampled allows one ([counts written by hand](#counts-written-by-hand)); a row by case is one case's repeats unless its `cases` says otherwise. |
| `independent` | `true`: every count's runs are independent samples, so each may carry an interval ([counts written by hand](#counts-written-by-hand)). |
| `by` | `arm` (default) or `case`: one row per case, each variant beneath its base. |
| `case`, `cases`, `arms` | Tally one case, only the listed cases, or only the listed arms (default every case and arm; by case, the arms' runs are pooled per case). |
| `identical` | Groups of arm ids given identical material. Each group sits together with the spread between its rates drawn as a band ("N points apart"): what chance alone produced. |
| `baseline` | An arm whose rate draws a labelled dashed reference line, and whose row is marked "baseline". |
| `references` | `[{value, label}]`, rates in 0–1 drawn as labelled dotted lines across every row, such as a decision rule's bar. |
| `sort` | `identity` (default) or `rate`. |
| `pairs` | `[{base, variant, label?, note?}]`, by case: places each variant under its base, marked "↳". |

Limit: pooling weights cases by their valid runs; read `cases` or `tapestry` when cases differ.

### tapestry

Each mark represents one run, in repeat order. Each cell shows passes over valid runs, counts invalid runs separately and distinguishes a combination that never ran. Select a mark to inspect the run. Choose subsets with `arms` and `cases`.

Cases occupy rows by default. With more than eight arms and fewer cases than arms, the reader puts arms on rows. Set `transpose` to `true` for arms or `false` for cases. Named groups (`groups: [{label, cases, note?}]`) always keep cases on rows. Use `pairs` as in `ladder` to place variants beside their bases.

### checks

How often each check held per arm over valid runs, passed over valid runs with a shaded bar.

| Field | Meaning |
| --- | --- |
| `by` | `check` brings each check’s results together across cases. A required check counts only where it decides a pass. If that covers a subset, the label gives the number of cases it applies to out of the total. `case` shows the required checks, judge results and recorded measures for each case, including numeric measures where available. The reader splits by case when the required checks differ, unless you ask for `check`. |
| `arms`, `cases`, `checks` | Subsets; `checks` names the checks to keep. |
| `pairs` | Variants follow their bases. |
| `required` | `false` shows only the recorded measures by case, for a page whose case views already show the required checks and judge. |

Limit: a check that ever records a non-boolean value is left out of the by-check table, and one that records text is left out of the by-case measures too (numbers show there as measures); the drawer shows every value.

### pairwise

Blind pairwise judgments from `trial.py pairwise`. Per pair, one stacked bar for all cases and one per case: the first arm preferred in both orders, ties, the second arm preferred, order-inconsistent pairs and invalid pairs, with the first arm's win rate and interval over decisive pairs only ("no decisive pairs" otherwise). Bar length is the number of pairs on one scale shared by every row, the all-cases row included, so a case with fewer pairs draws a shorter bar; the legend lists only the outcomes present. Field: `pair`, a key such as `"A__B"` (default every pair).

### cost

For each arm, inspect the individual runs, middle half, median and range of each recorded measure. Filled dots show passes and rings show failures. Invalid runs and missing measurements are counted separately. `arms` selects the arms and `measures` selects from `output_tokens`, `input_tokens`, `seconds` (executor time), `commands` and `total_cost_usd`. The table behind the view keeps exact values when the chart uses compact labels.

Compare like with like. If an executor accounts for cache reads or writes separately, the input measure adds them to `input_tokens` and identifies that convention. In this case a difference computed from `input_tokens` alone would use a different denominator. Baseline cost comparisons use the trial’s reference and its recorded per-case differences.

### invalid

Invalid runs grouped by `invalid_reason` (else `status`), each group with the reason in plain words and its remedy (a run whose executor did not finish is run again: into the same directory with the plan unchanged, `trial.py run PLAN --out RUN_DIR --retry-invalid`, or, after a repair that changes an arm or a scenario, which that directory refuses, into a new one, `trial.py run PLAN --out NEW_DIR`; a run whose executor finished is scored again once its check or judge can decide it, such as `trial.py recheck RUN_DIR --rejudge`, never run again; a run under `requires_exposure` that the arm's resources did not reach, or may not have, is reported, not resampled), counts per arm, the opening of the first run's message and a mark per run. The default description gives their share; with none, it says every run finished valid. Frame fields only.

### ledger

Each row opens one run. Search the ledger, filter by outcome, arm or case, sort by a column and save the matching runs in display order. The ledger includes a run number, outcome, case, arm and the cause of failure or invalidity. Repeat number, judgment, time and usage appear where recorded. The [run record](#the-run-drawer) holds the evidence behind a row. This block takes only the common frame fields.

### plan

Look up the recorded plan in tables of arms and cases. These include executor and model settings, required checks, judge questions, pass criteria and follow-up counts where supplied. Use `setup` to compare settings and material, and `cases` for each case’s prompt, follow-ups and results. `plan` takes only the common frame fields.

### setup

Compare what each arm received and what changed between arms. The view brings together settings, texts, repeats, judges and case variants. It distinguishes shared settings from differences and a missing text from an identical one. Where all arms encountered the same follow-up, the added turn is shown with the cases it affects. Select the full difference for unchanged context.

| Field | Meaning |
| --- | --- |
| `arms` | Subset of the trial's arms. |
| `baseline` | The arm whose text is the diff reference, marked "baseline" (default the trial's baseline). |
| `identical` | Groups of arm ids meant to receive identical material. An arm whose every recorded setting matches another's is marked "identical material"; a listed arm that differs is marked "listed as identical but differs in …". |
| `hide` | Setting names to leave out, such as `"base_url"`. |
| `settings` | Arm settings keyed by arm id, in place of the plan's (needs no trial). |
| `judge` | The judge's settings in place of the plan's; `null` shows none. |
| `pairs` | Case variants whose added turns to show: found by content (default `"auto"`), `"off"`, or `[base, variant]` or `{base, variant}` pairs. |

Every recorded setting is shown (executor, model, effort, base URL, command, allowed tools, permission and approval modes, resources, stub skills, digests and any other), `model` as resolved with the plan's `model_spec` on hover, long values folded behind "Show all", and a home-directory prefix anywhere in a value (a command line, a config path) read as `~`. A judge that uses the same model as an arm it scores is flagged "same model" (the plan's judge counts only the arms that record no judge of their own). An arm with no recorded settings says so, and a planned arm that never ran is footnoted. Limits: a text reaches the report only while the run directory still holds content matching its digest, cut at 24,000 characters (marked "cut"); otherwise the view says "not in this report" and names the run directory's `instructions/` or `artifacts/` folder.

### cases

Read each case on its own. The index lets a reader switch cases without scrolling through all their results. Each entry brings together the task and any follow-ups, pass conditions, per-arm counts and the runs behind those counts. The judge’s question and criterion appear when recorded. Required checks, recorded measures and failure causes have separate roles. A run mark opens the full record. Variants identify their base and what changed. Repeating a cases block gives the new copy its own controls.

| Field | Meaning |
| --- | --- |
| `cases`, `arms` | Subsets. `cases` keep the order given (default every case in the plan, then any only the runs name); `arms` keep identity order (default every arm that ran). |
| `groups` | `[{label, cases, note?}]`: headings with their case and passed counts, unless a variant set crosses groups, when the group labels name the variants instead. |
| `pairs` | Use `"auto"` for content-based pairing or `"off"` to keep the cases separate. Supply explicit pairs as `[base, variant]`, `{base, variant, label?, baseLabel?}`, `{base, variants, label?, baseLabel?}` or `{suffix, label?, baseLabel?}`. The `variants` field accepts a list or a map from case ID to label. A suffix matches X with X+suffix. |
| `index` | The overview; on by default with two or more entries. |
| `descriptions` | `{caseId: text}`: each case in plain words, shown as its description in place of the scenario file's own notes; the composition passes the narrative's `story.cases`. |

A shortened preview can open the whole text the report carries. The original run may have recorded only an excerpt. A missing change in the recorded fields leaves open a change in fixtures, setup or check code outside the report.

### failures

Group valid failed runs by cause across cases and arms. One run can contribute to several causes. The view counts failures once in its total and associates each cause with the runs and eligible cases behind it. Open a run to inspect the same explanation as in the ledger. The [invalid](#invalid) view accounts separately for runs without a result.

| Field | Meaning |
| --- | --- |
| `cases`, `arms` | Subsets (default all that ran). |
| `by` | `cause` (default) or `case`: one group per case with its causes beneath, and the cases with no failure named. |
| `reasons` | Reasons quoted per row before the rest fold away (default 1, at most 5). |

### contrast

How far one set of runs' pass rate sits from another's: per row the first rate minus the second in percentage points with a 95% Newcombe interval on a zero-centred axis, the counts of both sides, and a sentence saying whether the interval lies above zero, below it or includes it. With a `threshold` it also says where the interval sits against the bar. Invalid runs are left out of both sides and counted beside them. A row says "uneven case mix" when its sides spread their valid runs over the cases differently (a share more than 10 points apart, or a case with valid runs on one side only), and gets no interval when counts are missing, a side has no valid runs, `k` exceeds `n`, or the two sides share runs. A row tallied from runs of more than one case shows its difference of pooled counts as a hollow square with no interval (runs on one case repeat that case rather than sample new cases); its per-case rows (`by: "case"`) carry the intervals, and the composition asks for them whenever the trial has more than one case. Identical arms add a "Chance alone" group, and their largest gap draws as a band. Name the rows one of three ways:

| Form | Fields | Rows |
| --- | --- | --- |
| Counts | `rows: [{label?, arm?, vs?, note?, k1, n1, k2, n2, invalid1?, invalid2?, identical?, cases?}]`, `independent?` | Each `k1`/`n1` minus `k2`/`n2`; needs no trial; `identical: true` rows are the chance-alone group. A difference gets an interval only where both sides' sampling allows one ([counts written by hand](#counts-written-by-hand)): `cases` is how many cases each side pools. |
| Baseline | `baseline` (an arm or a list; default the trial's), `arms`, `cases` | Each other arm minus the baseline over the cases given (default all), leaving out the baseline's identical copies. |
| Two sets | `a` and `b`, each `{label?, arms? or arm?, cases? or case?}`; or `pair` (a suffix string or `{suffix}`) | `a` minus `b`; with `pair`, each case's variant (case plus suffix) against its base case. |

With no selection or baseline, several arms give every pair (later minus earlier). For a single arm, the view first looks for cases with matching tasks and additional turns in the plan. When that yields no pairs, it can compare names with a common suffix. It identifies that inference so the reader can check it. Other fields: `by` (`arm` or `case`: extra rows per arm under a two-set comparison, or per case under each comparison, each with a chip ("above 0", "below 0" or "includes 0") in place of the sentence; default `none`), `identical`, `threshold` (a share from −1 to 1 such as `0.15`, or `{value, label?}`, drawn as a bar), `sort` (`identity` default, or `difference`), `method` (`false` hides the method note). Limits: no p-values and no winners; the interval covers run-to-run variation on these cases, not cases the trial did not include; pooled rates weight cases by their valid runs.

## General blocks

These need no trial. Where a row takes `arm`, it gets that arm's color, shape and label.

### Counts written by hand

A count you write yourself (`k` of `n` in `ladder`, `contrast`, `intervals` or `trend` rows) carries an interval by the same rule as every count the library tallies: only when its `n` are not repeats pooled over several cases. Nothing in `k` and `n` alone says how they were sampled, so the rule needs one of these, in this order:

- A row naming an arm of the report's trial takes that arm's cases from its valid runs: one case, an interval; several, plain counts “across N cases”.
- `cases` on the row (on a `trend` point): how many cases the count pools. One keeps the interval (one case's repeats); more shows plain counts “across N cases”.
- `independent: true` on the block: every count's `n` are independent samples, such as one per case, so each keeps its interval.

A count with none of these shows its value and “no interval”. An interval you give as `lo` and `hi` is drawn as given. A [`units`](#units) row draws its counts as marks and never carries an interval.

| Block | Fields | Shows |
| --- | --- | --- |
| `text` | `text` (text) | Paragraphs. |
| `callout` | `text` (text), `title` (inside the box), `tone`, `label`, `id` | A boxed statement beside the evidence it qualifies. `tone`: `neutral`, `pass`, `fail`, `invalid`, `warn`, `accent`, or the aliases `note` (accent) and `limit` (warn); `label` replaces the tone's word (Note, Holds, Problem, Not measured, Limit). No `description` or `note`. |
| `list` | `items` (strings or `{text, tone?, detail?}`), `ordered` | A bulleted or numbered list. |
| `facts` | `items: [{label, value, mono?}]` | Label and value pairs; a null value reads "missing", `mono` shows code. |

### table

| Field | Meaning |
| --- | --- |
| `columns` | Header strings. |
| `rows` | Arrays of cells. Each cell can be text, a number, a boolean, null, or `{value, status?, note?, mono?}`. Use `pass`, `fail` or `invalid` to associate a recorded outcome with a cell. Zero stays visible. A dash identifies a missing value. |
| `numeric` | Zero-based column indexes to align as numbers. Numeric columns are also detected from their contents. |
| `rowHeader` | The first column names each row by default. Set `false` when it holds ordinary data. |

The table shows literal values. A link or markup in a cell stays part of the record. Keep identifiers, leading zeros, trailing decimal places and values outside the browser’s exact numeric range as strings. Numeric cells use the parsed number. Column headings keep their case, including units like `mW` and `MW`.

### matrix

Requirements against alternatives. `columns: [{id, label, arm?}]` (`arm: true` shows the arm named by `id`), `rows: [{id, label, detail?}]`, `cells: [{row, column, status?, text?, note?}]`, `status` an outcome or a tone. A missing cell, or one with status `missing`, reads "not established".

### intervals

Values with intervals on one axis, drawn like the ladder. `rows: [{label, arm?, k?, n?, cases?, value?, lo?, hi?, note?}]`, `independent`: `k` and `n` give a rate, with its 95% Wilson interval only where how the count was sampled allows one ([counts written by hand](#counts-written-by-hand)); otherwise `value`, `lo` and `hi` are drawn as given, and a row without a value says so. `percent` (default when every row is a count or a value within 0–1), `domain` (`[min, max]`; default 0–1 for percents, otherwise from 0, or the lowest negative value, to the largest), `unit` (after non-percent numbers), `reference: {value, label}` (a labelled line).

### bars

Use `segments: [{id, label, tone?}]` and `rows: [{label, arm?, values: {segment: number or null}, note?}]`. The default `scale: "count"` compares row totals on one axis. With `scale: "percent"` each row with a positive total spans the same distance. Segments then compare shares, and the total explains the size of the sample. A missing segment is distinct from a recorded zero.

### units

Use `rows: [{label?, arm?, k, n, invalid?, note?}]` for a small sample. Each row counts `k` passes out of `n` valid runs and lists invalid runs separately. Use `unit` for the singular noun each mark represents. The default is “run”. Above 400 marks the view summarizes the row with a bar and counts. Use [intervals](#intervals) to show uncertainty.

### trend

Change across ordered stages. `stages` (strings), `series: [{label, arm?, points: [{stage, k?, n?, cases?, value?, lo?, hi?}]}]`, `percent`, `independent`. Points with counts get a rate, and Wilson whiskers only where how the count was sampled allows one ([counts written by hand](#counts-written-by-hand)); a point without one says why in its tooltip and in the table; a "Values" table lists every point, "missing" where absent. A stage without a value breaks the line; `unit` follows non-percent values. Limit: a series without `arm` borrows an arm color by its position.

### diff

Compare two texts in `a` and `b`, each `{text, label?, arm?, source?}` with nonblank `text`. The view shows line numbers, additions, removals and changed words where the lines can be matched. Open a folded stretch to read the full difference without moving adjacent evidence. Spacing and line endings can matter even when the text looks alike.

### excerpts

Give each message its own entry in `items: [{text, source?, arm?, outcome?, note?}]`. Keep the original string in `text`. The reader formats paragraphs, headings, lists, quotes, fenced code and tables when it recognizes Markdown. A table needs a header and matching delimiter row. A bare answer such as `4|9|18` remains text. Switch to **Source** to inspect the exact message. Labels, notes and the outcome belong outside it.

### diagram

A Mermaid diagram: `source` (required), `title`, `caption`, `config` (Mermaid configuration), `description`, `note`, `id`. It is drawn in the browser by the bundled Mermaid, redrawn when the theme changes; the original source stays readable under "Diagram source", and a source that fails to render says why. The file must embed Mermaid, which `report.py` does whenever a `diagram` block appears. [Mermaid diagrams](../../references/mermaid-diagrams.md) lists what the bundled renderer supports.

## Trial composition

`trialReport(trial, narrative)`, which `report.py --trial` runs, builds a specification from the trial data and an optional narrative. `SECTION_IDS` lists the ids in order; each default section's `id` is the one in the table, so `#cases`, `#failures`, `#invalid` and `#runs` link to them.

| Id | Title | Blocks | Present |
| --- | --- | --- | --- |
| `verdict` | Verdict | `verdict` from the narrative's `decision` and the plan's `decision_rule`, then `figures`: runs, valid, invalid, pass rate (one arm only), arms, cases (base cases, with "+N variants: M versions" beside them), repeats, judge (judges, each with the arms it scored, when arms record judges of their own) | Always; without a `decision` the stamp reads "No decision recorded" and the rule leads, with `mentions` counts for the cases and arms it names (an id of letters only counts when the rule sets it in backticks) and the other cases pooled. A `decision` of your own, even with verdict `none`, gets no automatic counts; give `mentions` yourself. |
| `setup` | What was compared | `setup` with the narrative's `baseline`, `identical` and pairs | Always. `plan` is another id for it. |
| `arms` | Results by arm | `ladder` over all cases (left out when every case is in a variant pair), one for base cases and one for variants when there are pairs, one per `groups` entry; `contrast` "Difference from BASELINE" or "Difference between identical arms" when a baseline or `identical` is set (with `threshold`); with pairs, `contrast` of variants against base cases by arm, and with more than one pair a second, "Each variant against its base case", by pair | Several arms and a valid run. With one arm and variants, titled "Variants against base cases", holding only the variants `contrast`; otherwise absent. |
| `cases` | Case by case | `cases` in variant order, sectioned by `groups` | Always |
| `grid` | Every run | `tapestry`, sectioned by `groups`, variants beside bases | Only when `include` names `grid` and a run is valid; the dossiers already place every run. |
| `failures` | Why runs failed | `failures` | When a valid run failed |
| `checks` | Checks | `checks` | Several arms: a valid run, and runs record boolean checks or judge pass or fail verdicts. One arm: titled "Recorded measures" with `required: false`, when some case records measures beyond its required checks and judge, which its dossier already shows. |
| `pairwise` | Pairwise judgments | `pairwise` | When the trial has pairwise results |
| `cost` | Cost and time | `cost` | When a valid run records a cost measure |
| `invalid` | Invalid runs | `invalid` | When a run is invalid |
| `runs` | Run ledger | `ledger` | Always |

The composition resolves variants once for all views. A verdict you supply in `decision` keeps your own comparison. Standalone `setup` and `cases` use the same [pairing rules](#trial-blocks). For a specific [contrast](#contrast), give it `a` and `b` or a `pair` suffix.

If at least one in five runs is invalid, the verdict replaces any supplied `alert` with the reasons and a link to the invalid runs. Sections with nothing to show are omitted.

Every narrative field but `story` and `readings` is optional ([The story](#the-story)):

| Field | Meaning |
| --- | --- |
| `title` | Report title; default `question`, then the trial's `name`, then "Trial results". |
| `question` | The practical question; the title when there is no `title`, otherwise a meta line. |
| `summary` | Text under the title; default a sentence on the trial's shape: arms, base cases with the case versions named ("2 of them also run with 1 follow-up turn added (6 case versions)"), repeats, runs and judge (each judge with its arms, when arms were judged differently). With a decision rule and none of `title`, `question` and `summary`, it adds that the rule is the only statement of what was tested. |
| `kicker` | Default "Split test: NAME". |
| `decision` | The verdict block's fields except `rule` (always the plan's): `verdict`, `headline`, `detail`, `label`, `checks`, `conditions`, `limits`, `changes`, `mentions`, `pairs`, `alert`. |
| `arms` | `[{id, label?, note?}]` or `{id: {label?, note?}}`; these lead the identity order, other arms follow the plan. Only arms that ran are used. |
| `cases` | `{scenario: label}`. |
| `identical` | Groups of arm ids given identical material, for the ladder's noise band, the `contrast` chance-alone group and the setup marks. |
| `groups` | `[{label, cases, note?}]`: named sets of cases (conditions, variants, rounds), each with its own ladder (with several arms), a heading in the dossiers and its own section of the run grid (when `include` names `grid`). |
| `pairs` | Case variants as `[base, variant]` or `{base, variant, label?}`. Omit this field to use [content and scoring conditions](#trial-blocks). The closest matching base wins. A tie leaves the case unpaired. Use `[]` to disable pairing. |
| `baseline` | The reference arm for the ladder and difference views (default the trial's `baseline`). |
| `threshold` | The difference the decision rule asks for, on the difference view: a share such as `0.15` for +15 points, or `{value, label?}`; drawn only where the difference-from-baseline view appears (several arms and a `baseline`), and otherwise left out without a warning. |
| `include`, `exclude` | Default section ids: `include` keeps only the ones it names (`grid` appears only through `include`), `exclude` drops the ones it names. |
| `sections` | Extra sections, `{title, blocks, …, after?}`, each placed after the section whose id is `after` (a default id or an earlier extra's `id`), else at the end. |
| `append` | `{sectionId: [blocks]}` added to the end of a default section. Blocks appended to a section that is left out do not render; the check warns when `include`, `exclude` or an unnamed `grid` left it out, not when the section has nothing to show. |
| `story`, `readings` | The story and the reading of each section's views, by section id ([The story](#the-story)); both required. |
| `footer` | Closing line; default, when the trial records `generated_at`, "Report data written DATE. Every view is drawn from the data embedded in this file, and each run names its native record." |

The meta lines hold the question (when a title is also given), "Ran" (the date range of the trial's `ran`, the first and last `result.json` times, each placed on its day in UTC by the date rule of a collection member's `date`, and shown as written in any other form; the footer gives when the data were written) and the run directory, with a home-directory prefix shown as `~`. Write the `decision` after applying the plan's rule yourself; the composition carries the rule and the data, never a verdict of its own. [examples/fictional-narrative.json](examples/fictional-narrative.json) shows a complete decision. In JavaScript the result is an ordinary specification whose `sections` can be dropped, reordered or extended before rendering.

## Comparisons of any alternatives

A **comparison** is the general form of the data. Anything chosen between is an *alternative* (a prompt, a sandwich, an ad, a game rule, a research direction that holds approaches of its own), a *case* is any context it was tried in, and a *metric* is anything observed about it: nothing in it assumes agents, runs or pass/fail. `report.py --data comparison.json` or `--csv table.csv` composes a report from it ([composition](#comparison-composition)), the [views](#comparison-views) draw it inside a specification (its `comparison` field), and `report.py --check` checks it ([input checks](#input-checks)). [examples/comparisons/](examples/comparisons/) holds five fictional ones: a two-way lunch choice judged head to head with a decision matrix, nested research directions with two identical copies, ad totals by segment, game-design playtests with rankings and excerpts, and a commute table as CSV.

### Comparison data

| Field | Type | Meaning |
| --- | --- | --- |
| `alternatives` | `[{id, label?, description?, group?, attributes?, content?, note?}]`, required | What is compared; ids are unique. `group` is a path, outermost first (`["Ask people", "Interviews"]`; a string is one level), and a group is named by its full path, so two "Concept 1"s under different directions stay apart. `attributes` are recorded settings (string, number, boolean or null), shown as what differs. `content` is the full text compared, diffed against the baseline's. |
| `metrics` | `[{id, kind, label?, better?, unit?, levels?, primary?, description?, threshold?}]`, required | `kind` is one of the six [below](#metric-kinds). `better`: `higher`, `lower` or `none` (default: nothing is colored good or bad). `levels`: ordinal names, lowest first. `threshold`: a decision bar in the metric's units, a share in 0–1 for binary and count. Mark at most one `primary`: the views' default metric, listed first in the composition. |
| `cases` | `[{id, label?, description?, group?}]` | Contexts, with nested groups (segments, regions, rounds). A case named only by an observation is shown by its id, with a warning when the comparison declares any `cases`. |
| `observations` | `[{alternative, metric, value, case?, n?, unit?, valid?, invalid_reason?, note?, excerpt?, source?, id?}]` | One value each. `n`: the trials behind a count. `unit`: the repeat, rater or session. `excerpt`: a quotation or output behind the value. Only an http(s) `source` becomes a link. |
| `aggregates` | `[{alternative, metric, case?, k?, n?, mean?, sd?, median?, lo?, hi?, counts?, source?, note?}]` | Totals where no per-unit values exist: `k` of `n` (binary and count; wins of decisive judgments for preference), `mean` with `sd` and `n` (numeric and rank), `counts` per level (ordinal). An alternative's aggregates on a metric are read only when it has no observations on it. `lo` and `hi`, an interval the source reported, are drawn as given for binary, count, numeric and rank totals, and labelled so in the method note, when one aggregate stands alone; pooled totals recompute and grouped ones drop it. |
| `preferences` | `[{a, b, winner, case?, metric?, judge?, note?}]` | Head-to-head judgments. `winner` is `a`, `b`, `"tie"`, or `null` when none was reached (unreached, counted apart, never a loss; a winner naming neither is counted the same). `metric` names the criterion judged; a judgment naming none is the overall preference, and also counts toward the comparison's only preference metric, or its primary one. |
| `rankings` | `[{order, case?, metric?, judge?}]` | A full ordering, first place first. It gives each listed alternative a position on the `rank` metric it names (else the only or primary one), and every pair inside it counts as a judgment for the criterion `metric` names, or when it names none for the overall preference and the only or primary preference metric. |
| `baseline`, `identical` | id; `[[id, …]]` | The reference others are read against; groups of alternatives given identical material, whose gap is shown as chance alone. |
| `title`, `question`, `summary`, `decision_rule`, `sources` | text (`decision_rule` a single string); `[{label, href?, note?}]` | Headings, the rule fixed before results (quoted verbatim in the verdict) and where the data came from. |

#### Metric kinds

An observation is invalid, and counted by its reason, when `valid` is false, its value is empty (null, absent or `""`), or its value does not fit the kind (the reason says why: "not a number", "count has no trials (n)", "not one of the levels", …). Every interval is 95%, and the method note in `metric`, `difference` and `hierarchy` names its method; the bootstrap is seeded from the metric and alternative ids, so identical data give identical intervals.

| Kind | An observation's `value` | Summary of one alternative | Difference, first minus second |
| --- | --- | --- | --- |
| `binary` | `true` or `false` (or 1 and 0) | k of n valid, the rate with a Wilson score interval | Difference in rates, Newcombe's hybrid score interval (method 10) |
| `count` | Successes as a whole number, with `n` trials | k of the summed n, Wilson score interval | As binary |
| `numeric` | A number | Mean with a Student t interval, median, sample sd; every value shown (thinned evenly past 240 per alternative) | Difference in means, Welch interval (Welch–Satterthwaite degrees of freedom); difference in medians, percentile bootstrap of 2,000 seeded resamples per side |
| `ordinal` | A level name, or its position from 0 when `levels` is given; without `levels`, numbers are the levels in numeric order | Counts per level and the median level, never a mean of positions | P(a higher) + ½P(tie) − ½ (Vargha and Delaney's A less one half, half of Cliff's delta), percentile bootstrap |
| `rank` | A position, 1 first; or positions from `rankings` | Mean rank with a Student t interval, median, first-place share | Difference in mean rank: paired t within the rankings or `case` and `unit` pairs that placed both (two or more), else Welch |
| `preference` | None: read from `preferences` and `rankings` | Wins, losses and ties; win rate over decisive judgments, Wilson score interval | Net head-to-head share, (a's wins − b's wins) ÷ decisive judgments, interval 2p − 1 from a's Wilson interval |

Values pooled over several cases that each hold repeats (more than one observation, judgment or trial for an alternative in a case, a supplied total counting its `n`, its decisive judgments or its level counts) carry no interval, and neither do differences between them: observations on one case repeat that case rather than sample new cases, so an interval over them all would overstate certainty. The value and the difference still show, said to be pooled over what they pool, worded by the shared builder (`casesWords`) from the evidence itself, so evidence naming no case is said beside the cases ("pooled over 1 case, plus evidence naming no case"), in the judgment and ranking tables too. A difference says what both sides pool: one count when both pool the same, else the cases both have, then what only the first and only the second has ("pooled over 1 case both have; 1 case only the first has; evidence naming no case only the second has"), so it reads the same whichever way round it is taken. Each case keeps its own interval through a case filter, and an interval a source supplied is kept. Values with one observation per case are a sample of cases and keep their interval. A trial drawn through [`fromTrial`](#from-a-trial) keeps each run's case, so its runs pool this way too.

Totals-only numeric and rank data take the t interval from the supplied `mean`, `sd` and `n`; several such aggregates pool exactly; with no `sd` or fewer than two values there is no interval, and a difference says why. Filters (`cases`, `caseGroups`, `groups`, `alternatives`) narrow what a summary reads, and an observation naming no case is left out when `cases` is set. A group pools every observation of its members, so members with more observations weigh more, and groups at one depth are compared as alternatives of their own; judgments between two members of one group are set aside. An alternative with nothing recorded appears with n = 0, never as zero.

A Student’s t interval can extend beyond the limits of a scoring scale. The axis includes the whole interval. A unit such as “points out of 10” describes the observations and does not clip their interval.

#### CSV

`report.py --csv` reads a long table, one observation per row.

| Column | Meaning |
| --- | --- |
| `alternative`, `metric`, `value` | Required. Headers are case-insensitive and a UTF-8 BOM is accepted. |
| `case`, `unit`, `n`, `note`, `excerpt`, `invalid_reason` | The observation's fields. A new `case` is declared by its id. |
| `group` | The alternative's group path separated by `>`, outermost first; one path per alternative. |
| `valid` | true/false, yes/no, pass/fail or 1/0; empty is valid. |
| `source` | Default `FILE row N`: the table's file name and the row. |

A metric's kind comes from `--data` when it defines the metric; the two merge, `--data` supplying what a table cannot (labels, levels, directions, units, cases, the baseline, and every `ordinal`, `rank` or `preference` metric). Otherwise any `n` makes it a count, true/false, yes/no and pass/fail make it binary, and numbers make it numeric. When an ordinal metric lists its levels, a value can be a level name or its whole-number position starting at 0. An exact level name takes precedence, even when it looks like a number. An empty value or `valid` false is an invalid observation. Ambiguous or broken input is refused with an `error:` and a specific `hint:`: values that are only 0 and 1, numbers mixed with true/false words, text values with no levels given, a metric with no values to infer from, `n` on only some rows of a metric, an unknown (with a suggested spelling) or repeated column, a missing required column, a row with the wrong number of cells, an empty alternative or metric, an unreadable `valid` or `n`, one alternative in two groups, and a value its metric's kind cannot read (unless the row is invalid).

### Comparison views

Each view reads the specification's `comparison`, or its own `data` (a comparison; its alternatives take their arm identity), and takes the frame fields `title`, `description`, `note` and `id`. `metric`, `scorecard`, `difference` and `hierarchy` also share these fields; the other four take their own, listed with them.

| Shared field | Meaning |
| --- | --- |
| `metric` | The metric to draw; default the primary one, then the first. |
| `alternatives`, `cases` | Which alternatives (in this order) and cases to read. |
| `groups`, `caseGroups` | Group-path prefixes, outermost first, keeping the alternatives or cases inside them. |
| `baseline` | The reference; default the comparison's. One outside the alternatives shown is said and ignored. |
| `method` | `false` hides the method note: "How these values are computed" in `metric` and `hierarchy`, "How these differences are computed" in `difference`. |

Narrowing by `cases`, `groups` or `caseGroups` is named in an "Only …" line, and an unknown metric, alternative or case is listed in a problem box. When alternatives have data for different cases, an "Unequal cases" line names who lacks what (no data for a case it never ran, no valid result for a case it ran with only invalid observations), since a pooled gap can then come from the case mix; the views do not restrict to the shared cases themselves, so set `cases` for a like-with-like comparison. When they have data for the same cases but weight them differently (a case's share of an alternative's data more than 10 points apart, as the trial view's "uneven case mix" flag), an "Uneven case mix" line names the cases that carry the difference, with each one's share of the alternatives' data, since a pooled gap can then come from the weights alone. Both lines read each summary's own case weights, so they describe exactly the evidence the values were taken from after any filter: each observation (a count's trials), ranking or decisive judgment, a supplied total's `n` or an ordinal total's level counts where the summary reads that total, and evidence naming no case as a group of its own. Evidence names no case when its `case` is missing, null, empty or only spaces: every view reads a case through one function (`caseKey`), so all four forms are one group everywhere; a case filter reads its values the same way, so an empty or blank one selects that group ("Only evidence naming no case"), and the checks warn that an empty or blank case stands for it. That group is weighed beside the cases but never counted as one: every count of cases on a page, the report's Case tile, a value's "across …", an interval method's "pooled over …", these warnings, and a collection's "Cases" line and averages, is worded by one phrase builder (`casesWords`), as in "across 1 case, plus evidence naming no case"; so is every count of cases in a trial's views (a ladder's "across 3 cases", a contrast's, which names each side's count when they differ, the setup, failures, checks and case views). Every comparison view reads the comparison as its summaries do under its filter (`evidenceAs`), so no narrower filter, such as one case's panel, brings in a supplied total the value left out. "Better" or "worse than baseline" appears only when the metric has a direction and the 95% interval for the difference excludes zero. Fewer than five observations mark the n as rough.

#### metric

One metric drawn by its kind: rates with intervals and k of n (binary, count); a dot per numeric value (thinned evenly past 240 per alternative) with the mean, its interval and the median; ordinal levels as one bar split around a centre line with the median level named; mean rank with circles for each position's share; win rates against a 50% line (preference).

| Field | Meaning |
| --- | --- |
| `by` | `alternative` (default); `case`, a panel per case on the pooled rows' scale, which says when no entry names a case and counts those that name none when only some do; `group`, rows nested under pooled groups. |
| `depth` | With `by: "group"`, the group levels to nest; default 1. |
| `sort` | `identity` (default) or `value`: largest headline first (smallest first for `better: "lower"`, and for ranks unless `better: "higher"`), missing last. |
| `threshold` | A number, `{value, label?}`, or `null` to hide the metric's own: a line in the metric's units, not drawn for ordinal. |
| `center` | `mean` (default) or `median` as a numeric headline. |

#### scorecard

Alternatives against metrics: headline value, interval and count in each cell, a level bar for ordinal cells, missing cells said, the baseline marked, a tint with ▲ or ▼ only under the rule above, and group headers spanning their members. It scrolls sideways in its own frame.

| Field | Meaning |
| --- | --- |
| `metrics` | Metric ids in order; default every metric, the primary first. |
| `orient` | `columns` (alternatives across; the default up to 8 alternatives) or `rows`. |
| `center` | `mean` (default) or `median`. |

#### difference

Each alternative minus the baseline (or the pairs named), per metric, with a zero line, a plain reading of whether the interval excludes zero, and the gap between identical alternatives as a hatched band and its own "Chance alone" group.

| Field | Meaning |
| --- | --- |
| `metrics` | Metric ids, a panel each; default the single `metric`. |
| `pairs` | `baseline` (default with a baseline); `all` (every pair, later minus earlier; the default without one); or `[[a, b], …]`, a minus b. |
| `threshold` | A difference worth acting on, in difference units (0.05 is 5 points for rates); drawn only when one metric is shown. |
| `identical` | Groups of identical alternatives; default the comparison's; `false` hides them. |
| `sort` | `identity` (default) or `difference`, largest first. |
| `center` | `median` compares the medians of numeric metrics (a bootstrap interval); default `mean`. |

#### hierarchy

Nested groups as a tree: pooled group rows, members read against their group, and "Between" rows wherever a level holds two or more groups (one group minus another, among the top-level groups and among the groups inside each), all on one scale of their own, centred on zero.

| Field | Meaning |
| --- | --- |
| `depth` | Group levels to show; deeper groups fold into their ancestor; default all. |
| `between` | `false` hides the "Between" rows. |
| `center` | `mean` (default) or `median`. |

#### alternatives

Compare alternative descriptions, groups, attributes and material. Shared details, differences and identical texts are identified separately. The view compares texts with the baseline when present and otherwise uses the first alternative. It flags a claimed identical copy if recorded evidence contradicts the claim.

| Field | Meaning |
| --- | --- |
| `alternatives` | A subset of the comparison's. |
| `baseline` | The alternative whose text is the diff reference, marked "baseline"; default the comparison's. |
| `hide` | Attribute names to leave out. |
| `identical` | Groups of alternatives meant to be identical, in place of the comparison's. |

#### preferences

Head-to-head judgments and rankings: a census (decisive, tied, undecided and unreadable judgments, and the judges by name), a win matrix when two or more alternatives were judged (each cell the row's wins–losses against the column, ties beside, shaded by the row's share of decisive judgments), win rates over decisive judgments with Wilson intervals, rankings as first-place share, mean rank and the spread of positions (a win rate or first-place share pooled over several cases that were each judged more than once shows its count across those cases with no interval, as [summaries](#comparison-data) do), and by-case and by-criterion win-rate tables when several cases or criteria were judged. Undecided and unreadable judgments are counted and left out of the numbers. A ranking that lists fewer than two alternatives, repeats one or names one the comparison lacks is left out of the rankings table alone: its pairs still count in the win matrix and win rates, and its places in rank summaries.

| Field | Meaning |
| --- | --- |
| `metric` | The criterion (a preference metric's id). Omitted: the overall judgments, or the primary or first criterion when only criteria were judged, which a note says. |
| `alternatives`, `cases`, `groups` | Subsets; only judgments between the remaining alternatives count. |

#### decision-matrix

Criteria down, alternatives across: each cell's rating, text and collapsed evidence, "not assessed" where there is none, and a "best" mark on the top rating of a criterion whose ratings differ (the lowest for `better: "lower"`).

| Field | Meaning |
| --- | --- |
| `criteria` | Required. `[{id, label?, weight?, better?, description?, note?, metric?, scores?}]`. `weight` is a number of 0 or more. `better`: `higher` (default; for a measured criterion, its metric's `better`, else `lower` for a rank metric, else `none`), `lower`, or `none` (context only, not in a total). `note` is another word for `description`. `scores` is `{alternative: rating}` (a number, level or text; a boolean reads yes or no; null no rating), a shorter way to write cells. `metric` names a comparison metric: a criterion with it and no cells shows each alternative's measured value (rate, mean, mean rank, win rate or commonest level), marked "measured" and never scaled into a total. The composition derives a missing `id` from `metric`, then `label`, then the position. |
| `cells` | `[{criterion, alternative, rating?, text?, evidence?}]`. `rating` is a number or a level name from `scale.levels`; `evidence` is text or a list, shown collapsed. A cell naming a criterion or alternative the matrix lacks is counted, not shown; a repeat shows the first. |
| `scale` | `{min?, max?, levels?, labels?, note?}`. `levels` name the ratings lowest first from `min` (default 1); `max` defaults to the last level; `labels` are words for ratings as written (`{"1": "poor"}`); `note` closes the block. |
| `alternatives` | Ids or `{id, label}`; default the comparison's, then those the cells name. |

A weighted total appears only when the author gives weights. It sums weight × rating over the weighted criteria, a `lower` rating entering as min + max − rating (which needs `min` and `max`); a criterion with no number for an alternative is skipped, and that total is marked incomplete and not compared with complete ones. The arithmetic is shown per alternative, and a note names the criteria left out (no weight, `none`, measured, or a weight that is not a number of 0 or more).

#### observations

Inspect observations and supplied totals together. A value is read according to the metric’s kind, with its alternative, case, validity and supporting material. Totals are labelled separately from individual observations. Narrow the view with filters and search, then sort the remaining records. See [browser behavior](#browser-behavior).

| Field | Meaning |
| --- | --- |
| `alternatives`, `cases`, `groups` | Subsets; the page's filters narrow further. |
| `metrics`, `metric` | Metric ids to keep; `metric` is shorthand for one. |

### Comparison composition

`comparisonReport(comparison, narrative?)`, which `report.py --data` and `--csv` run, builds a specification. Each section appears only when the data holds its content, in this order (`COMPARISON_SECTION_IDS`).

| Id | Blocks | Present |
| --- | --- | --- |
| `verdict` | `verdict` from the narrative's `decision` and the data's `decision_rule`, then `figures` (alternatives, metrics, cases, valid and invalid observations, judgments) | Always; without a decision the stamp reads "No decision recorded". An alert links to the observations when all are invalid or a fifth or more are. |
| `compared` | `alternatives` | Any alternative. |
| `results` | `scorecard` with several metrics, then a `metric` per metric, the primary first | Any metric. |
| `differences` | `difference` over every metric | A metric and two or more alternatives, with a baseline, identical groups, or exactly two alternatives (first minus second). |
| `groups` | `hierarchy` on the primary metric | Any alternative names a group. |
| `cases` | `metric` with `by: "case"` per metric | More than one case and at least one metric. |
| `judgments` | `preferences` per preference metric with judgments, plus an overall one for judgments that name no metric when no preference metric is the only or primary one (the only block when no preference metric has judgments) | Any judgment or ranking. |
| `decision` | `decision-matrix` from the narrative's `criteria`, `cells` and `scale` | The narrative gives criteria. |
| `observations` | `observations`; titled "Every supplied total" when there are only totals | Any observation or supplied total. |
| `sources` | `list` | The data lists sources. |

The narrative is JSON beside the data; `report.py --skeleton --data …` starts one with every id spelled as recorded.

| Narrative field | Meaning |
| --- | --- |
| `story`, `readings` | As in the [trial composition](#trial-composition); see [The story](#the-story). |
| `title`, `question`, `summary`, `kicker`, `footer` | The page's words. Title: the narrative's `title`, its `question`, the data's `title` or `question`, else "Comparison". Summary: the narrative's, else the data's, else a generated sentence on the data's shape. Kicker: default "Comparison". |
| `decision` | The [verdict block's](#verdict) fields as in the [trial composition](#trial-composition) (`verdict`, `label`, `headline` (required), `detail`, `checks`, `conditions`, `limits`, `changes`, `alert`; `mentions` and `pairs` read trial data). Its `rule` is ignored: the verdict quotes the data's `decision_rule`. |
| `alternatives` | Labels, notes and identity order, as `[{id, label?, note?}]` or `{id: {label?, note?}}`; they win over the data's. |
| `baseline`, `identical` | Used in place of the data's when valid. |
| `criteria`, `cells`, `scale` | The decision matrix, with the fields above. |
| `include`, `exclude`, `sections`, `append` | As in the trial composition: choose sections by id, add `{title, blocks, id?, label?, lead?, after?}` sections (placed after `after`, else last) and append blocks to a section. Other names select a section too: `setup` and `alternatives` (compared), `metrics` (results), `hierarchy` (groups), `preferences` and `pairwise` (judgments), `matrix` (decision), `ledger` and `runs` (observations). |

### From a trial

`fromTrial(trial)` turns `trial.py report` data into a comparison. Arms become alternatives with their recorded settings as `attributes` and instructions as `content`; scenarios become cases; each run observes a primary `passed` yes/no metric (an invalid run stays invalid) with the judge's reason as `note`, the final-output excerpt as `excerpt` and the repeat as `unit`; usage and timing become numeric metrics where lower is better; checks whose values are all booleans or all numbers become `check:<name>` metrics (higher is better only for a check some case requires); the judge's verdict becomes a yes/no metric; pairwise summaries become head-to-head judgments (order-inconsistent and invalid pairs unreached); the plan's baseline and decision rule carry over. `report.py --trial trial.json --general [--narrative narrative.json]` draws a trial through these views, and the narrative is then a comparison narrative, which the page checks against the derived comparison (`--check` cannot, having no Python conversion). The trial composition is the default for trial data: it adds the run drawer, failure reasons, the tapestry and the cost views.

## Collections of reports

A collection holds trials, comparisons and authored specifications in one file. Each member supplies its data once. A reader can open any member or put two beside one another. Keep the shared question and scope in the collection's story and the findings in the individual reports.

### Collection data

`report.py --collection collection.json` reads a JSON object; a member's `trial`, `comparison`, `spec` or `narrative` given as a string is a JSON file named relative to `collection.json` and inside its directory (an absolute path, or one that leaves the directory through `..` or a link, is refused, since the page embeds the file whole), and the page embeds the collection with those files read in (`#av-collection`). In a specification's `collection` field they are the objects themselves.

| Field | Meaning |
| --- | --- |
| `members` | `[Member]`, required: the reports, in reading order. |
| `story`, `readings` | The story of the whole collection (what was being decided overall, the background, how the reports relate) and the reading of each section's views; both required ([The story](#the-story)). |
| `title`, `kicker`, `summary`, `footer` | The page's words; `summary` (text) is the story under the title. Default title "Report collection", kicker "Collection". |
| `themes` | `[{id, label?, summary}]`: groups in reading order, each with its story (text, required): what its reports set out to decide and how they relate. Members without a known theme are listed last under "Other reports". |
| `pairs` | `[{a, b, title?, note?}]`: two members worth reading side by side, such as one question on two model families. |

| Member field | Meaning |
| --- | --- |
| `id` | Required: letters, digits, `_`, `.` or `-`, starting with a letter; links name the member by it (`#report/ID`). |
| `trial`, `comparison` or `spec` | Exactly one: `trial.py report` data, [comparison data](#comparison-data), or a finished [specification](#specification) of any blocks, which opens as written (with the `trial` or `comparison` it carries feeding the collection views, and its first `verdict` block giving its decision). |
| `narrative` | The trial or comparison narrative; the member's full report is its standalone composition of these. A specification needs none and does not use one. |
| `theme` | A theme id. |
| `label`, `title` | A short name for compact views, and a title replacing the narrative's in the collection views. |
| `note` | One line on the member's card, such as what happened after the decision. |
| `follows` | The id of an earlier member this one follows up; the timeline links the two and offers them side by side. |
| `date` | The day the runs began, when the data's own dates (`ran.first`, else `generated_at`) do not say it right; a comparison has no date unless given. A date is a real calendar day written `YYYY-MM-DD` (years 0001 to 9999), alone or followed by `T` or a space and a time: `HH:MM` (hours 00 to 23, minutes 00 to 59), then optionally `:SS` (00 to 59) and a fraction such as `.250`, then optionally `Z` or an offset `+HH:MM` or `-HH:MM` (hours 00 to 23, minutes 00 to 59); a time with no zone is UTC. Any whitespace of the shared set around it is ignored. A day alone is that calendar day, with no time. A day with a time is the instant it names, placed on that instant's day in UTC, which must fall within years 0001 to 9999: `2026-01-01T23:30:00-08:00` is 07:30 UTC on 2 January. Any other value is ignored and the checks say so. The data's own times are read by the same rule, and the timeline (its days, order and shown times), the section it draws, each card's date and both checks read every date by this one rule. |
| `models` | Model names, when the data does not record them (comparisons and specifications; a trial's come from its plan's arms). |

A member's measure is a trial's pass rate (higher is better), or a comparison's primary metric of any kind with its own `better` and `unit`: a rate for yes/no and count metrics, the win share over decisive judgments for preferences, the mean (or median) for numeric metrics, the median level for ordinal ones and the mean rank for rankings. Its setups are a trial's arms, in its narrative's order, or a comparison's alternatives, each with that headline value, its 95% interval and the value in words. A value pooled over more than one case (a trial arm's runs across cases, or a comparison alternative's observations across cases) has no interval, says so in words (“3 of 6 runs passed across 2 cases”), and keeps each case's own value and interval, which a member's exact numbers list case by case. A member's cases are exactly the cases its report's story must describe (`reportCases`), so the story check and the collection never disagree about which cases a report ran: for a trial, those its runs ran, those its pairwise judgments name and any its narrative labels; for a comparison, those it declares and every case any of its evidence names on any metric, whether or not that evidence gave a value (an invalid observation, a tie, a judgment never reached or a supplied total no value reads still names its case); for a specification, those of every source of data it uses, its views' own data included, and those its rows and case labels name. Evidence naming no case names none, and the side-by-side "Cases" line says it beside the cases ("Cases: 1 case in both, plus evidence naming no case"). Its headline values are taken over the cases the headline metric's evidence names, with what names no case weighed as a group of its own and worded so wherever a count, an average or its coverage is stated ("averaged over the 1 case both ran, plus evidence naming no case, each weighted equally"), and values, counts and weights read only the evidence that gives a value. An ordinal measure's levels, where the metric lists none, are inferred from the evidence its values are read from, so a level only an unread total names is never shown. Each setup's value, its words, its interval, its per-case values, its cases and every change are read from one choice of evidence, the comparison's own: an alternative's supplied totals count only where it has no observations (or judgments) on the metric, for each case as for the whole. Every view that sets setups or reports against each other (the tracks of the index, shifts and matchups, the side-by-side view, every change, and the index's sorting) plots, differences and orders a setup's **case-balanced** value instead of its pooled one: its value on each case with a valid result (a rate, a mean, or for an ordinal measure its level shares), averaged with every case weighted equally, so neither a mix of cases nor an invalid run moves it; with one case the two are the same, and where they differ each value's words give both. A change's line on a track runs between the two values the change is taken over (the cases both setups ran), so its direction and length are the stated change's; with no case in common there is no change and no line. A track's scale always holds every value, interval and line end drawn on it. An ordinal change has no size: it is said as the median levels it runs between (“bad” → “ok”) and sorts after every change that has one. Preference and rank values depend on who else took part and are not balanced: in every collection view they are shown with their own counts and nothing more, with no change from a reference, no line, no better-or-worse colour and no sorting against another value; a case's entry counts the decisive judgments (a ranking's pairs among them) or rankings its value rests on, a supplied total as the number it stands for, and a case run with none says what happened there (“no decisive judgments (1 tie)”). Rates and win shares sit on 0–100%; other measures on their own range, shown at the ends of their track. A setup's lane is its model (a comparison alternative's: its group); a change is a setup's value minus its reference's (the narrative's `baseline`, else the data's) in the same lane, so a trial that runs several model families compares each setup only with the reference on its own model. A change is taken over the cases both the setup and its reference have a valid result on, each weighted equally: over one case it is that case's own comparison with a 95% Newcombe interval for rates or Welch for means, over several it has none and lists each case's own change with its interval instead. A change is drawn green where it is for the better and red where it is for the worse by the measure's direction, and grey where the measure names no `better`. A comparison's evidence is counted by kind: observations (valid as the comparison engine reads them, so a missing or malformed value is invalid), judgments, rankings and supplied totals. A trial's cost change is its own `pct_vs_baseline` median for `cost_usd` (the median over cases of the per-case difference in cost per run), used only when it was computed against that reference.

### Collection composition

| Id | Blocks | Present |
| --- | --- | --- |
| `glance` | `figures` (reports, trial runs with valid and invalid, adopted, not adopted, mixed or open, models, recorded cost, dates), then `decisions` | Always |
| `reports` | `reports` | Always |
| `shifts` | `shifts` | A member has a headline value. Titled for pass rates when every such member is a trial, otherwise for each report's own measure. |
| `cost-gain` | `cost-gain` | A change records both a rate difference and a cost difference. |
| `timeline` | `timeline` | Two members have dates, or one follows another. |
| `matchups` | `matchups` | The collection names pairs or follow-ups. |

`COLLECTION_SECTION_IDS` lists them in order. `memberReport(collection, id)` is a member's full report, composed afresh for each call, and `compareReport(collection, a, b)` the side-by-side page of two members, both ordinary specifications. Every composition and view reads the collection as it is when called: the per-member summaries the views share (`collectionModel`) are reused only while the collection, printed again, is unchanged, so an edit made in place to the same object is always read.

### Collection views

Each takes `members` (ids; the views keep that order, themes following their first member) or `themes` (theme ids) to draw a subset, besides the frame's `title`, `description`, `note` and `id`, and each needs the specification's `collection` (without it a notice says so).

| Block | Shows |
| --- | --- |
| `decisions` | See each member’s own decision in the context of its theme. A decision opens its report. |
| `reports` | Browse the report index. `layouts` selects and orders `cards`, `list`, `table` and `matrix`. The first opens initially. The controls apply across layouts. Open a member, inspect individual cases or select two reports to compare. |
| `shifts` | Compare setups on each report’s own scale. Read the labels, uncertainty and case weights alongside the changes. |
| `cost-gain` | Compare the change in cost per run with the change on the report’s measure against the reference on the same model. Read the exact values and intervals in the associated table. |
| `timeline` | Read the studies chronologically, with times in UTC where available. Follow the links between a report and the work it revisits. |
| `matchups` | Open suggested pairs. Provide `pairs` to override the collection’s suggestions. By default its pairs and follow-ups are offered once each. |
| `report-compare` | Two members, `a` and `b` (required): each one's stamp, title, headline and facts; what differs in words (decision, models, measures, setups matched, cases in common, a trial's setups together); when both measure the same thing (the same metric id, kind, direction and unit, and for an ordinal metric the same levels in the same order; every trial measures its pass rate), each matched setup's value in A and in B on one track with B minus A, toned by the measure's direction, and for rates case by case (the cases both ran on which the headline metric has a result; the "Cases" line counts every case each report ran, on any metric). A value pooled over cases moves with its mix of cases alone, so the change is case-balanced (direct standardization): the setup's value on each case both reports ran (a rate, a mean, or for an ordinal measure its level shares), averaged with every case weighted equally, and labelled so ("averaged over the 3 cases both ran, each case weighted equally"), beside each report's own pooled value; an invalid run or an uneven number of repeats then moves nothing. Averaged over several cases it has no interval, since the average pools cases; with one shared case it is that case's own comparison, with a 95% Newcombe interval for rates or Welch for means (where there is none it says why: a spread that is missing, values that never vary, or counts that allow none). When either report ran cases the other did not, or has no valid result on some it ran, it says how many each ran and how many have a valid result, and that the line covers only the cases both have a valid result on; with no case in common, the two values are listed apart and no change is drawn. The scale is drawn to hold every value plotted on it, and each mark's tip gives the value it is drawn at beside the report's own words. Links in the copied verdicts and result views (an alert's link to the invalid runs, a run) open the member's own report at that place. Preference and rank values are never set against another report's: a win share depends on who else was judged and how often, a mean rank on who else was ranked, so each report's values are shown apart in their own words with no connector, difference or coloring. When the reports measure different things, or one thing on different scales, each on its own track with each setup's value listed in its own words (an ordinal track named by its own lowest and highest levels), with what keeps them apart said in words and no connector or difference; median cost per run; each report's own result views (its ladder, scorecard, metric or preference views) side by side; and, behind a disclosure, each decision as its own report's verdict view states it. Setups match by label, then id, then id apart from an ending every id on its side shares (`-gpt` and `-cl`), then reference with reference; the rest are shown as only in A or only in B. |

### The reader

**Open a report.** Select its title or open `#report/ID`. Read the same evidence as in the standalone report. The collection controls let you visit a neighbor or return to the index. A link inside a report keeps its owner. For example, `#report/first/run-3` opens run 3 of `first`, and `#report/first/runs?outcome=fail` selects its failures.

**Compare whole reports.** Select two reports in the index, choose another report while reading one, or follow `#compare/A/B`. Each keeps its own evidence, units and reference. Selecting a third report replaces the older selection.

**Compare any two views.** Pin a view and then a second one anywhere in the same file. Choose **Side by side**. The views can be different kinds, two instances of the same kind or even come from different reports. Pinning a third view replaces the first. Each keeps its own units, sample and scale. Check whether they support a direct comparison before you compare their numbers.

Drag the divider or focus it and use the arrow keys. On narrow screens the second view sits below the first. Press Enter on the divider to give the views equal space. Choose **Swap** to exchange places. You can use the views’ filters while they are together. To inspect a run or follow a link, the reader takes you into the source report. Use **Open in report** to see the evidence in context.

**Share a pair.** Choose **Copy link**. A pair link identifies both views, their source reports and the order shown. It does not save the divider position, filters or scroll position. For a local file, send the HTML file and the part of the link starting with `#pair/`. The recipient can append that fragment to the address of their own copy.

For a reproducible example, assemble [the sample collection](examples/collection.json). Pin a trial’s pass rates, open a different member and pin its comparison of alternatives. The report links still open each source separately. To publish a fixed sequence, put the blocks in the same `sections[].blocks` array. Use `report-compare` when the subject is two entire studies.

## Arm identity and run marks

The reader assigns each arm or alternative a shape and a color in identity order. Eight colors and eight shapes give the first 64 arms distinct combinations. The next set uses hollow marks. Read the label and identifier when comparing across reports, since each member assigns its own identities.

A check marks a pass, a cross marks a failure and a slash marks an invalid run. A cost dot uses the arm’s color and distinguishes pass from failure by fill. The accompanying words give the recorded outcome.

### The run drawer

Select a run mark or a ledger row to open its record. Check the number, case, arm and repeat, then the outcome. A failure explains what did not hold. An invalid result explains why it could not be scored. Inspect the recorded checks, judgment, reply, timings, usage, status and full native record path when available. Previous and next follow the current ledger order when opened there. Copy a link to revisit that run. Escape returns to the evidence that opened it.

### Browser behavior

The generated file includes its inputs, scripts, styles and local assets. Open it directly in a current browser with JavaScript enabled. A page assembled from an older installation carries its own copy of that reader. Rebuild from the same inputs to pick up changes.

| Task | In the reader |
| --- | --- |
| Find a section | Follow the contents or use **Sections** in a narrower window. A section’s link targets its heading. |
| Search | Use **Search**, `/`, Ctrl+K or Command+K. Inside a ledger use the local search to narrow its rows. |
| Read a view | **How to read** explains the display where available. The data control opens the table behind a chart. Open long evidence or a full difference to read it without expanding the report grid. |
| Follow a result | Select a run or a supported summary to see the records behind it. Use Escape to go back. |
| Share a view | Use the link on the view, section or run. Keep the HTML file with the link. `#run-12` opens run 12. `#run-JOB` accepts a URL-encoded job id. |
| Reopen a filtered list | `#runs?outcome=fail&arm=ID&case=ID&q=TEXT` restores trial filters. `#observations?outcome=invalid&arm=ID&case=ID&metric=ID&q=TEXT` applies observation filters. Percent-encode values. |
| Save evidence | The ledger exports filtered runs as CSV in the current order. The report’s JSON export saves the underlying data when available. Keep the original files for reproducibility. |
| Change appearance | Cycle system, light and dark. The reader stores the theme locally when the browser permits. It respects reduced motion. |
| Read a collection | [Open members, compare reports or pin two views](#the-reader). |

## New block types

`AgenticVisuals.registerBlock(type, render)` adds a renderer for a new or existing type. The returned function removes just that registration. The newest remaining registration wins, falling back to the built-in view when present. `blockTypes()` lists available types in lexical order. A type begins with a lowercase letter and uses lowercase letters, digits and hyphens. `render(block, ctx)` returns HTML. Escape data at the point of insertion. `AgenticVisuals.escapeText` accepts text and finite numbers.

| Context | Use |
| --- | --- |
| `ctx.arms` | `tag(id, {id: false}?)`, `glyph(id)`, `label(id)`, `note(id)`, `color(id)` (a CSS color), `shape(id)`, `index(id)`, `ids()` |
| `ctx.trial`, `ctx.runs`, `ctx.runIndex` | The trial and its runs; set `data-run` on a button to `ctx.runIndex.get(run)` to open its record. This index starts at zero. A numbered URL such as `#run-1` starts at one. |
| `ctx.comparison` | The specification's comparison, or undefined |
| `ctx.caseLabels` | Case labels |
| `ctx.uid(base)` | A unique element id |

`AgenticVisuals.blocks.frame(kind, block, bodyHtml)` wraps a body in the shared block frame (title, description, note, id), and `renderBlock(block, ctx)` renders a built-in block inside a new one:

```js
AgenticVisuals.registerBlock("verbatim", (block, ctx) =>
  AgenticVisuals.blocks.frame("verbatim", block,
    `<ul>${block.items.map(i => `<li>${ctx.arms.tag(i.arm)} ${AgenticVisuals.escapeText(i.text)}</li>`).join("")}</ul>`));
```

Register a renderer before the automatic render. [Packaging](PACKAGING.md#custom-compositions) shows how to include an extra script after the library. The page recognizes registered types. The separate Python checker understands built-in types only, so `report.py --check` rejects a custom type. Use the theme’s properties in [src/theme.ts](src/theme.ts), including `--av-ink`, `--av-line`, `--av-pass` and `--av-fail`. Use `ctx.arms.color(id)` for an arm’s current color. `--av-arm-0` through `--av-arm-7` give the eight identity colors. For a label on a solid fill, set `--fill` to its background color and use `class="av-on-fill"`. In browsers with relative color support, the label switches between black and white for contrast. Supply a fallback color in your own stylesheet and check both themes.

## Faithfulness guarantees

- **Invalid is not failure.** Every rate, interval and difference counts valid runs only; invalid runs are counted beside them (ladder chip, tapestry and dossier counts, cost rows, failures opening line, invalid section, ledger filter) and stay visible as marks in the tapestry, dossiers, invalid section and ledger.
- **Uncertainty is drawn.** Rates from counts carry 95% Wilson intervals (counts written by hand only where how they were sampled is known to allow one), differences between rates 95% Newcombe intervals (none when counts are missing, a side has no valid runs, or the sides share runs). Counts pooled over several cases carry none, since runs on one case repeat that case rather than sample new cases: they are shown as plain counts, and each case keeps its own interval; fewer than five valid runs is flagged, identical arms show what chance alone produces, and a pooled difference over an "uneven case mix" says so.
- **Identity order is not rank.** Arms keep their identity order in every view unless you set a sort (a ladder's `sort: "rate"`, a contrast's or `difference` view's `sort: "difference"`, a `metric` view's `sort: "value"`) or the view orders by result: `preferences` in its win-rate and ranking tables, `invalid` in its arm counts.
- **Missing stays missing.** "missing", "not established", "not run", "not recorded", "no valid runs", "no value", "not in this report" and "N missing" replace absent values; nothing becomes a zero or a blank.
- **Order disagreement is reported.** Order-inconsistent and invalid pairs are their own segments, and win rates use decisive pairs only.
- **Cost is per run.** Medians and quartiles describe valid runs. The reader identifies log axes and measures that add cache reads. Differences use the trial’s per-case medians.
- **Checks keep their roles.** Required checks, the judge and directionless measures are separate groups, and a case's pass criteria are stated as `trial.py` applies them.
- **One account of a failure.** The ledger, drawer, marks, dossiers and failures view read one derivation, `failureCause`, so they cannot disagree; a failed run whose data name no cause says so rather than guessing.
- **Comparisons keep their kinds and say their methods.** Every comparison interval is 95%, and the method note in `metric`, `difference` and `hierarchy` names its method, labelling an interval the source reported "as reported by the source"; ordinal levels are counted, never averaged; bootstraps are seeded, so the same data give the same interval; a metric with no `better` is never colored good or bad, and "better" or "worse than baseline" needs an interval that excludes zero.
- **Uneven coverage is said.** Alternatives with data for different cases get an "Unequal cases" note, data naming no case is reported as such rather than drawn as empty panels, an unreached judgment is counted apart from wins and losses, and a missing rating or value reads "not assessed", "no value" or missing, never zero.
- **Settings and texts are as recorded.** `setup` shows the plan's recorded settings and texts, diffs the texts it has, marks a text it lacks or had to cut, and says when arms listed as identical are not.
- **The decision is the author's.** The verdict shows only what the narrative or specification states, with the plan's (or a comparison's `decision_rule`) rule verbatim, and a decision matrix totals only the author's weights over their own ratings, showing the arithmetic; without a decision it says none was recorded and counts only what the rule names. A `threshold` is drawn and described, never decided.
- **Recorded messages retain their source.** The reader formats supported Markdown and shows supplied HTML as text. Use the original string when spacing, punctuation or exact spelling could affect the result.
- **Input problems are listed.** A misspelled field, arm or block type appears in the page's input check, and an unknown block renders a notice instead of vanishing.
- **Every run reaches its record.** The drawer names each run's native record directory, and the CSV carries its path.
- **A collection decides nothing either.** Its views show each report's decision as its narrative wrote it, compare setups only with the reference on the same model, never rank reports by result, and open every report in full with its own evidence.

## What is not offered

- Verdicts, invented scores or weights, composite rankings, significance tests or p-values: the statistics are those named here (for trials, pass rates with Wilson intervals, differences between rates with Newcombe intervals, medians and quartiles, plus the trial's own percent differences; for comparisons, the [methods](#metric-kinds) each view names), and a weighted total appears only from the author's own weights with its arithmetic shown.
- Executable HTML, custom scripts or arbitrary markup in the input data. Use a [registered view](#new-block-types) to add a new component.
- Totals that hide per-run or per-case values.
- Adjustments the data's design might call for: comparison intervals treat observations as independent (apart from paired rank differences) and are not adjusted for several comparisons, and pooled values are not restricted to the shared cases, which the views flag instead.
- Network access, remote fonts, analytics, annotations, accounts or saved reader state beyond the theme choice: filters and links live in the address, and exports are files the reader saves.
- Anything `trial.py report` does not carry: transcripts and events stay in the native record, final outputs are cut at 2,000 characters, texts and descriptions at 24,000, and fixtures, setup and check code are not in the report.
- Rendering without JavaScript: the page draws itself from its embedded data, and without scripts the reader sees only a notice that points to the JSON blocks in the file's source.
