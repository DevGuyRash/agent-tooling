// The quantitative comparison views (metric, scorecard, difference and
// hierarchy) over small hand-checked comparisons, checked against the built
// bundle. Exact intervals belong to the statistics' own tests; these cases check
// what each view draws, what it says, and that nothing supplied becomes markup.
"use strict";
const H = require("./harness.cjs");
const { test } = H;

const V = H.loadVisuals();
const render = (block, comparison, spec = {}) => V.renderBlock(block, V.createContext({ ...spec, comparison }, spec.cases || {}));
const rows = html => [...html.matchAll(/<tbody\b[^>]*>([\s\S]*?)<\/tbody>/g)]
  .flatMap(([, body]) => body.match(/<tr\b[^>]*>[\s\S]*?<\/tr>/g) || []).map(H.text);
const times = (n, value) => Array.from({ length: n }, () => value);
const words = (html, label) => H.text(H.row(html, label));

// Two sandwiches rated by three people, on every metric kind.
const sandwich = () => ({
  baseline: "pb",
  alternatives: [{ id: "pb", label: "Peanut butter" }, { id: "jelly", label: "Jelly" }],
  metrics: [
    { id: "taste", label: "Taste", kind: "ordinal", levels: ["Bad", "Okay", "Good", "Great"], better: "higher", primary: true },
    { id: "again", label: "Would make again", kind: "binary" },
    { id: "minutes", label: "Time to make", kind: "numeric", unit: "min" },
    { id: "pick", label: "Picked", kind: "preference" },
    { id: "place", label: "Place", kind: "rank" },
  ],
  observations: [
    ...["Ana", "Ben", "Cy"].flatMap((u, i) => [
      { alternative: "pb", metric: "taste", value: ["Great", "Good", "Good"][i], unit: u },
      { alternative: "jelly", metric: "taste", value: ["Okay", "Good", "Bad"][i], unit: u },
      { alternative: "pb", metric: "minutes", value: [3, 4, 3.5][i], unit: u },
      { alternative: "jelly", metric: "minutes", value: [2, 2.5, 3][i], unit: u },
    ]),
    { alternative: "pb", metric: "again", value: true }, { alternative: "pb", metric: "again", value: true },
    { alternative: "pb", metric: "again", value: true }, { alternative: "pb", metric: "again", value: false },
    { alternative: "jelly", metric: "again", value: true }, { alternative: "jelly", metric: "again", value: null, valid: false, invalid_reason: "did not finish" },
  ],
  preferences: [{ a: "pb", b: "jelly", winner: "pb", metric: "pick" }, { a: "pb", b: "jelly", winner: "pb", metric: "pick" }, { a: "pb", b: "jelly", winner: "tie", metric: "pick" }],
  rankings: [{ order: ["pb", "jelly"], metric: "place" }, { order: ["jelly", "pb"], metric: "place" }, { order: ["pb", "jelly"], metric: "place" }],
});

// Two directions with two concepts each; Direction A converts far better.
const nested = () => {
  const alternatives = [], observations = [];
  const groups = [["Direction A", "Concept 1"], ["Direction A", "Concept 2"], ["Direction B", "Concept 3"], ["Direction B", "Concept 4"]];
  groups.forEach((g, gi) => [0, 1].forEach(j => {
    const id = `ad${gi * 2 + j + 1}`;
    alternatives.push({ id, label: `Ad ${gi * 2 + j + 1}`, group: g });
    ["north", "south"].forEach(c => observations.push({ alternative: id, metric: "conv", case: c, value: gi < 2 ? 80 : 20, n: 200 }));
  }));
  return { alternatives, observations, baseline: "ad1", cases: [{ id: "north", label: "North" }, { id: "south", label: "South" }], metrics: [{ id: "conv", label: "Conversion", kind: "count", better: "higher" }] };
};

// ------------------------------------------------------------------ framing and notices

test("every view sits in a frame and says so when there is no comparison", () => {
  for (const type of ["metric", "scorecard", "difference", "hierarchy"]) {
    const html = V.renderBlock({ type, title: "No comparison supplied" }, V.createContext({}, {}));
    const frame = H.text(H.frame(html, type));
    H.includes(frame, "No comparison supplied", `${type} title`);
    H.includes(frame, "needs a comparison", `${type} notice`);
  }
});

