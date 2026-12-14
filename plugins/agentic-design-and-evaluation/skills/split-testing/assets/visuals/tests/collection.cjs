// A collection of reports: its composition, the index views and their designs,
// the cross-report views and two reports side by side, each drawn from the
// members' own data with the members' own arm identities. Expected rates and
// intervals are worked out by hand (Wilson for 3 of 4 is 30%–95%, for 1 of 4
// 5%–70%; Newcombe for 1 of 4 minus 3 of 4 is −79 to +14 points).
"use strict";
const fs = require("node:fs");
const path = require("node:path");
const H = require("./harness.cjs");
const F = require("./fixtures.cjs");
const { test, text } = H;

const V = H.loadVisuals();
const read = name => JSON.parse(fs.readFileSync(path.join(H.VISUALS, "examples", name), "utf8"));

/** A two-arm trial on one model: by default the reference passes 3 of 4, the candidate 1 of 4. */
function pairTrial(ids, model, cost, marks = ["PPPF", "PFFF"]) {
  const [ref, cand] = ids;
  const data = F.gridTrial({ [ref]: { c1: marks[0] }, [cand]: { c1: marks[1] } }, run => ({ usage: { cost_usd: run.arm === ref ? cost : cost * 1.2 } }));
  data.name = `${ref}-trial`;
  data.plan.arms[ref].model = model; data.plan.arms[cand].model = model;
  data.baseline = ref;
  data.ran = { first: "2026-10-15T19:00:00Z", last: "2026-10-15T19:30:00Z" };
  data.pct_vs_baseline = { [cand]: { cost_usd: { median: 0.2, mean: 0.2, n_scenarios: 1 } } };
  return data;
}
const narrative = (ids, verdict, extra = {}) => ({
  title: `Question ${ids[0]}`, question: `Does ${ids[1]} beat ${ids[0]}?`,
  decision: { verdict, headline: `Decision for ${ids[0]}.` }, baseline: ids[0],
  arms: [{ id: ids[0], label: "Reference text" }, { id: ids[1], label: "Candidate text" }], ...extra,
});
function collection() {
  return {
    title: "Collected", summary: "Every report.",
    themes: [{ id: "t1", label: "Theme one", summary: "Story one." }, { id: "t2", label: "Theme two" }],
    members: [
      { id: "alpha", theme: "t1", label: "Alpha", trial: pairTrial(["ref-gpt", "new-gpt"], "model-g", 0.1), narrative: narrative(["ref-gpt", "new-gpt"], "adopt") },
      { id: "beta", theme: "t1", label: "Beta", follows: "alpha", date: "2026-10-16", trial: pairTrial(["ref-cl", "new-cl"], "model-c", 0.2), narrative: narrative(["ref-cl", "new-cl"], "reject", { arms: [{ id: "ref-cl", label: "Old wording" }, { id: "new-cl", label: "New wording" }] }) },
      { id: "sandwich", theme: "t2", date: "2026-10-17", comparison: read("comparisons/sandwich.json"), narrative: read("comparisons/sandwich-narrative.json") },
    ],
    pairs: [{ a: "alpha", b: "beta", title: "Same question, two families" }],
  };
}
const ctxOf = data => V.createContext({ collection: data });
const render = (block, data = collection()) => V.renderBlock(block, ctxOf(data));
const layout = (html, name) => H.element(html, 'data-view="' + name + '"');
const member = (html, id) => H.element(html, 'data-member="' + id + '"');
const idsIn = html => [...html.matchAll(/data-member="([^"]+)"/g)].map(m => m[1]);
const links = html => [...html.matchAll(/href="#report\/([\w.-]+)"/g)].map(m => m[1]);
const paired = data => render({ type: "report-compare", a: "a", b: "b" }, data);
const comparisons = (a, b) => ({ members: [{ id: "a", comparison: a }, { id: "b", comparison: b }] });
const copiesOf = comparison => comparisons(comparison, comparison);
const repeat = (n, x) => Array.from({ length: n }, () => x);

// Values can be printed directly, in the data table or on a mark's tooltip.
const tipWords = card => [card.title, ...Object.values(card.rows), card.note].join(" ");
function evidence(html) {
  return [text(html), ...H.cards(html).map(tipWords)].join("\n");
}
function containsAll(words, expected, where) {
  for (const value of expected) H.includes(words, value, where + ": " + value);
}
function matchedRows(html) {
  return [...html.matchAll(/<[^>]+class="av-rc-row"/g)].map(m => H.element(html.slice(m.index), "av-rc-row"));
}
function apartOnly(html, what) {
  H.includes(text(html), "never subtracted", what);
  H.excludes(text(html), "B − A", what + ": a difference");
  H.equal(matchedRows(html).length, 0, what + ": no shared scale");
}
function commonCases(words, count, what) {
  const stated = words.match(/(\d+) cases? in (?:common|both)\b/);
  H.equal(stated && Number(stated[1]), count, what + ": cases in common");
}
function noRelativeChange(data, what) {
  for (const type of ["shifts", "reports"]) {
    const html = render({ type }, data);
    H.excludes(html, "av-shift-line", what + ": a connector in " + type);
    H.ok(!/[+−]\d+(?:\.\d+)? (?:pts|places?)/.test(evidence(html)), what + ": a change in " + type);
  }
}

// ------------------------------------------------------------------ composition

test("the collection composition opens with the glance and the index, then the cross-report views that have content", () => {
  const data = collection();
  const spec = V.collectionReport(data);
  H.equal(H.plain(spec.sections.map(s => s.id)), ["glance", "reports", "shifts", "cost-gain", "timeline", "matchups"], "section ids");
  H.equal(H.plain(V.COLLECTION_SECTION_IDS), ["glance", "reports", "shifts", "cost-gain", "timeline", "matchups"], "every section id");
  const figures = H.plain(spec.sections[0].blocks[0].items);
  H.equal(figures.find(f => f.label === "Reports"), { value: 3, label: "Reports", note: "2 trials, 1 comparison" }, "the reports figure");
  H.equal(figures.find(f => f.label === "Trial runs"), { value: 16, label: "Trial runs", note: "16 valid, 0 invalid; the other reports hold 16 observations, 4 judgments" }, "trial runs, and the comparison's evidence by kind");
  H.equal([figures.find(f => f.label === "Adopted").value, figures.find(f => f.label === "Not adopted").value], [2, 1], "decisions");
  H.ok(spec.collection === data, "the spec carries the very collection it was composed from");
  H.equal(spec.title, "Collected", "its title");
});

test("a member's full report is the composition its standalone file draws", () => {
  const data = collection();
  H.equal(H.plain(V.memberReport(data, "alpha")), H.plain(V.trialReport(data.members[0].trial, data.members[0].narrative)), "trial member");
  H.equal(H.plain(V.memberReport(data, "sandwich")), H.plain(V.comparisonReport(data.members[2].comparison, data.members[2].narrative)), "comparison member");
  H.equal(V.memberReport(data, "nope"), null, "an unknown member");
});

test("a collection without members or one that is not an object is refused by the composition", () => {
  let threw = 0;
  for (const bad of [null, {}, { members: "x" }]) try { V.collectionReport(bad); } catch { threw++; }
  H.equal(threw, 3, "refusals");
});

// ------------------------------------------------------------------ the index and its designs

test("the index lists every report by theme, with its stamp, evidence and follow-up links", () => {
  const cards = layout(render({ type: "reports" }), "cards");
  H.equal(idsIn(cards), ["alpha", "beta", "sandwich"], "one entry per report");
  const alpha = member(cards, "alpha"), beta = member(cards, "beta");
  containsAll(text(alpha), ["Adopt", "Theme one", "Decision for ref-gpt.", "8 runs"], "Alpha");
  H.includes(alpha, 'href="#report/alpha"');
  H.includes(text(cards), "Story one.", "the theme's story");
  H.includes(text(beta), "Follows Alpha");
  H.includes(beta, 'href="#report/alpha"');
  H.includes(beta, 'href="#compare/alpha/beta"');
});

function trialIntervals(words) {
  containsAll(words, ["3 of 4 passed (75%)", "1 of 4 passed (25%)"], "Alpha");
  H.ok(/\b30%\s*(?:–|to)\s*95%/.test(words), "Wilson interval for the reference");
  H.ok(/\b5%\s*(?:–|to)\s*70%/.test(words), "Wilson interval for the candidate");
}

test("each card gives the exact values and their uncertainty, including small denominators", () => {
  const cards = layout(render({ type: "reports" }), "cards");
  const alpha = evidence(member(cards, "alpha"));
  trialIntervals(alpha);
  containsAll(alpha, ["−50 pts", "−79", "+14 pts"], "Alpha");
  H.includes(evidence(member(cards, "sandwich")), "won 2 of 2 decisive judgments (100%)", "the tie and unreached judgment are not decisive");
});

test("the requested layouts choose the switcher options and initial layout", () => {
  const options = html => [...html.matchAll(/data-av-layout="([^"]+)"/g)].map(m => m[1]);
  H.equal(options(render({ type: "reports" })), ["cards", "list", "table", "matrix"], "defaults");
  const ordered = render({ type: "reports", layouts: ["list", "cards", "zz"] });
  H.equal(options(ordered), ["list", "cards"], "requested order");
  H.includes(ordered, 'data-layout="list"', "first opens");
  const table = render({ type: "reports", layouts: ["table", "zz"] });
  H.equal(options(table), [], "no switcher for one design");
  H.equal(H.count(table, "data-view="), 1, "only the table");
  H.includes(layout(table, "table"), 'data-av-pick="alpha"', "the table can pick reports to compare");
});

test("every index layout opens every report, including a report without a model", () => {
  const html = render({ type: "reports" });
  for (const name of ["cards", "list", "table", "matrix"]) {
    const view = layout(html, name);
    for (const id of ["alpha", "beta", "sandwich"]) H.includes(view, 'href="#report/' + id + '"', name + " opens " + id);
  }
  const matrix = text(layout(html, "matrix"));
  containsAll(matrix, ["model-g", "model-c", "Adopt", "Do not adopt"], "models and decisions");
  H.excludes(matrix, "%", "the matrix shows decisions, not rates");
});

test("members and themes draw a subset in any view", () => {
  H.equal(idsIn(render({ type: "reports", layouts: ["cards"], members: ["beta"] })), ["beta"], "members");
  H.equal(links(render({ type: "decisions", themes: ["t2"] })), ["sandwich"], "themes");
  H.includes(text(render({ type: "shifts", members: ["nope"] })), "No report", "an empty subset says so");
});

test("the decision board tallies each theme and links each decision to its report", () => {
  const html = render({ type: "decisions" });
  H.equal(links(html), ["alpha", "beta", "sandwich"], "one link per decision");
  containsAll(text(html), ["2 reports · 1 adopt, 1 do not adopt", "1 report · 1 adopt"], "theme counts");
  for (const [id, stamp] of [["alpha", "Adopt"], ["beta", "Do not adopt"], ["sandwich", "Adopt"]]) {
    H.includes(text(H.element(html, 'href="#report/' + id + '"')), stamp, id + " decision");
  }
});

// ------------------------------------------------------------------ cross-report views

test("shifts identify the reference on each model and state the change and its interval", () => {
  const html = render({ type: "shifts" });
  for (const [id, name, model, ref] of [["alpha", "Alpha", "model-g", "Reference text"], ["beta", "Beta", "model-c", "Old wording"]]) {
    const entry = member(html, id);
    H.includes(evidence(entry), ref + ": 3 of 4 passed (75%)", id + " reference");
    H.ok(H.cards(entry).some(c => c.title.startsWith(ref + ":") && /reference/i.test(c.title.slice(ref.length))), id + " labelled as reference");
    containsAll(text(H.row(html, name)), [model, ref, "−50 pts", "−79 pts to +14 pts"], id);
  }
});

test("the data behind shifts includes each setup's counts and uncertainty", () => {
  const words = evidence(render({ type: "shifts", members: ["alpha"] }));
  trialIntervals(words);
});

test("cost against gain keeps each trial's own cost difference and setup identity", () => {
  const data = collection();
  data.members[1].trial.pct_vs_baseline["new-cl"].cost_usd.median = -0.1;
  const html = render({ type: "cost-gain" }, data);
  for (const [id, label, setup, arm, cost] of [["alpha", "Alpha", "Candidate text", "new-gpt", "+20%"], ["beta", "Beta", "New wording", "new-cl", "−10%"]]) {
    containsAll(text(H.row(html, label)), [setup, "−50 pts", "−79 pts to +14 pts", cost], id);
    const point = H.element(html, 'href="#report/' + id + '"');
    H.includes(evidence(point), cost, id + " cost on the plot");
    H.includes(point, V.createContext(V.memberReport(data, id)).arms.color(arm), id + " keeps its report's color");
  }
});

test("the timeline orders reports by when they ran and links each follow-up both ways", () => {
  const html = render({ type: "timeline" });
  H.equal(idsIn(html), ["alpha", "beta", "sandwich"], "reports in the order they ran");
  const alpha = member(html, "alpha"), beta = member(html, "beta");
  H.includes(text(alpha), "15 Oct 2026"); H.includes(text(beta), "16 Oct 2026");
  H.includes(text(member(html, "sandwich")), "17 Oct 2026");
  H.includes(text(alpha), "Followed by Beta"); H.includes(alpha, 'href="#report/beta"');
  H.includes(text(beta), "Follows Alpha"); H.includes(beta, 'href="#report/alpha"');
  H.includes(beta, 'href="#compare/alpha/beta"');
  H.includes(text(alpha), "19:00 UTC", "the data's own start time");
});

test("matchups pair the author's pairs and each follow-up once", () => {
  const html = render({ type: "matchups" });
  H.equal(H.count(html, 'href="#compare/alpha/beta"'), 1, "the pair and follow-up name the same reports");
  containsAll(text(html), ["Same question, two families", "adopt in A", "do not adopt in B", "model-g in A", "model-c in B"], "matchup");
});

test("side by side, setups match across model suffixes and an unknown report is named", () => {
  const html = render({ type: "report-compare", a: "alpha", b: "beta" });
  commonCases(text(html), 1, "shared case");
  const rows = matchedRows(html);
  H.equal(rows.length, 2, "both setups matched");
  containsAll(evidence(rows[0]), ["Reference text", "Old wording", "same id apart from -gpt and -cl", "3 of 4 passed (75%)", "B − A: 0 pts"], "references");
  containsAll(evidence(rows[1]), ["Candidate text", "New wording", "1 of 4 passed (25%)", "B − A: 0 pts"], "candidates");
  containsAll(text(render({ type: "report-compare", a: "alpha", b: "zz" })), ["zz", "not a report"], "unknown member");
});

test("both reports' own decisions and results can be read in full side by side", () => {
  const html = render({ type: "report-compare", a: "alpha", b: "beta" });
  for (const id of ["alpha", "beta"]) H.includes(html, 'href="#report/' + id + '"');
  H.equal(H.count(html, 'data-av-block="verdict"'), 2, "each report's full verdict");
  H.equal(H.count(html, 'data-av-block="ladder"'), 2, "each trial's results");
  containsAll(text(html), ["Decision for ref-gpt.", "Decision for ref-cl."], "both headlines");
});
test("collection views without a collection render a notice naming what they need", () => {
  for (const type of ["decisions", "reports", "shifts", "cost-gain", "timeline", "matchups", "report-compare"]) {
    const html = V.renderBlock({ type, a: "x", b: "y" }, V.createContext({}));
    H.includes(text(H.frame(html, type)), "needs a collection", type + " reason");
  }
});

