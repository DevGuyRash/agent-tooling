// The judgment views for a comparison of any alternatives: what was compared
// (alternatives), head-to-head judgments and rankings (preferences), the
// decision matrix, and the observations table. The data is deliberately not
// about agents: advertisements, sandwiches and a game design stand in.
"use strict";
const H = require("./harness.cjs");
const F = require("./fixtures.cjs");
const { test } = H;

const V = H.loadVisuals();

const AD_A1 = "Save an hour a day.\nTry it free.\nNo card needed.";
const AD_A2 = "Save two hours a day.\nTry it free.\nNo card needed.";

/** Four advertisements in two nested directions, one of them ungrouped. */
function ads(extra = {}) {
  return {
    title: "Ad copy", question: "Which headline earns more sign-ups?",
    alternatives: [
      { id: "a1", label: "Save an hour", description: "Benefit first.", group: ["Direction A", "Concept 1"], attributes: { channel: "search", budget: 500, tone: "calm" }, content: AD_A1, note: "The control." },
      { id: "a2", label: "Save two hours", group: ["Direction A", "Concept 2"], attributes: { channel: "search", budget: 500, tone: "bold" }, content: AD_A2 },
      { id: "b1", label: "Do not fall behind", group: "Direction B", attributes: { channel: "search", budget: 500, tone: "urgent" }, content: AD_A1 },
      { id: "c1", label: "Plain", attributes: { channel: "search", budget: 500, tone: "calm" } },
    ],
    cases: [{ id: "us", label: "United States" }, { id: "uk" }],
    metrics: [
      { id: "signup", kind: "binary", better: "higher", primary: true },
      { id: "cost", kind: "numeric", better: "lower", unit: "USD" },
      { id: "quality", kind: "ordinal", levels: ["poor", "fair", "good"] },
      { id: "taste", kind: "preference", better: "higher" },
      { id: "price", kind: "preference", better: "higher" },
    ],
    baseline: "a1",
    ...extra,
  };
}
const render = (type, input, comparison, arms = []) => V.renderBlock({ type, ...input }, V.createContext({ comparison, arms }));
const pref = (a, b, winner, extra = {}) => ({ a, b, winner, ...extra });

// ------------------------------------------------------------------ alternatives

const arm = (html, id) => H.element(html, `data-arm="${id}"`);
const rowText = (html, label) => H.text(H.row(html, label));

test("alternatives keeps the outer and inner groups with the right alternative", () => {
  const html = render("alternatives", {}, ads());
  H.includes(H.text(arm(html, "a1")), "Direction A › Concept 1");
  H.includes(H.text(arm(html, "a2")), "Direction A › Concept 2");
  H.includes(H.text(arm(html, "b1")), "Direction B");
  H.excludes(H.text(arm(html, "b1")), "Concept");
});

test("alternatives leaves an ungrouped alternative outside every group", () => {
  const plain = H.text(arm(render("alternatives", {}, ads()), "c1"));
  H.includes(plain, "Plain");
  H.excludes(plain, "Direction");
  H.excludes(plain, "Concept");
});

test("alternatives states shared attributes once and compares the differing values", () => {
  const html = render("alternatives", {}, ads());
  const words = H.text(html);
  for (const value of ["channel search", "budget 500"]) H.equal(H.count(words, value), 1, value);
  H.includes(rowText(html, "tone"), "tone calm bold urgent calm");
  H.excludes(H.text(H.element(html, "<table")), "channel");
});

test("alternatives compares changed words against the baseline and identifies identical content", () => {
  const html = render("alternatives", {}, ads());
  H.includes(H.text(arm(html, "a1")), "baseline");
  const words = H.text(html);
  H.includes(words, "Save two hours against Save an hour");
  H.includes(words, "+1 −1");
  H.includes(words, "Do not fall behind content identical to Save an hour");
  H.includes(H.text(H.element(H.row(html, "removed:"), "<mark")), "an hour");
  H.includes(H.text(H.element(H.row(html, "added:"), "<mark")), "two hours");
  H.includes(words, "Try it free. No card needed.");
});

