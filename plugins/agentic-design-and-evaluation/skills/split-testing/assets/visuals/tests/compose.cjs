// The reader-first composition follows the trial's shape: one arm, case
// variants, all-invalid runs, a baseline or identical arms. The trial views it
// composes say why runs failed, group checks by case, quote the decision rule
// whole with the counts it names, and explain invalid reasons in plain words.
// Every new text field stays escaped.
"use strict";
const fs = require("node:fs");
const path = require("node:path");
const H = require("./harness.cjs");
const F = require("./fixtures.cjs");
const { test } = H;

const V = H.loadVisuals();
const example = JSON.parse(fs.readFileSync(path.join(H.VISUALS, "examples", "fictional-trial.json"), "utf8"));
const exampleNarrative = JSON.parse(fs.readFileSync(path.join(H.VISUALS, "examples", "fictional-narrative.json"), "utf8"));
const ids = spec => spec.sections.map(s => s.id);
const section = (spec, id) => spec.sections.find(s => s.id === id);
const render = (block, trial, extra = {}) => V.renderBlock(block, V.createContext({ trial, ...extra }, extra.cases || {}));
const FOLLOW = "Before you finish, review your work.";

/** A trial whose cases ran as written and again with one follow-up turn, like
 * X and X-review2: same prompt, judge and required checks. */
function variantTrial(grid, extra) {
  const data = F.gridTrial(grid, extra);
  const scenario = name => {
    const base = name.replace(/-v$/, "");
    return { name, prompt: `Prompt for ${base}.`, followups: name.endsWith("-v") ? [FOLLOW] : [], judge: { question: "Q?", pass_when: "the reply is plain" }, required: ["done"] };
  };
  data.plan.scenarios = data.plan.scenarios.map(s => scenario(s.name));
  return data;
}

// ------------------------------------------------------------------ order and shape

test("the default order reads verdict, setup, results, cases, failures, then the detail", () => {
  H.equal(H.plain(ids(V.trialReport(example, exampleNarrative))), ["verdict", "setup", "arms", "cases", "failures", "checks", "pairwise", "cost", "invalid", "runs"], "section ids");
  H.equal(H.plain(V.trialReport(example).sections.map(s => s.title)).slice(0, 5), ["Verdict", "What was compared", "Results by arm", "Case by case", "Why runs failed"], "section titles");
  H.equal(H.plain(V.SECTION_IDS), ["verdict", "setup", "arms", "cases", "grid", "failures", "checks", "pairwise", "cost", "invalid", "runs"], "every section id, the run grid included");
});

test("the run grid repeats the case dossiers, so it is drawn only when include names it", () => {
  H.ok(!ids(V.trialReport(example)).includes("grid"), "a run grid by default");
  H.equal(H.plain(ids(V.trialReport(example, { include: ["cases", "grid"] }))), ["cases", "grid"], "the grid when include names it");
  H.ok(!ids(V.trialReport(example, { exclude: ["grid"] })).includes("grid"), "exclude still accepts the id");
});

test("a narrative threshold reaches the difference from the baseline", () => {
  const spec = V.trialReport(example, exampleNarrative);
  const contrast = section(spec, "arms").blocks.find(b => b.type === "contrast");
  H.equal(H.plain(contrast.threshold), exampleNarrative.threshold, "the threshold");
  const html = H.frame(V.renderReport(spec), "contrast");
  // Pooled over four cases, by hand: checklist 20 of 23 minus current 14 of 24 is +29 points, worked-example 15 of 22
  // minus 14 of 24 is +10; neither has an interval, and each case's own row (two arms by four cases) carries the bar.
  const words = H.text(html);
  H.includes(words, "+29 pts no interval: pooled over 4 cases 20/23 vs 14/24", "checklist against current");
  H.includes(words, "+10 pts no interval: pooled over 4 cases 15/22 vs 14/24", "worked example against current");
  H.includes(words, "short of +15 pts", "the interval below the bar");
  const marks = H.cards(html).filter(c => c.title === exampleNarrative.threshold.label);
  H.equal(marks.length, 10, "threshold on both comparisons and their eight cases, excluding chance alone");
});

test("the section explanations sit in leads", () => {
  const spec = V.trialReport(example, exampleNarrative);
  const runs = section(spec, "runs");
  H.includes(runs.lead, "Every run, filterable.", "the ledger's lead");
  H.equal(runs.blocks[0].description, "", "no second copy inside the panel");
  H.includes(section(spec, "cases").lead, "What each case asked, what counted as a pass, and how it went", "the cases lead");
});

test("the composed blocks carry the inputs the new views read", () => {
  const spec = V.trialReport(example, exampleNarrative);
  const setup = section(spec, "setup").blocks[0], cases = section(spec, "cases").blocks[0], failures = section(spec, "failures").blocks[0];
  H.equal(H.plain(setup), { type: "setup", arms: ["current", "current-copy", "checklist", "worked-example"], baseline: "current", identical: [["current", "current-copy"]], pairs: "off" }, "setup input");
  H.equal(H.plain([cases.type, cases.cases, cases.arms, cases.pairs]), ["cases", ["label-a-photo", "summarize-minutes", "reply-to-complaint", "explain-a-chart"], setup.arms, "off"], "cases input");
  H.equal(H.plain([failures.type, failures.cases, failures.arms]), ["failures", cases.cases, setup.arms], "failures input");
});

test("a single-arm trial skips the one-row arm ladder and puts its counts in the figures", () => {
  const spec = V.trialReport(F.gridTrial({ only: { c1: "PPF", c2: "PFF" } }));
  H.ok(!ids(spec).includes("arms"), `an arms section for one arm: ${ids(spec)}`);
  const figures = section(spec, "verdict").blocks[1].items;
  // 2 of 3 on c1 and 1 of 3 on c2: 3 of 6 runs across two cases, with no pooled rate or interval.
  const runs = figures.find(i => i.label === "Runs passed");
  H.ok(runs && runs.value === "3 of 6" && /across 2 cases/.test(runs.note), `runs passed figure ${JSON.stringify(runs)}`);
  H.ok(!figures.some(i => i.label === "Pass rate"), "a pooled pass rate figure");
  H.ok(!V.trialReport(F.gridTrial({ a: { c: "PF" }, b: { c: "PP" } })).sections[0].blocks[1].items.some(i => i.label === "Pass rate"), "a pooled pass rate across arms");
});

test("a contrast appears only with a baseline or identical arms", () => {
  const two = F.gridTrial({ a: { c: "PPF" }, b: { c: "PFF" } });
  const types = spec => section(spec, "arms").blocks.map(b => b.type);
  H.equal(H.plain(types(V.trialReport(two))), ["ladder"], "no baseline, no identical arms");
  const withBase = V.trialReport(two, { baseline: "a" });
  H.equal(H.plain(types(withBase)), ["ladder", "contrast"], "with a baseline");
  H.equal(section(withBase, "arms").blocks[1].baseline, "a", "the contrast's baseline");
  H.equal(H.plain(types(V.trialReport(two, { identical: [["a", "b"]] }))), ["ladder", "contrast"], "with identical arms");
  H.equal(H.plain(types(V.trialReport(two, { baseline: "nope" }))), ["ladder"], "a baseline that is not an arm is not used");
});