test("an unknown metric is reported instead of silently showing the primary one", () => {
  const html = render({ type: "metric", metric: "nope" }, sandwich());
  H.includes(H.text(html), "nope");
  H.excludes(html, 'data-arm="pb"', "unrequested metric");
});

test("unknown alternatives and an absent baseline are listed alongside the selected evidence", () => {
  const html = render({ type: "metric", metric: "again", alternatives: ["jelly", "ghost"], baseline: "pb" }, sandwich());
  H.equal(rows(html).length, 1, "one row for the one known alternative");
  H.includes(words(html, "Jelly"), "1 of 1");
  H.includes(H.text(html), "ghost");
  H.ok(/baseline.*pb/i.test(H.text(html)), "the absent baseline is named");
});

test("a block's own data is drawn, with its alternatives' labels", () => {
  const html = V.renderBlock({ type: "metric", metric: "again", data: sandwich() }, V.createContext({}, {}));
  H.includes(words(html, "Peanut butter"), "3 of 4");
  H.includes(words(html, "Jelly"), "1 of 1");
});

// ------------------------------------------------------------------ metric, by kind

test("binary: the valid share, count, interval and invalid observations stay with the right alternative", () => {
  const html = render({ type: "metric", metric: "again" }, sandwich());
  const pb = words(html, "Peanut butter"), jelly = words(html, "Jelly");
  H.includes(pb, "75%");
  H.includes(pb, "3 of 4");
  H.includes(pb, "30% to 95%", "Wilson interval for three of four");
  H.includes(jelly, "1 of 1", "the invalid observation is not a failure");
  H.includes(jelly, "100%");
  H.includes(H.text(html), "1 invalid");
  H.includes(H.text(html), "n = 4", "small sample count");
});

test("numeric: all observations, mean with unit and interval, and median", () => {
  const html = render({ type: "metric", metric: "minutes" }, sandwich());
  H.equal(H.count(html, 'class="av-strip"'), 6, "one mark per observation");
  const pb = words(html, "Peanut butter");
  H.includes(pb, "3.5 min");
  H.includes(pb, "2.26 min to 4.74 min", "t interval for 3, 4, 3.5");
  H.includes(words(html, "Jelly"), "median 2.5 min");
});

test("numeric with center median: the median leads and no mean interval is attributed to it", () => {
  const data = sandwich();
  data.observations.push({ alternative: "pb", metric: "minutes", value: 9.5 });
  const html = render({ type: "metric", metric: "minutes", center: "median" }, data);
  const summary = words(html, "Peanut butter");
  H.includes(summary, "3.75 min —", "median with no interval");
  H.includes(summary, "mean 5 min");
  H.excludes(H.text(html), "Student t interval for the mean");
});

test("ordinal: level counts, shares and median level, never a mean", () => {
  const html = render({ type: "metric", metric: "taste" }, sandwich());
  H.includes(words(html, "Peanut butter"), "Good — Bad 0, Okay 0, Good 2, Great 1");
  H.includes(words(html, "Jelly"), "Okay — Bad 1, Okay 1, Good 1, Great 0");
  const tips = H.cards(html).map(c => c.title);
  H.ok(tips.includes("Good: 2 of 3 (67%)"), "peanut butter's Good share");
  H.ok(tips.includes("Bad: 1 of 3 (33%)"), "jelly's Bad share");
});

test("rank: mean position and share placed first", () => {
  const html = render({ type: "metric", metric: "place" }, sandwich());
  for (const [label, mean, share] of [["Peanut butter", "1.33", "67%"], ["Jelly", "1.67", "33%"]]) {
    H.includes(words(html, label), mean);
    H.includes(words(html, label), `first in ${share}`);
  }
});

test("preference: decisive win shares exclude the tie and keep it visible", () => {
  const html = render({ type: "metric", metric: "pick" }, sandwich());
  for (const [label, wins, rate] of [["Peanut butter", 2, "100%"], ["Jelly", 0, "0%"]]) {
    H.includes(words(html, label), `${wins} won of 2 decisive · 1 tie`);
    H.includes(words(html, label), `3 0 ${rate}`);
  }
  H.includes(H.text(html), "50%", "even split on the scale");
});

