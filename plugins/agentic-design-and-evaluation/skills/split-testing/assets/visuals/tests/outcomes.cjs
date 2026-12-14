// Invalid runs are excluded from rates and never counted as failures, yet stay
// visible; missing values render as visibly missing rather than as blanks.
"use strict";
const H = require("./harness.cjs");
const F = require("./fixtures.cjs");
const { test } = H;

const V = H.loadVisuals();

// Arm "steady": 2 passes, 1 failure and 3 invalid runs. Arm "solid": 4 passes,
// 2 failures. Arm "broken": one invalid run and nothing else.
const seconds = { "c1__steady__r1": 10, "c1__steady__r2": 20, "c1__steady__r3": 1000, "c2__steady__r1": 30, "c2__steady__r2": 2000, "c2__steady__r3": 3000 };
const data = F.gridTrial({ steady: { c1: "PP-", c2: "F--" }, solid: { c1: "PFF", c2: "PPP" }, broken: { c1: "-" } }, run => ({
  seconds: seconds[run.job] ?? 15,
  usage: { output_tokens: 100 },
  invalid_reason: run.passed === null ? (run.job === "c2__steady__r3" ? "executor-crashed" : "timeout") : null,
  // Invalid runs carry failing checks; they must not reach any denominator.
  checks: { reply_written: run.passed === null ? false : run.job !== "c2__steady__r1", length_ok: run.passed !== false },
  judge: run.passed === null ? null : { verdict: run.passed ? "pass" : "fail", reason: "ok" },
}));
data.plan.scenarios.forEach(s => { s.required = ["reply_written"]; });
const spec = V.trialReport(data);
const html = V.renderReport(spec);
// The run grid is drawn only when a narrative's include names it.
const gridHtml = V.renderReport(V.trialReport(data, { include: ["grid"] }));
const block = kind => H.frame(kind === "tapestry" ? gridHtml : html, kind);
const ladderRow = arm => H.element(block("ladder"), `data-arm="${arm}"`);
const runIds = fragment => [...fragment.matchAll(/data-av-run="(\d+)"/g)].map(m => Number(m[1]));

test("the ladder counts only valid runs and identifies pooling across cases", () => {
  const row = ladderRow("steady");
  H.includes(row, "2 of 3 valid runs passed across 2 cases");
  H.includes(H.text(row), "2 of 3");
  H.includes(row, "no interval");
});

test("the ladder keeps invalid counts visible beside the rate", () => {
  H.includes(H.text(ladderRow("steady")), "3 invalid");
  H.includes(H.text(block("ladder")), "never as failures");
  H.excludes(H.text(ladderRow("solid")), "invalid");
});

test("an arm whose runs were all invalid stays in the ladder with no rate", () => {
  const row = H.text(ladderRow("broken"));
  H.includes(row, "no valid runs");
  H.includes(row, "1 invalid");
  H.excludes(row, "%", "a rate");
});

const steadyC2 = () => {
  const tap = block("tapestry");
  const start = tap.lastIndexOf('role="gridcell"', tap.indexOf('aria-label="steady on c2'));
  H.ok(start >= 0, "no grid cell for steady on c2");
  return H.element(tap.slice(tap.lastIndexOf("<", start)), 'role="gridcell"');
};

test("wide run grids put arms on rows unless a case grouping or an explicit choice says otherwise", () => {
  const many = F.gridTrial(Object.fromEntries(Array.from({ length: 9 }, (_, i) => ["arm-" + i, { labels: "P", images: "F" }])));
  const grid = attrs => V.renderBlock({ type: "tapestry", ...attrs }, V.createContext({ trial: many }));
  const corner = html => H.text(H.element(html, 'role="columnheader"'));
  H.equal(corner(grid({})), "Arm", "automatic for nine arms and two cases");
  H.equal(corner(grid({ transpose: false })), "Case", "explicit placement");
  H.equal(corner(grid({ arms: ["arm-0", "arm-1"] })), "Case", "count only selected arms");
  const grouped = grid({ groups: [{ label: "Printed proofs", cases: ["labels"] }], transpose: true });
  H.equal(corner(grouped), "Case", "a group stays with its cases");
  H.includes(H.text(grouped), "Printed proofs");
  H.equal(runIds(grouped).length, 18, "no runs left out or repeated");
});