test("failures and invalid sections appear only when there is something to explain", () => {
  H.ok(!ids(V.trialReport(F.gridTrial({ a: { c: "PP" }, b: { c: "PP" } }))).includes("failures"), "a failures section without failures");
  H.ok(ids(V.trialReport(F.gridTrial({ a: { c: "PF" }, b: { c: "PP" } }))).includes("failures"), "no failures section with a failure");
  H.ok(!ids(V.trialReport(F.gridTrial({ a: { c: "PP" }, b: { c: "PP" } }))).includes("invalid"), "an invalid section without invalid runs");
  H.ok(ids(V.trialReport(F.gridTrial({ a: { c: "P-" }, b: { c: "PP" } }))).includes("invalid"), "no invalid section with an invalid run");
});

test("when no run is valid, the report says so first and drops the views that would draw nothing", () => {
  const data = F.gridTrial({ a: { c1: "--" }, b: { c1: "-" } }, run => ({ invalid_reason: "judge-missing", seconds: 0.1, usage: {} }));
  const spec = V.trialReport(data);
  H.equal(H.plain(ids(spec)), ["verdict", "setup", "cases", "invalid", "runs"], "section ids");
  const verdict = section(spec, "verdict").blocks[0];
  H.includes(verdict.headline, "No run produced a valid result", "the headline");
  H.includes(verdict.alert.text, "All 3 runs are invalid (`judge-missing` ×3)", "the count and the breakdown by reason");
  const one = section(V.trialReport(F.gridTrial({ a: { c1: "-" } }, () => ({ invalid_reason: "timeout" }))), "verdict").blocks[0];
  H.includes(one.alert.text, "The only run is invalid (`timeout` ×1)", "the alert for a single run");
  H.equal(verdict.alert.href, "#invalid", "the link to the invalid runs");
  const html = V.renderReport(spec);
  H.includes(html, '<a href="#invalid">', "the rendered link");
  H.ok(!V.trialReport(data, { exclude: ["invalid"] }).sections[0].blocks[0].alert.href, "a link to an excluded section");
});

test("the decision at the top of the page carries its verdict's warning, and only when there is one", () => {
  const decision = { verdict: "adopt", headline: "Order linen again." };
  const slip = data => {
    const html = V.renderReport(V.trialReport(data, { decision }));
    H.equal(H.sectionIds(html)[0], "verdict", "the decision leads");
    return H.frame(html, "verdict");
  };
  const none = slip(F.gridTrial({ a: { c1: "-" } }, () => ({ invalid_reason: "timeout" })));
  H.includes(none, "Order linen again.", "the decision");
  H.includes(none, "The only run is invalid", "the warning beside it");
  H.includes(none, 'href="#invalid"', "the warning's link to the invalid runs");
  H.includes(slip(F.gridTrial({ a: { c: "PF--" }, b: { c: "PPPP" } })), "2 of 8 runs produced no valid result", "the warning for a large share");
  H.excludes(slip(F.gridTrial({ a: { c: "PFPF" }, b: { c: "PPP-" } })), "produced no valid result", "a warning for one invalid run in eight");
});

test("a large share of invalid runs is flagged under the verdict", () => {
  const spec = V.trialReport(F.gridTrial({ a: { c: "PF--" }, b: { c: "PPPP" } }));
  H.includes(section(spec, "verdict").blocks[0].alert.text, "2 of 8 runs produced no valid result", "the alert");
  H.ok(!section(V.trialReport(F.gridTrial({ a: { c: "PFPF" }, b: { c: "PPP-" } })), "verdict").blocks[0].alert, "an alert for one invalid run in eight");
});

test("the masthead says what ran, with a repeat range, a judge and a shortened home path", () => {
  const data = F.gridTrial({ a: { c1: "PP", c2: "PPP" }, b: { c1: "PP", c2: "PP" } });
  data.plan.judge = { executor: "host", model: "judge-model", effort: "high" };
  data.run_directory = "/home/someone/.cache/agent-trials/x";
  const spec = V.trialReport(data);
  H.equal(spec.summary, "2 arms (a, b) on 2 cases, 2–3 repeats each: 9 runs, judged by judge-model at high effort (host).", "summary");
  H.equal(H.plain(spec.meta), [{ label: "Run directory", value: "~/.cache/agent-trials/x" }], "meta");
  H.equal(section(spec, "verdict").blocks[1].items.find(i => i.label === "Repeats").value, "×2–3", "repeats figure");
  H.equal(V.trialReport({ ...data, run_directory: "/Users/someone" }).meta[0].value, "~", "a bare home directory");
  H.equal(V.trialReport({ ...data, run_directory: "/srv/trials/x" }).meta[0].value, "/srv/trials/x", "a path outside a home directory");
  H.equal(V.trialReport(data, { summary: "Narrative." }).summary, "Narrative.", "the narrative's summary wins");
});

test("the masthead and the verdict figures say which judge scored which arms when arms name judges of their own", () => {
  const judged = (own, planJudge) => {
    const data = F.gridTrial({ a: { c: "PP" }, b: { c: "PP" }, x: { c: "PP" } });
    for (const [arm, judge] of Object.entries(own)) data.plan.arms[arm].judge = judge;
    if (planJudge) data.plan.judge = planJudge;
    return V.trialReport(data);
  };
  const figures = spec => H.plain(section(spec, "verdict").blocks[1].items.filter(i => /^Judges?$/.test(i.label)));
  const one = { executor: "launcher", model: "judge-one", effort: "high" }, two = { executor: "host", model: "judge-two" };
  // two judges between three arms: each is named with the arms it scored, in arm order
  const split = judged({ a: one, b: one, x: two });
  H.equal(split.summary, "3 arms (a, b, x) on 1 case, 2 repeats each: 6 runs, judged by judge-one at high effort (launcher) for a, b; judge-two (host) for x.", "summary");
  H.equal(figures(split), [{ value: "2 judges", label: "Judges", note: "judge-one for a, b · judge-two for x" }], "figure");
  // the plan's judge scores the arms that name none: it is not described as the judge of them all
  const mixed = judged({ x: two }, one);
  H.equal(mixed.summary, "3 arms (a, b, x) on 1 case, 2 repeats each: 6 runs, judged by judge-one at high effort (launcher) for a, b; judge-two (host) for x.", "the plan's judge and an arm's");
  // a judge named for only some arms scored only those; the others had none
  const partial = judged({ a: two });
  H.equal(partial.summary, "3 arms (a, b, x) on 1 case, 2 repeats each: 6 runs, judged by judge-two (host) for a.", "a judge of one arm");
  H.equal(figures(partial), [{ value: "judge-two", label: "Judge", note: "for a" }], "its figure");
  // one judge for every arm reads as it always has, whether the plan names it or each arm does
  const same = judged({ a: one, b: one, x: one });
  for (const spec of [same, judged({}, one)]) {
    H.equal(spec.summary, "3 arms (a, b, x) on 1 case, 2 repeats each: 6 runs, judged by judge-one at high effort (launcher).", "one judge");
    H.equal(figures(spec), [{ value: "judge-one", label: "Judge", note: "launcher · high effort" }], "its figure");
  }
  H.ok(!/judged by/.test(judged({}).summary), "no judge named");
  // judges that read alike but were asked at different endpoints are two judges, numbered, never one merged judge
  const at = base_url => Object.assign({}, one, { base_url });
  const endpoints = judged({ a: at("http://one-a.invalid"), b: at("http://one-a.invalid"), x: at("http://one-b.invalid") });
  H.equal(endpoints.summary, "3 arms (a, b, x) on 1 case, 2 repeats each: 6 runs, judged by judge-one at high effort (launcher), endpoint 1 for a, b; judge-one at high effort (launcher), endpoint 2 for x.", "two endpoints");
  H.equal(figures(endpoints), [{ value: "2 judges", label: "Judges", note: "judge-one at high effort (launcher), endpoint 1 for a, b · judge-one at high effort (launcher), endpoint 2 for x" }], "their figure");
  // one model at two efforts: the figure names each in full, since the model alone would not tell them apart
  const efforts = judged({ a: one, b: one, x: Object.assign({}, one, { effort: "low" }) });
  H.equal(figures(efforts), [{ value: "2 judges", label: "Judges", note: "judge-one at high effort (launcher) for a, b · judge-one at low effort (launcher) for x" }], "two efforts");
});