test("a collection's untrusted text stays text in every view", () => {
  const data = collection();
  data.title = F.hostile("title"); data.themes[0].label = F.hostile("theme"); data.themes[0].summary = F.hostile("story");
  Object.assign(data.members[0], { label: F.hostile("label"), note: F.hostile("note"), models: [F.hostile("model")] });
  data.members[0].narrative.decision.headline = F.hostile("headline"); data.members[0].narrative.decision.label = F.hostile("stamp");
  data.pairs[0].title = F.hostile("pair");
  const html = V.renderReport(V.collectionReport(data)) + render({ type: "reports" }, data) + render({ type: "report-compare", a: "alpha", b: "beta" }, data);
  H.equal(F.rawHostileFields(html), [], "raw hostile markup");
  H.includes(html, F.escapedHostile("headline"), "escaped headline");
});

test("reader addresses name a report or two, and nothing else", () => {
  H.equal(H.plain(V.readerRoute("#report/alpha")), { kind: "report", id: "alpha", base: "#report/alpha" }, "a report");
  H.equal(H.plain(V.readerRoute("#report/alpha/runs?outcome=fail")), { kind: "report", id: "alpha", base: "#report/alpha" }, "an address inside it");
  H.equal(H.plain(V.readerRoute("#compare/alpha/beta")), { kind: "compare", a: "alpha", b: "beta", base: "#compare/alpha/beta" }, "two reports");
  H.equal([V.readerRoute("#runs"), V.readerRoute("#report/9x"), V.readerRoute("#compare/a"), V.readerRoute("")], [null, null, null, null], "other addresses");
});

// ------------------------------------------------------------------ regressions from review

/** Two trials of one question: A's reference passes 3 of 4, B's 1 of 4. */
function directional() {
  return { members: [
    { id: "first", label: "First", trial: pairTrial(["ref-gpt", "new-gpt"], "m", 0.1), narrative: narrative(["ref-gpt", "new-gpt"], "adopt") },
    { id: "second", label: "Second", trial: pairTrial(["ref-cl", "new-cl"], "m", 0.1, ["PFFF", "PPPF"]), narrative: narrative(["ref-cl", "new-cl"], "adopt") },
  ] };
}

test("side by side, B minus A keeps its sign and its interval, and swapping A and B reverses both", () => {
  const refs = (a, b) => evidence(matchedRows(render({ type: "report-compare", a, b }, directional()))[0]);
  containsAll(refs("first", "second"), ["A · Reference text: 3 of 4 passed (75%)", "B · Reference text: 1 of 4 passed (25%)", "B − A: −50 pts", "−79 pts to +14 pts"], "reference, first to second");
  containsAll(refs("second", "first"), ["A · Reference text: 1 of 4 passed (25%)", "B · Reference text: 3 of 4 passed (75%)", "B − A: +50 pts", "−14 pts to +79 pts"], "reference, reversed");
});

/** One binary metric per comparison: x succeeds k of n, y succeeds n − k of n. */
function single(metric, better, k, n, extra = {}) {
  const obs = (alt, hits) => Array.from({ length: n }, (_, i) => ({ alternative: alt, metric, value: i < hits }));
  return { alternatives: [{ id: "x" }, { id: "y" }], baseline: "x", metrics: [{ id: metric, kind: "binary", primary: true, ...(better ? { better } : {}) }], observations: [...obs("x", k), ...obs("y", n - k)], ...extra };
}

test("reports on different measures are shown apart, never subtracted", () => {
  const data = { members: [{ id: "a", comparison: single("success", "higher", 75, 100) }, { id: "b", comparison: single("defect", "lower", 25, 100) }] };
  const html = render({ type: "report-compare", a: "a", b: "b" }, data);
  apartOnly(html, "different measures");
  H.includes(text(html), "A measures success and B measures defect");
});

test("judging a change needs a direction and an interval excluding zero", () => {
  const shift = (better, k, n) => text(member(render({ type: "shifts" }, { members: [{ id: "d", comparison: single("defect", better, k, n) }] }), "d"));
  H.includes(shift("lower", 25, 100), "+50 pts worse", "more defects");
  H.includes(shift("lower", 75, 100), "−50 pts better", "fewer defects");
  for (const neutral of [shift(null, 25, 100), shift("lower", 1, 4)]) {
    H.includes(neutral, "+50 pts");
    H.ok(!/pts (better|worse)/.test(neutral), "no direction or interval spanning zero");
  }
});

test("a comparison's evidence is counted as the comparison engine reads it, judgments, rankings and totals apart", () => {
  const nul = { members: [{ id: "n", comparison: { alternatives: [{ id: "x" }], metrics: [{ id: "m", kind: "binary" }], observations: [{ alternative: "x", metric: "m", value: null }] } }] };
  const s = H.plain(V.collectionModel(nul).members[0]);
  H.equal([s.valid, s.invalid, s.evidence], [0, 1, [{ n: 1, noun: "observation", invalid: 1 }]], "a missing value is invalid");
  const sandwich = H.plain(V.collectionModel(collection()).byId.get("sandwich").evidence);
  H.equal(sandwich, [{ n: 16, noun: "observation", invalid: 2 }, { n: 4, noun: "judgment" }], "observations (Dee's two jelly ratings invalid) and judgments, each counted");
  containsAll(text(render({ type: "reports", layouts: ["cards"], members: ["sandwich"] })), ["16 observations", "2 invalid", "4 judgments"], "evidence counts");
});

test("a member's numeric or ordinal primary metric is drawn on its own scale with its own words", () => {
  const numeric = { alternatives: [{ id: "x" }, { id: "y" }], metrics: [{ id: "minutes", kind: "numeric", unit: "min", primary: true, better: "lower" }],
    observations: [2, 4, 6].map(v => ({ alternative: "x", metric: "minutes", value: v })).concat([5, 7, 9].map(v => ({ alternative: "y", metric: "minutes", value: v }))), baseline: "x" };
  const words = evidence(render({ type: "reports", layouts: ["cards"] }, { members: [{ id: "n", comparison: numeric }] }));
  containsAll(words, ["mean 4 min (n = 3)", "mean 7 min (n = 3)", "+3 min"], "means and change in minutes");
  const ordinal = { alternatives: [{ id: "x" }], metrics: [{ id: "taste", kind: "ordinal", levels: ["meh", "good", "great"], primary: true }], observations: ["meh", "great", "great"].map(v => ({ alternative: "x", metric: "taste", value: v })) };
  H.includes(evidence(render({ type: "reports", layouts: ["cards"] }, { members: [{ id: "o", comparison: ordinal }] })), "median level “great” (n = 3)", "the median of meh, great, great");
});

test("an explicit members list keeps its order in every grouped view", () => {
  const first = (html, ids) => ids.map(id => html.indexOf(`href="#report/${id}"`));
  for (const type of ["reports", "decisions", "shifts"]) {
    const [b, a] = first(render({ type, members: ["beta", "alpha"] }), ["beta", "alpha"]);
    H.ok(b >= 0 && a > b, `${type}: beta before alpha`);
    // Interleaved themes (alpha and beta in t1, sandwich in t2) keep the sequence asked for, not one group per theme.
    const [x, y, z] = first(render({ type, members: ["alpha", "sandwich", "beta"] }), ["alpha", "sandwich", "beta"]);
    H.ok(x >= 0 && y > x && z > y, `${type}: alpha, sandwich, beta in that order (${[x, y, z]})`);
  }
});

test("an impossible date triggers a warning and falls back to the trial date", () => {
  const data = collection(); data.members[1].date = "2026-02-30";
  H.equal(H.plain(V.validateCollection(data)).filter(p => p.where === "collection.members[1].date").map(p => p.message), ['"2026-02-30" is not a calendar day written YYYY-MM-DD, alone or with a time such as T09:30:00Z, so it is not used'], "warning");
  const html = render({ type: "timeline" }, data);
  H.excludes(html, "could not render", "a render failure");
  H.includes(text(member(html, "beta")), "15 Oct 2026", "beta falls back to the trial's day");
});

test("a member can be a finished specification of any blocks, with its decision from its verdict block", () => {
  const spec = { title: "Hand-built", sections: [{ title: "Decision", blocks: [{ type: "verdict", verdict: "reject", label: "Keep the old one", headline: "The new one lost." }, { type: "text", text: "Why." }] }] };
  const data = { members: [{ id: "custom", spec }, { id: "alpha", trial: pairTrial(["a", "b"], "m", 0.1) }] };
  const s = H.plain(V.collectionModel(data).byId.get("custom"));
  H.equal([s.kind, s.verdict, s.stamp, s.headline, s.title], ["spec", "reject", "Keep the old one", "The new one lost.", "Hand-built"], "its summary");
  H.ok(V.memberReport(data, "custom") === spec, "it opens as written");
  containsAll(text(member(render({ type: "reports", layouts: ["cards"] }, data), "custom")), ["Hand-built", "Keep the old one", "The new one lost.", "views only"], "the specification's card");
  const bad = { members: [{ id: "custom", spec: { title: "x", sections: [{ title: "S", blocks: [{ type: "verdit" }] }] }, narrative: {} }, { id: "two", spec: {}, trial: pairTrial(["a", "b"], "m", 0.1) }] };
  H.equal(H.plain(V.validateCollection(bad)).map(p => `${p.level} ${p.where}: ${p.message}`), [
    'error collection: missing "story", which tells a reader new to this work what it is about',
    'error collection.readings: no reading for the "glance" section',
    'error collection.readings: no reading for the "reports" section',
    'error collection.readings: no reading for the "shifts" section',
    'error collection.members[0].spec.sections[0].blocks[0]: unknown block type "verdit"',
    'error collection.members[0].spec: missing "story", which tells a reader new to this work what it is about',
    "error collection.members[0].spec.sections[0]: says nothing about what its views show for this data",
    'error collection.members[1]: has more than one of "trial", "comparison" and "spec"',
    "warning collection.members[0].narrative: a specification replaces the composition a narrative shapes, so this narrative is not used",
  ], "the collection's own story and readings, then the member's checks under its place");
});

test("the By model design lets any report be picked for comparison", () => {
  const html = render({ type: "reports", layouts: ["matrix"] });
  const matrix = layout(html, "matrix");
  for (const id of ["alpha", "beta", "sandwich"]) H.includes(matrix, 'data-av-pick="' + id + '"', id + " can be picked");
});

test("the index table counts every kind of evidence, and a trial's passes as counts", () => {
  // A comparison judged only head to head (three judgments, no observation) and a trial of 3 + 1 passes of 8 runs.
  const judged = { title: "Picks", alternatives: [{ id: "x", label: "X" }, { id: "y", label: "Y" }],
    metrics: [{ id: "pick", label: "Pick", kind: "preference", primary: true }],
    preferences: [{ a: "x", b: "y", winner: "x", metric: "pick" }, { a: "x", b: "y", winner: "x", metric: "pick" }, { a: "x", b: "y", winner: "y", metric: "pick" }] };
  const data = { title: "Evidence", members: [
    { id: "judged", label: "Judged", comparison: judged, narrative: { decision: { verdict: "adopt", headline: "X." } } },
    { id: "ran", label: "Ran", trial: pairTrial(["ref", "new"], "m", 0.1), narrative: narrative(["ref", "new"], "adopt") },
  ] };
  const html = V.renderReport({ title: "T", collection: data, sections: [{ title: "Index", blocks: [{ type: "reports", layouts: ["table"], read: { says: "Two reports." } }] }] });
  const table = layout(H.frame(html, "reports"), "table");
  H.includes(text(member(table, "judged")), "3 judgments");
  containsAll(text(member(table, "ran")), ["8 runs", "4 of 8"], "trial counts");
});

test("the shifts section speaks of pass rates only when every report it draws is a trial", () => {
  const shifts = data => V.collectionReport(data).sections.find(sec => sec.id === "shifts");
  const trials = shifts({ ...collection(), members: collection().members.filter(m => m.trial) });
  H.equal([trials.title, /0–100% scale per model/.test(trials.lead)], ["How the pass rates moved", true], "trials alone");
  const numeric = { alternatives: [{ id: "x" }, { id: "y" }], metrics: [{ id: "minutes", kind: "numeric", unit: "min", primary: true, better: "lower" }],
    observations: [2, 4, 6].map(v => ({ alternative: "x", metric: "minutes", value: v })).concat([5, 7, 9].map(v => ({ alternative: "y", metric: "minutes", value: v }))), baseline: "x" };
  const mixed = shifts({ ...collection(), members: [...collection().members, { id: "n", comparison: numeric }] });
  H.ok(!/pass rate/.test(mixed.title + mixed.lead), `no pass rates for a numeric member: ${mixed.title} / ${mixed.lead}`);
  H.ok(!/0–100% scale per model/.test(mixed.lead), "nor one 0–100% scale for every report");
  H.includes(mixed.lead, "its own", "each measure on its own scale");
});

test("ordinal ratings share a scale only when their ordered levels are the same", () => {
  // The reviewer's reproduction: one setup rated "good" in both reports, on ["bad", "ok", "good"] in A and ["bad", "good"] in B.
  const rated = levels => ({ alternatives: [{ id: "x" }], metrics: [{ id: "taste", kind: "ordinal", levels, better: "higher", primary: true }], observations: [{ alternative: "x", metric: "taste", value: "good" }] });
  const pair = (a, b) => ({ members: [{ id: "a", comparison: rated(a) }, { id: "b", comparison: rated(b) }] });
  const apart = render({ type: "report-compare", a: "a", b: "b" }, pair(["bad", "ok", "good"], ["bad", "good"]));
  apartOnly(apart, "different levels");
  H.includes(text(apart), "different ordered levels (A: bad, ok, good; B: bad, good)", "both scales");
  H.equal(H.count(text(apart), "median level “good”"), 2, "one rating on each scale");
  apartOnly(paired(pair(["bad", "ok", "good"], ["good", "ok", "bad"])), "reversed levels");
  const together = paired(pair(["bad", "ok", "good"], ["bad", "ok", "good"]));
  H.equal(matchedRows(together).length, 1, "equal ordered levels share a scale");
  H.equal(H.count(evidence(together), "median level “good”"), 2, "both ratings match");
  H.excludes(text(together), "B − A:", "ordinal positions cannot be subtracted");
  // The page that sets them side by side says so in its own story and reading.
  const page = V.compareReport(pair(["bad", "ok", "good"], ["bad", "good"]), "a", "b");
  H.includes(page.sections[0].reading, "different ordered levels", "the page's reading");
});

test("every measure kind set side by side checks what must match: units, direction and kind", () => {
  const pair = (a, b) => paired(comparisons(a, b));
  // Numbers in different units, or with opposite directions, stay apart.
  const timed = (unit, better) => ({ alternatives: [{ id: "x" }], metrics: [{ id: "time", kind: "numeric", unit, better, primary: true }], observations: [3, 5].map(value => ({ alternative: "x", metric: "time", value })) });
  H.includes(text(pair(timed("min", "lower"), timed("s", "lower"))), "A and B both measure time, but in different units (A: min; B: s)", "units");
  H.includes(text(pair(timed("min", "lower"), timed("min", "higher"))), "A and B both measure time, but in different directions (A: lower is better; B: higher is better)", "directions");
  H.includes(text(pair(timed("min", "lower"), timed("min", "lower"))), "B − A: 0 min", "same unit and direction");
  // Rates of different kinds stay apart; the same kind shares a scale.
  const rate = kind => ({ alternatives: [{ id: "x" }], metrics: [{ id: "ok", kind, primary: true }], observations: kind === "count" ? [{ alternative: "x", metric: "ok", value: 3, n: 4 }] : [true, false].map(value => ({ alternative: "x", metric: "ok", value })) });
  H.includes(text(pair(rate("binary"), rate("count"))), "A and B both measure ok, but as binary and count values", "kinds");
  H.includes(text(pair(rate("count"), rate("count"))), "B − A: 0 pts", "same kind");
});