test("direction: better or worse requires a direction and a difference interval excluding zero", () => {
  const data = nested();
  const view = () => H.text(render({ type: "metric", metric: "conv" }, data));
  H.excludes(view(), "worse than baseline", "pooled values have no interval");
  data.observations = data.observations.filter(o => o.case === "north");
  H.includes(view(), "higher is better");
  H.includes(view(), "worse than baseline", "20/200 against 80/200");
  delete data.metrics[0].better;
  H.excludes(view(), "worse than baseline");
  H.excludes(view(), "is better");
});

test("thresholds: the metric's own, an override with its label, or none", () => {
  const data = nested();
  data.metrics[0].threshold = 0.2;
  const view = threshold => H.text(render({ type: "metric", metric: "conv", threshold }, data));
  H.includes(view(), "Threshold 20%");
  const labelled = view({ value: 0.3, label: "Break-even" });
  H.includes(labelled, "Break-even");
  H.excludes(labelled, "Threshold 20%");
  H.excludes(view(null), "Threshold 20%");
});

test("case rows keep their own observations; group rows pool their members", () => {
  const data = nested();
  const byCase = render({ type: "metric", metric: "conv", by: "case" }, data);
  H.equal(rows(byCase).length, 16, "two cases times eight ads");
  for (const name of ["North", "South"]) {
    H.includes(H.text(byCase), `${name} Ad 1 200 40%`);
    H.includes(H.text(byCase), `${name} Ad 8 200 10%`);
  }
  const byGroup = render({ type: "metric", metric: "conv", by: "group" }, data);
  H.includes(words(byGroup, "Direction A"), "640 of 1,600");
  H.includes(words(byGroup, "Direction B"), "160 of 1,600");
  H.excludes(H.text(byGroup), "Concept 1", "only outermost groups by default");
  for (const a of data.alternatives) H.includes(H.text(byGroup), a.label);
});

test("an alternative without observations is marked missing", () => {
  const data = sandwich();
  data.alternatives.push({ id: "toast", label: "Toast" });
  H.includes(words(render({ type: "metric", metric: "again" }, data), "Toast"), "no valid values");
});

test("sort by value orders best first when the metric has a direction", () => {
  const data = nested();
  data.alternatives.reverse();
  const html = render({ type: "metric", metric: "conv", sort: "value", baseline: "ad8" }, data);
  H.includes(rows(html)[0], "40%");
  H.includes(rows(html).at(-1), "10%");
});

// ------------------------------------------------------------------ scorecard

test("scorecard: default columns mark the baseline and leave the missing alternative blank on each metric", () => {
  const data = sandwich();
  data.alternatives.push({ id: "toast", label: "Toast" });
  const html = render({ type: "scorecard" }, data);
  const head = H.text(H.element(html, "<thead"));
  H.includes(head, "Peanut butter");
  H.includes(head, "baseline");
  H.includes(head, "Toast");
  H.equal(rows(html).length, 5, "a row per metric");
  for (const row of rows(html)) H.ok(row.endsWith("—"), "missing evidence for Toast: " + row);
  H.includes(words(html, "Would make again"), "3 of 4");
  H.includes(words(html, "Would make again"), "1 invalid");
});

test("scorecard: orient selects which axis carries the alternatives", () => {
  const view = orient => render({ type: "scorecard", orient }, sandwich());
  const across = view("columns"), down = view("rows");
  H.includes(H.text(H.element(across, "<thead")), "Jelly");
  H.includes(words(across, "Time to make"), "3.5 min");
  H.includes(H.text(H.element(down, "<thead")), "Time to make");
  H.includes(words(down, "Jelly"), "2.5 min");
});

test("scorecard: worse than baseline only when direction and interval support that judgment", () => {
  const data = nested();
  const judgments = () => [...render({ type: "scorecard" }, data).matchAll(/<td\b[^>]*>[\s\S]*?<\/td>/g)]
    .filter(([cell]) => /\bworse\b/i.test(cell)).length;
  H.equal(judgments(), 0, "no interval for pooled repeats");
  data.observations = data.observations.filter(o => o.case === "north");
  H.equal(judgments(), 4, "four 20/200 alternatives are worse than the 80/200 baseline");
  data.metrics[0].better = "none";
  H.equal(judgments(), 0, "no direction");
  delete data.baseline;
  data.metrics[0].better = "higher";
  H.equal(judgments(), 0, "no baseline");
});

