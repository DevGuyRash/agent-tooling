"use strict";
const H = require("./harness.cjs");
const { test } = H;

const V = H.loadVisuals();
const render = (block, arms = []) => V.renderBlock(block, V.createContext({ arms }));
const spec = blocks => ({ title: "T", sections: [{ title: "S", blocks }] });
const problems = blocks => H.withoutStory(V.validateSpec(spec(blocks))).map(p => `${p.level} ${p.where}: ${p.message}`);

// ------------------------------------------------------------------ units

const units = rows => H.element(render({ type: "units", rows }), 'class="av-units-view"');
const marks = html => [...html.matchAll(/class="av-u is-(pass|fail|invalid)"/g)].map(m => m[1]);

test("units draw each run once, keeping invalid runs out of the denominator", () => {
  const row = units([{ label: "Careful", k: 13, n: 15, invalid: 2 }]);
  H.equal(marks(row), [...Array(13).fill("pass"), "fail", "fail", "invalid", "invalid"], "marks by outcome");
  H.includes(H.text(row), "Careful 13 of 15 runs passed");
  H.includes(H.text(row), "+2 invalid");
  H.excludes(H.text(row), "%", "a rate");
});

test("units preserve the arm, a separate row label and the author's unit", () => {
  const out = render({ type: "units", unit: "judgment", rows: [{ arm: "careful", k: 1, n: 2 }, { arm: "careful", label: "Careful, second round", k: 2, n: 2 }] }, [{ id: "careful", label: "Careful prompt" }]);
  H.includes(H.text(out), "Careful prompt");
  H.includes(H.text(out), "1 of 2 judgments passed");
  H.includes(H.text(out), "Careful, second round 2 of 2 judgments passed");
  H.includes(H.text(out), "one square per judgment");
});

test("units stop drawing marks past 400 but preserve the counts", () => {
  const drawn = marks(units([{ label: "Edge", k: 399, n: 399, invalid: 1 }]));
  H.equal(drawn.length, 400, "individual marks");
  H.equal(drawn.filter(outcome => outcome === "pass").length, 399, "passes");
  H.equal(drawn.at(-1), "invalid", "the final mark");
  const many = units([{ label: "Many", k: 300, n: 450 }]);
  H.equal(marks(many).length, 0, "no individual marks past the limit");
  H.includes(H.text(many), "300 of 450");
});

test("units never draw more passes than runs, even on direct render", () => {
  const odd = render({ type: "units", rows: [{ label: "Odd", k: 9, n: 4 }] });
  H.excludes(H.text(odd), "9 of 4");
  H.ok(marks(odd).filter(x => x === "pass").length <= 5, "more than four passes and a legend key");
});

test("units retain rows with no valid runs, including invalid-only groups", () => {
  const rows = [{ label: "Mixed", k: 1, n: 2 }, { label: "No attempts", k: 0, n: 0 }, { label: "Timeouts", k: 0, n: 0, invalid: 3 }];
  H.equal(problems([{ type: "units", rows }]), [], "valid counts");
  const out = units(rows);
  H.equal(["No attempts", "Timeouts"].filter(label => !H.text(out).includes(label)), [], "dropped rows");
  H.equal(marks(out), ["pass", "fail", "invalid", "invalid", "invalid"], "marks including the three timeouts");
});

test("units are validated alike: passes within valid runs, whole counts, rows required", () => {
  H.equal(problems([{ type: "units", rows: [{ label: "x", k: 5, n: 3 }, { label: "y", n: 2 }, { label: "z", k: 1, n: 2, invalid: -1 }] }, { type: "units" }]), [
    "error sections[0].blocks[0] (units).rows[0]: k (5) is larger than n (3)",
    'error sections[0].blocks[0] (units).rows[1]: missing required field "k"',
    "error sections[0].blocks[0] (units).rows[2].invalid: expected a whole number of 0 or more, found the number -1",
    'error sections[0].blocks[1] (units): missing required field "rows"',
  ], "problems");
});

// ------------------------------------------------------------------ diff