test("alternatives accounts for missing content when other alternatives have text", () => {
  const words = H.text(render("alternatives", {}, ads()));
  H.ok(/(?:Plain|1 alternative)[^.]*(?:no (?:text|content)|none|missing|not recorded)/i.test(words), "Plain has no recorded text");
});

test("alternatives shows descriptions without inventing attributes or content", () => {
  const html = render("alternatives", {}, { alternatives: [{ id: "pb", label: "Peanut butter" }, { id: "jam", label: "Jelly", description: "Grape." }], metrics: [] });
  H.includes(H.text(arm(html, "pb")), "Peanut butter");
  H.includes(H.text(arm(html, "jam")), "Grape.");
  H.excludes(html, "<table");
  H.excludes(html, "Shared by every alternative");
});

test("alternatives shows a single alternative's attributes without a comparison", () => {
  const html = render("alternatives", {}, { alternatives: [{ id: "only", attributes: { a: 1 } }], metrics: [] });
  H.includes(H.text(html), "only");
  H.includes(H.text(html), "a 1");
  H.excludes(html, "Where they differ");
});

test("alternatives names the differences in supposedly identical alternatives", () => {
  const words = H.text(render("alternatives", {}, ads({ identical: [["a1", "a2"], ["a1", "b1"]] })));
  H.includes(words, "Save an hour and Save two hours are called identical");
  H.includes(words, "tone and content differ");
  H.includes(words, "Save an hour and Do not fall behind are called identical");
});

test("alternatives narrows to a subset and hides named attributes", () => {
  const html = render("alternatives", { alternatives: ["a1", "b1"], hide: ["tone"] }, ads());
  H.excludes(html, 'data-arm="a2"');
  H.includes(html, 'data-arm="b1"');
  H.excludes(H.text(html), "urgent");
  H.includes(H.text(html), "channel search");
  H.ok(/(?:hidden|omitted|left out)[^.]*tone/i.test(H.text(html)), "disclose that tone is hidden");
});

test("alternatives renders explicit data and explains missing input", () => {
  const html = V.renderBlock({ type: "alternatives", data: ads() }, V.createContext({}));
  H.includes(H.text(html), "Save an hour");
  H.includes(H.text(V.renderBlock({ type: "alternatives" }, V.createContext({}))), "needs a comparison");
});

// ------------------------------------------------------------------ preferences

/** Judgments between a, b and c: a leads b 3-1 with a tie and an unreached judgment; c loses to a and splits with b. */
function judged(extra = {}) {
  return ads({
    alternatives: [{ id: "a", label: "A" }, { id: "b", label: "B" }, { id: "c", label: "C" }],
    preferences: [
      pref("a", "b", "a", { judge: "ana", case: "us" }), pref("a", "b", "a", { judge: "ana", case: "us" }), pref("b", "a", "a", { judge: "ben", case: "uk" }),
      pref("a", "b", "b", { judge: "ben", case: "uk" }), pref("a", "b", "tie", { judge: "ana", case: "uk" }), pref("a", "b", null, { judge: "ana", case: "us" }),
      pref("a", "c", "a", { judge: "ana", case: "us" }), pref("b", "c", "b", { judge: "ben", case: "us" }), pref("c", "b", "c", { judge: "ben", case: "uk" }),
    ],
    ...extra,
  });
}

test("preferences gives each side of a pair with ties and the counts in words", () => {
  const html = render("preferences", {}, judged());
  H.includes(rowText(html, "3–1"), "A 3–1 1t");
  H.includes(rowText(html, "1–3"), "B 1–3 1t");
  H.ok(H.cards(html).some(card => card.title === "A vs B: 3 won, 1 lost, 1 tie"), "pair counts in words");
});

test("preferences counts undecided judgments separately from losses", () => {
  const html = render("preferences", {}, judged());
  H.includes(H.text(html), "1 judgment reached no valid winner");
  H.includes(H.text(html), "Won Lost Tied");
  H.includes(rowText(html, "80%"), "A 4 1 1 80%");
});