test("run dates and the data's date reach the masthead and footer when the report records them", () => {
  const data = { ...F.gridTrial({ a: { c: "P" } }), ran: { first: "2026-10-04T09:00:00Z", last: "2026-10-05T18:00:00Z" }, generated_at: "2026-10-05T19:00:00Z" };
  const spec = V.trialReport(data);
  H.equal(H.plain(spec.meta.find(m => m.label === "Ran")), { label: "Ran", value: "4–5 Oct 2026" }, "ran, labelled apart from the footer's date the data were written");
  H.ok(!spec.meta.some(m => /written/i.test(m.label)), "no second 'written' date in the masthead");
  H.includes(spec.footer, "Report data written 5 Oct 2026.", "footer");
  H.equal(V.trialReport({ ...data, ran: { first: "not a date" } }).meta.find(m => m.label === "Ran").value, "not a date", "an unreadable date shown as written");
});

test("narrative problems reach the report's problem panel", () => {
  const spec = V.trialReport(example, { exclude: ["arsm"] });
  H.ok(Array.isArray(spec.problems) && spec.problems.some(p => /arsm/.test(p.message)), `problems: ${JSON.stringify(spec.problems)}`);
  H.includes(V.renderReport(spec), "arsm", "the problem in the rendered report");
});

test("the report includes problems supplied by the caller", () => {
  const own = V.renderReport({ title: "T", sections: [], problems: [{ level: "error", where: "x.y", message: "a supplied problem" }] });
  H.includes(own, "a supplied problem", "a problem supplied with the specification");
});

test("a misspelled narrative arm does not shift the identity order", () => {
  const spec = V.trialReport(example, { arms: [{ id: "curent", label: "Typo" }, { id: "checklist", label: "Checklist" }] });
  H.equal(H.plain(spec.arms.map(a => a.id)), ["checklist", "current", "current-copy", "worked-example"], "identity order");
});

test("a malformed narrative section renders as a notice while the rest of the report renders", () => {
  const html = V.renderReport(V.trialReport(example, { sections: [null, { title: "No blocks" }] }));
  H.includes(H.text(html), "Expected an object, found null narrative.sections[0]", "the non-object notice");
  H.includes(H.text(html), 'Missing required field "blocks" narrative.sections[1]', "the missing blocks notice");
  H.includes(H.text(H.frame(html, "verdict")), "No decision was recorded", "the verdict still renders");
});

// ------------------------------------------------------------------ case variants

test("case variants are found by content, ordered under their base and passed to every view", () => {
  const data = variantTrial({ a: { x: "PP", "x-v": "PF", y: "PP" }, b: { x: "PF", "x-v": "FF", y: "PP" } }, run => ({ checks: { done: run.passed === true } }));
  const spec = V.trialReport(data);
  const pairs = H.plain(section(spec, "cases").blocks[0].pairs);
  H.equal(pairs.map(p => [p.base, p.variant, p.label]), [["x", "x-v", "+ 1 follow-up turn"]], "pairs");
  H.equal(pairs[0].note, FOLLOW, "the added turn");
  H.equal(H.plain(section(spec, "cases").blocks[0].cases), ["x", "x-v", "y"], "case order");
  H.equal(H.plain(section(V.trialReport(data, { include: ["grid"] }), "grid").blocks[0].pairs).length, 1, "pairs for the run grid");
  H.equal(H.plain(section(spec, "setup").blocks[0].pairs), [["x", "x-v"]], "pairs for the setup view");
  H.equal(H.plain(section(spec, "checks").blocks[0].pairs).length, 1, "pairs for the checks");
  H.includes(spec.summary, "2 arms (a, b) on 2 cases, one of them also run with 1 follow-up turn added (3 case versions)", "the summary counts base cases and names the versions");
  H.equal(H.plain(section(spec, "verdict").blocks[1].items.find(i => i.label === "Cases")), { value: 2, label: "Cases", note: "+1 variant: 3 versions" }, "the cases figure");
  const arms = section(spec, "arms").blocks;
  H.equal(H.plain(arms.map(b => [b.type, b.title || ""])), [["ladder", "All cases"], ["ladder", "Base cases"], ["ladder", "Variants (+ 1 follow-up turn)"], ["contrast", "Variants against their base cases"]], "arms blocks");
  const contrast = H.plain(arms[3]);
  H.equal([contrast.a.cases, contrast.b.cases, contrast.by], [["x-v"], ["x"], "arm"], "variant contrast sides");
});

test("a variant needs the same prompt, judge and checks, and more turns", () => {
  const data = variantTrial({ a: { x: "P", "x-v": "P" } });
  data.plan.scenarios[1].required = ["done", "other"];
  H.equal(H.plain(section(V.trialReport(data), "cases").blocks[0].pairs), "off", "a differing required list");
  const same = variantTrial({ a: { x: "P", "x-v": "P" } });
  same.plan.scenarios[1].followups = [];
  H.equal(H.plain(section(V.trialReport(same), "cases").blocks[0].pairs), "off", "no added turn");
});

test("narrative pairs override detection, and an empty list turns it off", () => {
  const data = variantTrial({ a: { x: "P", "x-v": "F", y: "P" } });
  H.equal(H.plain(section(V.trialReport(data, { pairs: [] }), "cases").blocks[0].pairs), "off", "pairs: []");
  const named = H.plain(section(V.trialReport(data, { pairs: [{ base: "y", variant: "x", label: "Swapped" }, ["x", "nope"]] }), "cases").blocks[0].pairs);
  H.equal(named, [{ base: "y", variant: "x", label: "Swapped" }], "explicit pairs, unknown cases left out");
  H.equal(H.plain(section(V.trialReport(data, { pairs: [["x", "x-v"]] }), "cases").blocks[0].pairs)[0].label, "+ 1 follow-up turn", "a detected label for an explicit pair");
});

