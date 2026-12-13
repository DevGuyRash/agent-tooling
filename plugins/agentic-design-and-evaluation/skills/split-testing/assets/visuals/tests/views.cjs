// The views and layouts that let an author show small counts, texts and shares faithfully: every run counted as a
// mark, a diff of two texts, bars as shares of their own row and figures led by one. Each expectation is worked out
// by hand from its input.
"use strict";
const H = require("./harness.cjs");
const { test } = H;

const V = H.loadVisuals();
const render = (block, arms = []) => V.renderBlock(block, V.createContext({ arms }));
const spec = blocks => ({ title: "T", sections: [{ title: "S", blocks }] });
const problems = blocks => H.withoutStory(V.validateSpec(spec(blocks))).map(p => `${p.level} ${p.where}: ${p.message}`);
const widths = html => [...html.matchAll(/class="av-bar" style="width:([\d.]+)%"/g)].map(m => Number(m[1]));

// ------------------------------------------------------------------ units

test("units draw a mark per run in tens, passes first, with invalid runs set apart and never counted", () => {
  const out = render({ type: "units", rows: [{ label: "Careful", k: 13, n: 15, invalid: 2 }] });
  const marks = H.element(out, 'class="av-units-marks"');
  H.equal([H.count(marks, "av-mark--pass"), H.count(marks, "av-mark--fail"), H.count(marks, "av-mark--invalid")], [13, 2, 2], "marks for passes, failures and invalid runs");
  // 15 valid runs make a full ten and a ten of five; the two invalid runs are a ten of their own, apart.
  H.equal(H.count(marks, 'class="av-units-ten"'), 3, "groups of ten");
  const first = H.element(marks, 'class="av-units-ten"');
  H.equal([H.count(first, "av-mark--pass"), H.count(first, "av-mark--fail")], [10, 0], "the first ten is all passes");
  const apart = H.element(marks, 'class="av-units-apart"');
  H.equal([H.count(apart, "av-mark--invalid"), H.count(apart, "av-mark--pass"), H.count(apart, "av-mark--fail")], [2, 0, 0], "only the invalid runs are set apart");
  H.includes(out, 'aria-label="Careful: 13 of 15 passed, 2 failed, 2 invalid with no result"', "the row in words");
  H.includes(out, "<b>13</b> of 15", "the count of valid runs");
  H.includes(out, "+2 invalid", "the invalid runs beside it");
  H.excludes(out, "%", "a rate");
  H.includes(out, "one mark per run, in tens", "the legend");
  H.includes(out, "Every run as one mark, counted", "what the view shows");
});

test("units name a row by its arm, count in the author's unit, and give each row a card", () => {
  const out = render({ type: "units", unit: "judgment", rows: [{ arm: "careful", k: 1, n: 2 }, { arm: "careful", label: "Careful, second round", k: 2, n: 2 }] }, [{ id: "careful", label: "Careful prompt" }]);
  H.includes(out, 'aria-label="Careful prompt: 1 of 2 passed, 1 failed"', "the arm's label names the row");
  H.includes(out, '<span class="av-ladder-note">Careful, second round</span>', "a label other than the arm's is kept beside it");
  H.includes(out, "one mark per judgment, in tens", "the unit in the legend");
  const card = H.cards(out).find(c => c.title === "Careful prompt");
  H.equal(card && card.rows, { Passed: "1 of 2", Failed: "1", Invalid: "none" }, "the hover card");
});

test("units stop drawing marks past 400 in a row, and never show more passes than runs", () => {
  const drawn = H.element(render({ type: "units", rows: [{ label: "Edge", k: 399, n: 399, invalid: 1 }] }), 'class="av-units-marks"');
  H.equal([H.count(drawn, "av-mark--pass"), H.count(drawn, "av-mark--invalid")], [399, 1], "400 marks are drawn");
  const many = render({ type: "units", rows: [{ label: "Many", k: 300, n: 450 }] });
  H.equal(H.count(H.element(many, 'class="av-units-marks"'), "av-mark"), 0, "no marks past the limit");
  H.includes(many, "Too many to draw one mark per run; the counts stand alone.", "why there are none");
  H.includes(many, "<b>300</b> of 450", "the counts still");
  const odd = render({ type: "units", rows: [{ label: "Odd", k: 9, n: 4 }, { label: "None", k: 0, n: 0 }] });
  H.includes(odd, "<b>4</b> of 4", "passes held to the valid runs");
  H.equal(H.count(odd, "av-mark--pass"), 4 + 1, "four passes drawn, and one in the legend");
  H.includes(odd, "nothing recorded", "a row with no runs says so");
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
  const rows = H.element(out, 'class="av-diff"');
  H.equal([H.count(rows, "av-diff-row--same"), H.count(rows, "av-diff-row--del"), H.count(rows, "av-diff-row--add")], [2, 1, 2], "same, removed and added lines");
  H.equal([H.count(rows, '<span class="av-sr">Removed: </span>'), H.count(rows, '<span class="av-sr">Added: </span>')], [1, 2], "each change in words");
  H.equal([...rows.matchAll(/<mark class="av-diff-word">([^<]*)<\/mark>/g)].map(m => m[1]), ["twenty", "fifteen"], "the word only in A, then the word only in B");
  // A line replaced by one it shares nothing with is a change of the whole line, not of its words.
  H.excludes(render({ type: "diff", a: { text: "two" }, b: { text: "2" } }), "<mark", "a word mark on a wholly new line");
  H.includes(out, '<span class="av-tdiff-add">+2</span> lines only in B, <span class="av-tdiff-del">−1</span> only in A, 2 the same in both', "the summary");
  H.equal([H.count(out, '<span class="av-tdiff-name">Text A</span>'), H.count(out, '<span class="av-tdiff-name">Text B</span>')], [1, 1], "unnamed sides");
  H.includes(out, '<span class="av-tdiff-lines">3 lines</span>', "A's length");
  H.includes(out, '<span class="av-tdiff-lines">4 lines</span>', "B's length");
  H.includes(out, "What changed between two texts, line by line.", "what the view shows");
});