test("preferences gives Wilson intervals within one case and withholds them across repeated cases", () => {
  const a = arm(render("preferences", {}, judged()), "a");
  H.includes(H.text(a), "80% 4 won of 5");
  H.includes(a, "pooled over 2 cases, no interval");
  H.excludes(H.text(a), "38%–96%");
  // Two wins against B and one against C. Wilson for 3/3 is 43.9% to 100%.
  const us = arm(render("preferences", { cases: ["us"] }, judged()), "a");
  H.includes(H.text(us), "100% 3 won of 3");
  H.includes(H.text(us), "44%–100%");
});

test("preferences names the judges and counts judgments without one", () => {
  const words = H.text(render("preferences", {}, judged({ preferences: [...judged().preferences, pref("a", "b", "a")] })));
  H.includes(words, "ana");
  H.includes(words, "ben");
  H.ok(/1 (?:without|unnamed|not named)|(?:unnamed|not named)[: ]+1/i.test(words), "one judgment without a judge");
});

const rankings = ads({
  alternatives: [{ id: "a" }, { id: "b" }, { id: "c" }],
  rankings: [{ order: ["a", "b", "c"], judge: "x" }, { order: ["a", "c", "b"], judge: "y" }, { order: ["b", "a", "c"], judge: "z" }],
});

test("preferences counts each ranking as one judgment per pair", () => {
  const html = render("preferences", {}, rankings);
  H.includes(rowText(html, "2–1"), "a 2–1 3–0");
  H.includes(H.text(arm(html, "a")), "5 won of 6");
});

test("preferences shows first places, mean rank and positions for rankings", () => {
  const words = H.text(render("preferences", {}, rankings));
  H.includes(words, "2 of 3", "a is first twice");
  H.includes(words, "67%", "a's first-place share");
  H.includes(words, "1.33", "a's mean rank (1 + 1 + 2) / 3");
  H.ok(/position|second|2nd/i.test(words), "ranking positions");
});

test("preferences breaks down the record by case", () => {
  const html = render("preferences", {}, judged());
  H.includes(rowText(html, "United States"), "100%", "A wins all three US decisions");
  H.includes(rowText(html, "uk"), "50%", "A splits the UK decisions");
});

const criteriaData = ads({
  alternatives: [{ id: "a" }, { id: "b" }],
  preferences: [pref("a", "b", "a", { metric: "taste" }), pref("a", "b", "a", { metric: "taste" }), pref("a", "b", "b", { metric: "price" }), pref("a", "b", "b", { metric: "price" }), pref("a", "b", "a")],
});

test("preferences keeps overall judgments separate from selected criteria", () => {
  const overall = render("preferences", {}, criteriaData);
  H.includes(rowText(overall, "1–0"), "a 1–0");
  const taste = render("preferences", { metric: "taste" }, criteriaData);
  H.includes(H.text(taste), "taste");
  H.includes(rowText(taste, "2–0"), "a 2–0");
  H.includes(rowText(render("preferences", { metric: "price" }, criteriaData), "0–2"), "a 0–2");
});

test("preferences compares outcomes across criteria", () => {
  const html = render("preferences", {}, criteriaData);
  H.includes(rowText(html, "taste"), "100% 0%", "a wins both taste judgments");
  H.includes(rowText(html, "price"), "0% 100%", "b wins both price judgments");
});

test("preferences excludes malformed judgments and identifies unjudged alternatives", () => {
  const data = judged({ preferences: [pref("a", "b", "zzz"), pref("a", "a", "a"), pref("a", "ghost", "a"), pref("a", "b", "a")] });
  const html = render("preferences", {}, data);
  H.includes(H.text(arm(html, "c")), "no decisive judgment");
  H.includes(H.text(arm(html, "a")), "1 won of 1", "only a against b is valid");
  H.excludes(html, 'data-arm="ghost"');
  H.ok(/3 (?:unreadable|invalid|malformed|judgments)/i.test(H.text(html)), "count all three unreadable judgments");
});