test("scorecard: group membership is shown and many alternatives turn into rows", () => {
  const data = nested();
  const html = render({ type: "scorecard" }, data);
  for (const group of ["Direction A", "Direction B", "Concept 1", "Concept 2", "Concept 3", "Concept 4"]) H.includes(H.text(html), group);
  for (let i = 9; i <= 12; i++) data.alternatives.push({ id: `ad${i}`, group: ["Direction C"] });
  const tall = render({ type: "scorecard" }, data);
  H.includes(H.text(H.element(tall, "<thead")), "Conversion");
  H.includes(words(tall, "Ad 8"), "10%");
  H.includes(words(tall, "ad12"), "—");
});

// ------------------------------------------------------------------ difference

test("difference: each alternative minus the baseline, a zero line and a plain reading", () => {
  const data = { baseline: "old", alternatives: [{ id: "old" }, { id: "new" }, { id: "same" }], metrics: [{ id: "ok", kind: "count" }],
    observations: [{ alternative: "old", metric: "ok", value: 0, n: 20 }, { alternative: "new", metric: "ok", value: 20, n: 20 }, { alternative: "same", metric: "ok", value: 0, n: 20 }] };
  const html = render({ type: "difference" }, data);
  H.equal(rows(html).length, 2, "two rows against the baseline");
  H.includes(H.text(html), "new vs old +100 pts higher");
  H.includes(H.text(html), "same vs old 0 pts includes 0");
  H.includes(words(html, "new"), "Newcombe", "method for a difference of independent rates");
});

test("difference defaults to the primary metric", () => {
  const html = render({ type: "difference" }, sandwich());
  H.equal(rows(html).length, 1, "only Taste");
  H.includes(words(html, "Taste"), "Jelly Peanut butter");
});

test("difference: every pair, explicit pairs, and identical alternatives as chance alone", () => {
  const data = sandwich();
  data.alternatives.push({ id: "pb2", label: "Peanut butter again" });
  data.observations.push({ alternative: "pb2", metric: "again", value: true }, { alternative: "pb2", metric: "again", value: false });
  const all = render({ type: "difference", metric: "again", pairs: "all", identical: false }, data);
  H.equal(rows(all).length, 3, "three pairs");
  for (const pair of ["Jelly Peanut butter +25 pts", "Peanut butter again Peanut butter −25 pts", "Peanut butter again Jelly −50 pts"]) H.includes(H.text(all), pair);
  const noise = render({ type: "difference", metric: "again", identical: [["pb", "pb2"]] }, data);
  H.includes(H.text(noise), "chance alone");
  H.includes(H.text(noise), "identical copies −25 pts chance");
  const named = render({ type: "difference", metric: "again", pairs: [["jelly", "pb"], ["pb", "pb"]] }, data);
  H.equal(rows(named).length, 1, "one valid pair");
  H.includes(words(named, "Jelly"), "Peanut butter +25 pts");
  H.ok(/different alternatives|invalid pair|itself/i.test(H.text(named)), "a self-pair is reported");
});

test("difference: a threshold applies only to a single metric in its own units", () => {
  const threshold = { value: 0.1, label: "Worth it" };
  const html = render({ type: "difference", metric: "again", threshold }, sandwich());
  H.ok(H.cards(html).some(c => c.title === "Worth it"), "threshold on the difference scale");
  const multi = render({ type: "difference", metrics: ["taste", "again", "minutes"], threshold }, sandwich());
  H.equal(rows(multi).length, 3, "three metrics");
  H.includes(words(multi, "Taste"), "−0.39", "two ties and seven losses in nine comparisons, 1/9 minus 1/2");
  H.includes(words(multi, "Would make again"), "+25 pts");
  H.includes(words(multi, "Time to make"), "−1 min");
  H.ok(!H.cards(multi).some(c => c.title === "Worth it"), "one threshold applied across incompatible units");
  H.includes(H.text(multi), "one metric", "why the threshold was omitted");
});