test("a difference with no interval says why: pooled over cases, or a spread that is missing", () => {
  const timed = value => ({ alternatives: [{ id: "x" }], cases: [{ id: "c" }], metrics: [{ id: "time", kind: "numeric", unit: "min", better: "lower", primary: true }], observations: [{ alternative: "x", case: "c", metric: "time", value }] });
  const html = render({ type: "report-compare", a: "a", b: "b" }, { members: [{ id: "a", comparison: timed(3) }, { id: "b", comparison: timed(4) }] });
  containsAll(text(html), ["B − A: +1 min", "no interval: a spread is missing"], "one value each on one case");
  H.excludes(text(html), "pooled over cases", "not a pooling it never did");
});

test("ties and unreached judgments give no value and no invented reason", () => {
  const only = winner => ({ alternatives: [{ id: "x" }, { id: "y" }], metrics: [{ id: "pick", kind: "preference", better: "higher", primary: true }], preferences: [{ a: "x", b: "y", winner }] });
  for (const winner of ["tie", null]) {
    const data = { members: [{ id: "a", comparison: only(winner) }, { id: "b", comparison: only(winner) }] };
    const html = text(render({ type: "report-compare", a: "a", b: "b" }, data));
    H.excludes(html, "not recorded", `no claim of supplied totals (${winner})`);
    H.excludes(html, "faced different opponents", `no claim of different opponents (${winner})`);
    H.excludes(V.compareReport(data, "a", "b").sections[0].reading, "faced different opponents", `nor in the page's reading (${winner})`);
  }
});

test("the index never orders a change in preference or rank against another report's", () => {
  // The reviewer's partial rankings, with y as reference and z in a group of its own, so x's change is each report's only one.
  const ranked = orders => ({ alternatives: [{ id: "x" }, { id: "y" }, { id: "z", group: "other" }], baseline: "y", metrics: [{ id: "place", kind: "rank", better: "lower", primary: true }], rankings: orders.map(order => ({ order })) });
  const html = render({ type: "reports", layouts: ["table"] }, { members: [{ id: "a", comparison: ranked([["x", "y"], ["z", "y"]]) }, { id: "b", comparison: ranked([["z", "x"], ["z", "y"]]) }] });
  H.equal(idsIn(html), ["a", "b"], "both reports");
  H.ok(!/[+−]\d+(?:\.\d+)? places?/.test(text(html)), "no change from reference to sort");
});

test("a difference of means with no spread in either report says so, and claims no interval it does not have", () => {
  const timed = values => ({ alternatives: [{ id: "x" }], cases: [{ id: "c" }], metrics: [{ id: "time", kind: "numeric", unit: "min", better: "lower", primary: true }], observations: values.map(value => ({ alternative: "x", case: "c", metric: "time", value })) });
  const html = render({ type: "report-compare", a: "a", b: "b" }, { members: [{ id: "a", comparison: timed([3, 3]) }, { id: "b", comparison: timed([4, 4]) }] });
  containsAll(text(html), ["B − A: +1 min", "no interval: neither report's values vary"], "zero spread");
  H.excludes(html, "with a 95% Welch interval", "no claim of an interval");
});

test("preference and rank values are never set against another report's", () => {
  // The probe: x faces only y; in A it wins 9 on case c1 and loses 1 on c2, in B the reverse.
  const judged = prefs => ({ alternatives: [{ id: "x" }, { id: "y" }], cases: [{ id: "c1" }, { id: "c2" }], metrics: [{ id: "pick", kind: "preference", better: "higher", primary: true }], preferences: prefs.map(([a, b, winner, c]) => ({ a, b, winner, case: c })) });
  const over = paired(comparisons(judged([...repeat(9, ["x", "y", "x", "c1"]), ["x", "y", "y", "c2"]]), judged([["x", "y", "x", "c1"], ...repeat(9, ["x", "y", "y", "c2"])])));
  for (const html of [over, paired(comparisons(judged([["x", "y", "x", "c1"]]), judged([["x", "y", "x", "c1"]])))]) {
    apartOnly(html, "preference values");
  }
  H.includes(text(over), "a share of decisive judgments that depends on who else was judged and how often", "why");
  H.includes(text(over), "A · pick x won 9 of 10 decisive judgments (90%)", "A's value in its own words");
  H.includes(text(over), "B · pick x won 1 of 10 decisive judgments (10%)", "B's");
  const ranked = orders => ({ alternatives: ["x", "y", "z"].map(id => ({ id })), metrics: [{ id: "place", kind: "rank", better: "lower", primary: true }], rankings: orders.map(order => ({ order })) });
  const ranks = paired(comparisons(ranked([["x", "y", "z"]]), ranked([["x", "y", "z"]])));
  apartOnly(ranks, "identical rankings");
  H.includes(text(ranks), "A and B both measure place, a mean rank that depends on who else was ranked and how often", "why");
  H.includes(text(ranks), "x mean rank 1 (n = 1)", "each value in its own words");
});

test("the earlier preference and rank probes, and their controls, are all shown apart with no change", () => {
  const judged = (prefs, ids = ["x", "y", "z"]) => ({ alternatives: ids.map(id => ({ id })), metrics: [{ id: "pick", kind: "preference", better: "higher", primary: true }], preferences: prefs.map(([a, b, winner]) => ({ a, b, winner })) });
  const ranked = orders => ({ alternatives: [...new Set(orders.flat())].map(id => ({ id })), metrics: [{ id: "place", kind: "rank", better: "lower", primary: true }], rankings: orders.map(order => ({ order })) });
  const probes = {
    "different opponents": comparisons(judged([["x", "y", "x"], ["z", "y", "z"]]), judged([["z", "x", "z"], ["z", "y", "z"]])),
    "different opponent mix": comparisons(judged([...repeat(9, ["x", "y", "x"]), ["z", "x", "z"]]), judged([["x", "y", "x"], ...repeat(9, ["z", "x", "z"])])),
    "the same pair judged": comparisons(judged([["x", "y", "x"]], ["x", "y"]), judged([["x", "y", "y"]], ["x", "y"])),
    "3 places against 5": comparisons(ranked([["y", "x", "z"]]), ranked([["y", "x", "z", "u", "v"]])),
    "partial rankings": comparisons(ranked([["x", "y"], ["z", "y"]]), ranked([["z", "x"], ["z", "y"]])),
    "different ranking mix": comparisons(ranked([...repeat(9, ["x", "y"]), ["z", "x"]]), ranked([["x", "y"], ...repeat(9, ["z", "x"])])),
    "the same rankings": comparisons(ranked([["x", "y"], ["z", "y"]]), ranked([["y", "x"], ["y", "z"]])),
  };
  for (const [name, data] of Object.entries(probes)) {
    apartOnly(paired(data), name);
    H.excludes(V.compareReport(data, "a", "b").sections[0].reading, "sit on one scale", `the page's reading (${name})`);
  }
});

test("a change across reports is averaged over the cases both ran, each case weighted equally", () => {
  const pass = (marks, cases = ["easy", "hard"]) => ({ alternatives: [{ id: "x" }], cases: cases.map(id => ({ id })), metrics: [{ id: "ok", kind: "binary", better: "higher", primary: true }], observations: marks.map(([c, v]) => ({ alternative: "x", case: c, metric: "ok", value: v })) });
  // The probe: easy always passes and hard always fails in both; A ran 9 easy and 1 hard, B the reverse. Each case is
  // unchanged, so the case-balanced averages are 50% and 50%, and the line is flat.
  const mixed = paired(comparisons(pass([...repeat(9, ["easy", true]), ["hard", false]]), pass([["easy", true], ...repeat(9, ["hard", false])])));
  containsAll(evidence(mixed), ["A · x: 9 of 10 across 2 cases", "B · x: 1 of 10 across 2 cases", "B − A: 0 pts", "averaged over cases, no interval", "each case weighted equally"], "case mix");
  H.excludes(text(mixed), "different proportions", "nothing kept apart");
  // Shared cases with one invalid run on one side: the line is kept. A: easy 3 of 3, hard 0 of 3 (50%); B: easy 2 of 2
  // valid (one invalid), hard 2 of 3, so (100% + 66.7%) / 2 = 83.3%: +33 points.
  const trials = { members: [{ id: "a", trial: F.gridTrial({ x: { easy: "PPP", hard: "FFF" } }) }, { id: "b", trial: F.gridTrial({ x: { easy: "PPX", hard: "PPF" } }) }] };
  const kept = paired(trials);
  containsAll(text(kept), ["B − A: +33 pts", "averaged over cases, no interval"], "valid repeats");
  // Partial overlap: A ran three cases, B two; the line covers the two both ran and says so.
  const partial = paired(comparisons(pass([["easy", true], ["hard", false], ["extra", true]], ["easy", "hard", "extra"]), pass([["easy", true], ["hard", true]])));
  containsAll(text(partial), ["B − A: +50 pts", "A ran 3 cases and B 2", "covers only the 2 both ran"], "partial coverage");
  // One shared case among more: that case's own comparison, with its interval. Newcombe for 1 of 1 minus 0 of 1: Wilson
  // gives 0.2065–1 and 0–0.7935, so 1 − √(0.7935² + 0.7935²) = −0.122 to 1.
  const one = paired(comparisons(pass([["easy", false], ["hard", false]]), pass([["easy", true]], ["easy"])));
  containsAll(text(one), ["B − A: +100 pts", "−12 pts to +100 pts", "A ran 2 cases and B 1", "covers only the 1 both ran"], "one shared case");
  // No case in common: the values are shown apart.
  const none = paired(comparisons(pass([["c1", true]], ["c1"]), pass([["c2", false]], ["c2"])));
  H.excludes(text(none), "B − A", "no difference");
  H.includes(text(none), "ran no case in common in the two reports (A: c1; B: c2)", "why");
  // The values behind the change must be available even when the pooled values differ.
  containsAll(evidence(mixed), ["A 50%", "B 50%"], "unchanged cases");
  containsAll(evidence(kept), ["A 50%", "B 83%"], "invalid repeat");
  containsAll(evidence(one), ["easy", "A 0%", "B 100%"], "one case");
});

test("matched means and ordinal levels give each shared case equal weight", () => {
  const compare = (a, b) => paired(comparisons(a, b));
  // A numeric measure averages each case's mean; an ordinal one takes the median level of the cases weighted equally.
  const timed = obs => ({ alternatives: [{ id: "x" }], cases: [{ id: "c1" }, { id: "c2" }], metrics: [{ id: "t", kind: "numeric", unit: "min", better: "lower", primary: true }], observations: obs.map(([c, value]) => ({ alternative: "x", case: c, metric: "t", value })) });
  const means = compare(timed([["c1", 3], ...repeat(9, ["c2", 5])]), timed([...repeat(9, ["c1", 3]), ["c2", 5]]));
  containsAll(evidence(means), ["B − A: 0 min", "averaged over cases, no interval", "A 4 min", "B 4 min"], "means of 3 and 5 in both");
  const rated = obs => ({ alternatives: [{ id: "x" }], cases: [{ id: "c1" }, { id: "c2" }], metrics: [{ id: "q", kind: "ordinal", levels: ["bad", "ok", "good"], better: "higher", primary: true }], observations: obs.map(([c, value]) => ({ alternative: "x", case: c, metric: "q", value })) });
  const ord = compare(rated([...repeat(9, ["c1", "good"]), ["c2", "bad"]]), rated([["c1", "good"], ...repeat(9, ["c2", "bad"])]));
  containsAll(evidence(ord), ["A “bad”", "B “bad”"], "same weighted median");
  H.excludes(text(ord), "B − A:", "no numeric difference of levels");
});

test("matched numeric marks give the value over the shared cases alongside the pooled mean", () => {
  // The reviewer's numbers: A has nine 0 s on c1 and one 100 s on c2, B nine 0 s and one 120 s. Balanced: 50 s and 60 s.
  const timed = (c2) => ({ alternatives: [{ id: "x" }], cases: [{ id: "c1" }, { id: "c2" }], metrics: [{ id: "t", kind: "numeric", unit: "s", better: "lower", primary: true }],
    observations: [...repeat(9, ["c1", 0]), ["c2", c2]].map(([c, value]) => ({ alternative: "x", case: c, metric: "t", value })) });
  const axes = paired({ members: [{ id: "a", comparison: timed(100) }, { id: "b", comparison: timed(120) }] });
  const row = matchedRows(axes)[0];
  containsAll(evidence(row), ["mean 10 s", "mean 12 s", "50 s", "60 s", "B − A: +10 s"], "observed and case-balanced values");
});

test("a table of trials with opposite case mixes keeps the raw counts and the case-balanced change", () => {
  // The reviewer's index: the reference always fails; the candidate always passes easy and fails hard. A ran nine easy and one
  // hard of each, B the reverse. Each case is unchanged, so both changes are +50 points and both case-balanced rates 25%.
  const trial = (easy, hard) => { const t = F.gridTrial({ ref: { easy: "F".repeat(easy), hard: "F".repeat(hard) }, cand: { easy: "P".repeat(easy), hard: "F".repeat(hard) } }); t.baseline = "ref"; return t; };
  const index = render({ type: "reports", layouts: ["table"] }, { members: [{ id: "a", trial: trial(9, 1), narrative: { baseline: "ref" } }, { id: "b", trial: trial(1, 9), narrative: { baseline: "ref" } }] });
  for (const [id, passes] of [["a", 9], ["b", 1]]) {
    containsAll(text(member(index, id)), [passes + " of 20", "+50 pts"], id);
  }
});

test("matched rates include cases named only by observations, and distinguish an invalid result from an absent case", () => {
  const named = v => ({ alternatives: [{ id: "x" }], metrics: [{ id: "ok", kind: "binary", better: "higher", primary: true }], observations: [["c1", true], ["c2", v]].map(([c, value]) => ({ alternative: "x", case: c, metric: "ok", value })) });
  const undeclared = paired({ members: [{ id: "a", comparison: named(true) }, { id: "b", comparison: named(false) }] });
  commonCases(text(undeclared), 2, "the cases the data name");
  // A case that ran with no valid result: A's c2 run is invalid, B's fails.
  const invalid = text(render({ type: "report-compare", a: "a", b: "b" }, { members: [{ id: "a", trial: F.gridTrial({ x: { c1: "P", c2: "X" } }) }, { id: "b", trial: F.gridTrial({ x: { c1: "P", c2: "F" } }) }] }));
  commonCases(invalid, 2, "both ran both");
  H.includes(invalid, "A ran 2 cases, 1 with a valid result, and B 2; the line covers only the 1 case both have a valid result on", "coverage");
  containsAll(invalid, ["c1", "A 100%", "B 100%"], "the valid shared case");
  containsAll(text(H.row(undeclared, "c2")), ["100%", "0%"], "c2's rates");
});

test("each copied invalid-run alert leads to the member that owns it", () => {
  const alerted = render({ type: "report-compare", a: "a", b: "b" }, { members: [{ id: "a", trial: F.gridTrial({ x: { c1: "PX" } }) }, { id: "b", trial: F.gridTrial({ x: { c1: "XF" } }) }] });
  H.includes(alerted, 'href="#report/a/invalid"', "A's alert to A's invalid runs"); H.includes(alerted, 'href="#report/b/invalid"', "B's to B's");
  H.excludes(alerted, 'href="#invalid"', "no link to a section this page lacks");
});

test("an ordinal change names its median level", () => {
  const rated = obs => ({ alternatives: [{ id: "x" }], cases: [{ id: "c1" }, { id: "c2" }], metrics: [{ id: "q", kind: "ordinal", levels: ["bad", "ok", "good"], better: "higher", primary: true }], observations: obs.map(([c, value]) => ({ alternative: "x", case: c, metric: "q", value })) });
  const ord = paired(comparisons(rated([["c1", "good"], ["c2", "bad"]]), rated([["c1", "good"], ["c2", "ok"]])));
  H.excludes(ord, "case-balanced means", "no mean of levels");
  H.includes(ord, "median level", "the statistic it computed");
});