test("preferences filters both sides of a judgment by alternative or group", () => {
  const subset = render("preferences", { alternatives: ["a", "b"] }, judged());
  H.includes(H.text(arm(subset, "a")), "3 won of 4 · 1 tie");
  H.includes(H.text(subset), "1 judgment reached no valid winner");
  H.excludes(subset, 'data-arm="c"');
  const grouped = ads({
    alternatives: [{ id: "x", group: ["G1"] }, { id: "y", group: ["G1"] }, { id: "z", group: ["G2"] }],
    preferences: [pref("x", "y", "x"), pref("x", "z", "z"), pref("y", "z", "y")],
  });
  const g1 = render("preferences", { groups: ["G1"] }, grouped);
  H.includes(H.text(arm(g1, "x")), "1 won of 1");
  H.excludes(g1, 'data-arm="z"');
  const obs = ads({ alternatives: grouped.alternatives, observations: [{ alternative: "x", metric: "signup", value: true }, { alternative: "z", metric: "signup", value: false }] });
  const kept = render("observations", { groups: ["G2"], metric: "signup" }, obs);
  H.includes(rowText(kept, "signup"), "z signup");
  H.excludes(kept, 'data-alt="x"');
});

test("preferences is an empty notice without judgments", () => {
  H.includes(H.text(render("preferences", {}, ads())), "No head-to-head judgments");
});

// ------------------------------------------------------------------ decision matrix

const SANDWICH = {
  alternatives: ["pb", { id: "jelly", label: "Jelly" }],
  criteria: [
    { id: "taste", label: "Taste", weight: 3, description: "How it tastes." },
    { id: "mess", label: "Mess", weight: 2, better: "lower" },
    { id: "effort", label: "Effort" },
  ],
  scale: { min: 1, max: 5 },
  cells: [
    { criterion: "taste", alternative: "pb", rating: 4, text: "Rich.", evidence: ["Ate it twice.", "A friend agreed."] },
    { criterion: "taste", alternative: "jelly", rating: 3 },
    { criterion: "mess", alternative: "pb", rating: 2, evidence: "Knife stuck." },
    { criterion: "mess", alternative: "jelly", rating: 5 },
    { criterion: "effort", alternative: "pb", rating: 5 },
  ],
};
const matrix = (input, comparison) => V.renderBlock({ type: "decision-matrix", ...input }, V.createContext({ comparison }));

test("decision-matrix associates ratings with evidence and marks missing assessments", () => {
  const html = matrix(SANDWICH);
  const taste = H.row(html, "Taste");
  H.includes(H.text(arm(taste, "pb")), "4 Rich. Ate it twice. A friend agreed.");
  H.includes(H.text(arm(taste, "jelly")), "3", "Jelly's taste");
  H.includes(rowText(html, "Mess"), "2 Knife stuck.");
  H.includes(rowText(html, "Effort"), "5 not rated");
  H.equal(H.count(H.text(html), "not rated"), 1, "only Jelly's effort is missing");
});

test("decision-matrix computes no total without weights", () => {
  const html = matrix({ ...SANDWICH, criteria: SANDWICH.criteria.map(({ weight, ...c }) => c) });
  H.excludes(html, "Weighted total");
  H.includes(H.text(html), "no total is computed");
});

test("decision-matrix sums weighted ratings and excludes unweighted criteria", () => {
  const html = matrix(SANDWICH);
  const totals = H.row(html, "Weighted total");
  // Mess is lower-is-better on 1–5, so 2 becomes 4 and 5 becomes 1.
  H.ok(/3×4 \+ 2×(?:4|\((?:1\+5|6)−2\)) = 20/.test(H.text(arm(totals, "pb"))), "pb: 12 + 8 = 20");
  H.ok(/3×3 \+ 2×(?:1|\((?:1\+5|6)−5\)) = 11/.test(H.text(arm(totals, "jelly"))), "jelly: 9 + 2 = 11");
  H.ok(/(?:no weight|without a weight|not in the total)[^.]*Effort/i.test(H.text(html)), "Effort named as unweighted");
});

const weighted = { ...SANDWICH, criteria: SANDWICH.criteria.map(c => c.id === "effort" ? { ...c, weight: 1 } : c) };

test("decision-matrix reports the weighted sum, not the mean", () => {
  const totals = H.row(matrix(weighted), "Weighted total");
  const pb = H.text(arm(totals, "pb"));
  H.includes(pb, "= 25", "12 + 8 + 5");
  const jelly = H.text(arm(totals, "jelly"));
  H.includes(jelly, "= 11", "9 + 2");
  H.excludes(pb, "÷ 6", "25 divided by six");
  H.excludes(jelly, "÷ 5", "11 divided by five");
});

