/** How every view explains itself. The library supplies what each kind of view shows and how to read it (READING);
 * the author supplies what it says for this data (a block's read.says, a section's reading). The story opens a report
 * for a reader new to the work, before any result. */
import type { RenderContext } from "./model";
import { esc, stripText } from "./core";
import { icon, inline, prose } from "./ui";

export interface Reading { shows?: string | string[]; how?: string | string[]; says?: string | string[] }
export interface Story {
  /** What a newcomer needs to know first, naming every alternative in plain words. */
  background: string | string[];
  /** What the person deciding wanted, quoted where it was recorded. */
  intent: string | string[];
  /** The questions or theories the work set out to test. */
  questions: string[];
  /** How the decision was to be made, in plain words. */
  rule?: string | string[];
  covers: string | string[];
  notCovered: string | string[];
  /** Each alternative (arm) and each case, by id, in plain words: what it is, why it exists, what it checks. */
  alternatives?: Record<string, string | string[]>;
  cases?: Record<string, string | string[]>;
  glossary?: Array<{ term: string; meaning: string | string[] }>;
}

/** What each kind of view shows and how to read it, in the library's words. label names a view that has no title. */
export const READING: Record<string, { shows: string; how: string; label?: string }> = {
  verdict: { label: "Decision", shows: "The decision the author reached, the rule fixed before the results, and the counts the rule names.", how: "The seal is the author's decision, never the library's. Holds when says what the decision depends on, limits what it does not cover, and would change if what evidence would overturn it. Each check sets what was observed against the threshold the rule fixed." },
  figures: { label: "Headline numbers", shows: "The headline counts.", how: "Invalid runs and observations are counted apart: they are neither passes nor failures, and no rate includes them." },
  ladder: { label: "Pass rates", shows: "Each pass rate over valid runs, with its 95% interval.", how: "The mark is the observed rate and the bar its 95% Wilson interval; rates whose bars overlap heavily are not reliably different. Pooled over several cases, runs repeat each case rather than sample new ones, so a pooled row shows its counts without an interval. Invalid runs are counted beside the rate, never as failures. Identical arms show how far chance alone moves a rate." },
  tapestry: { label: "Every run", shows: "Every run as one mark, by case and arm.", how: "A filled disc with a check passed, an open ring with a cross failed, and a slashed grey disc was invalid: no result, so neither pass nor failure. Select a mark to open that run." },
  checks: { label: "Checks", shows: "How often each check held, over valid runs.", how: "Required checks decide a run's pass; recorded measures never do, whatever their value. Each cell is the share of valid runs in which the check held, with its counts; a dash means the check was not recorded there." },
  pairwise: { label: "Pairwise judgments", shows: "Head-to-head judgments of matched runs, each pair judged in both orders.", how: "A pair counts as a win only when the judge chose the same run in both orders. Ties, inconsistent pairs and invalid pairs are counted apart, and the win rate is taken over decisive pairs with its 95% interval." },
  cost: { label: "Cost and time", shows: "Usage and time for every valid run, as each executor reported it.", how: "Each dot is one run and the tick its arm's median; nothing is averaged away and outliers stay on the scale. Executors report different fields, so compare like with like." },
  invalid: { label: "Invalid runs", shows: "Runs that produced no valid result, by reason.", how: "An invalid run is neither a pass nor a failure: it is left out of every rate. Each reason says what happened and what would fix it." },
  ledger: { label: "Run ledger", shows: "Every run, one row each.", how: "Filter by outcome, arm or case, search any text and sort any column. The address keeps the view, so a link opens it as you see it. Select a row for the run's full record; the CSV exports the rows in view." },
  plan: { label: "Plan", shows: "The trial's plan as recorded: arms, cases and judge.", how: "Settings appear exactly as the plan recorded them." },
  setup: { label: "Setup", shows: "What each arm was given, what they share and how they differ.", how: "Settings every arm shares are listed once; differences are set side by side and instruction texts compared word by word. Arms called identical are checked against their recorded settings, and a judge that shares a model with an arm it scores is flagged." },
  cases: { label: "Cases", shows: "Each case: what it asked, what counted as a pass, and how it went.", how: "Prompts and follow-ups are verbatim. Each arm's counts are passes over valid runs, with invalid runs beside them; select a run for its record. A variant is set against its base case." },
  failures: { label: "Failures", shows: "Why runs failed, grouped by cause.", how: "A run fails when a required check does not hold or the judge rules it failed. Each group names the check or the judge's reason and lists the runs behind it." },
  contrast: { label: "Differences", shows: "Differences between pass rates, with 95% intervals.", how: "Each bar is the first rate minus the second, in percentage points, with a 95% Newcombe interval. A difference whose interval crosses zero cannot be told apart from no difference. A dashed line marks the threshold the rule asks for; identical arms show how far chance alone moves a difference." },
  text: { label: "Text", shows: "", how: "" },
  callout: { label: "Note", shows: "", how: "" },
  list: { label: "List", shows: "", how: "" },
  facts: { label: "Facts", shows: "", how: "" },
  table: { label: "Table", shows: "Values as supplied.", how: "Numbers align on their digits. A dash means nothing was recorded; a status mark repeats its meaning in words." },
  matrix: { label: "Requirements", shows: "Each requirement against each alternative.", how: "Each cell says in words and with a mark whether the requirement is met; color only repeats it. A dash means not assessed." },
  intervals: { label: "Intervals", shows: "Values with their 95% intervals.", how: "The mark is the estimate and the bar its interval. Where counts are given the interval is Wilson's; rows pooled over several cases show counts with no interval." },
  bars: { label: "Parts of a whole", shows: "Each row split into its parts.", how: "Parts follow the legend's order and each carries its count; the table holds every value." },
  units: { label: "Counts", shows: "Small samples as counts, one square per run.", how: "A filled square passed, an open square failed and a slashed square was invalid. With few runs the count says more than a rate." },
  trend: { label: "Change across stages", shows: "How values changed from stage to stage.", how: "Each line joins one series across the stages, with 95% intervals where counts are given. Stages are in the order given, not on a time scale." },
  excerpts: { label: "Excerpts", shows: "Recorded text, verbatim, with its outcome.", how: "Markdown is rendered by default and Source shows the exact text; copying always copies the exact text." },
  diff: { label: "Text difference", shows: "Two texts compared line by line and word by word.", how: "Removed words are struck through and added words underlined; unchanged stretches fold away and open in place." },
  diagram: { label: "Diagram", shows: "A diagram drawn from its source.", how: "The source is kept with the drawing, readable and copyable." },
  scorecard: { label: "Scorecard", shows: "Every alternative on every metric.", how: "Each cell holds the metric's value and its interval. Color marks better or worse only where the metric names a direction and the difference from the reference excludes zero. Rows follow the given order, not a ranking." },
  metric: { label: "Metric", shows: "One metric for each alternative, with its uncertainty.", how: "Rates use Wilson intervals, means t intervals and medians a seeded bootstrap; the method is named with the chart. Ordinal levels are shown as distributions and never averaged. Invalid observations are counted beside each value." },
  difference: { label: "Differences", shows: "Differences between alternatives, metric by metric.", how: "Left of zero is lower and right of zero higher, with a 95% interval and its method named. Better or worse is said only where the metric names a direction and the interval excludes zero." },
  hierarchy: { label: "Groups", shows: "Alternatives inside their groups, pooled at every level.", how: "A group's value pools its members' evidence; read each member against its group and groups against each other." },
  alternatives: { label: "Alternatives", shows: "What each alternative is, what they share and how they differ.", how: "Shared attributes are listed once and differing ones set side by side; content texts are compared word by word against the reference." },
  preferences: { label: "Head to head", shows: "Who beat whom in head-to-head judgments.", how: "Each cell is how often the row's alternative beat the column's, over decisive judgments; ties sit beside the wins and unreached judgments are counted apart. First-place shares come from rankings." },
  "decision-matrix": { label: "Decision matrix", shows: "How each alternative meets the author's criteria.", how: "Ratings and weights are the author's. A weighted total appears only where weights are given, with its arithmetic shown; a total missing a criterion is marked incomplete." },
  observations: { label: "Observations", shows: "Every observation, one row each.", how: "Filter by alternative, metric or case and search any text; an invalid observation says why it has no value. The address keeps the view." },
  decisions: { label: "Decisions", shows: "What each report decided, grouped by theme.", how: "Each seal is that report's own decision; the collection decides nothing. Select one to open its report." },
  reports: { label: "Reports", shows: "Every report in the collection.", how: "Filter by decision, theme or model, search, sort, and switch layouts. Open a report to read it in full, or choose two to set side by side." },
  shifts: { label: "Shifts", shows: "Every setup each report tried, each on its report's own measure.", how: "A ring marks each report's reference setup and the line from it how far each change moved the result, taken on the same model. Reports with different measures never share a scale." },
  "cost-gain": { label: "Cost against gain", shows: "Each change's gain against its cost.", how: "Up is a higher result than the reference and right a higher cost per run, both taken against the reference on the same model. Up is better only where the measure names higher as better, and worse where it names lower; the vertical axis says which, and a measure with no direction is neither." },
  timeline: { label: "Timeline", shows: "The reports in the order they ran.", how: "Each follow-up is linked to the report it followed." },
  matchups: { label: "Side by side", shows: "Pairs of reports worth reading together.", how: "Open a pair to see both decisions and their setups side by side, on one scale only where both measure the same thing." },
  "report-compare": { label: "Two reports", shows: "Two reports side by side, and what differs between them.", how: "Each decision is shown as its report states it. Where both measure the same thing, matched setups are compared over the cases both ran, each weighted equally; otherwise each keeps its own scale and nothing is subtracted." },
};