test("a change names the cases it is taken over, and what it leaves out", () => {
  // The reference ran easy, hard and extra; the candidate easy and hard. The change covers easy and hard: (100% − 100% +
  // 50% − 0%) / 2 = +25 points.
  const t = F.gridTrial({ ref: { easy: "PP", hard: "FF", extra: "PF" }, cand: { easy: "PP", hard: "PF" } });
  t.baseline = "ref";
  const g = V.collectionModel({ members: [{ id: "a", trial: t, narrative: { baseline: "ref" } }] }).members[0].gains[0];
  H.equal(g.delta, 0.25, "the change over the shared cases");
  H.includes(g.method, "over easy and hard, each case weighted equally", "the cases named");
  H.includes(g.method, "ref ran 3 cases and cand 2; the line covers only the 2 both ran", "what it leaves out");
  const shown = evidence(render({ type: "shifts" }, { members: [{ id: "a", trial: t, narrative: { baseline: "ref" } }] }));
  containsAll(shown, ["easy", "hard", "3 cases", "2 both ran"], "what the change covers");
});

test("the change in shifts and cards starts at the reference value over the shared cases", () => {
  // The reviewer's trial: the reference passes easy, fails hard and passes an extra case (its own balanced value 66.7%); the
  // candidate passes easy and 1 of 4 hard (62.5%). Over the two cases both ran the reference is 50%, so the change is +12.5
  // points, and its line runs up from 50% to 62.5%, for the better.
  const t = F.gridTrial({ ref: { easy: "P", hard: "F", extra: "P" }, cand: { easy: "P", hard: "PFFF" } }); t.baseline = "ref";
  const one = { members: [{ id: "a", trial: t, narrative: { baseline: "ref" } }] };
  for (const type of ["shifts", "reports"]) {
    const html = render({ type, ...(type === "reports" ? { layouts: ["cards"] } : {}) }, one);
    containsAll(evidence(html), ["+13 pts", "50%", "63%"], type + ": the change on the two shared cases");
    H.excludes(evidence(html), "−13 pts", "never a decrease");
  }
  H.includes(render({ type: "shifts" }, one), "+13 pts", "the stated change");
});

test("disjoint cases have no change", () => {
  // Wholly different cases: no change can be taken, so no line is drawn.
  const apart = F.gridTrial({ ref: { c1: "P" }, cand: { c2: "F" } }); apart.baseline = "ref";
  const disjoint = render({ type: "shifts" }, { members: [{ id: "a", trial: apart, narrative: { baseline: "ref" } }] });
  H.excludes(disjoint, "av-shift-line", "no comparison of disjoint cases");
  H.excludes(text(disjoint), "−100 pts", "no decrease from unrelated data");
});

test("mixed evidence uses observations for the plotted value and its description", () => {
  // The reviewer's mixed evidence: one failing observation on c1 and a supplied 10 of 10 on c2. The comparison reads an
  // alternative's totals only when it has no observations, so its value is 0 of 1, everywhere.
  const mixed = kind => ({ alternatives: [{ id: "x" }], metrics: [{ id: "m", kind, primary: true }],
    observations: [{ alternative: "x", case: "c1", metric: "m", value: kind === "binary" ? false : 0 }],
    aggregates: [{ alternative: "x", case: "c2", metric: "m", ...(kind === "binary" ? { k: 10, n: 10 } : { mean: 100, sd: 1, n: 10 }) }] });
  for (const kind of ["binary", "numeric"]) {
    const row = V.collectionModel({ members: [{ id: "a", comparison: mixed(kind) }] }).members[0].rows[0];
    H.equal([row.value, row.balanced, row.perCase.map(c => c.id)], [0, 0, ["c1"]], `${kind}: the value, the balanced value and the cases from the same evidence`);
    const html = render({ type: "reports", layouts: ["cards"] }, { members: [{ id: "a", comparison: mixed(kind) }] });
    H.includes(evidence(html), kind === "binary" ? "0 of 1 (0%)" : "mean 0 (n = 1)", kind + ": only the observation");
  }
});

test("judgments and rankings count the cases they name, even without declared cases", () => {
  const judged = winner => ({ alternatives: [{ id: "x" }, { id: "y" }], metrics: [{ id: "pick", kind: "preference", primary: true }], preferences: ["c1", "c2"].map(c => ({ a: "x", b: "y", winner, case: c })) });
  const ranked = order => ({ alternatives: [{ id: "x" }, { id: "y" }], metrics: [{ id: "place", kind: "rank", primary: true }], rankings: ["c1", "c2"].map(c => ({ order, case: c })) });
  for (const [name, data] of [["judgments", comparisons(judged("x"), judged("y"))], ["rankings", comparisons(ranked(["x", "y"]), ranked(["y", "x"]))]]) {
    const html = paired(data);
    commonCases(text(html), 2, name);
    apartOnly(html, name);
  }
});

test("preference and rank values stand alone in every collection view, and every track holds what it draws", () => {
  // The reviewer's judgments: Y beats X once, X beats Z nine times, Z beats Y nine times. X is the reference. No change,
  // line, colour or sorting is drawn for a preference or rank value, within a report or across reports.
  const prefs = { alternatives: ["x", "y", "z"].map(id => ({ id })), baseline: "x", metrics: [{ id: "pick", kind: "preference", better: "higher", primary: true }],
    preferences: [{ a: "y", b: "x", winner: "y" }, ...repeat(9, { a: "x", b: "z", winner: "x" }), ...repeat(9, { a: "z", b: "y", winner: "z" })] };
  const ranks = { alternatives: ["x", "y"].map(id => ({ id })), baseline: "x", metrics: [{ id: "place", kind: "rank", better: "lower", primary: true }], rankings: [{ order: ["x", "y"] }, { order: ["y", "x"] }] };
  for (const [name, comparison] of [["preference", prefs], ["rank", ranks]]) {
    const data = { members: [{ id: "a", comparison }] };
    H.equal(V.collectionModel(data).members[0].gains.length, 0, `${name}: no change from the reference`);
    noRelativeChange(data, name);
  }
  // The reviewer's numbers: X has 0 and 0 on c1 and 100 and 100 on c2; Y has 60 and 60 on c1. The change over c1 runs from
  // 0 to 60. The domain must hold both ends even though the reference's own balanced value is 50.
  const timed = { alternatives: [{ id: "x" }, { id: "y" }], baseline: "x", metrics: [{ id: "t", kind: "numeric", unit: "s", better: "higher", primary: true }],
    observations: [["x", "c1", 0], ["x", "c1", 0], ["x", "c2", 100], ["x", "c2", 100], ["y", "c1", 60], ["y", "c1", 60]].map(([alternative, c, value]) => ({ alternative, case: c, metric: "t", value })) };
  const track = render({ type: "shifts" }, { members: [{ id: "a", comparison: timed }] });
  H.includes(evidence(track), "+60 s", "the shared case alone");
  const summary = V.collectionModel({ members: [{ id: "a", comparison: timed }] }).members[0];
  H.ok(summary.measure.domain[0] <= 0 && summary.measure.domain[1] >= 60, "the scale holds the shared-case change");
  const gain = summary.gains[0];
  H.equal([gain.from, gain.to], [0, 60], "the actual shared-case endpoints");
  // Supplied preference totals: X won 9 of 10 and Y 1 of 10 on each of two cases. Each case's entry is ten judgments, as a total.
  const totals = { alternatives: [{ id: "x" }, { id: "y" }], metrics: [{ id: "pick", kind: "preference", primary: true }],
    aggregates: ["c1", "c2"].flatMap(c => [{ alternative: "x", metric: "pick", case: c, k: 9, n: 10 }, { alternative: "y", metric: "pick", case: c, k: 1, n: 10 }]) };
  const row = V.collectionModel({ members: [{ id: "a", comparison: totals }] }).members[0].rows[0];
  H.equal(row.perCase.map(c => c.text), ["10 decisive judgments, as a supplied total", "10 decisive judgments, as a supplied total"], "each case's count as the total says");
  const rankTotals = { alternatives: [{ id: "x" }], metrics: [{ id: "place", kind: "rank", primary: true }], aggregates: [{ alternative: "x", metric: "place", case: "c1", mean: 1.5, sd: 0.5, n: 6 }] };
  H.equal(V.collectionModel({ members: [{ id: "a", comparison: rankTotals }] }).members[0].rows[0].perCase.map(c => c.text), ["6 rankings, as a supplied total"], "a rank total's count");
});

// ------------------------------------------------------------------ the sweep: a selected matrix of evidence kinds and views

// Two alternatives, x (the reference) and y, over two cases weighted unevenly, so pooled and case-balanced values differ.
// Hand-worked for the rates: x passes 3 of 3 on c1 and 0 of 1 on c2 (pooled 3 of 4 = 75%, balanced (100% + 0%) / 2 = 50%);
// y passes 1 of 1 on c1 and 2 of 3 on c2 (pooled 75%, balanced (100% + 66.7%) / 2 = 83.3%). The change over both cases is
// ((1 − 1) + (2/3 − 0)) / 2 = +33.3 points. For the numbers: x has 10, 10, 10 on c1 and 0 on c2 (pooled 7.5, balanced 5);
// y has 10 on c1 and 20, 20, 20 on c2 (pooled 17.5, balanced 15), a change of +10.
const SWEEP = (() => {
  const obs = (rows, metric) => rows.map(([alternative, c, value, extra]) => ({ alternative, ...(c ? { case: c } : {}), metric, value, ...(extra || {}) }));
  const base = (metric, extra = {}) => ({ alternatives: [{ id: "x" }, { id: "y" }], baseline: "x", metrics: [{ id: "m", primary: true, better: "higher", ...metric }], ...extra });
  const rate = { value: { x: 0.5, y: 5 / 6 }, observed: ["3 of 4 across 2 cases", "3 of 4 across 2 cases"], balanced: ["50%", "83%"], change: 1 / 3, changeText: "+33 pts" };
  const num = { value: { x: 5, y: 15 }, observed: ["mean 7.5 (n = 4, across 2 cases)", "mean 17.5 (n = 4, across 2 cases)"], balanced: ["5", "15"], change: 10, changeText: "+10" };
  const binRows = (c2 = "c2") => [["x", "c1", true], ["x", "c1", true], ["x", "c1", true], ["x", c2, false], ["y", "c1", true], ["y", c2, true], ["y", c2, true], ["y", c2, false]];
  return {
    "binary observations": { data: base({ kind: "binary" }, { observations: obs(binRows(), "m") }), ...rate },
    "binary totals": { data: base({ kind: "binary" }, { aggregates: [["x", "c1", 3, 3], ["x", "c2", 0, 1], ["y", "c1", 1, 1], ["y", "c2", 2, 3]].map(([alternative, c, k, n]) => ({ alternative, case: c, metric: "m", k, n })) }), ...rate },
    "count observations": { data: base({ kind: "count" }, { observations: obs([["x", "c1", 3, { n: 3 }], ["x", "c2", 0, { n: 1 }], ["y", "c1", 1, { n: 1 }], ["y", "c2", 2, { n: 3 }]], "m") }), ...rate },
    "numeric observations": { data: base({ kind: "numeric" }, { observations: obs([["x", "c1", 10], ["x", "c1", 10], ["x", "c1", 10], ["x", "c2", 0], ["y", "c1", 10], ["y", "c2", 20], ["y", "c2", 20], ["y", "c2", 20]], "m") }), ...num },
    "numeric totals": { data: base({ kind: "numeric" }, { aggregates: [["x", "c1", 10, 3], ["x", "c2", 0, 1], ["y", "c1", 10, 1], ["y", "c2", 20, 3]].map(([alternative, c, mean, n]) => ({ alternative, case: c, metric: "m", mean, sd: 0, n })) }),
      ...num },
    // Evidence naming no case is a group of its own beside c1: the same values, worded as one case plus that evidence.
    "unnamed and named cases": { data: base({ kind: "binary" }, { observations: obs(binRows(null), "m") }), ...rate, unnamed: true,
      observed: ["3 of 4 across 1 case, plus evidence naming no case", "3 of 4 across 1 case, plus evidence naming no case"] },
    "an invalid observation": { data: base({ kind: "binary" }, { observations: [...obs(binRows(), "m"), { alternative: "x", case: "c1", metric: "m", value: null }] }), ...rate, invalid: 1 },
  };
})();

test("each rate and number kind balances the same evidence across the collection model, shifts and matched reports", () => {
  for (const [kind, e] of Object.entries(SWEEP)) {
    const data = { members: [{ id: "a", comparison: e.data }] };
    const s = V.collectionModel(data).members[0];
    const [x, y] = ["x", "y"].map(id => s.rows.find(r => r.id === id));
    // The per-setup summary.
    H.ok(Math.abs(x.balanced - e.value.x) < 1e-9 && Math.abs(y.balanced - e.value.y) < 1e-9, `${kind}: balanced ${x.balanced}, ${y.balanced}`);
    H.equal([x.cases, y.cases, x.interval, y.interval], [2, 2, null, null], `${kind}: two cases each, so no interval`);
    if (e.invalid) H.equal(x.invalid, e.invalid, `${kind}: the invalid observation counted apart`);
    if (e.unnamed) H.equal(x.perCase.map(c => c.label), ["c1", "evidence naming no case"], `${kind}: the unnamed evidence named as such`);
    const g = s.gains[0];
    H.ok(Math.abs(g.delta - e.change) < 1e-9 && g.from === x.balanced && g.to === y.balanced && g.interval === null, `${kind}: the change ${g.delta} from ${g.from} to ${g.to}`);
    H.equal([x.text, y.text], e.observed, kind + ": observed values");
    H.includes(text(render({ type: "shifts" }, data)), e.changeText, kind + ": stated change");
    const pair = paired(copiesOf(e.data));
    commonCases(text(pair), e.unnamed ? 1 : 2, kind);
    const rows = matchedRows(pair);
    H.equal(rows.length, 2, kind + ": both setups matched");
    for (const row of rows) {
      containsAll(text(row), ["B − A: 0", "averaged over cases, no interval"], kind + ": identical reports");
      H.excludes(text(row), "95%", kind + ": no interval");
    }
  }
});

for (const view of ["shifts", "cards", "list", "table"]) {
  test(view + " reports the change on the shared cases for every rate and number kind", () => {
    for (const [kind, e] of Object.entries(SWEEP)) {
      const data = { members: [{ id: "a", comparison: e.data }] };
      const html = render(view === "shifts" ? { type: view } : { type: "reports", layouts: [view] }, data);
      H.includes(evidence(html), e.changeText, kind + ": case-balanced change");
      if (view === "table") continue;
      for (const [i, id] of ["x", "y"].entries()) {
        const tip = H.cards(html).find(c => c.title === id || c.title.startsWith(id + ":"));
        H.ok(tip, kind + ": value for " + id);
        const words = tipWords(tip);
        H.includes(words, e.observed[i], kind + ": observed value for " + id);
        H.ok(words.split(/[ ,;:]+/).includes(e.balanced[i]), kind + ": weighted value " + e.balanced[i] + " for " + id);
        H.equal(/reference/i.test(words), id === "x", kind + ": reference status for " + id);
        H.excludes(words, "95%", kind + ": no interval across cases");
      }
    }
  });
}

test("uneven case weights are flagged on both the individual metric and the scorecard", () => {
  for (const [kind, e] of Object.entries(SWEEP)) {
    for (const type of ["metric", "scorecard"]) {
      const block = type === "metric" ? { type, metric: "m" } : { type };
      const words = text(V.renderBlock(block, V.createContext({ comparison: e.data })));
      H.includes(words.toLowerCase(), "uneven case mix", kind + ": " + type);
    }
  }
});

const observations = rows => rows.map(([alternative, c, value]) => ({ alternative, case: c, metric: "m", value }));
const two = (metric, extra) => ({ alternatives: [{ id: "x" }, { id: "y" }], baseline: "x", metrics: [{ id: "m", primary: true, better: "higher", ...metric }], ...extra });