test("decision-matrix names the skipped criterion and cautions against comparing incomplete totals", () => {
  const html = matrix(weighted);
  const totals = H.row(html, "Weighted total");
  const jelly = arm(totals, "jelly");
  H.includes(H.text(jelly), "incomplete");
  H.includes(jelly, "Effort");
  H.excludes(H.text(arm(totals, "pb")), "incomplete");
  H.excludes(H.text(totals), "highest");
  H.ok(/(?:not comparable|cannot be compared|do not compare)/i.test(H.text(html)), "warn against comparing partial and complete totals");
});

test("decision-matrix refuses to guess a scale for reversing ratings", () => {
  const html = matrix({ ...weighted, scale: undefined });
  H.excludes(H.text(html), "Weighted total");
  H.ok(/(?:min.*max|scale.*missing|no scale)/i.test(H.text(html)), "missing bounds prevent reversal");
});

const levels = {
  alternatives: ["x", "y"], criteria: [{ id: "fun", weight: 1 }], scale: { levels: ["dull", "ok", "great"] },
  cells: [{ criterion: "fun", alternative: "x", rating: "great" }, { criterion: "fun", alternative: "y", rating: "ok" }, { criterion: "fun", alternative: "y", rating: "dull" }, { criterion: "zzz", alternative: "x", rating: 1 }],
};

test("decision-matrix reads scale levels from one and uses the first repeated cell", () => {
  const html = matrix(levels);
  H.includes(rowText(html, "fun"), "great ok");
  const totals = H.row(html, "Weighted total");
  H.includes(H.text(arm(totals, "x")), "1×3 = 3");
  H.includes(H.text(arm(totals, "y")), "1×2 = 2");
});

test("decision-matrix counts stray and repeated cells", () => {
  const words = H.text(matrix(levels));
  H.ok(/1 (?:stray|unknown|cell names)/i.test(words), "one unknown criterion");
  H.ok(/1 (?:duplicate|repeat|cell repeats)/i.test(words), "one duplicate cell");
});

const measured = ads({ observations: [
  { alternative: "a1", metric: "signup", value: true }, { alternative: "a1", metric: "signup", value: false },
  { alternative: "a2", metric: "signup", value: true }, { alternative: "a2", metric: "signup", value: true }, { alternative: "a2", metric: "signup", value: null },
] });
const scored = {
  alternatives: ["a1", "a2"], scale: { levels: ["poor", "ok", "great"] }, cells: [],
  criteria: [
    { id: "fit", label: "Fit", weight: 2, scores: { a1: "great", a2: "ok", ghost: "ok" } },
    { id: "signup", label: "Sign-up rate", metric: "signup", weight: 1, note: "Measured in the pilot." },
    { id: "flag", scores: { a1: true, a2: null } },
  ],
};

test("decision-matrix uses scores as shorthand for ratings and counts unknown alternatives", () => {
  const html = matrix(scored, measured);
  H.includes(rowText(html, "flag"), "yes");
  H.excludes(rowText(html, "Fit"), "not rated");
  const totals = H.row(html, "Weighted total");
  H.includes(H.text(arm(totals, "a1")), "2×3 = 6");
  H.includes(H.text(arm(totals, "a2")), "2×2 = 4");
  H.ok(/1 (?:stray|unknown|cell names)/i.test(H.text(html)), "one unknown alternative");
});

test("decision-matrix reports measured values and invalid counts separately from weighted ratings", () => {
  const html = matrix(scored, measured);
  const rate = H.row(html, "Sign-up rate");
  H.includes(H.text(rate), "Measured in the pilot.");
  H.includes(H.text(arm(rate, "a1")), "50%");
  H.includes(H.text(arm(rate, "a2")), "100%");
  H.includes(H.text(arm(rate, "a2")), "1 invalid");
  H.excludes(H.text(arm(rate, "a1")), "invalid");
  H.ok(/(?:not scaled|excluded|not in the total)[^.]*Sign-up rate/i.test(H.text(html)), "exclude the measured criterion from totals");
});