const parts = (v: unknown): string[] => (Array.isArray(v) ? v : [v]).filter((x): x is string => typeof x === "string" && !!stripText(x));
const said = (v: unknown): boolean => parts(v).length > 0;

/** A view's reading: what it shows, what it says for this data, and how to read it. */
export function readHtml(kind: string, read: Reading | undefined): string {
  const base = READING[kind] || { shows: "", how: "" };
  const shows = said(read?.shows) ? parts(read!.shows).map(inline).join(" ") : base.shows ? esc(base.shows) : "";
  const how = said(read?.how) ? prose(read!.how, "av-prose av-prose--sm") : base.how ? '<p>' + esc(base.how) + '</p>' : "";
  const says = said(read?.says) ? prose(read!.says, "av-prose") : "";
  if (!shows && !how && !says) return "";
  return '<div class="av-read">' + (shows ? '<p class="av-read-shows">' + shows + '</p>' : "") + (says ? '<div class="av-says"><span class="av-says-tag">' + icon("spark") + 'What it says</span>' + says + '</div>' : "") + (how ? '<div class="av-read-how"><span class="av-read-tag">' + icon("book") + 'How to read it</span>' + how + '</div>' : "") + '</div>';
}

function listOrProse(v: unknown, cls: string, mark: "check" | "x" | ""): string {
  const ps = parts(v);
  if (!ps.length) return "";
  if (ps.length === 1 && !mark) return prose(ps[0]);
  return '<ul class="' + cls + '">' + ps.map(p => '<li>' + (mark ? '<span class="av-li-mark av-li-mark--' + mark + '">' + icon(mark) + '</span>' : "") + '<div>' + prose(p, "av-prose av-prose--tight") + '</div></li>').join("") + '</ul>';
}