test("ordinal observations and totals give the same case-balanced levels without a numeric difference", () => {
  // Ordinal, by hand: x has good, good, good on c1 and bad on c2 (pooled median "good"; each case weighted equally, the
  // shares are bad 50% and good 50%, so the median is "bad"); y has good on c1 and ok, ok, ok on c2 (pooled "ok"; balanced
  // ok 50%, good 50%: "ok"). The line runs from "bad" (0%) to "ok" (50%), for the better; no size is computed for levels.
  const levels = ["bad", "ok", "good"];
  const ordRows = [["x", "c1", "good"], ["x", "c1", "good"], ["x", "c1", "good"], ["x", "c2", "bad"], ["y", "c1", "good"], ["y", "c2", "ok"], ["y", "c2", "ok"], ["y", "c2", "ok"]];
  const ordinals = {
    "ordinal observations": two({ kind: "ordinal", levels }, { observations: observations(ordRows) }),
    "ordinal totals": two({ kind: "ordinal", levels }, { aggregates: [["x", "c1", { good: 3 }], ["x", "c2", { bad: 1 }], ["y", "c1", { good: 1 }], ["y", "c2", { ok: 3 }]].map(([alternative, c, counts]) => ({ alternative, case: c, metric: "m", counts })) }),
  };
  for (const [kind, data] of Object.entries(ordinals)) {
    const members = { members: [{ id: "a", comparison: data }] };
    const s = V.collectionModel(members).members[0];
    H.equal(s.rows.map(r => [r.balanced, r.text]), [[0, "median level “good” (n = 4, across 2 cases)"], [1, "median level “ok” (n = 4, across 2 cases)"]], `${kind}: the balanced levels and the report's own words`);
    const shifts = render({ type: "shifts" }, members);
    H.equal([s.gains[0].from, s.gains[0].to, s.gains[0].delta], [0, 1, null], kind + ": level transition");
    containsAll(evidence(shifts), ["median level “good” (n = 4, across 2 cases)", "median level “bad”", "“ok”", "reference"], kind + ": observed and balanced");
    const table = render({ type: "reports", layouts: ["table"] }, members);
    containsAll(text(member(table, "a")), ["bad", "ok"], kind + ": level transition in index");
    const pair = paired(copiesOf(data));
    H.equal(matchedRows(pair).length, 2, kind + ": both setups");
    H.excludes(text(pair), "B − A:", kind + ": no sized difference");
    H.includes(text(V.renderBlock({ type: "metric", metric: "m" }, V.createContext({ comparison: data }))), "Uneven case mix", `${kind}: the comparison's own warning`);
  }
});

test("judgments, rankings and totals keep each value with its own counts", () => {
  const relatives = {
    "preference judgments": [two({ kind: "preference" }, { preferences: [{ a: "x", b: "y", winner: "x", case: "c1" }, { a: "x", b: "y", winner: "y", case: "c2" }, { a: "x", b: "y", winner: "x", case: "c2" }] }), "won 2 of 3 decisive judgments (67%)", ["1 decisive judgment", "2 decisive judgments"]],
    "preference totals": [two({ kind: "preference" }, { aggregates: [{ alternative: "x", metric: "m", case: "c1", k: 3, n: 4 }, { alternative: "y", metric: "m", case: "c1", k: 1, n: 4 }] }), "won 3 of 4 decisive judgments (75%)", ["4 decisive judgments, as a supplied total"]],
    "rankings": [two({ kind: "rank", better: "lower" }, { rankings: [{ order: ["x", "y"], case: "c1" }, { order: ["y", "x"], case: "c2" }, { order: ["x", "y"], case: "c2" }] }), "mean rank 1.33 (n = 3, across 2 cases)", ["1 ranking", "2 rankings"]],
    "rank observations": [two({ kind: "rank", better: "lower" }, { observations: observations([["x", "c1", 1], ["y", "c1", 2]]) }), "mean rank 1 (n = 1)", ["1 ranking"]],
    "rank totals": [two({ kind: "rank", better: "lower" }, { aggregates: [{ alternative: "x", metric: "m", case: "c1", mean: 1.5, sd: 0.5, n: 6 }, { alternative: "y", metric: "m", case: "c1", mean: 1.5, sd: 0.5, n: 6 }] }), "mean rank 1.5 (n = 6)", ["6 rankings, as a supplied total"]],
  };
  for (const [kind, [data, words, counts]] of Object.entries(relatives)) {
    const members = { members: [{ id: "a", comparison: data }] };
    const s = V.collectionModel(members).members[0];
    const x = s.rows.find(r => r.id === "x");
    H.equal([x.text, x.perCase.map(c => c.text), s.gains.length], [words, counts, 0], `${kind}: its words, its counts case by case, and no change`);
    noRelativeChange(members, kind);
    const pair = paired(copiesOf(data));
    apartOnly(pair, kind);
    H.includes(text(pair), "x " + words, kind + ": own words");
  }
});

test("a trial retains valid counts and balanced changes across the collection and its own results", () => {
  // x passes 3 of 3 valid on c1 (one invalid) and 0 of 1 on c2; y 1 of 1 and 2 of 3.
  const t = F.gridTrial({ x: { c1: "PPPX", c2: "F" }, y: { c1: "P", c2: "PPF" } }, run => ({ usage: { cost_usd: run.arm === "x" ? 0.1 : 0.12 } }));
  t.baseline = "x"; t.pct_vs_baseline = { y: { cost_usd: { median: 0.2, mean: 0.2, n_scenarios: 2 } } };
  const trial = { members: [{ id: "a", trial: t, date: "2026-10-15", narrative: { baseline: "x", decision: { verdict: "adopt", headline: "H." } } }, { id: "b", trial: t, date: "2026-10-16", follows: "a", narrative: { baseline: "x", decision: { verdict: "adopt", headline: "H." } } }] };
  const ts = V.collectionModel(trial).members[0];
  H.equal(ts.rows.map(r => [r.text, Math.round(r.balanced * 1000) / 1000, r.invalid]), [["3 of 4 runs passed across 2 cases", 0.5, 1], ["3 of 4 runs passed across 2 cases", 0.833, 0]], "the trial's words, balanced values and invalid run");
  H.includes(text(render({ type: "shifts" }, trial)), "+33 pts", "the trial's case-balanced change");
  const cost = render({ type: "cost-gain" }, trial);
  H.includes(text(cost), "+33", "the cost view places the change at its case-balanced size");
  H.includes(text(render({ type: "timeline" }, trial)), "Follows", "the timeline links the follow-up");
  const ownTrial = V.renderReport(V.trialReport(t, { baseline: "x" }));
  containsAll(text(H.frame(ownTrial, "ladder")), ["3 of 4", "2 cases", "1 invalid"], "pooled counts");
  const matchup = evidence(render({ type: "matchups" }, trial));
  H.ok(H.count(matchup, "83%") >= 2 && H.count(matchup, "50%") >= 2, "both sides of the matchup show balanced rates");
});

test("the trial contrast warns about a rate gap hidden by the mix of cases", () => {
  const t = F.gridTrial({ x: { c1: "PPPX", c2: "F" }, y: { c1: "P", c2: "PPF" } });
  const ownTrial = V.renderReport(V.trialReport(t, { baseline: "x" }));
  H.includes(text(H.frame(ownTrial, "contrast")).toLowerCase(), "uneven case mix", "trial contrast");
});

test("judgments from rankings are counted as judgments, and a shared invalid case is not a case never run", () => {
  // One ranking [x, y, z] on each of c1 and c2, read as a preference: each alternative takes part in two pairwise
  // judgments per case (x beats y and z; y beats z and loses to x; z loses both).
  const ranked = { alternatives: ["x", "y", "z"].map(id => ({ id })), metrics: [{ id: "pick", kind: "preference", primary: true }], rankings: ["c1", "c2"].map(c => ({ order: ["x", "y", "z"], case: c })) };
  const rows = V.collectionModel({ members: [{ id: "a", comparison: ranked }] }).members[0].rows;
  H.equal(rows.map(r => [r.text, r.perCase.map(c => c.text)]), [
    ["won 4 of 4 decisive judgments (100%)", ["2 decisive judgments", "2 decisive judgments"]],
    ["won 2 of 4 decisive judgments (50%)", ["2 decisive judgments", "2 decisive judgments"]],
    ["won 0 of 4 decisive judgments (0%)", ["2 decisive judgments", "2 decisive judgments"]],
  ], "each case's judgments as the win shares count them");
  // Both reports ran x on c1, each with only an invalid observation: a case in common with no valid result.
  const invalid = { alternatives: [{ id: "x" }], metrics: [{ id: "ok", kind: "binary", primary: true }], observations: [{ alternative: "x", case: "c1", metric: "ok", value: null }] };
  const reading = V.compareReport({ members: [{ id: "a", comparison: invalid }, { id: "b", comparison: invalid }] }, "a", "b").sections[0].reading;
  H.excludes(reading, "no case in common", "not a case never run");
  H.includes(reading, "no case with a valid result in both", "what it is");
});

test("an edited composition is checked for what was edited", () => {
  const sandwich = read("comparisons/sandwich.json"), told = read("comparisons/sandwich-narrative.json");
  const fresh = () => V.comparisonReport(sandwich, told);
  H.equal(H.plain(V.validateSpec(fresh())).filter(p => p.level === "error"), [], "as composed, nothing to say");
  // The story deleted after composition.
  const bare = fresh(); delete bare.story;
  H.ok(H.plain(V.validateSpec(bare)).some(p => /missing "story"/.test(p.message)), "a deleted story is missing");
  H.includes(text(V.renderReport(bare)).toLowerCase(), 'missing "story"', "and the page says so");
  // A section appended without a reading.
  const extended = fresh(); extended.sections.push({ title: "More", blocks: [{ type: "figures", items: [{ label: "x", value: "1" }] }] });
  H.ok(H.plain(V.validateSpec(extended)).some(p => /says nothing about what/.test(p.message)), "an appended view without its reading");
  // Its own sections, untouched, keep the composition's treatment.
  H.equal(H.plain(V.validateSpec(extended)).filter(p => p.level === "error").length, 1, "only the appended section is faulted");
});

test("an edit to a composed comparison triggers a fresh story check", () => {
  // The sandwich comparison, composed with its narrative, then edited inside its own data: a case the story never describes.
  const spec = V.comparisonReport(read("comparisons/sandwich.json"), read("comparisons/sandwich-narrative.json"));
  H.equal(H.plain(V.validateSpec(spec)), [], "as composed, nothing to say");
  spec.comparison.cases = [{ id: "new-case" }];
  spec.comparison.observations.push({ ...spec.comparison.observations[0], case: "new-case" });
  H.ok(H.plain(V.validateSpec(spec)).some(p => p.level === "error" && p.where === "story.cases" && /does not describe case "new-case"/.test(p.message)), "the new case the story leaves out");
  H.includes(text(V.renderReport(spec)).toLowerCase(), 'does not describe case "new-case"', "and the page says so");
});

test("inferred levels come only from evidence contributing to the result", () => {
  // An ordinal metric without levels: x has 2, 2 on c1 and 2, 2 on c2, and a total on c0 its observations leave unread.
  // Every value read is 2, so every weighting of the cases gives 2; level "0" is only in the unread total.
  const ord = { alternatives: [{ id: "x" }], metrics: [{ id: "m", kind: "ordinal", primary: true }],
    observations: [["c1", 2], ["c1", 2], ["c2", 2], ["c2", 2]].map(([c, value]) => ({ alternative: "x", case: c, metric: "m", value })),
    aggregates: [{ alternative: "x", metric: "m", case: "c0", counts: { 0: 100 } }] };
  const one = { members: [{ id: "a", comparison: ord }] };
  const s = V.collectionModel(one).members[0];
  H.equal([s.measure.levels[s.rows[0].balanced], s.rows[0].text], ["2", "median level “2” (n = 4, across 2 cases)"], "the balanced level and the report's words");
  for (const view of ["cards", "list", "shifts"]) {
    const words = evidence(render(view === "shifts" ? { type: view } : { type: "reports", layouts: [view] }, one));
    H.includes(words, "median level “2”", view + ": level 2");
    H.excludes(words, "“0”", view + ": never level 0");
  }
  const copies = evidence(paired(copiesOf(ord)));
  H.includes(copies, "A “2”", "first level"); H.includes(copies, "B “2”", "second level");
  H.excludes(copies, "“0”", "never level 0");
});

test("a case with no counted result is a case run in both reports", () => {
  // Two reports that both name c1, with nothing on it that counts toward a value: a tie, a judgment never reached, and
  // rank observations with no value. Each is a case both ran, said with what happened on it.
  const two = (metric, extra) => ({ alternatives: [{ id: "x" }, { id: "y" }], cases: [{ id: "c1" }], metrics: [{ id: "m", primary: true, ...metric }], ...extra });
  const variants = [
    ["a tie", two({ kind: "preference" }, { preferences: [{ a: "x", b: "y", winner: "tie", case: "c1" }] }), "no decisive judgments (1 tie)"],
    ["a judgment never reached", two({ kind: "preference" }, { preferences: [{ a: "x", b: "y", winner: null, case: "c1" }] }), "no decisive judgments (1 invalid: no judgment reached)"],
    ["rank observations with no value", two({ kind: "rank" }, { observations: ["x", "y"].map(alternative => ({ alternative, case: "c1", metric: "m", value: null })) }), "no valid rankings (1 invalid: no value)"],
  ];
  for (const [what, data, said] of variants) {
    const pair = copiesOf(data);
    const m = V.collectionModel(pair).members[0];
    H.equal(H.plain(m.cases.map(c => c.id)), ["c1"], `${what}: c1 is a case the report ran`);
    H.equal(m.rows.find(r => r.id === "x").perCase.map(c => c.text), [said], `${what}: what happened there`);
    commonCases(text(paired(pair)), 1, what);
  }
});

test("a collection composed again after an edit in place reads the edit", () => {
  // One member: x passes once on c1. A failed observation is then added to the same object, and the collection is composed again.
  const data = { title: "C", members: [{ id: "a", comparison: { alternatives: [{ id: "x" }], metrics: [{ id: "ok", kind: "binary", primary: true }], observations: [{ alternative: "x", case: "c1", metric: "ok", value: true }] } }] };
  const first = evidence(V.renderReport(V.collectionReport(data)));
  H.includes(first, "1 observation", "as first composed"); H.includes(first, "1 of 1 (100%)", "its rate");
  data.members[0].comparison.observations.push({ alternative: "x", case: "c1", metric: "ok", value: false });
  const again = evidence(V.renderReport(V.collectionReport(data)));
  containsAll(again, ["2 observations", "1 of 2 (50%)"], "recomposed");
  H.excludes(again, "1 of 1 (100%)", "never the rate before the edit");
  H.includes(text(V.renderReport(V.memberReport(data, "a"))), "50%", "the member's own report agrees");
});