test("decision-matrix takes its alternatives from the report's comparison", () => {
  const html = matrix({ criteria: [{ id: "k" }], cells: [{ criterion: "k", alternative: "a1", rating: 1 }] }, ads());
  H.includes(H.text(html), "Save an hour");
  H.equal(H.count(H.text(html), "not rated"), 3, "the other three alternatives were not assessed");
});

// ------------------------------------------------------------------ observations

function observed() {
  return ads({
    observations: [
      { alternative: "a1", metric: "signup", case: "us", value: true, unit: 1, source: "https://example.test/export.csv", note: "First session." },
      { alternative: "a1", metric: "signup", case: "us", value: false, unit: 2 },
      { alternative: "a2", metric: "signup", case: "uk", value: null, note: "Tracking was down." },
      { alternative: "a2", metric: "cost", case: "uk", value: 12.5, excerpt: "Invoice 4471\nline two" },
      { alternative: "b1", metric: "cost", value: "n/a", valid: false, invalid_reason: "export failed" },
      { alternative: "b1", metric: "quality", value: "good" },
    ],
    aggregates: [{ alternative: "c1", metric: "signup", k: 12, n: 340, source: "javascript:alert(1)" }, { alternative: "c1", metric: "cost", mean: 9.5, sd: 2.1, n: 40 }],
  });
}

test("observations lists every observation and every aggregate", () => {
  const html = render("observations", {}, observed());
  H.equal(H.count(html, 'data-valid="'), 6, "six observations");
  H.includes(H.text(html), "6 observations");
  H.includes(H.text(html), "2 supplied totals");
  H.includes(rowText(html, "12 of 340"), "Plain signup");
  H.includes(rowText(html, "mean"), "mean $9.50 · sd 2.1 · n 40");
});

test("observations gives the rate beside aggregate binary counts", () => {
  H.includes(rowText(render("observations", {}, observed()), "12 of 340"), "3.5%");
});

test("observations keeps missing and invalid values distinct from negative outcomes", () => {
  const html = render("observations", {}, observed());
  H.includes(H.text(html), "2 invalid");
  H.includes(rowText(html, "Tracking was down"), "invalid no value");
  H.includes(rowText(html, "export failed"), "invalid export failed");
  H.equal(H.count(html, 'data-valid="invalid"'), 2, "invalid rows");
  H.includes(rowText(html, "United States no"), "no 2");
});

test("observations supplies filters and row data for the reader", () => {
  const html = render("observations", {}, observed());
  const tools = H.element(html, "data-av-obs-controls");
  for (const key of ["alt", "case", "metric", "q"]) H.includes(tools, `data-av-obs-filter="${key}"`);
  H.includes(tools, 'data-av-obs-valid="invalid"');
  const row = H.row(html, "First session.");
  H.includes(row, 'data-case="us"');
  H.includes(row, 'data-metric="signup"');
  H.includes(row, 'data-alt="a1"');
});

test("observations exposes sorting by value", () => {
  const html = render("observations", {}, observed());
  H.ok(/sort/i.test(H.row(html, "Value")), "sortable value column");
});

test("observations lets readers filter for supplied totals", () => {
  const html = render("observations", {}, observed());
  H.ok(/aggregate|supplied totals/i.test(H.text(H.element(html, "data-av-obs-controls"))), "filter for aggregates");
});

test("observations preserves multiline excerpts and links only web sources", () => {
  const html = render("observations", {}, observed());
  H.includes(rowText(html, "Invoice 4471"), "Invoice 4471 line two");
  H.includes(H.row(html, "First session."), 'href="https://example.test/export.csv"');
  H.excludes(html, 'href="javascript:');
  H.includes(rowText(html, "12 of 340"), "javascript:alert(1)");
});

test("observations reads binary and monetary values by their metric", () => {
  const html = render("observations", {}, observed());
  H.includes(rowText(html, "First session."), "signup United States yes 1");
  H.includes(rowText(html, "United States no"), "signup United States no 2");
  H.includes(rowText(html, "Invoice 4471"), "cost uk $12.50");
});

test("observations shows the ordinal level and its position", () => {
  const quality = rowText(render("observations", {}, observed()), "quality");
  H.includes(quality, "good");
  H.includes(quality, "3 of 3");
});