test("a diff marks each line only in A or only in B, the words that changed, and counts both", () => {
  const out = render({ type: "diff", a: { text: "one\nKeep it under twenty words.\nthree" }, b: { text: "one\nKeep it under fifteen words.\nthree\nfour" } });
  const rows = H.element(out, "data-av-diff");
  H.equal((rows.match(/<tr\b[^>]*>[\s\S]*?<\/tr>/g) || []).map(H.text), [
    "1 1 unchanged: one",
    "2 − removed: Keep it under twenty words.",
    "2 + added: Keep it under fifteen words.",
    "3 3 unchanged: three",
    "4 + added: four",
  ], "line numbers, signs, descriptions and content");
  H.equal([...rows.matchAll(/<mark\b[^>]*>([^<]*)<\/mark>/g)].map(m => m[1]), ["twenty", "fifteen"], "the changed words");
  H.excludes(render({ type: "diff", a: { text: "two" }, b: { text: "2" } }), "<mark", "a word mark on a wholly new line");
  H.includes(H.text(out), "Before After +2 −1 2 same", "unnamed sides and summary");
});

test("a diff of identical texts says so instead of drawing one", () => {
  const out = render({ type: "diff", a: { text: "same\ntext" }, b: { text: "same\ntext" } });
  H.includes(H.text(out), "identical");
  H.includes(H.text(out), "+0 −0 2 same");
  H.excludes(out, "data-av-diff", "a diff");
});

test("line ending or trailing newline changes are not byte-for-byte matches", () => {
  for (const text of ["same\r\ntext", "same\ntext\n"]) {
    const out = render({ type: "diff", a: { text: "same\ntext" }, b: { text } });
    H.excludes(H.text(out), "identical");
    H.ok(/line ending|line break|newline/i.test(H.text(out)), "missing explanation of the line breaks");
  }
});

test("a diff preserves the source, arm and side label", () => {
  const out = render({ type: "diff", a: { text: "x", label: "Old prompt", source: "prompts/old.md" }, b: { text: "y", arm: "new", label: "Version 2" } }, [{ id: "new", label: "New prompt" }]);
  H.includes(H.text(out), "Old prompt prompts/old.md");
  H.includes(H.text(out), "New prompt");
  H.includes(H.text(out), "Version 2");
});

test("a diff requires two nonblank texts", () => {
  H.equal(problems([{ type: "diff", a: { text: "x" } }, { type: "diff", a: { text: "  " }, b: { text: "y" } }]), [
    'error sections[0].blocks[0] (diff): missing required field "b"',
    'error sections[0].blocks[1] (diff).a.text: "text" is empty',
  ], "problems");
});