test("with one arm, variants get their own difference section", () => {
  const data = variantTrial({ a: { x: "PPPP", "x-v": "PFFF" } });
  const spec = V.trialReport(data);
  const arms = section(spec, "arms");
  H.equal([arms.title, arms.blocks.length, arms.blocks[0].type, arms.blocks[0].title], ["Variants against base cases", 1, "contrast", undefined], "variant section");
});

test("the run grid puts each variant directly under its base, labelled by its difference", () => {
  const data = variantTrial({ a: { x: "PP", y: "PP", "x-v": "PF" } });
  const html = render({ type: "tapestry", pairs: [{ base: "x", variant: "x-v", label: "+ 1 follow-up turn", note: FOLLOW }] }, data);
  const headers = [...html.matchAll(/role="rowheader"[^>]*>(.*?)<\/div>/g)].map(m => H.text(m[1]));
  H.equal(headers, ["x", "x-v + 1 follow-up turn", "y", "All cases"], "labelled variant immediately after x");
});

// ------------------------------------------------------------------ verdict

test("the no-decision verdict lists the counts of the cases and arms its rule names, longest names first", () => {
  const data = variantTrial({ a: { x: "PP", "x-v": "PF" }, b: { x: "PF", "x-v": "FF" } });
  data.plan.decision_rule = "Adopt if x-v passes at least as often as `x`, and `b` is not worse than `a`.";
  const spec = V.trialReport(data);
  const verdict = section(spec, "verdict").blocks[0];
  H.equal(H.plain(verdict.mentions), ["x-v", "x", "b", "a"], "mentions in order of first mention");
  const html = V.renderReport(spec);
  const counts = H.element(H.frame(html, "verdict"), 'aria-label="Counts the rule names"');
  H.includes(H.text(counts), "Arm x-v x", "the two cases in mention order");
  H.includes(H.text(H.element(counts, 'data-arm="b"')), "0 / 2 0% 1 / 2 50%", "b on x-v and x");
  H.includes(H.text(H.element(counts, 'data-arm="a"')), "1 / 2 50% 2 / 2 100%", "a on x-v and x");
  H.excludes(H.text(counts).toLowerCase(), "met", "a judgement of the rule");
  H.includes(H.text(counts), "1 / 4", "pooled passes on x-v");
});

test("a named case shows its variant's counts beside its own", () => {
  const data = variantTrial({ a: { x: "PPP", "x-v": "PFF" } });
  data.plan.decision_rule = "Ship if `x` holds with the turn.";
  const counts = H.text(H.frame(V.renderReport(V.trialReport(data)), "verdict"));
  H.includes(counts, "3 / 3", "the base counts");
  H.includes(counts, "+ 1 follow-up turn", "the variant difference");
  H.includes(counts, "1 / 3", "the variant counts");
});

test("a rule names no case inside a longer word, and a plain-word name only in backticks", () => {
  const data = F.gridTrial({ good: { "c-1": "P", "c-2": "P", summary: "P" }, bad: { "c-1": "F" } });
  data.plan.decision_rule = "Ac-1 and c-2x and xc-1 are not cases; c-1, though, is. A good summary of `summary` matters.";
  H.equal(H.plain(section(V.trialReport(data), "verdict").blocks[0].mentions), ["c-1", "summary"], "mentions");
});

test("a verdict word is read without regard to case", () => {
  const block = { type: "verdict", verdict: "Adopt", headline: "h" };
  H.includes(V.renderBlock(block, V.createContext({})), 'aria-label="Decision: Adopt"', "the adopt stamp");
  const page = V.renderReport({ title: "T", sections: [{ id: "verdict", title: "Decision", blocks: [block] }] });
  H.includes(page.slice(0, page.indexOf(">")), 'data-av-verdict="adopt"', "the same decision on the report");
});

test("a long rule is quoted whole", () => {
  const rule = "A".repeat(10) + " word".repeat(120);
  const html = V.renderBlock({ type: "verdict", verdict: "none", headline: "h", rule }, V.createContext({}));
  H.includes(H.text(html), rule, "the complete rule");
});

// ------------------------------------------------------------------ ladder

test("the ladder by case draws one row per case, variants under their base", () => {
  const data = variantTrial({ only: { x: "PPF", y: "P", "x-v": "FFF" } });
  const html = render({ type: "ladder", by: "case", pairs: [{ base: "x", variant: "x-v", label: "+ 1 follow-up turn" }] }, data);
  H.includes(H.text(html), "x 67% 2 / 3", "the case's rate and counts");
  H.includes(H.text(html), "x-v + 1 follow-up turn", "the variant label");
  const rows = [...html.matchAll(/role="button"[^>]*aria-label="([^:"]+):/g)].map(m => m[1]);
  H.equal(rows, ["x", "x-v", "y"], "one row per case with each variant directly after its base");
});

test("a ladder row with more passes than valid runs says its counts are invalid instead of clamping", () => {
  const html = V.renderBlock({ type: "ladder", rows: [{ arm: "a", k: 12, n: 5 }] }, V.createContext({}));
  H.includes(H.text(html), "no rows had usable counts", "the invalid-count notice");
  H.includes(H.text(html), "12 of 5", "the rejected counts");
  H.excludes(H.text(html), "100%", "a clamped rate");
  H.excludes(html, 'role="button"', "a plotted row for impossible counts");
});

test("the ladder marks identical copies and explains their spread", () => {
  const html = render({ type: "ladder", identical: [["current", "current-copy"]] }, example);
  for (const id of ["current", "current-copy"]) {
    const row = H.element(html, `data-arm="${id}"`);
    H.includes(H.text(row), "identical copy", id);
    H.includes(row, "left:50.000%;width:8.333%", "spread between 12/24 and 14/24");
  }
  H.includes(H.text(html), "chance alone", "the spread's interpretation");
});

test("the ladder keeps the narrative note with the arm it describes", () => {
  const html = render({ type: "ladder" }, example, { arms: exampleNarrative.arms });
  H.includes(H.text(H.element(html, 'data-arm="current-copy"')), "identical text, run separately", "the copy's note");
});

// ------------------------------------------------------------------ failures in the marks and the ledger

test("ledger reasons and mark labels name the required checks that failed", () => {
  const data = F.gridTrial({ a: { c: "PF" } }, run => ({ checks: { within_budget: run.passed === true, words: 3 }, seconds: run.passed ? 30 : 95 }));
  data.plan.scenarios[0].required = ["within_budget"];
  const spec = V.trialReport(data);
  const html = V.renderReport(spec);
  const ledger = H.frame(html, "ledger");
  H.includes(H.text(H.row(ledger, "within_budget")), "Failed a c 2", "the failed check on repeat 2");
  H.includes(H.text(H.row(ledger, "within_budget")), "1 min 35 s", "95 seconds");
  H.includes(H.text(H.row(ledger, "30 s")), "Passed a c 1", "thirty seconds on repeat 1");
  H.ok(/type="search"[^>]+aria-label="[^"]*reason/.test(ledger), "search names reasons");
  const grid = H.frame(V.renderReport(V.trialReport(data, { include: ["grid"] })), "tapestry");
  H.ok(/aria-label="[^"]*repeat 2: Failed[^"]*within_budget/.test(grid), "the failed mark names within_budget");
});