test("observations is an empty notice without data", () => {
  H.includes(H.text(render("observations", {}, ads())), "No observations or supplied totals");
});

// ------------------------------------------------------------------ escaping and registration

test("every supplied text field of the judgment views renders as text", () => {
  const h = F.hostile;
  const data = {
    title: h("title"), question: h("question"),
    alternatives: [
      { id: "a", label: h("alt-label"), description: h("alt-description"), group: [h("group-1"), h("group-2")], attributes: { [h("attr-key")]: h("attr-a") }, content: `${h("text-a")}\none`, note: h("alt-note") },
      { id: "b", label: "B", attributes: { [h("attr-key")]: h("attr-b") }, content: `${h("text-b")}\none` },
    ],
    cases: [{ id: h("case"), label: h("case-label") }],
    metrics: [{ id: "m", label: h("metric-label"), kind: "numeric", unit: h("unit") }, { id: "q", kind: "preference" }],
    observations: [{ alternative: "a", metric: "m", case: h("case"), value: 1, unit: h("repeat"), note: h("obs-note"), excerpt: h("obs-excerpt"), source: h("obs-source") }, { alternative: "b", metric: "m", value: "x", valid: false, invalid_reason: h("reason") }, { alternative: h("ghost"), metric: h("ghost-metric"), value: 1 }],
    aggregates: [{ alternative: "a", metric: "m", mean: 1, note: h("agg-note"), source: h("agg-source") }],
    preferences: [{ a: "a", b: "b", winner: "a", judge: h("judge"), case: h("case") }, { a: "a", b: "b", winner: "b", judge: h("judge"), case: "other" }],
    rankings: [{ order: ["a", "b"], judge: h("ranker") }],
  };
  const dm = { criteria: [{ id: "c", label: h("criterion"), description: h("criterion-description") }], alternatives: [{ id: "a", label: h("dm-alt") }, "b"], cells: [{ criterion: "c", alternative: "a", rating: h("rating"), text: h("cell-text"), evidence: [h("evidence")] }, { criterion: "c", alternative: "b", rating: 1 }], scale: { note: h("scale-note") } };
  const ctx = V.createContext({ comparison: data });
  const out = ["alternatives", "preferences", "observations"].map(type => V.renderBlock({ type, title: h("block-title"), description: h("block-description"), note: h("block-note") }, ctx)).concat(V.renderBlock({ type: "decision-matrix", ...dm }, ctx)).join("\n");
  const raw = F.rawHostileFields(out);
  if (raw.length) H.fail(`unescaped markup from: ${raw.join(", ")}`);
  const fields = ["alt-label", "alt-description", "group-1", "attr-key", "attr-a", "text-a", "alt-note", "obs-note", "obs-excerpt", "reason", "judge", "ranker", "criterion", "cell-text", "evidence", "rating", "scale-note", "block-title"];
  H.equal(fields.filter(f => !out.includes(F.escapedHostile(f))), [], "missing escaped fields");
});

test("the judgment blocks are registered and compose into a report with the other views", () => {
  for (const t of ["alternatives", "preferences", "decision-matrix", "observations"]) H.ok(V.blockTypes().includes(t), `${t} is a block type`);
  const comparison = judged({ observations: [{ alternative: "a", metric: "signup", value: true, note: "First session." }] });
  const spec = { title: "Ads", sections: [{ title: "Setup", blocks: [{ type: "alternatives" }] }, { title: "Judged", blocks: [{ type: "preferences" }, { type: "observations" }, { type: "decision-matrix", ...SANDWICH }] }], comparison };
  const html = V.renderReport(spec);
  H.includes(H.text(arm(H.frame(html, "alternatives"), "a")), "A");
  H.includes(H.text(H.frame(html, "preferences")), "4 won of 5");
  H.includes(H.text(H.frame(html, "observations")), "First session.");
  H.includes(H.text(H.frame(html, "decision-matrix")), "Rich.");
});

test("the judgment views never print missing or malformed values", () => {
  const out = [render("alternatives", {}, ads()), render("preferences", {}, judged()), render("observations", {}, observed()), matrix(SANDWICH)].join("\n");
  for (const token of ["NaN", "undefined", "[object"]) H.excludes(out, token);
});

H.report();