test("secondary evidence counts towards shared coverage even when headline cases are disjoint", () => {
  // A ran its headline metric on only-a, B on only-b; both recorded a second metric on shared, as an observation, a supplied
  // total, a tied judgment or a ranking. Both reports ran shared.
  const report = (own, extra) => ({ alternatives: [{ id: "x" }, { id: "y" }], metrics: [{ id: "ok", kind: "binary", primary: true }, ...extra.metrics],
    observations: [...["x", "y"].map(alternative => ({ alternative, case: own, metric: "ok", value: true })), ...(extra.observations || [])], ...(extra.rest || {}) });
  const second = {
    "an observation": { metrics: [{ id: "s", kind: "numeric" }], observations: [{ alternative: "x", case: "shared", metric: "s", value: 3 }] },
    "a supplied total": { metrics: [{ id: "s", kind: "numeric" }], rest: { aggregates: [{ alternative: "x", case: "shared", metric: "s", mean: 3, n: 2 }] } },
    "a tied judgment": { metrics: [{ id: "s", kind: "preference" }], rest: { preferences: [{ a: "x", b: "y", winner: "tie", case: "shared" }] } },
    "a ranking": { metrics: [{ id: "s", kind: "rank" }], rest: { rankings: [{ order: ["x", "y"], case: "shared" }] } },
  };
  for (const [what, extra] of Object.entries(second)) {
    const pair = { members: [{ id: "a", comparison: report("only-a", extra) }, { id: "b", comparison: report("only-b", extra) }] };
    H.equal(H.plain(V.collectionModel(pair).members.map(m => m.cases.map(c => c.id).sort())), [["only-a", "shared"], ["only-b", "shared"]], `${what}: each report's cases`);
    const words = text(paired(pair));
    commonCases(words, 1, what);
    containsAll(words, ["shared", "1 only in A", "1 only in B"], what);
  }
});

test("data edited in place, levels inferred beside unread totals, and cases run with nothing counted, in every kind of composition and view", () => {
  // Data edited in place, in each kind of composition: what the edit breaks is found, as it is in a copy read from JSON.
  const errors = spec => H.plain(V.validateSpec(spec)).filter(p => p.level === "error").map(p => `${p.where}: ${p.message}`);
  const trialSpec = V.trialReport(read("fictional-trial.json"), read("fictional-narrative.json"));
  H.equal(errors(trialSpec), [], "the trial as composed");
  trialSpec.trial.runs.push({ ...trialSpec.trial.runs[0], job: "new__current__r1", scenario: "new-scenario" });
  H.ok(errors(trialSpec).includes('story.cases: does not describe case "new-scenario"'), "trial: a run on a case the story leaves out");
  const story = { background: "b", intent: "i", questions: ["q"], covers: "c", notCovered: "n" }, readings = { glance: "g", reports: "r", shifts: "s", "cost-gain": "c", timeline: "t", matchups: "m" };
  const collSpec = V.collectionReport({ ...collection(), story, readings });
  const verdict = e => e.startsWith("collection.members[0].narrative.decision.verdict");
  H.ok(!errors(collSpec).some(verdict), "the collection as composed: its members' verdicts are fine");
  collSpec.collection.members[0].narrative.decision.verdict = "perhaps";
  H.ok(errors(collSpec).some(verdict), "collection: a member's verdict changed in place");
  const cmpSpec = V.comparisonReport(read("comparisons/sandwich.json"), read("comparisons/sandwich-narrative.json"));
  cmpSpec.comparison.alternatives.push({ id: "toast" });
  cmpSpec.comparison.observations.push({ ...cmpSpec.comparison.observations[0], alternative: "toast" });
  H.ok(errors(cmpSpec).some(e => /story\.alternatives: does not describe alternative "toast"/.test(e)), `comparison: an alternative the story leaves out (${errors(cmpSpec).join(" | ")})`);
  // Levels inferred beside unread totals, in the comparison's own views: x reads 2, 2 on c1 and 2 on c2; a total for x on c0
  // naming level 0 is unread, so no view names level 0, the case panels included.
  const ord = { alternatives: [{ id: "x" }, { id: "y" }], metrics: [{ id: "m", kind: "ordinal" }],
    observations: [["x", "c1", 2], ["x", "c1", 2], ["x", "c2", 2], ["y", "c1", 2], ["y", "c2", 2]].map(([alternative, c, value]) => ({ alternative, case: c, metric: "m", value })),
    aggregates: [{ alternative: "x", metric: "m", case: "c0", counts: { 0: 100 } }] };
  const cview = block => text(V.renderBlock(block, V.createContext({ comparison: ord })));
  for (const block of [{ type: "metric", metric: "m" }, { type: "metric", metric: "m", by: "case" }, { type: "metric", metric: "m", cases: ["c1"] }, { type: "scorecard" }]) {
    const html = cview(block);
    H.excludes(html, "“0”", `${JSON.stringify(block)}: never level 0 quoted`); H.excludes(html, "0: 100", `${JSON.stringify(block)}: never the unread total`);
  }
  const matrix = cview({ type: "decision-matrix", criteria: [{ id: "taste", label: "Taste", metric: "m" }] });
  H.includes(matrix, "2 median level of 3", "three ratings of level 2"); H.excludes(matrix, "0: 0", "no level from an unread total");
  // Cases run with nothing counted, for every kind: each is a case the report ran, said as what happened there.
  const two = (metric, extra) => ({ alternatives: [{ id: "x" }, { id: "y" }], metrics: [{ id: "m", primary: true, ...metric }], ...extra });
  const invalidOn = (value, kind, extra = {}) => two({ kind, ...extra }, { observations: [{ alternative: "x", case: "c1", metric: "m", value: kind === "count" ? 1 : kind === "numeric" ? 1 : kind === "ordinal" ? "good" : true, ...(kind === "count" ? { n: 1 } : {}) }, { alternative: "x", case: "c2", metric: "m", value }, { alternative: "y", case: "c1", metric: "m", value: kind === "count" ? 1 : kind === "numeric" ? 1 : kind === "ordinal" ? "good" : true, ...(kind === "count" ? { n: 1 } : {}) }, { alternative: "y", case: "c2", metric: "m", value }] });
  const kinds = [
    ["binary", invalidOn(null, "binary"), "no valid observations"],
    ["count", invalidOn(null, "count"), "no valid observations"],
    ["numeric", invalidOn("n/a", "numeric"), "no valid observations"],
    ["ordinal", invalidOn("superb", "ordinal", { levels: ["bad", "good"] }), "no valid observations"],
    ["rank", two({ kind: "rank" }, { observations: [{ alternative: "x", case: "c1", metric: "m", value: 1 }, { alternative: "y", case: "c1", metric: "m", value: 2 }, { alternative: "x", case: "c2", metric: "m", value: null }, { alternative: "y", case: "c2", metric: "m", value: null }] }), "no valid rankings (1 invalid: no value)"],
    ["preference with a tie", two({ kind: "preference" }, { preferences: [{ a: "x", b: "y", winner: "x", case: "c1" }, { a: "x", b: "y", winner: "tie", case: "c2" }] }), "no decisive judgments (1 tie)"],
    ["preference never reached", two({ kind: "preference" }, { preferences: [{ a: "x", b: "y", winner: "x", case: "c1" }, { a: "x", b: "y", winner: null, case: "c2" }] }), "no decisive judgments (1 invalid: no judgment reached)"],
  ];
  for (const [kind, data, said] of kinds) {
    const pair = copiesOf(data);
    const m = V.collectionModel(pair).members[0];
    H.equal(H.plain(m.cases.map(c => c.id)), ["c1", "c2"], `${kind}: both cases ran`);
    H.equal(m.rows.find(r => r.id === "x").perCase.map(c => c.id === "c2" ? c.text : "c1"), ["c1", said], `${kind}: what happened on c2`);
    commonCases(text(paired(pair)), 2, kind);
  }
  // The comparison's own coverage line says a case ran with no valid result, not that it has no data: x's rank on c2 has no
  // value, y's is 1.
  const ranked = two({ kind: "rank" }, { observations: [["x", "c1", 1], ["y", "c1", 2], ["x", "c2", null], ["y", "c2", 1]].map(([alternative, c, value]) => ({ alternative, case: c, metric: "m", value })) });
  const own = text(V.renderBlock({ type: "metric", metric: "m" }, V.createContext({ comparison: ranked })));
  containsAll(own, ["x", "no valid result", "c2"], "a case run without a valid result"); H.excludes(own, "x has no data for c2", "is not a case without data");
});

const view = (block, data) => text(V.renderBlock(block, V.createContext({ comparison: data })));

test("alternative filters change the case mix warning", () => {
  // An alternative filter: z weighs c1 nine to one, x and y evenly. Without the filter z's mix is named; with x and y alone,
  // nothing is uneven.
  const three = { alternatives: ["x", "y", "z"].map(id => ({ id })), metrics: [{ id: "m", kind: "binary" }],
    observations: [["x", "c1"], ["x", "c2"], ["y", "c1"], ["y", "c2"], ...repeat(9, ["z", "c1"]), ["z", "c2"]].map(([alternative, c]) => ({ alternative, case: c, metric: "m", value: c === "c1" })) };
  const all = view({ type: "metric", metric: "m" }, three);
  containsAll(all.toLowerCase(), ["uneven case mix", "z", "90%"], "z has nine of ten observations on c1");
  H.excludes(view({ type: "metric", metric: "m", alternatives: ["x", "y"] }, three), "Uneven case mix", "nothing uneven between x and y alone");
});

test("case filters can bring in supplied totals alongside a warning about their weights", () => {
  // Totals a filter brings in: values, the case breakdown and the warning all read the totals (100% on c1, 0% on c2 for both).
  const activated = { alternatives: [{ id: "x" }, { id: "y" }], metrics: [{ id: "m", kind: "binary" }], observations: [{ alternative: "x", case: "c0", metric: "m", value: true }],
    aggregates: [["x", "c1", 9, 9], ["x", "c2", 0, 1], ["y", "c1", 1, 1], ["y", "c2", 0, 9]].map(([alternative, c, k, n]) => ({ alternative, case: c, metric: "m", k, n })) };
  const filtered = view({ type: "metric", metric: "m", cases: ["c1", "c2"] }, activated);
  containsAll(filtered.toLowerCase(), ["90%", "10%", "uneven case mix"], "the activated totals and the weights behind the gap");
  const byCase = view({ type: "metric", metric: "m", by: "case" }, activated);
  H.excludes(byCase, "9 of 9", "without the filter, x's value is its observation on c0, and no case panel brings its totals back");
});

test("case-group filters omit unnamed evidence and rank weights ignore unused totals", () => {
  // A case-group filter keeps unnamed evidence out of values and weights alike: both are 1 of 1 on c1.
  const grouped = { alternatives: [{ id: "x" }, { id: "y" }], cases: [{ id: "c1", group: "selected" }], metrics: [{ id: "m", kind: "binary" }],
    observations: [{ alternative: "x", case: "c1", metric: "m", value: true }, { alternative: "y", case: "c1", metric: "m", value: true }, ...repeat(9, { alternative: "x", metric: "m", value: false }), { alternative: "y", metric: "m", value: false }] };
  const inGroup = view({ type: "metric", metric: "m", caseGroups: ["selected"] }, grouped);
  H.includes(inGroup, "100%", "1 of 1 each"); H.excludes(inGroup, "Uneven case mix", "no mix"); H.excludes(inGroup, "evidence naming no case", "no unnamed evidence");
  // Rank totals left unread by rankings: one ranking each case, so both have a mean rank of 1.5 and even weights.
  const ranked = { alternatives: [{ id: "x" }, { id: "y" }], metrics: [{ id: "m", kind: "rank" }], rankings: [{ order: ["x", "y"], case: "c1" }, { order: ["y", "x"], case: "c2" }],
    aggregates: [["x", "c1", 90], ["x", "c2", 10], ["y", "c1", 10], ["y", "c2", 90]].map(([alternative, c, n]) => ({ alternative, case: c, metric: "m", mean: 1.5, sd: 0.5, n })) };
  H.excludes(view({ type: "metric", metric: "m" }, ranked), "Uneven case mix", "the rankings' weights, not the totals'");
  H.equal(V.collectionModel({ members: [{ id: "a", comparison: { ...ranked, metrics: [{ id: "m", kind: "rank", primary: true }] } }] }).members[0].rows.map(r => [r.text, r.perCase.map(c => c.text)]),
    // One ranking per case is a sample of cases, not repeats, so the value is not called pooled (the comparison's rule).
    [["mean rank 1.5 (n = 2)", ["1 ranking", "1 ranking"]], ["mean rank 1.5 (n = 2)", ["1 ranking", "1 ranking"]]], "each case one ranking, the totals unread");
  // Rankings read as judgments: [x, y, z] on two cases gives x 2 decisive judgments per case.
  const asJudged = { alternatives: ["x", "y", "z"].map(id => ({ id })), metrics: [{ id: "p", kind: "preference", primary: true }], rankings: ["c1", "c2"].map(c => ({ order: ["x", "y", "z"], case: c })) };
  H.equal(V.collectionModel({ members: [{ id: "a", comparison: asJudged }] }).members[0].rows[0].perCase.map(c => c.text), ["2 decisive judgments", "2 decisive judgments"], "a ranking's pairs counted");
  // Edited compositions, of each kind: a story removed, and a section added without a reading, are both found.
  const sandwich = read("comparisons/sandwich.json"), told = read("comparisons/sandwich-narrative.json");
  const narrative = read("fictional-narrative.json"), trial = read("fictional-trial.json");
  for (const [name, make] of [["comparison", () => V.comparisonReport(sandwich, told)], ["trial", () => V.trialReport(trial, narrative)], ["collection", () => V.collectionReport({ ...collection(), story: { background: "b", intent: "i", questions: ["q"], covers: "c", notCovered: "n" }, readings: { glance: "g", reports: "r", shifts: "s", "cost-gain": "c", timeline: "t", matchups: "m" } })]]) {
    const errors = spec => H.plain(V.validateSpec(spec)).filter(p => p.level === "error").map(p => p.message);
    const before = errors(make());
    const bare = make(); delete bare.story;
    H.ok(errors(bare).some(m => /missing "story"/.test(m)), `${name}: a removed story is found`);
    const more = make(); more.sections.push({ title: "More", blocks: [{ type: "figures", items: [{ label: "x", value: "1" }] }] });
    H.equal(errors(more).length, before.length + 1, `${name}: an added section without its reading is found, and nothing else is newly faulted`);
  }
});

test("a collection edited in place in each of its parts, read again by every composition and view", () => {
  // Edits in place, each to the same object composed before: every composition and view reads the collection as it is now.
  const data = collection();
  const glance = spec => H.plain(spec.sections[0].blocks[0].items);
  H.equal(glance(V.collectionReport(data)).find(f => f.label === "Adopted").value, 2, "two adopted before the edits");
  const alphaCard = () => evidence(member(layout(H.frame(V.renderReport(V.collectionReport(data)), "reports"), "cards"), "alpha"));
  H.includes(alphaCard(), "75%", "alpha's reference before the edits");
  // A trial run added: alpha's reference now passes 3 of 5 (60%).
  const runs = data.members[0].trial.runs, one = runs.find(r => r.arm === "ref-gpt");
  runs.push({ ...one, job: `${one.job}-extra`, repeat: 99, passed: false, valid: true });
  // A verdict changed, a theme renamed, a pair added.
  data.members[0].narrative.decision.verdict = "reject";
  data.themes[0].label = "Renamed theme";
  data.pairs.push({ a: "alpha", b: "sandwich", title: "Added pair" });
  const spec = V.collectionReport(data);
  H.equal([glance(spec).find(f => f.label === "Adopted").value, glance(spec).find(f => f.label === "Not adopted").value], [1, 2], "the decisions as edited");
  H.equal(glance(spec).find(f => f.label === "Trial runs").value, 17, "the added run counted");
  const page = text(V.renderReport(spec));
  for (const [needle, what] of [["Renamed theme", "the renamed theme"], ["Added pair", "the added pair"]]) H.includes(page, needle, what);
  containsAll(alphaCard(), ["60%", "Do not adopt", "Renamed theme"], "alpha's edited card");
  H.excludes(alphaCard(), "75%", "never the rate before the edit");
  for (const type of ["shifts", "matchups"]) H.includes(evidence(render({ type }, data)), "60%", type + ": the rate as edited");
  H.includes(evidence(render({ type: "report-compare", a: "alpha", b: "beta" }, data)), "3 of 5", "side by side");
  const ladder = H.frame(V.renderReport(V.memberReport(data, "alpha")), "ladder");
  H.includes(text(H.row(ladder, "Reference text")), "3 5 0 60%", "the member's ladder, passed / valid / invalid / rate");
  // A member's report is composed for each call: changing one returned does not change the next.
  const mine = V.memberReport(data, "alpha"); mine.title = "Changed by its reader";
  H.ok(V.memberReport(data, "alpha").title !== "Changed by its reader", "each call composes its own");
});