// ------------------------------------------------------------------ hierarchy

test("hierarchy: two directions and four nested concepts pool their own members", () => {
  const data = nested();
  const html = render({ type: "hierarchy", between: false }, data);
  const body = H.text(html);
  for (const [name, rate] of [["Direction A", "40%"], ["Direction B", "10%"]]) H.includes(body, `${name} 4 ${rate}`);
  for (let i = 1; i <= 4; i++) H.includes(body, `Concept ${i} 2 ${i <= 2 ? "40%" : "10%"}`);
  for (const a of data.alternatives) H.includes(body, a.label);
  H.excludes(body, "Between top-level groups");
});

test("hierarchy: differences between siblings at every level by default", () => {
  const html = render({ type: "hierarchy" }, nested());
  // Direction A has 640 of 1,600 against B's 160 of 1,600. The two concepts in either direction tie.
  const gaps = rows(html);
  H.equal(gaps.length, 3, "one direction pair and two pairs of concepts");
  H.ok(gaps.some(g => /Direction B .*Direction A −30 pts|Direction A .*Direction B \+30 pts/.test(g)), "signed difference between directions");
  H.equal(gaps.filter(g => /Concept .* 0 pts/.test(g)).length, 2, "tied siblings");
  H.includes(H.text(html), "pooled over 2 cases", "why the gap has no interval");
});

test("hierarchy: depth folds deeper groups and retains all alternatives", () => {
  const data = nested();
  const shallow = H.text(render({ type: "hierarchy", depth: 1 }, data));
  H.includes(shallow, "Direction A");
  H.includes(shallow, "Direction B");
  H.excludes(shallow, "Concept");
  for (const a of data.alternatives) H.includes(shallow, a.label);
});

test("hierarchy: ungrouped alternatives remain readable beside the notice", () => {
  const flat = H.text(render({ type: "hierarchy", metric: "again" }, sandwich()));
  H.includes(flat, "No alternative names a group");
  H.includes(flat, "Peanut butter");
  H.includes(flat, "Jelly");
});

test("a group filter narrows to one branch and says so", () => {
  const html = render({ type: "metric", metric: "conv", groups: ["Direction B"] }, nested());
  H.equal(rows(html).length, 4, "Direction B's four alternatives");
  H.excludes(html, 'data-arm="ad1"');
  H.includes(H.text(html), "Direction B");
});

test("thirty alternatives in nested groups across ten cases render whole", () => {
  const alternatives = [], observations = [];
  for (let i = 0; i < 30; i++) {
    alternatives.push({ id: `a${i}`, group: [i < 15 ? "A" : "B", `c${Math.floor(i / 8)}`] });
    for (let c = 0; c < 10; c++) observations.push({ alternative: `a${i}`, metric: "m", case: `s${c}`, value: (i * 7 + c * 3) % 11 });
  }
  const data = { alternatives, observations, baseline: "a0", metrics: [{ id: "m", kind: "numeric" }] };
  for (const type of ["metric", "scorecard", "hierarchy", "difference"]) {
    const html = render({ type, by: type === "metric" ? "case" : undefined }, data);
    H.frame(html, type);
    H.excludes(html, "NaN", `${type} NaN`);
    if (type === "metric") H.equal(rows(html).length, 300, "one row per case and alternative");
    if (type === "difference") H.equal(rows(html).length, 29, "one comparison per non-baseline alternative");
    for (const a of alternatives) H.includes(html, `data-arm="${a.id}"`, `${type}: ${a.id}`);
  }
  H.equal(rows(render({ type: "metric" }, data)).length, 30, "a row per alternative");
});

// ------------------------------------------------------------------ escaping