test("every field both checkers take as text shows a number written there", () => {
  // Both checkers accept a number wherever they ask for text (a year, a version, a count), so a view that drew only
  // strings dropped what passed: a diff once showed neither of its years nor either source it came from.
  const trial = require("../examples/fictional-trial.json");
  const pair = { base: "label-a-photo", variant: "summarize-minutes" };
  const contrastRows = extra => ({ type: "contrast", rows: [{ label: "Pair", k1: 1, n1: 2, k2: 2, n2: 2, ...extra }] });
  const verdict = extra => ({ type: "verdict", verdict: "adopt", headline: "Use the second.", ...extra });
  const cases = {
    "a diff's labels": [{ type: "diff", a: { text: "x\ny", label: 2025 }, b: { text: "x\nz", label: 2026 } }],
    "a diff's sources": [{ type: "diff", a: { text: "x\ny", source: 101 }, b: { text: "x\nz", source: 102 } }],
    "the unit units count in": [{ type: "units", unit: 4017, rows: [{ label: "Morning", k: 1, n: 2 }] }],
    "a list entry": [{ type: "list", items: [4018, "and words"] }],
    "a verdict's headline": [verdict({ headline: 4019 })],
    "a verdict's own label": [verdict({ label: 4020 })],
    "the group of a verdict's check": [verdict({ checks: [{ label: "Speed", observed: "fast", group: 4021 }, { label: "Cost", observed: "low", group: "Money" }] })],
    "a verdict's conditions, limits and changes": [verdict({ conditions: [4022], limits: [4023], changes: [4024] })],
    "a verdict's warning": [verdict({ alert: { text: 4025 } })],
    "a pair's label and note": [{ type: "ladder", by: "case", pairs: [{ ...pair, label: 4026, note: 4027 }] }],
    "a group's note in the tapestry": [{ type: "tapestry", groups: [{ label: "Photos", note: 4028, cases: ["label-a-photo"] }] }],
    "a group's note among the cases": [{ type: "cases", groups: [{ label: "Photos", note: 4029, cases: ["label-a-photo"] }] }],
    "the name of a contrast's side": [{ type: "contrast", a: { label: 4030, cases: ["label-a-photo"] }, b: { label: "Minutes", cases: ["summarize-minutes"] } }],
    "a contrast row's label and note": [contrastRows({ label: 4031, note: 4032 })],
    "the label of a contrast's threshold": [{ ...contrastRows({}), threshold: { value: 0.1, label: 4033 } }],
    "the suffix that pairs a contrast's cases": [{ type: "contrast", pair: { suffix: 4034 } }],
  };
  // Fields that already showed a number, kept beside them: a table sets a number in a cell as a number, and a trend's
  // hover card carries its stage as given.
  const before = {
    "a table cell and column": [{ type: "table", columns: ["Name", 4035], rows: [["Morning", 4036]] }],
    "an excerpt's source": [{ type: "excerpts", items: [{ text: "Quiet.", source: 4037 }] }],
    "a stage of a trend": [{ type: "trend", stages: ["May", 4038], series: [{ label: "Walks", points: [{ stage: "May", k: 1, n: 2 }, { stage: 4038, k: 1, n: 2 }] }] }],
  };
  // A number is drawn exactly as the same value written as text would be, wherever that is (some views show a note
  // only on hover), and it is drawn somewhere.
  const given = n => typeof n === "number" && (n === 101 || n === 102 || (n >= 2025 && n <= 2026) || (n >= 4017 && n <= 4038));
  const asText = v => Array.isArray(v) ? v.map(asText) : v && typeof v === "object" ? Object.fromEntries(Object.entries(v).map(([k, x]) => [k, asText(x)])) : given(v) ? String(v) : v;
  const evidence = html => H.text(html) + " " + JSON.stringify(H.cards(html));
  const refused = [], unlike = [], dropped = [];
  for (const [what, blocks] of [...Object.entries(cases), ...Object.entries(before)]) {
    const page = { ...spec(blocks), trial }, shown = evidence(V.renderReport(page));
    refused.push(...H.withoutStory(V.validateSpec(page)).map(p => `${what}: ${p.where}: ${p.message}`));
    if (what in cases && shown !== evidence(V.renderReport({ ...spec(asText(blocks)), trial }))) unlike.push(what);
    const values = new Set(shown.replace(/(\d),(?=\d{3}\b)/g, "$1").match(/\d+(?:\.\d+)?/g));
    const expected = new Set(JSON.stringify(blocks).match(/\b(?:4\d{3}|20\d{2}|10[12])\b/g));
    for (const n of expected) if (!values.has(n)) dropped.push(`${what}: ${n}`);
  }
  H.equal(refused, [], "problems the checkers raise");
  H.equal(unlike, [], "numbers drawn otherwise than the same text");
  H.equal(dropped, [], "numbers not drawn");
});

// ------------------------------------------------------------------ bars as shares

const segments = [{ id: "on", label: "On time", tone: "pass" }, { id: "late", label: "Late", tone: "fail" }];
const bars = (rows, scale) => render({ type: "bars", scale, segments, rows });
const tracks = out => [...out.matchAll(/<div class="av-brow-bar"[^>]*>([\s\S]*?)<\/div>/g)].map(m => m[1]);
const widths = out => tracks(out).map(track => [...track.matchAll(/width:([\d.]+)%/g)].map(m => Number(m[1])));