test("the case list includes all evidence but the per-case rates only cover the headline measure", () => {
  // A report's cases: x's headline metric on c1, and a second metric's evidence on c2 of each kind, valid or not; a total no
  // value reads (x has observations of s) still records c9, and evidence naming no case names none.
  const base = extra => ({ alternatives: [{ id: "x" }, { id: "y" }], metrics: [{ id: "ok", kind: "binary", primary: true }, ...extra.metrics],
    observations: [{ alternative: "x", case: "c1", metric: "ok", value: true }, ...(extra.observations || [])], ...(extra.rest || {}) });
  const kinds = {
    "a valid observation": [{ metrics: [{ id: "s", kind: "numeric" }], observations: [{ alternative: "x", case: "c2", metric: "s", value: 1 }] }, ["c1", "c2"]],
    "an invalid observation": [{ metrics: [{ id: "s", kind: "numeric" }], observations: [{ alternative: "x", case: "c2", metric: "s", value: null }] }, ["c1", "c2"]],
    "an observation of an unknown metric": [{ metrics: [], observations: [{ alternative: "x", case: "c2", metric: "nope", value: 1 }] }, ["c1", "c2"]],
    "a supplied total": [{ metrics: [{ id: "s", kind: "binary" }], rest: { aggregates: [{ alternative: "x", case: "c2", metric: "s", k: 1, n: 2 }] } }, ["c1", "c2"]],
    "an unread total": [{ metrics: [{ id: "s", kind: "numeric" }], observations: [{ alternative: "x", case: "c2", metric: "s", value: 1 }], rest: { aggregates: [{ alternative: "x", case: "c9", metric: "s", mean: 1, n: 5 }] } }, ["c1", "c2", "c9"]],
    "a decisive judgment": [{ metrics: [{ id: "s", kind: "preference" }], rest: { preferences: [{ a: "x", b: "y", winner: "x", case: "c2" }] } }, ["c1", "c2"]],
    "a judgment never reached": [{ metrics: [{ id: "s", kind: "preference" }], rest: { preferences: [{ a: "x", b: "y", winner: null, case: "c2" }] } }, ["c1", "c2"]],
    "a ranking": [{ metrics: [{ id: "s", kind: "rank" }], rest: { rankings: [{ order: ["y", "x"], case: "c2" }] } }, ["c1", "c2"]],
    "evidence naming no case": [{ metrics: [{ id: "s", kind: "numeric" }], observations: [{ alternative: "x", metric: "s", value: 1 }] }, ["c1"]],
  };
  for (const [what, [extra, cases]] of Object.entries(kinds)) {
    const c = base(extra);
    const m = V.collectionModel({ members: [{ id: "a", comparison: c }] }).members[0];
    H.equal(H.plain(m.cases.map(x => x.label)), cases, `${what}: the report's cases`);
    H.equal(H.plain(m.rows.find(r => r.id === "x").perCase.map(x => x.id)), ["c1"], `${what}: the headline values stay on the headline metric's cases`);
    const pair = paired(copiesOf(c));
    commonCases(text(pair), cases.length, what);
    if (what === "evidence naming no case") H.includes(text(pair), "plus evidence naming no case", what);
    const rows = (pair.match(/<tr\b[^>]*>[\s\S]*?<\/tr>/g) || []).map(text);
    H.ok(rows.some(r => r.includes("c1")), what + ": missing headline case");
    for (const other of cases.slice(1)) H.ok(!rows.some(r => r.includes(other)), what + ": unrelated case " + other);
  }
});

test("a report's cases include those named only by totals no value reads", () => {
  // Both report the headline metric on c1 and a total of a second metric on shared; A observes the second metric on
  // only-a and B on only-b, so neither reads its total. Both ran c1 and shared.
  const report = own => ({ alternatives: [{ id: "x" }], metrics: [{ id: "ok", kind: "binary", primary: true }, { id: "s", kind: "numeric" }],
    observations: [{ alternative: "x", case: "c1", metric: "ok", value: true }, { alternative: "x", case: own, metric: "s", value: 2 }],
    aggregates: [{ alternative: "x", case: "shared", metric: "s", mean: 3, n: 4 }] });
  const totals = { members: [{ id: "a", comparison: report("only-a") }, { id: "b", comparison: report("only-b") }] };
  const seen = text(paired(totals));
  commonCases(seen, 2, "c1 and shared in both");
  containsAll(seen, ["c1", "shared", "1 only in A", "1 only in B"], "coverage");
});

test("a case named in a specification block counts towards shared coverage", () => {
  // Two specifications whose one view carries its own comparison: x passes once on shared.
  const view = { alternatives: [{ id: "x" }], metrics: [{ id: "ok", kind: "binary" }], observations: [{ alternative: "x", case: "shared", metric: "ok", value: true }] };
  const spec = title => ({ title, sections: [{ title: "Result", reading: "x passed on shared.", blocks: [{ type: "metric", metric: "ok", data: view }] }] });
  const specs = { members: [{ id: "a", spec: spec("A") }, { id: "b", spec: spec("B") }] };
  commonCases(text(paired(specs)), 1, "shared in both");
});

test("every member kind's cases are exactly the cases its story must describe", () => {
  // The story check names each case a report's story must describe; a collection's cases for that member are the same list.
  const blank = { background: "b", intent: "i", questions: ["q"], covers: "c", notCovered: "n", rule: "r", alternatives: {}, cases: {} };
  const owed = spec => H.plain(V.validateSpec({ ...spec, story: blank })).filter(p => p.where === "story.cases").map(p => /^does not describe case "(.*)"$/.exec(p.message)?.[1]).filter(Boolean).sort();
  const trial = read("fictional-trial.json"), narrative = read("fictional-narrative.json");
  const sandwich = read("comparisons/sandwich.json"), told = read("comparisons/sandwich-narrative.json");
  const mixed = { alternatives: [{ id: "x" }, { id: "y" }], cases: [{ id: "declared", label: "Declared" }], metrics: [{ id: "ok", kind: "binary", primary: true }, { id: "s", kind: "numeric" }, { id: "p", kind: "preference" }, { id: "r", kind: "rank" }],
    observations: [{ alternative: "x", case: "c1", metric: "ok", value: true }, { alternative: "y", case: "bad", metric: "ok", value: null }, { alternative: "x", metric: "ok", value: false }, { alternative: "x", case: "c2", metric: "s", value: 1 }],
    aggregates: [{ alternative: "x", case: "unread", metric: "s", mean: 1, n: 3 }, { alternative: "y", case: "total", metric: "s", mean: 2, n: 3 }],
    preferences: [{ a: "x", b: "y", winner: "tie", case: "tied" }], rankings: [{ order: ["y", "x"], case: "ranked" }] };
  const view = { alternatives: [{ id: "x" }], metrics: [{ id: "ok", kind: "binary" }], observations: [{ alternative: "x", case: "in-view", metric: "ok", value: true }] };
  const members = [
    { id: "trial", trial, narrative: { ...narrative, cases: { ...(narrative.cases || {}), "labelled-only": "A case the narrative labels" } } },
    { id: "comparison", comparison: sandwich, narrative: told },
    { id: "mixed", comparison: mixed },
    { id: "spec-trial", spec: { title: "T", trial, sections: [{ title: "Ladder", reading: "r", blocks: [{ type: "ladder" }] }] } },
    { id: "spec-comparison", spec: { title: "C", comparison: mixed, sections: [{ title: "Metric", reading: "r", blocks: [{ type: "metric", metric: "ok" }] }] } },
    { id: "spec-views", spec: { title: "V", cases: { labelled: "Labelled" }, sections: [{ title: "Metric", reading: "r", blocks: [{ type: "metric", metric: "ok", data: view }] }] } },
  ];
  const data = { members };
  const model = V.collectionModel(data);
  for (const m of members) {
    const cases = H.plain(model.byId.get(m.id).cases.map(c => c.id)).sort();
    // The sandwich comparison names no case (its tasters are units), so its list is empty on both sides; every other has cases.
    H.ok(m.id === "comparison" ? cases.length === 0 : cases.length > 0, `${m.id}: ${cases.length} cases`);
    H.equal(cases, owed(V.memberReport(data, m.id)), `${m.id}: its cases are those its story must describe`);
  }
  // By hand, for the mixed comparison: declared, then every case its evidence names on any metric, valid or not, read or not.
  H.equal(H.plain(model.byId.get("mixed").cases.map(c => c.label)), ["Declared", "c1", "bad", "c2", "unread", "total", "tied", "ranked"], "the mixed comparison's cases, declared first, by label");
  H.equal(H.plain(model.byId.get("spec-views").cases.map(c => c.label)).sort(), ["Labelled", "in-view"], "a specification's labelled case and its view's own");
});

test("evidence naming no case is one group beside the cases, worded alike by every statement of what was covered, pooled or averaged", () => {
  // x passes 3 of 3 on c1 and fails its one observation naming no case; y passes 1 of 1 on c1 and 2 of 3 naming no case.
  // Values weigh that evidence as a group of its own: x 50%, y 83% with c1 and the group weighted equally. Its words count
  // one case, plus that evidence, never two cases.
  const rows = [["x", "c1", true], ["x", "c1", true], ["x", "c1", true], ["x", null, false], ["y", "c1", true], ["y", null, true], ["y", null, true], ["y", null, false]];
  const data = { alternatives: [{ id: "x" }, { id: "y" }], baseline: "x", metrics: [{ id: "m", primary: true, better: "higher", kind: "binary" }],
    observations: rows.map(([alternative, c, value]) => ({ alternative, ...(c ? { case: c } : {}), metric: "m", value })) };
  const group = "1 case, plus evidence naming no case";
  // The standalone report: its Case tile, its summary, its views' pooled values, its interval method and its mix warning.
  const spec = V.comparisonReport(data, {});
  const tile = H.plain(spec.sections.flatMap(s => s.blocks).find(b => b.type === "figures").items).find(f => /^Cases?$/.test(f.label));
  H.equal([tile.value, tile.label, tile.note], [1, "Case", "plus evidence naming no case"], "the Case tile");
  const own = evidence(V.renderReport(spec));
  H.includes(own, `across ${group}`, "the pooled values"); H.excludes(own, "across 2 cases", "never two cases");
  H.includes(own, `pooled over ${group}`, "the interval method and the difference"); H.excludes(own, "pooled over 2 cases", "never two cases there either");
  H.includes(own, "evidence naming no case carries", "the mix warning names the group as the tile does");
  // The collection: the row's words, the side-by-side "Cases" line, and the change between the two copies.
  const pair = copiesOf(data);
  const x = V.collectionModel(pair).members[0].rows.find(r => r.id === "x");
  H.equal(x.text, `3 of 4 across ${group}`, "the row's words");
  H.equal(H.plain(x.perCase.map(c => c.label)), ["c1", "evidence naming no case"], "its group, named as the page names it");
  const side = text(paired(pair));
  commonCases(side, 1, "one named case");
  containsAll(side, ["1 case both ran, plus evidence naming no case", "each weighted equally", "A 50%", "B 50%"], "what the change averages");
  H.excludes(side, "2 cases", "nothing on the page counts two cases");
  containsAll(evidence(render({ type: "shifts" }, pair)), ["50%", "each weighted equally"], "the shifts’ words");
});

test("judgment and ranking summaries distinguish unnamed evidence from cases", () => {
  // Four judgments of x against y, two on shared and two naming no case: each alternative's four decisive judgments
  // pool one case and that evidence.
  const judged = { alternatives: [{ id: "x" }, { id: "y" }], metrics: [{ id: "p", kind: "preference", primary: true }],
    preferences: [["shared", "x"], ["shared", "y"], [null, "x"], [null, "y"]].map(([c, winner]) => ({ a: "x", b: "y", winner, ...(c ? { case: c } : {}) })) };
  const prefs = view({ type: "preferences", metric: "p" }, judged);
  containsAll(prefs, ["1 case, plus evidence naming no case", "no interval"], "win rate"); H.excludes(prefs, "across 2 cases", "never two cases");
  // The same with four rankings: the win-rate table and the first-place table.
  const ranked = { alternatives: [{ id: "x" }, { id: "y" }], metrics: [{ id: "p", kind: "preference", primary: true }],
    rankings: [["shared", ["x", "y"]], ["shared", ["y", "x"]], [null, ["x", "y"]], [null, ["y", "x"]]].map(([c, order]) => ({ order, ...(c ? { case: c } : {}) })) };
  const ranks = view({ type: "preferences", metric: "p" }, ranked);
  containsAll(ranks, ["1 case, plus evidence naming no case", "no interval", "first"], "win rate and first places");
  H.excludes(ranks, "across 2 cases", "never two cases");
});

test("a difference describes each side's coverage, including unnamed observations", () => {
  // x has two binary observations on each of c1 and c2; y two on c1 and two naming no case. Either way round, the
  // difference says what both sides pooled: c1 in both, c2 only in x, and evidence naming no case only in y.
  const obs = (alternative, c, value) => ({ alternative, ...(c ? { case: c } : {}), metric: "ok", value });
  const sided = { alternatives: [{ id: "x" }, { id: "y" }], metrics: [{ id: "ok", kind: "binary" }],
    observations: [obs("x", "c1", true), obs("x", "c1", false), obs("x", "c2", true), obs("x", "c2", false), obs("y", "c1", true), obs("y", "c1", false), obs("y", null, true), obs("y", null, false)] };
  H.includes(V.difference(sided, "ok", "x", "y").method, "pooled over 1 case both have; 1 case only the first has; evidence naming no case only the second has", "x minus y");
  H.includes(V.difference(sided, "ok", "y", "x").method, "pooled over 1 case both have; evidence naming no case only the first has; 1 case only the second has", "y minus x");
});

test("every page distinguishes the named case from an additional group of unnamed evidence", () => {
  // Every alternative's evidence holds one named case and evidence naming no case, with repeats, so every pooled value,
  // average and coverage statement must say "1 case …, plus evidence naming no case" and none may count two cases.
  const named = (c, rows) => rows.map(r => ({ ...r, ...(c ? { case: c } : {}) }));
  const observations = (metric, values) => ["x", "y"].flatMap(alternative => ["c1", null].flatMap(c => named(c, values.map(value => ({ alternative, metric, value, ...(metric === "n" ? { n: 2 } : {}) })))));
  const kinds = {
    binary: { metrics: [{ id: "m", kind: "binary", primary: true, better: "higher" }], observations: observations("m", [true, false]) },
    count: { metrics: [{ id: "n", kind: "count", primary: true, better: "higher" }], observations: observations("n", [1, 2]) },
    numeric: { metrics: [{ id: "m", kind: "numeric", primary: true, better: "higher" }], observations: observations("m", [1, 3]) },
    ordinal: { metrics: [{ id: "m", kind: "ordinal", levels: ["bad", "good"], primary: true, better: "higher" }], observations: observations("m", ["bad", "good"]) },
    "rank observations": { metrics: [{ id: "m", kind: "rank", primary: true }], observations: ["c1", null].flatMap(c => named(c, [{ alternative: "x", metric: "m", value: 1 }, { alternative: "y", metric: "m", value: 2 }, { alternative: "x", metric: "m", value: 2 }, { alternative: "y", metric: "m", value: 1 }])) },
    judgments: { metrics: [{ id: "m", kind: "preference", primary: true }], preferences: ["c1", null].flatMap(c => named(c, [{ a: "x", b: "y", winner: "x" }, { a: "x", b: "y", winner: "y" }])) },
    rankings: { metrics: [{ id: "m", kind: "rank", primary: true }, { id: "p", kind: "preference" }], rankings: ["c1", null].flatMap(c => named(c, [{ order: ["x", "y"] }, { order: ["y", "x"] }])) },
  };
  const counted = /(across|pooled over|averaged over|balanced over|covers only)( the)? (\d+) (cases?)([^.;:)]*)/g;
  for (const [kind, extra] of Object.entries(kinds)) {
    const data = { alternatives: [{ id: "x" }, { id: "y" }], baseline: "x", ...extra };
    const pages = {
      report: V.renderReport(V.comparisonReport(data, {})),
      collection: V.renderReport(V.collectionReport({ members: [{ id: "a", comparison: data }, { id: "b", comparison: data }], pairs: [{ a: "a", b: "b" }] })),
      pair: V.renderReport(V.compareReport({ members: [{ id: "a", comparison: data }, { id: "b", comparison: data }] }, "a", "b")),
    };
    for (const [page, html] of Object.entries(pages)) {
      const said = evidence(html);
      H.ok([...said.matchAll(counted)].length > 0, `${kind} (${page}): the page states what its values pool`);
      for (const m of said.matchAll(counted)) {
        H.equal(m[3], "1", `${kind} (${page}): "${m[0].trim()}" counts the named cases only`);
        H.ok(/, plus evidence naming no case/.test(m[5]), `${kind} (${page}): "${m[0].trim()}" says the evidence naming no case beside them`);
      }
      H.excludes(said, "2 cases", `${kind} (${page}): nothing counts two cases`);
      if (page === "pair") commonCases(said, 1, kind + ": the cases in common");
    }
  }
});

