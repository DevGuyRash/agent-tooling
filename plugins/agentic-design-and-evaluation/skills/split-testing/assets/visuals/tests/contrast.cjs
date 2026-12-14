// The contrast block (difference in pass rate with a 95% Newcombe interval)
// and the interval arithmetic behind it, checked against the built bundle.
"use strict";
const H = require("./harness.cjs");
const F = require("./fixtures.cjs");
const { test } = H;

const V = H.loadVisuals();
const block = (input, spec = {}) => V.renderBlock({ type: "contrast", ...input }, V.createContext(spec, spec.cases || {}));
const near = (actual, expected, what, digits = 4) => {
  if (!Array.isArray(actual)) H.fail(`${what}: expected an interval, got ${JSON.stringify(actual)}`);
  const a = actual.map(x => x.toFixed(digits)), e = expected.map(x => x.toFixed(digits));
  H.equal(a, e, what);
};
// Three arms on four cases, six repeats: the fictional example's shape.
const grid = F.gridTrial({
  current: { photo: "PPPPFF", minutes: "PPFFFF", complaint: "PPPPFF", chart: "PPPPFF" },
  "current-copy": { photo: "PPFFFF", minutes: "PPFFFF", complaint: "PPPPPF", chart: "PPPFFF" },
  checklist: { photo: "PPPPFF", minutes: "PPPPPP", complaint: "PPPPPF", chart: "PPPPP-" },
});
const trialSpec = { trial: grid, arms: [{ id: "current", label: "Current guidance" }, { id: "current-copy", label: "Current (copy)" }, { id: "checklist", label: "Checklist" }] };

// ------------------------------------------------------------------ arithmetic

test("newcombe reproduces Newcombe (1998) Table II, method 10, to four decimals", () => {
  // Newcombe RG. Interval estimation for the difference between independent
  // proportions: comparison of eleven methods. Statistics in Medicine 1998;17:873–890.
  const table = [
    [[56, 70, 48, 80], [0.0524, 0.3339]],
    [[9, 10, 3, 10], [0.1705, 0.8090]],
    [[6, 7, 2, 7], [0.0582, 0.8062]],
    [[5, 56, 0, 29], [-0.0381, 0.1926]],
    [[0, 10, 0, 20], [-0.1611, 0.2775]],
    [[0, 10, 0, 10], [-0.2775, 0.2775]],
    [[10, 10, 0, 20], [0.6791, 1.0000]],
    [[10, 10, 0, 10], [0.6075, 1.0000]],
  ];
  for (const [args, expected] of table) near(H.plain(V.newcombe(...args)), expected, `newcombe(${args.join(", ")})`);
});

test("newcombe handles zero and full counts on either side and refuses unusable counts", () => {
  for (const args of [[0, 6, 6, 6], [6, 6, 0, 6], [0, 5, 0, 5], [5, 5, 5, 5], [0, 1, 1, 1]]) {
    const ci = H.plain(V.newcombe(...args)), d = args[0] / args[1] - args[2] / args[3];
    H.ok(ci && ci[0] >= -1 && ci[1] <= 1 && ci[0] <= d && d <= ci[1], `newcombe(${args}) gave ${JSON.stringify(ci)}, which does not hold ${d}`);
  }
  near(H.plain(V.newcombe(0, 5, 5, 5)), [-1, -0.3855], "0/5 against 5/5");
  for (const args of [[0, 0, 1, 2], [1, 2, 0, 0], [3, 2, 1, 2], [-1, 4, 1, 2], [NaN, 4, 1, 2], [1, 4, 1, Infinity]])
    H.equal(V.newcombe(...args), null, `newcombe(${args})`);
});

// ------------------------------------------------------------------ explicit counts

const comparisons = html => [...html.matchAll(/<tr\b[^>]*>\s*<t[hd]\b[^>]*>(.*?)<\/t[hd]>/g)].slice(1).map(m => H.text(m[1]));
const words = html => H.text(H.frame(html, "contrast"));