test("every supplied text is escaped, and style attributes carry only computed values", () => {
  const X = `<img src=x onerror=alert(1)>"'&`;
  const data = {
    baseline: `a${X}`,
    alternatives: [{ id: `a${X}`, label: `L${X}`, note: `N${X}`, group: [`G${X}`, `H${X}`] }, { id: "b", label: "B", group: [`G2${X}`] }],
    cases: [{ id: `c${X}`, label: `C${X}`, group: [`R${X}`] }],
    metrics: [
      { id: `m${X}`, label: `M${X}`, kind: "numeric", unit: `U${X}`, description: `D${X}`, better: "higher" },
      { id: "o", label: "O", kind: "ordinal", levels: [`low${X}`, `high${X}`] },
    ],
    observations: [
      { alternative: `a${X}`, metric: `m${X}`, case: `c${X}`, value: 1 }, { alternative: `a${X}`, metric: `m${X}`, case: `c${X}`, value: 3 },
      { alternative: "b", metric: `m${X}`, case: `c${X}`, value: 5 }, { alternative: "b", metric: `m${X}`, case: `c${X}`, value: 9 },
      { alternative: `a${X}`, metric: "o", value: `low${X}` }, { alternative: "b", metric: "o", value: `high${X}` },
    ],
  };
  const blocks = [
    { type: "metric", by: "case", threshold: { value: 2, label: `T${X}` } }, { type: "metric", by: "group" }, { type: "metric", metric: "o" },
    { type: "scorecard" }, { type: "scorecard", orient: "rows" }, { type: "difference", threshold: { value: 1, label: `T${X}` } },
    { type: "difference", pairs: [[`a${X}`, "b"], [`z${X}`]] }, { type: "hierarchy" }, { type: "metric", metric: `nope${X}` },
    { type: "metric", alternatives: [`ghost${X}`, "b"], cases: [`k${X}`], groups: [`G2${X}`] },
  ];
  for (const b of blocks) {
    const html = render({ ...b, title: `Ti${X}`, description: `De${X}`, note: `No${X}` }, data);
    const where = `${b.type} ${JSON.stringify(b).slice(0, 60)}`;
    H.excludes(html, "<img", `${where}: raw markup`);
    H.excludes(html, `"'&`, `${where}: unescaped quotes`);
    H.includes(html, "&lt;img src=x onerror=alert(1)&gt;&quot;&#39;&amp;", `${where}: escaped text`);
    for (const m of html.matchAll(/style="([^"]*)"/g)) if (/[<>'&]|url\(|expression|NaN|undefined/i.test(m[1])) H.fail(`${where}: unexpected style text: ${m[1]}`);
  }
});

test("numbers that are not finite never reach markup", () => {
  const data = { alternatives: [{ id: "a" }, { id: "b" }], metrics: [{ id: "m", kind: "count", threshold: Infinity }],
    observations: [{ alternative: "a", metric: "m", value: NaN, n: 10 }, { alternative: "b", metric: "m", value: 3, n: Infinity }],
    aggregates: [{ alternative: "a", metric: "m", k: -1, n: 2.5 }] };
  for (const type of ["metric", "scorecard", "difference", "hierarchy"]) {
    const html = render({ type, threshold: NaN }, data);
    H.frame(html, type);
    H.excludes(html, "NaN", `${type} NaN`);
    H.excludes(html, "Infinity", `${type} Infinity`);
  }
});

const partialCoverage = () => ({
  alternatives: [{ id: "a", label: "Alpha" }, { id: "b", label: "Beta" }],
  cases: [{ id: "x", label: "Morning" }, { id: "y", label: "Evening" }],
  metrics: [{ id: "m", kind: "binary", better: "higher" }, { id: "s", label: "Seats", kind: "count" }],
  observations: [
    { alternative: "a", metric: "m", case: "x", value: true }, { alternative: "a", metric: "m", case: "y", value: false },
    { alternative: "b", metric: "m", case: "x", value: true },
    { alternative: "a", metric: "s", value: 3, n: 5 }, { alternative: "b", metric: "s", value: 4, n: 5 },
  ],
});

for (const type of ["metric", "scorecard", "difference", "hierarchy"]) {
  test(`${type}: unequal case coverage names the missing case until filtered to shared cases`, () => {
    const block = { type, metric: "m", ...(type === "difference" ? { pairs: [["a", "b"]] } : {}) };
    const data = partialCoverage();
    const html = H.text(render(block, data));
    H.includes(html, "Unequal cases");
    H.includes(html, "Beta has no data for Evening");
    H.excludes(H.text(render({ ...block, cases: ["x"] }, data)), "Unequal cases");
  });
}