/** The story a report opens with: background, the decider's intent, the questions, how the decision was to be made,
 * what the work covers and leaves out, each alternative and case in plain words, and the words it uses. */
export function storyHtml(story: Story, ctx: RenderContext): string {
  if (!story || typeof story !== "object") return "";
  const bg = parts(story.background), intent = parts(story.intent), qs = parts(story.questions);
  const alts = story.alternatives && typeof story.alternatives === "object" ? Object.keys(story.alternatives).filter(k => !k.startsWith("$") && said(story.alternatives![k])) : [];
  const cases = story.cases && typeof story.cases === "object" ? Object.keys(story.cases).filter(k => !k.startsWith("$") && said(story.cases![k])) : [];
  const gloss = Array.isArray(story.glossary) ? story.glossary.filter(g => g && typeof g === "object" && typeof g.term === "string" && stripText(g.term) && said(g.meaning)) : [];
  const caseName = (id: string) => ctx.caseLabels[id] || ctx.comparison?.cases?.find(c => c && c.id === id)?.label || id;
  const block = (cls: string, eyebrow: string, iconName: string, body: string) => body ? '<div class="av-story-part ' + cls + '"><p class="av-eyebrow">' + icon(iconName) + esc(eyebrow) + '</p>' + body + '</div>' : "";
  const out = [
    bg.length ? '<div class="av-story-part av-story-bg"><p class="av-eyebrow">' + icon("book") + 'Background</p>' + prose(bg, "av-prose av-prose--lede") + '</div>' : "",
    intent.length ? '<figure class="av-story-part av-story-intent"><span class="av-story-quote" aria-hidden="true">' + icon("quote") + '</span><blockquote>' + prose(intent, "av-prose") + '</blockquote><figcaption>What the person deciding wanted</figcaption></figure>' : "",
    qs.length ? block("av-story-questions", qs.length === 1 ? "The question" : "The questions", "target", '<ol class="av-qlist">' + qs.map((q, i) => '<li><span class="av-qnum av-num">' + (i + 1) + '</span><div>' + prose(q, "av-prose av-prose--tight") + '</div></li>').join("") + '</ol>') : "",
    said(story.rule) ? '<div class="av-story-part av-story-rule"><p class="av-eyebrow">' + icon("lock") + 'How the decision was to be made</p>' + prose(story.rule) + '</div>' : "",
    said(story.covers) || said(story.notCovered) ? '<div class="av-story-part av-story-scope"><div class="av-scope av-scope--in"><p class="av-eyebrow">' + icon("check") + 'What this covers</p>' + listOrProse(story.covers, "av-scope-list", "check") + '</div><div class="av-scope av-scope--out"><p class="av-eyebrow">' + icon("x") + 'What it does not cover</p>' + listOrProse(story.notCovered, "av-scope-list", "x") + '</div></div>' : "",
    alts.length ? block("av-story-alts", alts.length === 1 ? "The alternative" : "The alternatives", "layers", '<dl class="av-deflist">' + alts.map(id => '<div class="av-def" data-arm="' + esc(id) + '"><dt>' + ctx.arms.tag(id) + '</dt><dd>' + prose(story.alternatives![id], "av-prose av-prose--tight") + '</dd></div>').join("") + '</dl>') : "",
    cases.length ? block("av-story-cases", cases.length === 1 ? "The case" : "The cases", "file", '<dl class="av-deflist av-deflist--cases">' + cases.map(id => '<div class="av-def"><dt><span class="av-case-name">' + esc(caseName(id)) + '</span>' + (caseName(id) !== id ? '<code class="av-case-id">' + esc(id) + '</code>' : "") + '</dt><dd>' + prose(story.cases![id], "av-prose av-prose--tight") + '</dd></div>').join("") + '</dl>') : "",
    gloss.length ? block("av-story-glossary", "Words used here", "hash", '<dl class="av-gloss">' + gloss.map(g => '<div><dt>' + esc(g.term) + '</dt><dd>' + prose(g.meaning, "av-prose av-prose--tight") + '</dd></div>').join("") + '</dl>') : "",
  ].filter(Boolean);
  return out.length ? '<div class="av-story">' + out.join("") + '</div>' : "";
}