test("explicit rows show the difference, its interval, both counts and a zero reference without a trial", () => {
  const html = block({ independent: true, rows: [{ label: "Pooled", k1: 20, n1: 23, k2: 14, n2: 24 }] });
  H.includes(words(html), "+29 pts");
  H.includes(words(html), "95% +3 pts to +50 pts");
  H.includes(words(html), "20/23 vs 14/24");
  H.includes(H.text(H.row(html, "Pooled")), "Pooled 20 23 14 24 +29 pts +3 pts to +50 pts", "the accessible reading");
  H.ok(/>0<\//.test(html), "zero labelled on the axis");
});

test("explicit rows preserve the names and direction of the comparison", () => {
  const html = block({ independent: true, rows: [{ label: "Pooled", k1: 20, n1: 23, k2: 14, n2: 24 }], a: { label: "Checklist" }, b: { label: "Current" } });
  H.ok(/Checklist.*(?:minus|vs).*Current/.test(words(html)), "identify Checklist minus Current beside the pooled result");
});

test("the reading names where each interval lies and never claims significance", () => {
  const out = words(block({ independent: true, rows: [
    { label: "up", k1: 9, n1: 10, k2: 3, n2: 10 },
    { label: "down", k1: 0, n1: 5, k2: 5, n2: 5 },
    { label: "unclear", k1: 4, n1: 12, k2: 3, n2: 12 },
  ] }));
  H.includes(out, "up +60 pts better");
  H.includes(out, "down −100 pts worse");
  H.includes(out, "unclear +8 pts includes 0");
  H.includes(out, "cannot be told apart from no difference");
  H.ok(!/significan|p-value|p =|winner/i.test(out.replace(/no p-values and no winners/, "")), "the view must not call a difference significant or name a winner");
});

test("a pass difference appears only when both sides have the same number of valid runs", () => {
  const differ = words(block({ rows: [{ k1: 20, n1: 23, k2: 14, n2: 24 }] }));
  H.ok(!/[+−]\d+ passes/.test(differ), "a pass difference over unequal denominators");
  H.includes(words(block({ rows: [{ k1: 11, n1: 15, k2: 9, n2: 15 }] })), "+2 passes");
});

test("invalid runs are counted beside their side and excluded from its valid denominator", () => {
  const html = block({ rows: [{ arm: "x", vs: "y", k1: 5, n1: 5, k2: 4, n2: 6, invalid1: 1 }] });
  H.includes(words(html), "5/5 vs 4/6");
  H.includes(words(html), "+33 pts");
  H.ok(H.cards(html).some(c => /5 of 5 valid passed, 1 invalid run.*4 of 6/.test(c.title)), "one invalid beside the first side only");
});

test("impossible counts remain identifiable, with no clamping or interval", () => {
  const out = words(block({ independent: true, rows: [{ label: "bad", k1: 12, n1: 5, k2: 1, n2: 5 }] }));
  H.includes(out, "bad");
  H.ok(!/95% [−+]?\d|100%/.test(out), "no interval or clamped rate");
  H.ok(/12(?:\/| passed of )5/.test(out), "identify the impossible 12 passes out of 5");
});

test("missing counts and empty sides are distinguished and have no difference", () => {
  const out = words(block({ independent: true, rows: [{ label: "absent", k1: 3, n1: 5, n2: 5 }, { label: "empty", k1: 0, n1: 0, k2: 2, n2: 4 }] }));
  H.includes(out, "absent");
  H.includes(out, "empty");
  H.ok(!/\d pts/.test(out), "no estimate or interval");
  H.ok(/missing/i.test(out) && /no valid runs?/i.test(out), "distinguish missing counts from zero valid runs");
});

test("a threshold is drawn and read against the whole interval", () => {
  const html = block({ rows: [{ k1: 20, n1: 23, k2: 14, n2: 24, cases: 1 }, { k1: 6, n1: 6, k2: 0, n2: 6, cases: 1 }], threshold: { value: 0.15, label: "rule: +15 points" } });
  H.includes(words(html), "rule: +15 points");
  H.equal(H.cards(html).filter(c => c.title === "rule: +15 points").length, 2, "a labelled threshold on both tracks");
  H.includes(words(html), "+29 pts better straddles +15 pts 95% +3 pts to +50 pts");
  H.includes(words(html), "+100 pts better clears +15 pts");
});

test("a threshold outside the share range is reported instead of silently rescaled", () => {
  const out = words(block({ rows: [{ k1: 1, n1: 2, k2: 1, n2: 2 }], threshold: 7 }));
  H.ok(/[−-]1 (?:to|and) \+?1/i.test(out), "explain that thresholds must be between −1 and 1");
});

// ------------------------------------------------------------------ trial data

test("a baseline compares candidates and distinguishes the chance-alone reference", () => {
  const html = block({ baseline: "current", identical: [["current", "current-copy"]], by: "none" }, trialSpec);
  H.equal(comparisons(html).sort(), ["Checklist vs Current guidance", "Current (copy) vs Current guidance"], "one candidate and one copy");
  H.includes(H.text(H.row(html, "Current (copy)")), "12 24 14 24 −8 pts none identical copies");
  H.includes(H.text(H.row(html, "Checklist")), "20 23 14 24 +29 pts none");
  H.ok(H.cards(html).some(c => /identical copies.*8 pts.*chance alone/i.test(c.title)), "the observed gap marked as chance on the candidate");
});

test("several baselines give one row per baseline, with each case under it", () => {
  const html = block({ baseline: ["current", "current-copy"], arms: ["checklist"], by: "case" }, trialSpec);
  const expected = ["Current guidance", "Current (copy)"].flatMap(base =>
    ["", " · photo", " · minutes", " · complaint", " · chart"].map(suffix => "Checklist vs " + base + suffix));
  H.equal(comparisons(html), expected, "four cases under each comparison");
  H.includes(words(html), "photo 0 pts includes 0");
});

test("without a baseline every pair of arms is compared, later minus earlier", () => {
  H.equal(comparisons(block({ by: "none" }, trialSpec)), ["Current (copy) vs Current guidance", "Checklist vs Current guidance", "Checklist vs Current (copy)"], "three directed pairs");
});

test("case variants pair by suffix even with side labels", () => {
  const variants = F.gridTrial({ only: { a: "PPPP", "a-v2": "PFFF", b: "PPFF", "b-v2": "PPPF" } });
  const html = block({ pair: { suffix: "-v2" }, by: "case", a: { label: "With v2" }, b: { label: "Without" } }, { trial: variants });
  H.includes(words(html), "With v2 minus Without");
  H.includes(H.text(H.row(html, "With v2")), "4 8 6 8 −25 pts", "variants against the base cases");
  H.equal(comparisons(html).slice(1), ["a-v2 vs a", "b-v2 vs b"], "one row per pair");
});

test("a one-arm trial can detect a suffix and name a single pair", () => {
  const variants = F.gridTrial({ only: { a: "PPPP", "a-v2": "PFFF", b: "PPFF", "b-v2": "PPPF" } });
  const auto = words(block({}, { trial: variants }));
  H.includes(auto, "-v2");
  H.includes(auto, "−25 pts");
  const one = words(block({}, { trial: F.gridTrial({ only: { c: "PPPPPP", "c-review2": "PPFFFF" } }) }));
  H.ok(/c-review2 (?:minus|vs) c/.test(one), "a single pair is named by its cases");
});

test("two named sets can pool several arms on one side", () => {
  const html = block({ a: { arms: ["checklist"] }, b: { arms: ["current", "current-copy"] } }, trialSpec);
  H.includes(words(html), "Checklist minus Current guidance and Current (copy)");
  H.includes(words(html), "20/23 vs 26/48");
});

test("overlapping sets identify shared runs", () => {
  const overlap = block({ a: { arms: ["checklist"] }, b: { cases: ["photo"] } }, trialSpec);
  H.ok(/share.*6 runs|6 (?:shared|overlapping) runs/i.test(words(overlap)), "name the six runs in common");
});

test("overlap alone rules out an interval even on one case", () => {
  const single = block({ cases: ["photo"], a: { arm: "checklist" }, b: { arms: ["current", "checklist"] } }, trialSpec);
  H.includes(H.text(H.row(single, "Checklist")), "4 6 8 12 0 pts none", "no interval for overlapping samples");
});

test("by arm splits a two-set comparison per arm, and sort orders comparisons by difference", () => {
  const variants = F.gridTrial({ x: { a: "PPPP", "a-v2": "PPFF" }, y: { a: "PPFF", "a-v2": "PPPP" } });
  const html = block({ pair: "-v2", by: "arm" }, { trial: variants });
  H.equal(comparisons(html).slice(1), ["x", "y"], "one row per arm");
  H.includes(words(html), "x −50 pts");
  H.includes(words(html), "y +50 pts");
  const sorted = block({ baseline: "current", arms: ["current-copy", "checklist"], sort: "difference", by: "none" }, trialSpec);
  H.equal(comparisons(sorted), ["Checklist vs Current guidance", "Current (copy) vs Current guidance"], "the larger difference first");
});

test("rows whose sides weight the cases very differently are marked, with the reason on hand", () => {
  const lopsided = F.gridTrial({ base: { p: "PPPPPP", q: "FFFFFF" }, alt: { p: "PPPPPP", q: "F-----" } });
  const html = block({ baseline: "base" }, { trial: lopsided });
  H.excludes(words(block({ baseline: "current" }, trialSpec)).toLowerCase(), "uneven case mix", "a mark for one invalid run in 24");
  H.includes(words(html).toLowerCase(), "uneven case mix");
  H.ok(/weight.*cases|case.*share/i.test(words(html) + H.cards(html).map(c => c.title).join(" ")), "explain the difference in case weights");
});

test("unknown arms, cases and options are named visibly and add no phantom arm", () => {
  const ctx = V.createContext(trialSpec);
  const html = V.renderBlock({ type: "contrast", baseline: "curent", arms: ["checklist", "ghost"], cases: ["nope"], by: "sideways" }, ctx);
  H.ok(!H.plain(ctx.arms.ids()).includes("ghost") && !H.plain(ctx.arms.ids()).includes("curent"), "a misspelled arm joined the identity order");
  for (const term of ["curent", "ghost", "nope", "arm", "case", "none"]) H.includes(words(html), term, "a diagnostic naming " + term);
});

test("without rows or trial data the block renders a visible notice, not a crash", () => {
  H.includes(words(block({ baseline: "x" })), "needs the trial's runs, or rows of counts");
});

test("a contrast block composes into a full report through a narrative section", () => {
  const spec = V.trialReport(grid, { arms: trialSpec.arms, sections: [{ id: "differences", title: "Difference from baseline", after: "arms", blocks: [{ type: "contrast", baseline: "current", identical: [["current", "current-copy"]] }] }] });
  const html = V.renderReport(spec);
  H.ok(H.sectionIds(html).includes("differences"), "the differences section");
  H.includes(words(H.element(html, 'id="differences"')), "20/23 vs 14/24");
});

// ------------------------------------------------------------------ escaping

test("every text field of a contrast block renders as escaped text", () => {
  const h = F.hostile, A = F.ARM_A, B = F.ARM_B, C1 = F.CASE_1;
  const trial = F.hostileTrial();
  const spec = { trial, arms: [{ id: A, label: h("c-arm-label") }, { id: B }], cases: { [C1]: h("c-case-label") } };
  const outputs = [
    block({ title: h("c-title"), description: h("c-description"), note: h("c-note"), a: { label: h("c-a-label") }, b: { label: h("c-b-label") },
      threshold: { value: 0.1, label: h("c-threshold-label") },
      rows: [{ label: h("c-row-label"), note: h("c-row-note"), k1: 1, n1: 2, k2: 0, n2: 2 }, { label: "Arms", arm: h("c-row-arm"), vs: h("c-row-vs"), k1: 1, n1: 2, k2: 1, n2: 2, identical: true }] }),
    block({ rows: [{ arm: h("c-row-arm"), vs: h("c-row-vs"), k1: 1, n1: 2, k2: 1, n2: 2 }] }),
    block({ baseline: A, by: "case", identical: [[A, B]], threshold: 0.1 }, spec),
    block({ baseline: h("c-unknown-baseline"), cases: [h("c-unknown-case")] }, spec),
    block({ pair: { suffix: h("c-suffix") } }, spec),
    block({ a: { arms: [A], cases: [C1] }, b: { arms: [B] }, by: "case" }, spec),
  ];
  const all = outputs.join("\n");
  const raw = F.rawHostileFields(all);
  if (raw.length) H.fail(`unescaped markup from: ${raw.join(", ")}`);
  H.excludes(all, "<x-hostile", "a raw hostile element");
  const fields = ["c-title", "c-description", "c-note", "c-a-label", "c-b-label", "c-threshold-label", "c-row-label", "c-row-note", "c-row-arm", "c-row-vs",
    "c-arm-label", "c-case-label", "c-unknown-baseline", "c-unknown-case", "c-suffix", "arm-b", "case-1"];
  const hidden = fields.filter(f => !all.includes(F.escapedHostile(f)));
  if (hidden.length) H.fail(`these fields are not visible: ${hidden.join(", ")}`);
});

test("numbers reach markup and style attributes only as coerced numbers", () => {
  const html = block({ rows: [{ label: "x", k1: "3", n1: { toString: () => "<b>" }, k2: 1e400, n2: -2 }, { label: "y", k1: 1.7, n1: 4.2, k2: 1, n2: 4 }] });
  H.excludes(html, "<b>\"", "an object coerced into markup");
  H.excludes(html, "Infinity");
  H.excludes(html, "NaN");
  for (const m of html.matchAll(/style="([^"]*)"/g)) if (/[<>]|url\(|expression/i.test(m[1])) H.fail(`unexpected style text: ${m[1]}`);
  H.includes(words(html), "1/4 vs 1/4", "floor fractional counts to whole runs");
  H.includes(H.text(H.row(html, "y")), "1 4 1 4 0 pts", "the same whole counts determine the estimate");
});

H.report();