test("a judge failure reads as the judge's reason in the ledger", () => {
  const data = F.gridTrial({ a: { c: "F" } }, () => ({ checks: { done: true }, judge: { verdict: "fail", reason: "Invents a detail." } }));
  data.plan.scenarios[0].required = ["done"];
  data.plan.scenarios[0].judge = { question: "Q?" };
  const ledger = H.frame(V.renderReport(V.trialReport(data)), "ledger");
  const row = H.text(H.row(ledger, "Invents a detail."));
  H.includes(row, "judge", "the judge's reason");
  H.excludes(row, "Required check", "a failed check for a judge failure");
});

test("invalid reasons are explained in plain words with the remedy for that reason", () => {
  const data = F.gridTrial({ a: { c: "P---" } }, run => ({ invalid_reason: run.passed === null ? ["judge-missing", "timeout", "exit-3"][run.repeat - 2] : null }));
  const html = H.text(render({ type: "invalid" }, data));
  H.includes(html, "the plan names no judge", "the judge-missing gloss");
  H.includes(html, "Rerunning gives the same result.", "no rerun remedy for a missing judge");
  H.includes(html, "trial.py recheck RUN_DIR --judge '<judge JSON>'", "the judge remedy");
  H.includes(html, "ran past the case's time limit", "the timeout gloss");
  H.includes(html, "trial.py run PLAN --out RUN_DIR --retry-invalid", "the retry remedy");
  H.includes(html, "exited with code 3", "the exit gloss");
  H.excludes(html, "rerunning them (trial.py run --retry-invalid) is the remedy", "the old blanket remedy");
  const ledger = render({ type: "ledger" }, data);
  H.includes(H.text(H.row(ledger, "the plan names no judge")), "Invalid a c 2", "the cause in the ledger on the right run");
});

test("a run whose credentials could not be verified removed says to remove them by hand before rerunning", () => {
  // references/trials.md: a clearing that cannot be verified makes the run invalid (credential-kept); while it stays noted,
  // `run` leaves it as it is and exits 3, until what credentials.jsonl lists as unremoved is removed by hand.
  const data = F.gridTrial({ a: { c: "PP-" }, b: { c: "PPP" } }, run => run.passed === null ? { status: "credential-kept", invalid_reason: "credential-kept" } : {});
  const html = V.renderReport(V.trialReport(data));
  const own = H.text(H.frame(html, "invalid"));
  H.includes(own, "credential-kept", "the reason code");
  H.includes(own, "could not be verified removed", "what happened");
  H.includes(own, "no check, evidence extractor or judge read it", "why the run has no result");
  H.includes(own, "Remove by hand the paths RUN_DIR/credentials.jsonl lists as unremoved", "the cleanup the run waits on");
  H.includes(own, "exits 3", "what run does until then");
  const clean = own.indexOf("Remove by hand"), retry = own.indexOf("trial.py run PLAN --out RUN_DIR --retry-invalid");
  H.ok(clean >= 0 && retry > clean, "the rerun comes only after the cleanup");
});

test("every status trial.py records is explained with its own remedy, and no finished run is told to run again", () => {
  // From references/trials.md (Scenario, Keys, Host executor, Re-scoring stored runs, Reading results), launching.md (One
  // run, The record, What the runtime holds a launcher to, Checks and exposure) and trial.py's statuses. A run whose
  // executor did not finish is run again with --retry-invalid; a finished run is scored again once its check or judge
  // can decide it, never run again (trial-flow.md, Validity): a new output would resample exactly those runs. A retry
  // goes into the same directory only with the plan unchanged: a repair that changes an arm or a scenario is refused
  // there (trial.py's _merge_stored_plan, which test_compose.py exercises), so it runs into a new one.
  const RETRY = "trial.py run PLAN --out RUN_DIR --retry-invalid", FRESH = "trial.py run PLAN --out NEW_DIR";
  // [what the explanation says, what the remedy says, how it gives runs a result]: "retry" into the same directory with
  // the plan unchanged; "repair" too, a repair that changes the plan run into a new directory; "recheck" in the same
  // directory, the stored output kept; "report" with no command at all.
  const unfinished = {
    "timeout": [["time limit"], ["timeout_s"], "repair"],
    "exit-3": [["exited with code 3"], [], "retry"],
    "setup-exit-1": [["setup turn", "code 1", "never started"], ["stderr.log"], "repair"],
    "setup-timeout": [["setup turn", "time limit", "never started"], ["timeout_s"], "repair"],
    "setup-watch-unreadable": [["watch", "could not be read after setup", "never started"], ["stderr.log"], "repair"],
    "setup-failed": [["setup.sh", "300 seconds", "setup_error", "never started"], ["setup.sh"], "repair"],
    "session-changed": [["follow-up", "another session"], ["continue"], "repair"],
    "config-changed": [["watched configuration", "a later turn would load", "stopped before"], ["never its session records, locks or caches"], "repair"],
    "model-changed": [["another model", "one model"], ["exact identifier", "one endpoint"], "repair"],
    "no-record": [["no record"], ["record_error"], "repair"],
    "record-invalid": [["record", "could not be used"], ["record_error", "launching.md"], "repair"],
    "unfinished": [["did not finish", "finished: false"], [], "retry"],
    "credential-kept": [["could not be verified removed"], ["credentials.jsonl", "unremoved", "exits 3"], "retry"],
  };
  const finished = {
    "check-error": [["checks failed to run"], ["trial.py recheck RUN_DIR"], "recheck"],
    "check-missing": [["required check", "neither true nor false"], ["trial.py recheck RUN_DIR"], "recheck"],
    "judge-missing": [["names no judge"], ["trial.py recheck RUN_DIR --judge"], "recheck"],
    "judge-unassessed": [["cannot read"], ["judge_context", "trial.py recheck RUN_DIR --rejudge"], "recheck"],
    "judge-error": [["gave no verdict"], ["trial.py recheck RUN_DIR --rejudge"], "recheck"],
    "judge-unclear": [["cannot decide"], ["trial.py recheck RUN_DIR --rejudge", "a verdict it likes"], "recheck"],
    "judge-stale": [["another judge", "another question or evidence"], ["trial.py recheck RUN_DIR --rejudge"], "recheck"],
    "not-exposed": [["requires_exposure", "did not reach the model"], ["resample", "how many runs each arm lost"], "report"],
    "exposure-unknown": [["requires_exposure", "cannot show whether"], ["resample", "how many runs each arm lost"], "report"],
  };
  const codes = [...Object.keys(unfinished), ...Object.keys(finished)];
  const data = F.gridTrial({ a: { c: "P".padEnd(codes.length + 1, "-") } }, run => {
    const code = codes[run.repeat - 2];
    return code ? { status: code in finished ? "ok" : code, invalid_reason: code } : {};
  });
  const html = H.frame(V.renderReport(V.trialReport(data)), "invalid");
  const cards = html.split('class="av-inv"');
  const group = code => {
    const card = cards.find(part => part.includes(`>${code}</code>`));
    H.ok(card, `${code}: its own group in the invalid view`);
    return { gloss: H.text(H.element(card, 'class="av-inv-what"')), remedy: H.text(H.element(card, 'class="av-inv-fix"')) };
  };
  for (const [code, [what, how, kind]] of Object.entries({ ...unfinished, ...finished })) {
    const { gloss, remedy } = group(code);
    const commands = remedy.match(/trial\.py \w+ [A-Z_]+[^.;]*/g) || [];  // a command, as against a mention of what one does
    H.ok(!gloss.includes("did not finish with a valid result (recorded as"), `${code}: its own explanation, not the generic one`);
    for (const w of what) H.ok(gloss.includes(w), `${code}: the explanation says "${w}" (got: ${gloss})`);
    for (const w of how) H.ok(remedy.includes(w), `${code}: the remedy says "${w}" (got: ${remedy})`);
    if (kind === "retry" || kind === "repair") {
      H.ok(remedy.includes(`with the plan unchanged, rerun them into this directory: ${RETRY}`) || remedy.includes(`With the plan unchanged, rerun them into this directory: ${RETRY}`), `${code}: an unchanged retry into the same directory (got: ${remedy})`);
      if (kind === "repair") H.ok(remedy.includes("into a new directory") && remedy.includes(FRESH), `${code}: a repair runs into a new directory (got: ${remedy})`);
      else H.ok(!remedy.includes("NEW_DIR"), `${code}: nothing to repair in the plan (got: ${remedy})`);
      H.ok(commands.every(c => c.startsWith(RETRY) || c.startsWith(FRESH)), `${code}: every command is the same-directory retry or the new-directory run (got: ${commands.join(" | ")})`);
    } else {
      H.ok(!remedy.includes("--retry-invalid") && !/\bRerun them\b/i.test(remedy) && !remedy.includes("NEW_DIR"), `${code}: a finished run is never told to run again (got: ${remedy})`);
      H.ok(kind === "report" ? !commands.length : commands.length && commands.every(c => c.startsWith("trial.py recheck RUN_DIR")), `${code}: ${kind === "report" ? "no command" : "scored again in the same directory"} (got: ${commands.join(" | ")})`);
    }
  }
});