test("by case: count unnamed entries and omit empty cases", () => {
  const data = partialCoverage();
  const seats = () => render({ type: "metric", metric: "s", by: "case" }, data);
  const empty = seats();
  H.excludes(H.text(empty), "Morning");
  H.excludes(H.text(empty), "Evening");
  H.ok(/no case named|no .*names? a case/i.test(H.text(empty)), "no observation names a case");
  data.observations.push({ alternative: "a", metric: "s", case: "x", value: 1, n: 2 });
  const mixed = seats();
  const unnamed = rows(mixed).filter(row => row.includes("No case named"));
  H.ok(H.text(mixed).includes("2 of 3") || (unnamed.length === 2 && rows(mixed).length === 3), "account for both unnamed entries");
  H.includes(words(mixed, "Morning"), "1 of 2");
  H.excludes(H.text(mixed), "Evening");
});

test("a comparison of totals alone still lists the totals it was given", () => {
  const spec = V.comparisonReport({ alternatives: [{ id: "a" }, { id: "b" }], metrics: [{ id: "m", kind: "count" }], aggregates: [{ alternative: "a", metric: "m", k: 1, n: 4 }, { alternative: "b", metric: "m", k: 2, n: 4 }] }, {});
  H.ok(spec.sections.some(s => s.id === "observations" && s.title === "Every supplied total"), "a totals section");
});

test("case mix: equal pass rates within cases still require a warning for unequal weights", () => {
  // Both alternatives always pass easy and fail hard; x has nine easy and one hard, y the reverse.
  // Pooled, 90% against 10%; case by case, the same.
  const obs = (alt, easy, hard) => [...times(easy, ["easy", true]), ...times(hard, ["hard", false])].map(([c, value]) => ({ alternative: alt, case: c, metric: "ok", value }));
  const data = { alternatives: [{ id: "x" }, { id: "y" }], cases: [{ id: "easy" }, { id: "hard" }], metrics: [{ id: "ok", kind: "binary", better: "higher" }], observations: [...obs("x", 9, 1), ...obs("y", 1, 9)] };
  for (const type of ["metric", "scorecard", "difference"]) {
    const html = render({ type, ...(type === "metric" ? { metric: "ok" } : {}) }, data);
    H.includes(html, "Uneven case mix", `${type} warns`);
    H.includes(H.text(html), "easy carries 90% of x's data but 10% of y's", `${type} easy weights`);
    H.includes(H.text(html), "hard carries 90% of y's data but 10% of x's", `${type} hard weights`);
  }
  // Even weights draw no warning.
  H.excludes(render({ type: "metric", metric: "ok" }, { ...data, observations: [...obs("x", 3, 3), ...obs("y", 2, 2)] }), "Uneven case mix", "the same shares");
});

test("an uneven case mix is found from every kind of evidence: level counts, totals, and observations naming no case", () => {
  // Ordinal totals: X has {good: 9} on easy and {bad: 1} on hard; Y {good: 1} and {bad: 9}. Identical case by case.
  const ordinal = { alternatives: [{ id: "x" }, { id: "y" }], cases: [{ id: "easy" }, { id: "hard" }], metrics: [{ id: "q", kind: "ordinal", levels: ["bad", "good"] }],
    aggregates: [["x", "easy", { good: 9 }], ["x", "hard", { bad: 1 }], ["y", "easy", { good: 1 }], ["y", "hard", { bad: 9 }]].map(([alternative, c, counts]) => ({ alternative, case: c, metric: "q", counts })) };
  const ord = H.text(render({ type: "metric", metric: "q" }, ordinal));
  H.includes(ord, "Uneven case mix", "ordinal totals weighted by their level counts");
  H.includes(ord, "easy carries 90% of x's data but 10% of y's", "how");
  // Named and unnamed: X has nine passes on easy and one failure naming no case; Y one pass on easy and nine failures naming none.
  const mixed = { alternatives: [{ id: "x" }, { id: "y" }], metrics: [{ id: "ok", kind: "binary" }],
    observations: [...times(9, ["x", "easy", true]), ["x", undefined, false], ["y", "easy", true], ...times(9, ["y", undefined, false])].map(([alternative, c, value]) => ({ alternative, ...(c ? { case: c } : {}), metric: "ok", value })) };
  const named = H.text(render({ type: "metric", metric: "ok" }, mixed));
  H.includes(named, "Uneven case mix", "observations naming no case are a case of their own");
  H.includes(named, "evidence naming no case carries 90% of y's data but 10% of x's", "named as such");
});