test("a diff of identical texts says so instead of drawing one", () => {
  const out = render({ type: "diff", a: { text: "same\ntext" }, b: { text: "same\ntext" } });
  H.includes(out, "The two texts are identical, line for line.", "the notice");
  H.excludes(out, 'class="av-diff"', "a diff");
  H.equal(H.count(out, '<span class="av-tdiff-lines">2 lines</span>'), 2, "both lengths");
  const endings = render({ type: "diff", a: { text: "same\ntext" }, b: { text: "same\r\ntext\n" } });
  H.includes(endings, "The two texts differ only in line endings or a final line break.", "texts alike line for line but not byte for byte");
  H.excludes(endings, "identical", "texts that differ called identical");
  H.excludes(endings, 'class="av-diff"', "a diff of matching lines");
});

test("a diff names each side by its label or its arm, with where the text came from", () => {
  const out = render({ type: "diff", a: { text: "x", label: "Old prompt", source: "prompts/old.md" }, b: { text: "y", arm: "new", label: "Version 2" } }, [{ id: "new", label: "New prompt" }]);
  H.includes(out, '<span class="av-tdiff-name">Old prompt</span><code class="av-tdiff-src">prompts/old.md</code>', "A's label and source");
  H.includes(out, "New prompt", "B's arm");
  H.includes(out, '<span class="av-tdiff-note">Version 2</span>', "B's own label beside its arm");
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
  const refused = [], unlike = [], dropped = [];
  for (const [what, blocks] of [...Object.entries(cases), ...Object.entries(before)]) {
    const page = { ...spec(blocks), trial }, html = V.renderReport(page);
    refused.push(...H.withoutStory(V.validateSpec(page)).map(p => `${what}: ${p.where}: ${p.message}`));
    if (what in cases && html !== V.renderReport({ ...spec(asText(blocks)), trial })) unlike.push(what);
    for (const n of new Set(JSON.stringify(blocks).match(/\b(?:4\d{3}|20\d{2}|10[12])\b/g))) if (!new RegExp(`(^|[^\\d.])${n}($|[^\\d.])`).test(html)) dropped.push(`${what}: ${n}`);
  }
  H.equal(refused, [], "problems the checkers raise");
  H.equal(unlike, [], "numbers drawn otherwise than the same text");
  H.equal(dropped, [], "numbers not drawn");
});

// ------------------------------------------------------------------ bars as shares