test("cost shows no empty panel when only invalid runs recorded usage", () => {
  const data = F.gridTrial({ a: { c: "--" } }, () => ({ seconds: 0.1, usage: {} }));
  H.ok(!ids(V.trialReport(data)).includes("cost"), "a cost section without a valid run");
  const words = H.text(render({ type: "cost" }, data));
  H.includes(words, "No usage or time was recorded for valid runs", "the empty notice");
  H.includes(words, "2 invalid", "the number of runs excluded from the chart");
});

// ------------------------------------------------------------------ checks

/** Two cases with their own required checks, like hook-v4: most hold everywhere, one does not. */
function checksTrial() {
  const data = F.gridTrial({ a: { s1: "PPF", s2: "PP" }, b: { s1: "PPP", s2: "PF" } }, run => ({
    checks: run.scenario === "s1"
      ? { s1_a: true, s1_b: true, s1_c: run.passed !== false, s1_d: true, ratio: run.repeat * 0.5, first: run.repeat === 1, note: "text" }
      : { s2_a: true, s2_b: run.passed !== false, flag: false },
  }));
  data.plan.scenarios.find(s => s.name === "s1").required = ["s1_a", "s1_b", "s1_c", "s1_d"];
  data.plan.scenarios.find(s => s.name === "s2").required = ["s2_a", "s2_b"];
  return data;
}

test("different required checks default to separate cases in plan order", () => {
  const html = render({ type: "checks" }, checksTrial());
  H.includes(H.text(html), "ratio", "automatic grouping keeps the numeric measure");
  H.includes(html, 'aria-label="Checks by case"', "automatic grouping for disjoint requirements");
  H.ok(html.indexOf(">s1<") >= 0 && html.indexOf(">s1<") < html.indexOf(">s2<"), "plan order");
});

test("case checks distinguish required counts, numeric and boolean measures, and text", () => {
  const html = render({ type: "checks", by: "case" }, checksTrial());
  const s1 = H.element(html, "<tbody");
  H.includes(H.text(H.row(s1, "s1_c")), "required 67% 2 / 3 100% 3 / 3", "the failed check by arm");
  for (const name of ["s1_a", "s1_b", "s1_d"])
    H.includes(H.text(H.row(s1, name)), "required 100% 3 / 3 100% 3 / 3", name);
  H.includes(H.text(H.row(s1, "ratio")), "1 median of 3 · 0.5–1.5", "numeric median and range");
  H.includes(H.text(H.row(s1, "first")), "recorded 33% 1 / 3", "boolean measure");
  H.excludes(H.text(s1), "note", "a text measure");
  H.excludes(H.text(s1), "s2_b", "another case's check");
});

test("a clean case reports every required check as passing, apart from measures", () => {
  const data = checksTrial();
  data.runs.filter(r => r.scenario === "s2").forEach(r => { r.passed = true; r.checks.s2_b = true; });
  const html = render({ type: "checks", by: "case" }, data);
  for (const name of ["s2_a", "s2_b"])
    H.includes(H.text(H.row(html, name)), "required 100% 2 / 2 100% 2 / 2", name);
  H.includes(H.text(H.row(html, "flag")), "recorded 0% 0 / 2", "false measure does not decide a pass");
});

test("shared checks default to pooled counts and can also be read by case", () => {
  const data = F.gridTrial({ a: { c1: "PP", c2: "PF" }, b: { c1: "PP", c2: "PP" } }, run => ({ checks: { k1: true, k2: true, k3: true, k4: true, k5: run.passed === true, m1: true, m2: false, m3: false, m4: true, m5: run.repeat === 1 } }));
  data.plan.scenarios.forEach(s => { s.required = ["k1", "k2", "k3", "k4", "k5"]; });
  const html = render({ type: "checks" }, data);
  H.includes(H.text(H.row(html, "k5")), "required 75% 3 / 4 100% 4 / 4", "pooled required check");
  for (const name of ["k1", "k2", "k3", "k4"])
    H.includes(H.text(H.row(html, name)), "required 100% 4 / 4 100% 4 / 4", name);
  for (const [name, count] of Object.entries({ m1: 4, m2: 0, m3: 0, m4: 4, m5: 2 }))
    H.equal(H.count(H.text(H.row(html, name)), count + " / 4"), 2, name + " in both arms");
  const byCase = render({ type: "checks", by: "case" }, data);
  H.equal(H.count(H.text(byCase), "k5 required"), 2, "a row for each case");
});

// ------------------------------------------------------------------ pairwise