test("bars as shares fill each measured row and retain the counts and totals", () => {
  const rows = [{ label: "Big", values: { on: 18, late: 6 } }, { label: "Small", values: { on: 1, late: 1 } }, { label: "Blank", values: { on: null, late: null } }];
  const out = bars(rows, "percent");
  H.equal(widths(out), [[75, 25], [50, 50], []], "segment widths");
  H.equal(tracks(out).map(H.text), ["75% 25%", "50% 50%", ""], "share labels");
  H.includes(H.text(out), "Big 75% 25% 24");
  H.includes(H.text(out), "Small 50% 50% 2");
  H.includes(H.text(out), "On time, Late not recorded");
  H.includes(H.text(out), "each row as 100%");
  H.includes(H.text(H.element(out, "<table")), "Big 18 6 24 Small 1 1 2", "raw values and totals");
  const [big, small] = widths(bars(rows));
  const sum = parts => parts.reduce((a, b) => a + b, 0);
  H.ok(sum(big) <= 100.001 && Math.abs(sum(small) * 12 - sum(big)) < 0.02, "count widths follow the 24:2 ratio");
  H.equal(problems([{ type: "bars", scale: "percentage", segments, rows: rows.slice(0, 1) }]), ['warning sections[0].blocks[0] (bars).scale: "percentage" is not one of the allowed values'], "an unknown scale");
});

const terminals = [{ label: "Bluff", values: { on: 173, late: 111 } }, { label: "Park", values: { on: 252, late: 159 } }, { label: "Beach", values: { on: 30, late: 20 } }];

test("percent labels distinguish shares that round to the same whole percent", () => {
  const out = bars(terminals, "percent");
  H.equal(tracks(out).map(H.text), ["60.9% 39.1%", "61.3% 38.7%", "60.0% 40.0%"], "shares to one decimal");
  H.includes(out, "On time: 252 (61.3%)", "the same precision in the tip");
  H.excludes(H.text(out), "61%", "rounded tie");
});

test("count labels keep their own units when shares would tie", () => {
  const rows = tracks(bars(terminals, "count"));
  H.equal(rows.slice(0, 2).map(H.text), ["173 111", "252 159"], "counts in the large segments");
  H.equal(H.cards(rows[2]).map(card => card.title.split(" (")[0]), ["On time: 30", "Late: 20"], "both small segments retain exact counts");
});

test("almost all is distinguishable from all", () => {
  const out = bars([{ label: "Nearly", values: { on: 249, late: 1 } }], "percent");
  H.includes(H.text(tracks(out)[0]), "99.6%");
});

test("a fractional measurement and its total are not rounded to zero", () => {
  const out = bars([{ label: "Stream", values: { on: 0.25, late: 0.5 } }], "percent");
  H.includes(H.text(H.row(out, "Stream")), "Stream 0.25 0.5 0.75");
});

test("fractional measurements preserve the same shares beside a missing row", () => {
  const rows = terminals.map(r => ({ ...r, values: { on: r.values.on / 1000, late: r.values.late / 1000 } }));
  rows.push({ label: "Pier", values: { on: null, late: null } });
  H.equal(tracks(bars(rows, "percent")).map(H.text), ["60.9% 39.1%", "61.3% 38.7%", "60.0% 40.0%", ""], "fractional shares");
});

// ------------------------------------------------------------------ figures

test("lead figures keep all values in order and the default layout gives them equal weight", () => {
  const items = n => Array.from({ length: n }, (_, i) => ({ label: `F${i + 1}`, value: i + 1 }));
  for (const n of [1, 2, 4, 5]) {
    const row = H.element(render({ type: "figures", layout: "lead", items: items(n) }), "<dl");
    H.equal(H.text(row), items(n).map(it => it.label + " " + it.value).join(" "), "labels and values");
    if (n > 1) H.includes(row, "av-figs--lead");
  }
  H.excludes(render({ type: "figures", items: items(3) }), "av-figs--lead");
  H.equal(problems([{ type: "figures", layout: "hero", items: items(2) }]), ['warning sections[0].blocks[0] (figures).layout: "hero" is not one of the allowed values'], "an unknown layout");
});

test("figures retain fractional values", () => {
  const out = render({ type: "figures", items: [{ label: "Ratio", value: 0.58 }] });
  H.includes(H.text(out), "Ratio 0.58");
});

test("the registry and the validator know the new views", () => {
  const types = H.plain(V.blockTypes());
  for (const t of ["units", "diff"]) H.ok(types.includes(t), `${t} is not registered`);
  H.equal(problems([{ type: "units", rows: [{ label: "x", k: 1, n: 1 }] }, { type: "diff", a: { text: "x" }, b: { text: "y" } }]), [], "valid inputs");
});

H.report();