test("bars as shares run every row with a value the whole track, label parts as shares and end with their total", () => {
  const segments = [{ id: "p", label: "passed", tone: "pass" }, { id: "f", label: "failed", tone: "fail" }];
  const rows = [{ label: "Big", values: { p: 18, f: 6 } }, { label: "Small", values: { p: 1, f: 1 } }, { label: "Blank", values: { p: null, f: null } }];
  const out = render({ type: "bars", scale: "percent", segments, rows });
  H.equal(widths(out), [100, 100, 0], "bar widths");
  H.equal([...out.matchAll(/class="av-bar-seg[^"]*"[^>]*>([^<]*)<\/span>/g)].map(m => m[1]), ["75%", "25%", "50%", "50%"], "each part labelled with its share");
  H.includes(out, '<span class="av-bar-of">of </span>24</span>', "the total Big's shares are of");
  H.includes(out, '<span class="av-bar-of">of </span>2</span>', "the total Small's shares are of");
  H.includes(out, 'aria-label="Big: passed 18 (75%), failed 6 (25%)"', "the row in words, with its shares");
  H.includes(out, "2 missing", "the blank row's missing parts");
  H.includes(out, '<span class="av-axis-title">share of the row</span>', "the axis title");
  for (const tick of ["0%", "25%", "50%", "75%", "100%"]) H.includes(out, `>${tick}</span>`, `the tick ${tick}`);
  H.includes(out, "What share of each item each part makes up.", "what the view shows");
  // As counts (the default), each bar is as long as its total on one scale: Small's two runs are far shorter.
  const counted = widths(render({ type: "bars", segments, rows }));
  H.ok(counted[1] < counted[0] / 5 && counted[0] < 100.001, `count widths follow the totals, got ${counted}`);
  H.equal(problems([{ type: "bars", scale: "percentage", segments, rows: rows.slice(0, 1) }]), ['warning sections[0].blocks[0] (bars).scale: "percentage" is not one of the allowed values'], "an unknown scale");
});

test("bars as shares print one decimal when whole percents would show different shares alike, and only in parts with room", () => {
  const segments = [{ id: "on", label: "On time", tone: "pass" }, { id: "late", label: "Late", tone: "fail" }];
  const labels = (rows, scale = "percent") => [...render({ type: "bars", scale, segments, rows }).matchAll(/class="av-bar-seg[^"]*"[^>]*>([^<]*)<\/span>/g)].map(m => m[1]);
  // Park beat Bluff, 252 of 411 against 173 of 284, yet in whole percents both are 61% on time and 39% late.
  const terminals = [{ label: "Bluff", values: { on: 173, late: 111 } }, { label: "Park", values: { on: 252, late: 159 } }, { label: "Beach", values: { on: 30, late: 20 } }];
  const tenths = ["60.9%", "39.1%", "61.3%", "38.7%", "60.0%", "40.0%"];
  H.equal(labels(terminals), tenths, "every share to one decimal");
  const out = render({ type: "bars", scale: "percent", segments, rows: terminals });
  H.includes(out, 'aria-label="Park: On time 252 (61.3%), Late 159 (38.7%)"', "the row in words, to the same decimal");
  H.ok(!out.includes("61%"), "no whole 61% left in a part, tip or words");
  H.equal(labels(terminals.map(r => ({ ...r, values: { on: r.values.on / 1000, late: r.values.late / 1000 } })).concat({ label: "Pier", values: { on: null, late: null } })), tenths, "fractions with the same shares, beside a row with nothing recorded");
  H.equal(labels(terminals, "count"), ["173", "111", "252", "159", "30", "20"], "as counts, parts still print their counts");
  // A decimal needs more room: at 320 px, 7.1% and 7.4% got 20–21 px for labels needing 24. Whole percents keep 7%.
  H.equal(labels([71, 74, 121].map(on => ({ label: `Row ${on}`, values: { on, late: 1000 - on } }))), ["", "92.9%", "", "92.6%", "12.1%", "87.9%"], "a share with a decimal prints only past 12%");
  H.equal(labels([{ label: "Row 74", values: { on: 74, late: 926 } }]), ["7%", "93%"], "a lone 7.4% stays whole and prints past 7%");
  H.equal(labels([{ label: "Nearly", values: { on: 249, late: 1 } }]), ["99.6%", ""], "99.6% is distinguished from the whole");
});

// ------------------------------------------------------------------ figures led by one

test("figures led by one set the rest beside it in up to two columns, and a single figure leads nothing", () => {
  const items = n => Array.from({ length: n }, (_, i) => ({ label: `F${i + 1}`, value: i + 1 }));
  H.includes(render({ type: "figures", layout: "lead", items: items(5) }), '<dl class="av-figures-row av-figures-row--lead" style="--cols:2;--rows:2">', "four beside the lead, in two columns of two");
  H.includes(render({ type: "figures", layout: "lead", items: items(4) }), '<dl class="av-figures-row av-figures-row--lead" style="--cols:2;--rows:2">', "three beside it still take two rows");
  H.includes(render({ type: "figures", layout: "lead", items: items(2) }), '<dl class="av-figures-row av-figures-row--lead" style="--cols:1;--rows:1">', "one beside it, in one column");
  H.includes(render({ type: "figures", layout: "lead", items: items(1) }), '<dl class="av-figures-row">', "nothing to lead");
  H.includes(render({ type: "figures", items: items(3) }), '<dl class="av-figures-row">', "the row by default");
  H.equal(problems([{ type: "figures", layout: "hero", items: items(2) }]), ['warning sections[0].blocks[0] (figures).layout: "hero" is not one of the allowed values'], "an unknown layout");
});

test("the registry and the validator know the new views", () => {
  const types = H.plain(V.blockTypes());
  for (const t of ["units", "diff"]) H.ok(types.includes(t), `${t} is not registered`);
  H.equal(problems([{ type: "units", rows: [{ label: "x", k: 1, n: 1 }] }, { type: "diff", a: { text: "x" }, b: { text: "y" } }]), [], "valid inputs");
});

H.report();