test("the tapestry distinguishes invalid marks from failures in repeat order", () => {
  const tap = block("tapestry"), cell = steadyC2();
  H.includes(cell, 'data-arm="steady"');
  H.includes(H.text(cell), "0/1 +2");
  H.equal(runIds(cell), [3, 4, 5], "the three repeats");
  const outcomes = h => [...h.matchAll(/aria-label="[^"]+? repeat \d+: (Passed|Failed|Invalid)(?:: [^"]+)?"/g)].map(m => m[1]);
  H.includes(cell, "repeat 1: Failed: ");
  H.includes(cell, "reply_written");
  H.includes(cell, "repeat 2: Invalid: ");
  H.equal(outcomes(cell), ["Failed", "Invalid", "Invalid"], "mark labels");
  const all = outcomes(tap);
  H.equal(["Passed", "Failed", "Invalid"].map(o => all.filter(x => x === o).length), [6, 3, 4], "marks by outcome");
});

test("a missing arm never widens a view to other arms", () => {
  for (const type of ["ladder", "tapestry", "checks", "cost"]) {
    const render = arms => V.renderBlock({ type, arms }, V.createContext({ trial: data }));
    const none = render(["absent"]);
    H.includes(H.text(none), "absent", type);
    H.excludes(none, 'data-arm="steady"', type);
    H.excludes(none, "data-av-run=", type);
    const mixed = render(["steady", "absent"]);
    H.includes(H.text(mixed), "absent", type);
    H.includes(mixed, 'data-arm="steady"', type);
    H.excludes(mixed, 'data-arm="solid"', type);
  }
});

test("a missing case never widens a filtered comparison to all cases", () => {
  for (const type of ["ladder", "tapestry", "checks"]) {
    const render = cases => V.renderBlock({ type, cases }, V.createContext({ trial: data }));
    const none = render(["absent"]);
    H.includes(H.text(none), "absent", type);
    H.excludes(none, 'data-arm="solid"', type);
    H.excludes(none, "data-av-run=", type);
    const mixed = render(["c1", "absent"]);
    H.includes(H.text(mixed), "absent", type);
    H.includes(mixed, 'data-arm="solid"', type);
    H.excludes(mixed, "steady on c2", type);
    H.excludes(mixed, "2 of 3 valid runs passed across 2 cases", type);
  }
});

test("a case interval is based on one valid failure, excluding the two invalid runs", () => {
  H.includes(steadyC2(), "0%–79%", "the Wilson interval for 0 of 1");
});

test("the invalid view groups every invalid run by reason without calling them failures", () => {
  const inv = block("invalid"), words = H.text(inv);
  H.includes(words, "4 runs of 13 produced no valid result");
  H.includes(words, "not a failure");
  H.includes(words, "timeout 3 runs · 23% of all");
  H.includes(words, "executor-crashed 1 run · 8% of all");
  H.equal(runIds(inv).sort((a, b) => a - b), [2, 4, 5, 12], "each invalid run once");
});

test("a clean trial has no invalid section, a zero figure and an all-clear block", () => {
  const data = F.gridTrial({ a: { c: "PF" } });
  const spec = V.trialReport(data), clean = V.renderReport(spec);
  H.ok(!spec.sections.some(s => s.id === "invalid"), "an invalid-runs section for a clean trial");
  H.includes(H.text(H.frame(clean, "figures")), "Invalid 0");
  H.includes(H.text(V.renderBlock({ type: "invalid" }, V.createContext({ trial: data }))), "Every run produced a valid result");
});

test("the ledger labels invalid runs as invalid, never as failed", () => {
  const ledger = block("ledger");
  H.includes(H.text(ledger), "Failed 3 Invalid 4");
  const rows = ledger.match(/<tr\b[^>]*data-av-run="\d+"[^>]*>[\s\S]*?<\/tr>/g) || [];
  for (const [label, ids] of [["Invalid", [2, 4, 5, 12]], ["Failed", [3, 7, 8]]]) {
    H.equal(rows.filter(row => H.text(row).includes(label)).flatMap(runIds), ids, label + " rows");
  }
});

test("the headline figures count valid and invalid runs separately", () => {
  const figures = H.text(block("figures"));
  H.includes(figures, "Runs 13");
  H.includes(figures, "Valid 9");
  H.includes(figures, "Invalid 4 excluded, not failures");
});

test("checks count only valid runs", () => {
  const row = H.text(H.row(block("checks"), "reply_written"));
  H.includes(row, "2 / 3 100% 6 / 6 —", "steady and solid counts followed by no value for broken");
});

test("judge pass counts use valid judged runs only", () => {
  const row = H.text(H.row(block("checks"), "Judge said pass"));
  H.includes(row, "2 / 3 67% 4 / 6 —");
});

function timeRow() {
  const cost = block("cost");
  H.includes(cost, "Executor time");
  return H.element(cost.slice(cost.indexOf("Executor time")), 'data-arm="steady"');
}

test("cost medians and plotted times cover exactly the valid runs", () => {
  const time = timeRow();
  H.includes(H.text(time), "20 s median", "the median of 10, 20 and 30 seconds");
  H.equal(runIds(time), [0, 1, 3], "the two valid passes and one failure");
});

test("cost identifies the three invalid runs excluded from the arm's measurements", () => {
  const words = H.text(timeRow());
  H.ok(/3 (?:invalid|not shown|excluded)/i.test(words), "missing excluded count on " + words);
});

test("Wilson bounds for 2 of 3 and no interval without observations", () => {
  const ci = V.wilson(2, 3);
  H.ok(ci && ci[0] > 0.2 && ci[0] < 0.21 && ci[1] > 0.93 && ci[1] < 0.95, `Wilson 2/3 interval ${JSON.stringify(ci)}`);
  H.equal(V.wilson(0, 0), null, "no interval without valid runs");
});

// ------------------------------------------------------------------ missing values

const ctx = V.createContext({});
const render = b => V.renderBlock(b, ctx);

test("facts mark a null or absent value as missing", () => {
  const out = render({ type: "facts", items: [{ label: "A", value: null }, { label: "B" }] });
  H.includes(H.text(out), "A not recorded B not recorded");
});

test("tables mark null cells and short rows as missing", () => {
  const out = render({ type: "table", columns: ["Name", "Value", "Extra"], rows: [["a", null], ["b", { value: null, note: "n" }, 1]] });
  H.includes(H.text(out), "a — — b — 1");
});

test("a table without rows says so", () => {
  H.includes(render({ type: "table", columns: ["A"], rows: [] }), 'The table has no rows.', "the empty notice");
});

test("matrices mark absent and missing cells as not established", () => {
  const out = render({ type: "matrix", columns: [{ id: "c1", label: "C1" }, { id: "c2", label: "C2" }], rows: [{ id: "r", label: "R" }], cells: [{ row: "r", column: "c2", status: "missing" }] });
  H.equal(H.count(H.text(out), "Not assessed"), 2, "unassessed cells");
});

test("trend values mark an absent point as missing", () => {
  const out = render({ type: "trend", stages: ["one", "two"], series: [{ label: "s", points: [{ stage: "one", value: 0.5 }] }] });
  H.includes(H.text(H.element(out, "<table")), "s 0.5 —");
  H.includes(render({ type: "trend", stages: ["one"], series: [{ label: "s", points: [{ stage: "one", value: null }] }] }), "No series has a usable value.", "the empty notice");
});

test("bars identify a missing segment value", () => {
  const out = render({ type: "bars", segments: [{ id: "a", label: "A" }, { id: "b", label: "B" }], rows: [{ label: "r", values: { a: 2, b: null } }] });
  H.includes(H.text(out), "B not recorded");
  H.includes(H.text(H.element(out, "<table")), "r 2 — 2", "missing segment and known total");
});

test("intervals show a row without a value as having none", () => {
  const out = render({ type: "intervals", rows: [{ label: "none", value: null }, { label: "zero", k: 0, n: 0 }] });
  H.includes(H.text(out), "none — no value");
  H.includes(H.text(out), "zero unusable counts —");
});

test("an unevaluated rule check says so", () => {
  const out = render({ type: "verdict", headline: "h", checks: [{ label: "rule", observed: "x", met: null }] });
  H.includes(H.text(H.row(out, "rule")), "Not assessed");
});

test("the tapestry marks a case an arm never ran", () => {
  const sparse = V.renderReport(V.trialReport(F.gridTrial({ a: { c1: "P", c2: "F" }, b: { c1: "P" } }), { include: ["grid"] }));
  H.includes(H.text(H.frame(sparse, "tapestry")), "c2 0/1 —", "a failure and an unrun cell");
});

const sparse = F.gridTrial({ a: { c: "P" }, b: { c: "F" } }, run =>
  run.arm === "a" ? { seconds: 0, judge: { verdict: "pass", reason: "ok" } } : {});
sparse.plan.arms.a.model = "fictional";
const ledger = H.frame(V.renderReport(V.trialReport(sparse)), "ledger");

function ledgerColumn(name) {
  const columns = [...H.element(ledger, "<thead").matchAll(/<th\b[^>]*>([\s\S]*?)<\/th>/g)].map(m => H.text(m[1]));
  const index = columns.indexOf(name);
  H.ok(index >= 0, "missing ledger column " + name);
  return [0, 1].map(i => {
    const row = H.element(ledger, `data-av-run="${i}"`);
    return [...row.matchAll(/<td\b[^>]*>([\s\S]*?)<\/td>/g)].map(m => H.text(m[1]))[index];
  });
}

test("the ledger distinguishes zero seconds from missing time", () => {
  H.equal(ledgerColumn("Time"), ["0 s", "—"], "time cells");
});

test("the ledger distinguishes a judge verdict from a missing judgment", () => {
  H.equal(ledgerColumn("Judge").map(v => v.toLowerCase()), ["pass", "—"], "judge cells");
});

test("the plan marks an unrecorded model", () => {
  const plan = V.renderBlock({ type: "plan" }, V.createContext({ trial: sparse }));
  H.includes(H.text(plan), "a command fictional");
  H.includes(H.text(plan), "b command —");
});

test("a figure with a null value shows it as missing", () => {
  const out = render({ type: "figures", items: [{ value: null, label: "Judge" }] });
  H.includes(H.text(out), "Judge —");
});

H.report();