test("a case left out and a case written empty are one group of evidence naming no case", () => {
  // Each alternative passes twice on c1, and fails twice with no case field and twice with case "". The unnamed evidence is
  // one group of four failures, so with c1 and that group weighted equally the value is (100% + 0%) / 2 = 50%.
  const obs = (alternative, c, value) => ({ alternative, ...(c === undefined ? {} : { case: c }), metric: "ok", value });
  const data = { alternatives: [{ id: "x" }, { id: "y" }], baseline: "x", metrics: [{ id: "ok", kind: "binary", primary: true, better: "higher" }],
    observations: ["x", "y"].flatMap(a => [obs(a, "c1", true), obs(a, "c1", true), obs(a, undefined, false), obs(a, undefined, false), obs(a, "", false), obs(a, "", false)]) };
  const pair = copiesOf(data);
  const x = V.collectionModel(pair).members[0].rows.find(r => r.id === "x");
  H.equal([x.balanced, x.text, H.plain(x.perCase.map(c => [c.label, c.n]))], [0.5, "2 of 6 across 1 case, plus evidence naming no case", [["c1", 2], ["evidence naming no case", 4]]], "one group of four");
  const shift = render({ type: "shifts" }, pair);
  const xTip = H.cards(shift).find(c => c.title === "x" || c.title.startsWith("x:"));
  H.ok(xTip, "x has a value");
  H.includes(tipWords(xTip), "50%", "x averages its two groups equally");
  // Every unnamed observation written with case "": the pair still says the evidence naming no case.
  const empty = { ...data, observations: data.observations.map(o => o.case === undefined ? { ...o, case: "" } : o) };
  const side = text(paired(copiesOf(empty)));
  commonCases(side, 1, "only c1");
  H.includes(side, "plus evidence naming no case", "empty case is unnamed");
});

test("every form of an unnamed case, missing, null, empty and blank, is one group in every view", () => {
  // Each kind holds evidence on c1 and on each of the four unnamed forms; read as one group, every view counts one case,
  // plus evidence naming no case, and the values equal those of the same evidence with the case field left out.
  const forms = [undefined, null, "", "   "];
  const at = (c, x) => c === undefined ? { ...x } : { ...x, case: c };
  const kinds = {
    observations: (c, i) => ({ observations: ["x", "y"].flatMap(alternative => [at(c, { alternative, metric: "m", value: (i + (alternative === "x" ? 0 : 1)) % 2 === 0 })]) }),
    totals: (c, i) => ({ aggregates: ["x", "y"].map(alternative => at(c, { alternative, metric: "m", k: alternative === "x" ? i : 1, n: 4 })) }),
    judgments: (c, i) => ({ preferences: [at(c, { a: "x", b: "y", winner: i % 2 ? "y" : "x" })] }),
    rankings: (c, i) => ({ rankings: [at(c, { order: i % 2 ? ["y", "x"] : ["x", "y"] })] }),
  };
  const metric = { observations: { id: "m", kind: "binary", primary: true }, totals: { id: "m", kind: "binary", primary: true }, judgments: { id: "m", kind: "preference", primary: true }, rankings: { id: "m", kind: "preference", primary: true } };
  for (const [kind, make] of Object.entries(kinds)) {
    const join = parts => parts.reduce((all, p) => { for (const [k, v] of Object.entries(p)) all[k] = [...(all[k] || []), ...v]; return all; }, {});
    const c1 = join([0, 1].map(i => make("c1", i)));
    const build = cs => ({ alternatives: [{ id: "x" }, { id: "y" }], baseline: "x", metrics: [metric[kind]], ...join([c1, ...cs.map((c, i) => make(c, i))]) });
    const mixed = build(forms), plain = build(forms.map(() => undefined));
    const words = d => { const m = V.collectionModel(copiesOf(d)).members[0]; return H.plain([m.rows.map(r => [r.text, r.balanced, (r.perCase || []).map(c => [c.label, c.n])]), m.cases.map(c => c.id), m.noCase]); };
    H.equal(words(mixed), words(plain), `${kind}: the four forms read as the case field left out`);
    H.equal(H.plain(V.reportCases(V.comparisonReport(mixed, {}))), ["c1"], `${kind}: the story owes c1 alone`);
    const own = evidence(V.renderReport(V.comparisonReport(mixed, {})));
    H.excludes(own, "2 cases", `${kind}: the report never counts two cases`);
    const side = text(paired(copiesOf(mixed)));
    commonCases(side, 1, kind + ": only c1");
    H.includes(side, "plus evidence naming no case", kind + ": unnamed evidence");
    H.excludes(side, "2 cases", kind + ": no second case");
    for (const s of V.summarize(mixed, "m")) H.equal(H.plain((s.caseWeights || []).length), 2, `${kind}: ${s.alternative} weighs c1 and one unnamed group`);
  }
});

function dated(members, readings = { glance: "g", reports: "r", shifts: "s", timeline: "t" }) {
  const story = { background: "b", intent: "i", questions: ["q"], covers: "c", notCovered: "n" };
  const told = { story: { ...story, alternatives: { a: "A." }, cases: { c1: "C." } }, readings: { setup: "s", cases: "c", runs: "r" }, decision: { verdict: "adopt", headline: "H." } };
  const runs = [{ job: "j1", arm: "a", scenario: "c1", repeat: 1, passed: true, valid: true }];
  return { story, readings, members: members.map((m, i) => ({ id: "m" + i, narrative: told, ...m, trial: { runs, ...m.trial } })) };
}
const dateProblems = data => H.plain(V.validateCollection(data)).filter(p => p.where === "collection.readings" || /\.date$/.test(p.where)).map(p => `${p.level} ${p.where}: ${p.message}`);

test("a member's date is read one way by the timeline, the section it draws and both checks", () => {
  // The reviewer's collection: two trials with no run times and no follow-up, dated with a leading space, with readings
  // for every section but the timeline. Dated by the one rule, the timeline is drawn, so its reading is required.
  const byDate = dates => dated(dates.map(date => ({ date })), { glance: "g", reports: "r", shifts: "s" });
  for (const pad of [" ", "\u00a0", "\ufeff", "\t"]) {
    const data = byDate([`${pad}2026-01-01`, `2026-01-02${pad}`]);
    H.equal(dateProblems(data), ['error collection.readings: no reading for the "timeline" section'], `padded with U+${pad.charCodeAt(0).toString(16)}: the timeline's reading is required, and no date is called unused`);
    H.equal(H.plain(V.collectionModel(data).members.map(m => m.date)), ["2026-01-01", "2026-01-02"], "the days the timeline reads");
    H.ok(V.collectionReport(data).sections.some(s => s.id === "timeline"), "and the timeline is drawn");
  }
  // A day with a time after it is the same day; anything else is not a date, is not drawn, and is said to be unused.
  H.equal(H.plain(V.collectionModel(byDate(["2026-01-01T09:30:00Z", "2026-01-02 10:00"])).members.map(m => m.date)), ["2026-01-01", "2026-01-02"], "a day with its time");
  for (const odd of ["2026-02-30", "2026-01-011", "01/02/2026", "x 2026-01-01"]) {
    const data = byDate([odd, "2026-01-02"]);
    H.equal(dateProblems(data), [`warning collection.members[0].date: "${odd}" is not a calendar day written YYYY-MM-DD, alone or with a time such as T09:30:00Z, so it is not used`], `${odd}: unused, and said to be`);
    H.ok(!V.collectionReport(data).sections.some(s => s.id === "timeline"), `${odd}: no timeline from one dated report`);
  }
});

test("a time is placed, ordered and shown by the one instant it names, in UTC", () => {
  // Every expected day, order and time below is worked out by hand from the written values.
  const ran = first => ({ trial: { ran: { first, last: first } } });
  const placed = data => {
    const html = render({ type: "timeline" }, data), model = V.collectionModel(data);
    const order = idsIn(html);
    const entries = order.map(id => text(member(html, id)));
    return {
      days: entries.map(entry => entry.match(/\d{1,2} [A-Z][a-z]{2} \d{4}/)?.[0]),
      order,
      shown: entries.map(entry => entry.match(/\d\d:\d\d UTC/)?.[0] || ""),
      dates: model.members.map(m => m.date), times: model.members.map(m => m.time), cards: model.members.map(m => m.dates),
    };
  };
  // The reviewer's two runs: A began at 23:30 on 1 Jan at UTC-8, which is 07:30 on 2 Jan in UTC; B began at 00:15 on
  // 2 Jan in UTC. Both fall on 2 Jan, B first, and A's card says 2 Jan as its timeline entry does.
  const reviewer = dated([ran("2026-01-01T23:30:00-08:00"), ran("2026-01-02T00:15:00Z")]);
  H.equal(dateProblems(reviewer), [], "both checks: nothing to say");
  H.equal(placed(reviewer), { days: ["2 Jan 2026", "2 Jan 2026"], order: ["m1", "m0"], shown: ["00:15 UTC", "07:30 UTC"], dates: ["2026-01-02", "2026-01-02"], times: [Date.UTC(2026, 0, 2, 7, 30), Date.UTC(2026, 0, 2, 0, 15)], cards: ["2 Jan 2026", "2 Jan 2026"] }, "an offset time is placed by its instant in UTC");
  // A time with no zone is UTC wherever the page is read: in a time zone 14 hours ahead it is still 00:15 on 2 Jan.
  const zone = process.env.TZ;
  process.env.TZ = "Pacific/Kiritimati";
  try {
    H.equal(placed(dated([ran("2026-01-02 00:15"), ran("2026-01-01T23:30")])), { days: ["1 Jan 2026", "2 Jan 2026"], order: ["m1", "m0"], shown: ["23:30 UTC", "00:15 UTC"], dates: ["2026-01-02", "2026-01-01"], times: [Date.UTC(2026, 0, 2, 0, 15), Date.UTC(2026, 0, 1, 23, 30)], cards: ["2 Jan 2026", "1 Jan 2026"] }, "a time with no zone is UTC");
  } finally { if (zone === undefined) delete process.env.TZ; else process.env.TZ = zone; }
  // A member's own date is read by the same rule: its instant gives its day and its shown time. A day alone has no time,
  // and comes before the timed reports of its day.
  H.equal(placed(dated([{ date: "2026-01-01T23:30:00.250-08:00", ...ran("2026-01-01T00:00:00Z") }, { date: "2026-01-02" }])), { days: ["2 Jan 2026", "2 Jan 2026"], order: ["m1", "m0"], shown: ["", "07:30 UTC"], dates: ["2026-01-02", "2026-01-02"], times: [Date.UTC(2026, 0, 2, 7, 30, 0, 250), null], cards: ["2 Jan 2026", "2 Jan 2026"] }, "a member's own date with a time");
  // Years 0001-0099 are real years: both checks use the dates (so the timeline's reading is required), the cards and the
  // timeline write the year in full, and the times of one day still run in order.
  const early = dated([{ date: "0099-01-01" }, { date: "0099-01-02" }], { glance: "g", reports: "r", shifts: "s" });
  H.equal(dateProblems(early), ['error collection.readings: no reading for the "timeline" section'], "a year below 100 is used");
  H.equal(placed(early), { days: ["1 Jan 0099", "2 Jan 0099"], order: ["m0", "m1"], shown: ["", ""], dates: ["0099-01-01", "0099-01-02"], times: [null, null], cards: ["1 Jan 0099", "2 Jan 0099"] }, "and written in full");
  H.equal(placed(dated([ran("0099-01-02T10:00:00Z"), ran("0099-01-02T09:00:00Z")])), { days: ["2 Jan 0099", "2 Jan 0099"], order: ["m1", "m0"], shown: ["09:00 UTC", "10:00 UTC"], dates: ["0099-01-02", "0099-01-02"], times: [new Date("0099-01-02T10:00:00Z").getTime(), new Date("0099-01-02T09:00:00Z").getTime()], cards: ["2 Jan 0099", "2 Jan 0099"] }, "times before 1970 in order");
});

test("UTC dates accept only valid calendar days and real times within years 0001 through 9999", () => {
  // The time after a day is a real time: HH:MM, then :SS and a fraction if given, then Z or ±HH:MM if given. Its day is
  // the instant's day in UTC, which must fall within 0001-01-01 and 9999-12-31.
  const days = {
    "2026-01-01T10:00": "2026-01-01", "2026-01-01 10:00Z": "2026-01-01", "2026-01-01T10:00:30": "2026-01-01", "2026-01-01T10:00:30.5": "2026-01-01",
    "2026-01-01T10:00:30.123456+05:30": "2026-01-01", "2026-01-01T02:00+05:30": "2025-12-31", "2025-12-31T23:59:59.999-00:01": "2026-01-01",
    "2024-02-28T20:00-08:00": "2024-02-29", "0001-01-01": "0001-01-01", "0001-01-01T00:30-01:00": "0001-01-01", "9999-12-31T23:30+01:00": "9999-12-31",
    " 2026-01-01T10:00Z\u00a0": "2026-01-01", "2026-01-01 ": "2026-01-01",
  };
  for (const [date, day] of Object.entries(days)) {
    const data = dated([{ date }, { date: "2026-01-02" }]);
    H.equal(dateProblems(data), [], `${JSON.stringify(date)}: used`);
    H.equal(V.collectionModel(data).members[0].date, day, `${JSON.stringify(date)}: the day`);
  }
  for (const odd of ["2026-01-01Tgarbage", "2026-01-02 rubbish", "2026-01-01T24:00", "2026-01-01T10:60", "2026-01-01T10:00:60", "2026-01-01T10", "2026-01-01T1:00", "2026-01-01T10:00+24:00", "2026-01-01T10:00+05:60", "2026-01-01T10:00+0530", "2026-01-01T10:00z", "2026-01-01T10:00:30.", "2026-01-01T", "0000-01-01", "0001-01-01T00:30+01:00", "9999-12-31T23:30-01:00"]) {
    const data = dated([{ date: odd }, { date: "2026-01-02" }]);
    H.equal(dateProblems(data), [`warning collection.members[0].date: "${odd}" is not a calendar day written YYYY-MM-DD, alone or with a time such as T09:30:00Z, so it is not used`], `${odd}: unused, and said to be`);
    H.equal(V.collectionModel(data).members[0].date, null, `${odd}: no day`);
  }
});

H.report();