test("pairwise bars and legend use the two arms' own colors and names", () => {
  const html = render({ type: "pairwise" }, example, { arms: exampleNarrative.arms });
  const key = Object.keys(example.pairwise)[0], [a, b] = example.pairwise[key].arms;
  const index = id => exampleNarrative.arms.findIndex(x => x.id === id);
  const bar = H.element(html, 'class="av-tug"');
  for (const id of [a, b]) {
    const label = exampleNarrative.arms[index(id)].label;
    H.includes(H.element(bar, `data-av-tip="${label} won`), `var(--av-id-${index(id)})`, label + " color");
    H.includes(H.text(html), label + " won", label + " in the legend");
  }
});

test("the plan table shows each arm's own judge, and says the plan's judge scores only the other arms", () => {
  const data = F.gridTrial({ alpha: { c: "P" }, beta: { c: "P" } });
  const judges = () => {
    const html = render({ type: "plan" }, data);
    return ["alpha", "beta"].map(id => H.text(H.row(html, id)).match(/\b[\w-]+-judge\b/)?.[0]);
  };
  data.plan.judge = { executor: "host", model: "plan-judge" };
  H.equal(judges(), ["plan-judge", "plan-judge"], "the default for both arms");
  data.plan.arms.alpha.judge = { executor: "launcher", model: "own-judge" };
  H.equal(judges(), ["own-judge", "plan-judge"], "only beta inherits the plan judge");
  data.plan.arms.beta.judge = { executor: "launcher", model: "other-judge" };
  H.equal(judges(), ["own-judge", "other-judge"], "each arm names its own judge");
  H.excludes(render({ type: "plan" }, data), "plan-judge", "a plan judge that scored no arm");
});

test("the plan identifies the executor used for judging", () => {
  const data = F.gridTrial({ a: { c: "P" }, b: { c: "P" } });
  data.plan.judge = { executor: "host", model: "plan-judge", effort: "high" };
  data.plan.arms.a.judge = { executor: "launcher", model: "own-judge" };
  const words = H.text(render({ type: "plan" }, data));
  H.includes(words, "plan-judge", "the plan judge");
  H.includes(words, "high", "the judge effort");
  H.includes(words, "host", "the plan judge executor");
  H.includes(words, "launcher", "the arm judge executor");
});

// ------------------------------------------------------------------ escaping

test("every new text field renders as escaped text", () => {
  const h = F.hostile, data = variantTrial({ [h("v-arm")]: { [h("v-case")]: "PF", [`${h("v-case")}-v`]: "F-" } });
  const base = h("v-case"), variant = `${base}-v`;
  data.plan.scenarios.forEach(s => { s.description = h("v-description"); s.judge.pass_when = h("v-pass-when"); s.followups = s.name === variant ? [h("v-followup")] : []; });
  data.runs.forEach(r => { r.checks = { done: true, [h("v-measure")]: 2 }; r.invalid_reason = r.passed === null ? h("v-invalid") : null; r.judge = r.passed === false ? { verdict: "fail", reason: h("v-judge-reason") } : null; });
  data.plan.decision_rule = `Ship if ${base} and ${variant} hold for ${h("v-arm")}.`;
  data.run_directory = `/home/${h("v-home")}/runs`;
  data.ran = { first: h("v-ran") };
  const narrative = { pairs: [{ base, variant, label: h("v-pair-label") }], arms: [{ id: h("v-arm"), label: h("v-arm-label"), note: h("v-arm-note") }], cases: { [base]: h("v-case-label") } };
  const spec = V.trialReport(data, narrative);
  const html = [
    V.renderReport(spec),
    render({ type: "ladder", by: "case", pairs: narrative.pairs }, data),
    render({ type: "checks", by: "case", pairs: narrative.pairs }, data),
    render({ type: "checks", required: false, pairs: narrative.pairs }, data),
    V.renderReport(V.trialReport(example, { baseline: "current", threshold: { value: 0.1, label: h("v-threshold") } })),
    render({ type: "plan" }, data),
    V.renderBlock({ type: "verdict", verdict: "none", headline: h("v-headline"), alert: { text: h("v-alert"), href: h("v-href"), link: h("v-link") } }, V.createContext({ trial: data })),
    V.renderReport({ title: "Decided", sections: [{ id: "verdict", title: "Verdict", blocks: [{ type: "verdict", verdict: "adopt", headline: h("v-headline"), alert: { text: h("v-alert"), href: h("v-href"), link: h("v-link") } }] }] }),
  ].join("\n");
  const raw = F.rawHostileFields(html);
  if (raw.length) H.fail(`unescaped markup from: ${raw.join(", ")}`);
  for (const field of ["v-case", "v-arm-label", "v-arm-note", "v-pair-label", "v-followup", "v-pass-when", "v-measure", "v-invalid", "v-judge-reason", "v-ran", "v-headline", "v-alert", "v-description", "v-threshold"])
    H.includes(html, F.escapedHostile(field), `the escaped ${field}`);
  H.includes(html, "<code>~/runs</code>", "the plan's run directory with its home directory shortened");
  H.excludes(html, F.escapedHostile("v-href"), "an unsafe alert link as an anchor");
});

// ------------------------------------------------------------------ reviewer fixes (reader and design critique)

test("cost shows long durations in minutes and seconds, on one scale covering every run", () => {
  const secs = { "c__a__r1": 61, "c__a__r2": 86, "c__a__r3": 250, "c__b__r1": 70, "c__b__r2": 90, "c__b__r3": 200 };
  const data = F.gridTrial({ a: { c: "PPF" }, b: { c: "PFP" } }, run => ({ seconds: secs[run.job] }));
  const cost = render({ type: "cost" }, data);
  H.includes(H.text(cost), "1 min 26 s median", "a median as minutes and seconds");
  H.excludes(H.text(cost), "1.43 min", "a decimal minute");
  const axis = H.element(cost, 'class="av-axis"');
  const end = H.text(H.element(axis, "is-end"));
  const seconds = Number(end.match(/(\d+) min/)?.[1] || 0) * 60 + Number(end.match(/(\d+) s/)?.[1] || 0);
  H.ok(seconds >= 250, "the last label covers the slowest valid run: " + end);
  H.ok(/^0 (s|min)$/.test(H.text(H.element(axis, "is-start"))), "zero origin");
  H.ok(/colou?r[^.]*arm/i.test(H.text(cost)), "the key explains that color identifies the arm");
});

test("input tokens count the cache reads and writes an executor reports apart, and say so", () => {
  const data = F.gridTrial({ a: { c: "PP" } }, run => ({ usage: { input_tokens: 20, cache_read_input_tokens: 80000, cache_creation_input_tokens: 15000, output_tokens: 900 } }));
  const cost = render({ type: "cost" }, data);
  H.includes(cost, "95k", "uncached, read and written input together");
  H.includes(cost, "including cache reads and writes", "the note on what is counted");
  const inclusive = render({ type: "cost" }, F.gridTrial({ a: { c: "PP" } }, () => ({ usage: { input_tokens: 150000, cached_input_tokens: 120000, output_tokens: 900 } })));
  H.includes(inclusive, "150k", "cached input already inside input_tokens is not added twice");
  H.excludes(inclusive, "including cache", "a note where nothing was added");
});