test("a specification's own section called story keeps its id; the inserted story takes another", () => {
  const spec = { title: "S", story: { background: "b", intent: "i", questions: ["q"], covers: "c", notCovered: "n" }, sections: [{ id: "story", title: "Recorded outcome", reading: "r", blocks: [{ type: "text", text: "t" }] }] };
  const html = V.renderReport(spec);
  const ids = [...html.matchAll(/ id="([^"]+)"/g)].map(m => m[1]);
  H.equal(ids.filter((id, i) => ids.indexOf(id) !== i), [], "no id used twice");
  const sections = H.sectionIds(html);
  H.equal(sections.length, 2, "two sections");
  for (const id of sections) H.includes(html, `href="#${id}"`, "section link");
  H.includes(H.text(H.element(html, 'id="story"')), "Recorded outcome", "authored section keeps its id");
});

test("the comparison views' warnings read the evidence their values read, after the filter", () => {
  const views = (data, filter = {}) => ["metric", "scorecard", "difference"].map(type => [type, H.text(render({ type, ...(type === "metric" ? { metric: "m" } : {}), ...filter }, data))]);
  // Totals that the filter brings in: X has one observation on c0, which the filter leaves out, so X's totals are read:
  // 9 of 9 on c1 and 0 of 1 on c2; Y's 1 of 1 and 0 of 9. 100% on c1 and 0% on c2 for both: the gap is all weights.
  const activated = { alternatives: [{ id: "x" }, { id: "y" }], metrics: [{ id: "m", kind: "binary" }], observations: [{ alternative: "x", case: "c0", metric: "m", value: true }],
    aggregates: [["x", "c1", 9, 9], ["x", "c2", 0, 1], ["y", "c1", 1, 1], ["y", "c2", 0, 9]].map(([alternative, c, k, n]) => ({ alternative, case: c, metric: "m", k, n })) };
  for (const [type, html] of views(activated, { cases: ["c1", "c2"] })) H.includes(html, "c1 carries 90% of x's data but 10% of y's", `${type}: the totals the values read`);
  // A case-group filter: c1 is in group "selected"; X and Y pass once each on c1, and X has nine failures naming no case, Y one.
  // Within the group both are 1 of 1 on c1: no case mix at all.
  const grouped = { alternatives: [{ id: "x" }, { id: "y" }], cases: [{ id: "c1", group: "selected" }], metrics: [{ id: "m", kind: "binary" }],
    observations: [{ alternative: "x", case: "c1", metric: "m", value: true }, { alternative: "y", case: "c1", metric: "m", value: true }, ...times(9, { alternative: "x", metric: "m", value: false }), { alternative: "y", metric: "m", value: false }] };
  for (const [type, html] of views(grouped, { caseGroups: ["selected"] })) { H.excludes(html, "Uneven case mix", `${type}: nothing outside the group`); H.excludes(html, "evidence naming no case", `${type}: no unnamed evidence`); }
  // Rank totals the rankings leave unread: [x, y] on c1 and [y, x] on c2 give both a mean rank of 1.5 over one ranking each.
  const ranked = { alternatives: [{ id: "x" }, { id: "y" }], metrics: [{ id: "m", kind: "rank" }], rankings: [{ order: ["x", "y"], case: "c1" }, { order: ["y", "x"], case: "c2" }],
    aggregates: [["x", "c1", 90], ["x", "c2", 10], ["y", "c1", 10], ["y", "c2", 90]].map(([alternative, c, n]) => ({ alternative, case: c, metric: "m", mean: 1.5, sd: 0.5, n })) };
  for (const [type, html] of views(ranked)) H.excludes(html, "Uneven case mix", `${type}: rankings weigh one each, the totals not at all`);
});

H.report();