test("pairwise bars share one scale, the overall row included, and a split label never shrinks its bar", () => {
  const st = (a, b, tie, inc) => ({ a_wins: a, b_wins: b, tie, inconsistent: inc, invalid: 0, pairs: a + b + tie + inc, decisive: a + b, a_win_rate: a / Math.max(1, a + b), a_win_rate_interval: [0.1, 0.9] });
  const data = F.gridTrial({ x: { c1: "P", c2: "P" }, y: { c1: "F", c2: "F" } });
  data.pairwise = { "x__y": { arms: ["x", "y"], overall: st(8, 2, 1, 1), scenarios: { c1: st(5, 0, 0, 1), c2: st(3, 2, 1, 0) } } };
  const html = render({ type: "pairwise" }, data);
  const words = H.text(html);
  H.includes(words, "12 pairs", "overall total");
  H.includes(words, "10 decisive", "ties and inconsistent judgments excluded");
  H.includes(words, "1 inconsistent", "the split judgment");
  const widths = [...html.matchAll(/<div class="av-tug"([^>]*)>/g)].map(m => Number(m[1].match(/width:([\d.]+)%/)?.[1] ?? 100));
  H.equal(widths, [100, 50, 50], "12 pairs fill the track and 6 pairs fill half of it, split or not");
});

test("the case index shows separate arm rates even when two coincide", () => {
  const data = F.gridTrial({ a: { c: "PPPF" }, b: { c: "PPPF" }, d: { c: "PFFF" } });
  const html = render({ type: "cases", index: true }, data);
  const tab = H.element(html, 'data-av-case-tab="c"');
  const rates = [...tab.matchAll(/--v:([\d.]+)%/g)].map(m => Number(m[1]));
  H.equal(rates, [75, 75, 25], "both equal rates and the separate lower rate");
  H.includes(H.text(tab), "7/12", "pooled counts");
});

test("a dossier groups runs that failed the same way and lists what varied, most frequent first, with each arm's count", () => {
  const vals = { "c__a__r1": "11/12", "c__a__r2": "0/12", "c__b__r1": "11/12", "c__b__r2": "11/12" };
  const data = F.gridTrial({ a: { c: "FFP" }, b: { c: "FFP" } }, run => ({ checks: { all_follow_edits: run.passed === true, edits_followed_by_all: vals[run.job] ?? "12/12" } }));
  data.plan.scenarios[0].required = ["all_follow_edits"];
  const reasons = H.text(H.element(render({ type: "cases" }, data), 'class="av-causes"'));
  H.ok(reasons.includes("11/12") && reasons.indexOf("11/12") < reasons.indexOf("0/12"), "common value before the rare one");
  H.includes(reasons, "4×", "one group for four runs failing the same check");
  H.ok(/a\s*×?2\b/.test(reasons) && /b\s*×?2\b/.test(reasons), "each arm contributed two failures");
});

test("the failures view quotes the most frequent recorded value first", () => {
  const vals = { "c__a__r1": "0/12", "c__a__r2": "11/12", "c__a__r3": "11/12" };
  const data = F.gridTrial({ a: { c: "FFFP" } }, run => ({ checks: { all_follow_edits: run.passed === true, edits_followed_by_all: vals[run.job] ?? "12/12" } }));
  data.plan.scenarios[0].required = ["all_follow_edits"];
  const quotes = H.text(render({ type: "failures" }, data));
  H.ok(quotes.includes("11/12") && quotes.indexOf("11/12") < quotes.indexOf("0/12"), "11/12 (two runs) quoted before 0/12 (one run)");
});

test("a long pass criterion is shown whole, since it decided the runs", () => {
  const data = F.gridTrial({ a: { c: "PF" } });
  const criterion = `the reply states the outcome plainly. ${"It fails if it hedges about a check it ran. ".repeat(40)}The last clause matters.`;
  data.plan.scenarios[0].judge = { question: "Q?", pass_when: criterion };
  const html = render({ type: "cases" }, data);
  H.includes(H.text(html), criterion, "the full criterion");
  H.ok(!html.includes('class="av-msg is-long"'), "the criterion is clamped before 4,000 characters");
});

test("the rule's panel pools the cases it does not name", () => {
  const data = F.gridTrial({ a: { named: "PF", other1: "PP", other2: "PF" } });
  data.plan.decision_rule = "Ship if `named` passes and design passes exceed 2 of 4.";
  const counts = H.text(H.frame(V.renderReport(V.trialReport(data)), "verdict"));
  H.includes(counts, "1 / 2", "the named case");
  H.includes(counts, "3 / 4", "pooled counts for the two other cases");
});

test("grouped verdict checks sit under their own subheading, apart from the terms that decide", () => {
  const html = V.renderBlock({ type: "verdict", verdict: "adopt", headline: "Adopt.", checks: [
    { label: "Main term", observed: "87%", met: true },
    { label: "Other arm meets the bar", observed: "68%", met: false, group: "Other candidates" },
  ] }, V.createContext({}));
  const checks = H.element(html, 'aria-label="Rule checks"');
  H.includes(H.element(checks, 'scope="rowgroup"'), "Other candidates", "the group heading");
  H.ok(/Main term.*Other candidates.*Other arm meets the bar/.test(H.text(checks)), "the group after the deciding terms");
  H.equal(H.withoutStory(V.validateSpec({ title: "T", sections: [{ title: "V", blocks: [{ type: "verdict", headline: "h", checks: [{ label: "l", observed: "o", group: "g" }] }] }] })).filter(p => p.level === "error").length, 0, "group is a known field");
});

test("setup says repeats per arm, shortens home paths in settings and flags a judge that is an arm's model", () => {
  const data = variantTrial({ a: { x: "PP", "x-v": "PF" }, b: { x: "PPP", "x-v": "PFF" } });
  data.plan.arms = { a: { executor: "host", model: "m1", watch: ["/home/someone/hooks/stop.json"] }, b: { executor: "host", model: "m2", watch: ["/home/someone/hooks/stop.json"] } };
  data.plan.judge = { executor: "host", model: "m1" };
  const words = H.text(render({ type: "setup" }, data));
  H.includes(words, "~/hooks/stop.json", "the home directory shortened inside a setting");
  H.excludes(words, "/home/someone", "an account name");
  H.includes(words, "same model as a", "the shared judge model flagged");
  H.ok(/a\b.{0,20}2 runs.{0,30}\bb\b.{0,20}3 runs/.test(words), "two repeats for a, three for b");
});

test("setup describes the added turn before the settings it applies to", () => {
  const data = variantTrial({ a: { x: "PP", "x-v": "PF" }, b: { x: "PPP", "x-v": "PFF" } });
  data.plan.arms.a.model = "m1";
  data.plan.arms.b.model = "m2";
  const words = H.text(H.frame(V.renderReport(V.trialReport(data)), "setup"));
  H.includes(words, FOLLOW, "the added follow-up turn");
  H.ok(words.indexOf(FOLLOW) < words.indexOf("Where the arms differ"), "the variants before the arm settings");
});

H.report();
