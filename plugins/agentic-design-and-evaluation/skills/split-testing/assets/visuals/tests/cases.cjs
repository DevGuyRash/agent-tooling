// Case dossiers, comparisons, run targets and the overview in a rendered report.
"use strict";
const H = require("./harness.cjs");
const F = require("./fixtures.cjs");
const { test } = H;

const V = H.loadVisuals();

/** Render a cases block over `trial` inside a one-section report. */
function render(trial, block = {}, extra = {}) {
  return V.renderReport({ title: "Cases", sections: [{ id: "cases", title: "Cases", blocks: [{ type: "cases", ...block }] }], trial, ...extra });
}
const caseOrder = html => [...H.frame(html, "cases").matchAll(/\bdata-case="([^"]+)"/g)].map(m => m[1]);
const dossier = (html, name) => H.element(H.frame(html, "cases"), `data-case="${name}"`);
const armResult = (panel, id) => H.element(panel, `data-arm="${id}"`);
const words = html => H.text(html).replace(/\s*\/\s*/g, "/");
const runButtons = html => html.match(/<button\b[^>]*\bdata-av-run="\d+"[^>]*>/g) || [];

function run(scenario, arm, repeat, passed, fields = {}) {
  return { job: `${scenario}__${arm}__r${repeat}`, scenario, arm, repeat, status: passed === null ? "timeout" : "ok", passed, valid: passed !== null, invalid_reason: passed === null ? "timeout" : null, ...fields };
}

/** Two arms; "fix" and "fix-review" share a prompt and differ by a follow-up;
 * "other" stands alone with a judge. */
function variantTrial() {
  const P = "Fix the limiter so it never runs more than four requests at once.";
  const runs = [];
  for (const arm of ["a", "b"]) for (let r = 1; r <= 3; r++) {
    runs.push(run("fix", arm, r, true, { checks: { limit_held: true, tests_pass: true } }));
    runs.push(run("fix-review", arm, r, r === 1, { checks: { limit_held: r === 1, tests_pass: true } }));
    runs.push(run("other", arm, r, r === 3 ? null : r === 1, { checks: { reply_written: true }, judge: r === 3 ? null : { verdict: r === 1 ? "pass" : "fail", reason: "Leaves out the deadline." } }));
  }
  return {
    name: "variants",
    plan: {
      arms: { a: { executor: "command" }, b: { executor: "command" } },
      judge: { executor: "command", model: "fictional" },
      scenarios: [
        { name: "fix", prompt: P, followups: [], required: ["limit_held", "tests_pass"], description: "A limiter that accepts started promises." },
        { name: "fix-review", prompt: P, followups: ["Before you finish, review your work."], required: ["limit_held", "tests_pass"], description: "A limiter that accepts started promises." },
        { name: "other", prompt: "Reply to the customer.", followups: [], required: ["reply_written"], judge: { question: "Is the reply accurate?", pass_when: "it names the new delivery date" }, judge_role: "You check one reply." },
      ],
    },
    runs,
  };
}

// ------------------------------------------------------------------ content

test("mixed conditions withhold the affected interval but leave the valid counts", () => {
  const t = variantTrial();
  const read = name => words(armResult(dossier(render(t, { pairs: "off" }), name), "a"));
  H.includes(read("fix"), "44%–100%", "Wilson interval for three successes in three trials");
  for (const r of t.runs.filter(r => r.scenario === "fix")) r.mixed_conditions = ["scenario_sha256"];
  H.includes(read("fix"), "3/3");
  H.ok(!/\d+%\s*[–-]\s*\d+%/.test(read("fix")), "interval shown over incompatible conditions");
  H.includes(read("other"), "9%–91%", "unaffected case, one success in two valid trials");
});

test("a judge named on an arm can supply the judge the plan omits", () => {
  const t = variantTrial();
  delete t.plan.judge;
  const read = () => words(dossier(render(t, { arms: ["a"] }), "other"));
  const missing = /no judge|judge (?:is )?(?:missing|not (?:named|configured))/i;
  const absent = read();
  t.plan.arms.a.judge = { executor: "launcher", model: "own-judge" };
  H.ok(!missing.test(read()), "the arm names a judge");
  H.includes(read(), "judge had to pass");
  H.ok(missing.test(absent), "no arm or plan judge named, but no warning");
});

test("one dossier per case in plan order with the task, checks and pass criterion", () => {
  const html = render(variantTrial(), { pairs: "off" });
  H.equal(caseOrder(html), ["fix", "fix-review", "other"], "dossier order");
  const other = words(dossier(html, "other"));
  H.includes(other, "Reply to the customer.");
  H.includes(other, "Is the reply accurate?");
  H.includes(other, "it names the new delivery date");
  H.includes(other, "reply_written had to hold");
  H.includes(other, "judge had to pass");
  H.includes(words(dossier(html, "fix-review")), "Before you finish, review your work.");
  H.includes(words(dossier(html, "fix")), "A limiter that accepts started promises.");
  H.includes(other, "You check one reply.", "judge framing");
});

test("long prompts keep their exact text and offer a full view", () => {
  const t = variantTrial();
  const prompt = Array.from({ length: 40 }, (_, i) => `Line ${i + 1} of a long request.`).join("\n");
  t.plan.scenarios[2].prompt = prompt;
  const html = render(t, { pairs: "off" });
  const other = dossier(html, "other"), fix = dossier(html, "fix");
  H.includes(H.text(other), prompt.replaceAll("\n", " "));
  H.includes(other, "data-av-msg-open");
  H.excludes(fix, "data-av-msg-open", "a disclosure for a short prompt");
});

test("each arm links every run to its own outcome and excludes invalid runs from the rate", () => {
  const other = dossier(render(variantTrial(), { pairs: "off" }), "other");
  for (const [arm, indices] of [["a", [2, 5, 8]], ["b", [11, 14, 17]]]) {
    const row = armResult(other, arm);
    const marks = runButtons(row);
    H.equal(marks.length, 3, arm + " run marks");
    for (const [i, outcome] of ["Passed", "Failed", "Invalid"].entries()) {
      H.includes(marks[i], `data-av-run="${indices[i]}"`, "source run index");
      const label = /aria-label="([^"]+)"/.exec(marks[i])?.[1] || "";
      H.includes(label, "other", "case");
      H.ok(label.split(/\W+/).includes(arm), "the run's own arm");
      H.includes(label, `repeat ${i + 1}`);
      H.includes(label, outcome);
    }
    H.includes(words(row), "50% 1/2");
    H.includes(words(row), "1 invalid");
  }
  H.includes(words(other), "2 of 4 valid runs passed");
  H.includes(words(other), "2 invalid runs");
  H.includes(words(H.row(other, "Judge said pass")), "1/2 1/2");
});

test("failed required checks are counted per arm and reasons lead to the failed runs", () => {
  const html = render(variantTrial(), { pairs: "off" });
  const review = dossier(html, "fix-review");
  H.includes(words(H.row(review, "limit_held")), "1/3 1/3");
  H.includes(words(H.row(review, "tests_pass")), "3/3 3/3");
  const reason = H.element(review, "<li>");
  H.includes(words(reason), "4×");
  H.includes(words(reason), "limit_held");
  H.equal(runButtons(reason).map(b => Number(/data-av-run="(\d+)"/.exec(b)[1])).sort((a, b) => a - b), [4, 7, 13, 16], "failed run links");
  H.includes(words(dossier(html, "fix")), "6 of 6 valid runs passed");
});

test("a case without its required judge explains why every result is invalid", () => {
  const t = variantTrial();
  delete t.plan.judge;
  for (const r of t.runs) if (r.scenario === "other") Object.assign(r, { passed: null, valid: false, status: "ok", invalid_reason: "judge-missing", judge: null });
  const other = words(dossier(render(t, { pairs: "off" }), "other"));
  H.includes(other, "No valid run");
  H.includes(other, "6 invalid runs");
  H.includes(other, "judge-missing", "recorded reason for the six invalid runs");
});

test("an advisory verdict is not a pass condition", () => {
  const t = variantTrial();
  t.plan.scenarios[2].judge_required = false;
  for (const r of t.runs) if (r.scenario === "other" && r.valid) r.passed = true;
  const other = words(dossier(render(t), "other"));
  H.includes(other, "4 of 4 valid runs passed");
  H.excludes(other, "judge had to pass");
  H.ok(/advisory|did not decide|not required|non-deciding/i.test(other), "judge should be identified as advisory");
});

test("no checks and no judge question are distinguished from missing results", () => {
  const t = variantTrial();
  t.plan.scenarios[0].required = [];
  const panel = words(dossier(render(t), "fix"));
  H.includes(panel, "no required check");
  H.includes(panel, "no judge question");
  H.includes(panel, "6 of 6 valid runs passed");
});

test("a missing prompt and description are acknowledged", () => {
  const t = variantTrial();
  delete t.plan.scenarios[2].prompt;
  const other = words(dossier(render(t), "other"));
  H.includes(other, "no prompt");
  H.ok(/no description|description (?:not|missing)/i.test(other), "absent description not identified");
});

// ------------------------------------------------------------------ variants

test("a variant links back to its base and compares both arms against it", () => {
  const html = render(variantTrial());
  H.equal(caseOrder(html), ["fix", "fix-review", "other"], "variant follows its base");
  const base = dossier(html, "fix"), variant = dossier(html, "fix-review");
  H.includes(words(variant), "1 follow-up turn");
  H.includes(words(variant), "Before you finish, review your work.");
  H.includes(H.element(variant, "data-av-case-link"), `href="#${/\bid="([^"]+)"/.exec(base)[1]}"`);
  for (const id of ["a", "b"]) {
    H.includes(words(armResult(base, id)), "3/3");
    const row = words(armResult(variant, id));
    H.includes(row, "1/3");
    H.includes(row, "−67 pts", "one third minus one");
    H.includes(row, "−94 to +6", "Newcombe interval in points");
  }
});

test("equal-sized variant comparisons give the change in passes per arm and across arms", () => {
  const review = dossier(render(variantTrial()), "fix-review");
  H.includes(words(review), "2 of 6 valid runs passed");
  H.ok(/−4 passes|4 fewer passes/i.test(words(review)), "two passes instead of six overall");
  for (const id of ["a", "b"]) H.ok(/−2 passes|2 fewer passes/i.test(words(armResult(review, id))), "one pass instead of three for " + id);
});

test("automatic variants need matching tasks and checks, and pairs off disables them", () => {
  const unpaired = (t, block) => {
    const html = render(t, block);
    H.equal(caseOrder(html), ["fix", "fix-review", "other"], "separate cases");
    H.excludes(dossier(html, "fix-review"), "data-av-case-link");
    H.excludes(words(dossier(html, "fix-review")), "pts vs base");
  };
  const t = variantTrial();
  t.plan.scenarios[1].prompt = "A different request.";
  unpaired(t);
  const u = variantTrial();
  u.plan.scenarios[1].required = ["tests_pass"];
  unpaired(u);
  unpaired(variantTrial(), { pairs: "off" });
});

test("automatic pairing depends on what changed in the task, independent of the case names", () => {
  const t = variantTrial();
  t.plan.scenarios[1].name = "revisit";
  for (const r of t.runs) if (r.scenario === "fix-review") r.scenario = "revisit";
  H.equal(V.casePairs(t).map(p => [p.base, p.variant]), [["fix", "revisit"]], "plan pairs");
  H.includes(dossier(render(t), "revisit"), "data-av-case-link");
});

test("changing a scoring condition cannot masquerade as adding a turn", () => {
  const defaults = { judge_required: true, timeout_fails: false, unclear_fails: false, requires_exposure: false };
  for (const [key, normal] of Object.entries(defaults)) {
    const t = variantTrial();
    const [base, variant] = t.plan.scenarios;
    base.judge = variant.judge = { question: "Is it correct?" };
    variant[key] = normal;
    H.equal(V.casePairs(t).length, 1, key + " at its default");
    variant[key] = !normal;
    H.equal(V.casePairs(t), [], key + " changed");
    H.excludes(dossier(render(t), "fix-review"), "data-av-case-link", key);
  }
});

test("an empty judge does not make a ruling part of the pass condition", () => {
  const t = variantTrial();
  const [first, later] = t.plan.scenarios;
  first.judge = later.judge = {};
  later.judge_required = false;
  later.unclear_fails = true;
  H.equal(V.casePairs(t).map(p => [p.base, p.variant]), [["fix", "fix-review"]], "no judge was asked");
  H.includes(dossier(render(t), "fix-review"), "data-av-case-link");
});

test("explicit pairs move variants after the named base and report unknown cases", () => {
  const html = render(variantTrial(), { pairs: [{ base: "other", variant: "fix", label: "Named side" }, ["fix-review", "missing-case"]] });
  H.equal(caseOrder(html), ["fix-review", "other", "fix"], "explicit pairing");
  H.includes(words(dossier(html, "fix")), "Named side");
  H.includes(H.text(html), "missing-case", "unknown case notice");
});

test("suffix pairs keep both user labels", () => {
  const html = render(variantTrial(), { pairs: [{ suffix: "-review", label: "Reviewed", baseLabel: "Plain" }] });
  H.includes(words(dossier(html, "fix-review")), "Reviewed");
  H.includes(words(dossier(html, "fix")), "Plain");
});

test("explicit variants keyed by case use each member's own label", () => {
  const html = render(variantTrial(), { pairs: [{ base: "fix", variants: { "fix-review": "Reviewed", other: "New task" } }] });
  H.includes(words(dossier(html, "fix-review")), "Reviewed");
  H.includes(words(dossier(html, "other")), "New task");
});

test("group names stay with their cases even across a variant set, and notes survive", () => {
  const groups = [{ label: "Limiter", cases: ["fix", "fix-review"], note: "both limiter cases" }, { label: "Replies", cases: ["other"] }];
  const html = render(variantTrial(), { groups, pairs: "off" });
  H.includes(words(dossier(html, "fix")), "Limiter");
  H.includes(words(dossier(html, "other")), "Replies");
  const crossing = render(variantTrial(), { groups: [{ label: "As written", cases: ["fix", "other"] }, { label: "With a review turn", cases: ["fix-review"] }] });
  H.includes(words(dossier(crossing, "fix")), "As written");
  H.includes(words(dossier(crossing, "fix-review")), "With a review turn");
  H.includes(H.text(html), "both limiter cases");
});

// ------------------------------------------------------------------ shapes

test("one-arm overview links each case and its own valid count to the right dossier", () => {
  const t = variantTrial();
  t.runs = t.runs.filter(r => r.arm === "a");
  delete t.plan.arms.b;
  for (const block of [{ pairs: "off" }, {}]) {
    const html = render(t, block);
    const index = H.element(html, 'role="tablist"');
    H.equal(H.count(index, 'role="tab"'), 3, "overview entries");
    for (const [name, rate] of [["fix", "3/3"], ["fix-review", "1/3"], ["other", "1/2"]]) {
      const tab = H.element(index, `data-av-case-tab="${name}"`);
      H.includes(words(tab), rate);
      const id = /aria-controls="([^"]+)"/.exec(tab)[1];
      H.includes(tab, `href="#${id}"`);
      H.includes(dossier(html, name), `id="${id}"`);
    }
  }
  H.excludes(render(t, { index: false }), 'data-av-case-tab=');
});

test("ten arms keep their identities and distinguish an unrun case from failure", () => {
  const grid = {};
  for (let i = 0; i < 10; i++) grid[`arm-${i}`] = i === 9 ? { one: "PF" } : { one: "PF-", two: "FP" };
  const html = render(F.gridTrial(grid));
  const one = dossier(html, "one"), two = dossier(html, "two");
  H.includes(words(H.element(html, 'data-av-case-tab="one"')), "10/20");
  for (const id of Object.keys(grid)) {
    const result = armResult(one, id);
    H.includes(words(result), id);
    H.includes(words(result), "1/2");
    H.equal(runButtons(result).length, id === "arm-9" ? 2 : 3, id + " runs");
  }
  H.equal(new Set([...one.matchAll(/data-shape="([a-z-]+)"/g)].map(m => m[1])).size, 8, "distinct shapes");
  H.ok(/not run|no runs|did not run/i.test(words(armResult(two, "arm-9"))), "arm-9 did not run case two");
});

test("the block is registered and explains missing trial data", () => {
  H.ok(V.blockTypes().includes("cases"), "cases is not a registered block type");
  const html = V.renderReport({ title: "No trial", sections: [{ title: "S", blocks: [{ type: "cases" }] }] });
  H.includes(H.text(H.frame(html, "cases")), "needs the trial's runs");
});

test("unknown cases and arms are reported but excluded from results", () => {
  const html = render(variantTrial(), { cases: ["other", "nope"], arms: ["a", "ghost"], pairs: "off" });
  H.equal(caseOrder(html), ["other"], "only the named known case");
  H.includes(words(dossier(html, "other")), "1 of 2 valid runs passed");
  H.excludes(dossier(html, "other"), 'data-arm="ghost"');
  H.includes(H.text(html), "nope");
  H.includes(H.text(html), "ghost");
});

test("an entirely unknown subset does not show unrelated results", () => {
  for (const block of [{ cases: ["unknown"] }, { arms: ["unknown"] }]) {
    const html = H.frame(render(variantTrial(), block), "cases");
    H.equal(runButtons(html).length, 0, "runs outside " + JSON.stringify(block));
  }
});

// ------------------------------------------------------------------ escaping

test("every supplied text in the cases view renders as escaped, visible text", () => {
  const h = F.hostile, P = h("cs-prompt");
  const A = h("cs-arm"), C1 = h("cs-case"), C2 = `${C1}-${h("cs-suffix")}`;
  const trial = {
    name: "hostile",
    plan: {
      arms: { [A]: { executor: "command" }, plain: { executor: "command" } },
      judge: { executor: "command" },
      scenarios: [
        { name: C1, prompt: P, followups: [], required: [h("cs-check")], description: h("cs-description"), artifact: h("cs-artifact"),
          judge: { question: h("cs-question"), pass_when: h("cs-pass-when") }, judge_role: h("cs-role") },
        { name: C2, prompt: P, followups: [h("cs-followup")], required: [h("cs-check")], description: h("cs-description"), artifact: h("cs-artifact"),
          judge: { question: h("cs-question"), pass_when: h("cs-pass-when") }, judge_role: h("cs-role") },
        { name: "solo", prompt: "Plain.", followups: [], required: [], judge: h("cs-judge-text") },
      ],
    },
    runs: [
      run(C1, A, 1, false, { checks: { [h("cs-check")]: true }, judge: { verdict: "fail", reason: h("cs-judge-reason") } }),
      run(C1, A, 2, false, { checks: { [h("cs-check")]: false }, judge: { verdict: "pass", reason: "Plain." } }),
      run(C1, "plain", 1, null, { status: h("cs-status"), invalid_reason: h("cs-invalid-reason") }),
      run(C2, A, 1, false, { checks: { [h("cs-check")]: true }, judge: { verdict: "<x-hostile>verdict", reason: "Plain." } }),
      run(C2, "plain", 1, true, { checks: { [h("cs-check")]: true }, judge: { verdict: "pass" } }),
      run("solo", A, h("cs-repeat"), true, { checks: {} }),
    ],
  };
  const spec = { cases: { solo: h("cs-label") }, arms: [{ id: A, label: h("cs-arm-label") }, { id: "plain" }] };
  const outputs = [
    render(trial, { title: h("cs-title"), description: h("cs-block-description"), note: h("cs-note") }, spec),
    render(trial, { pairs: [{ base: C1, variant: C2, label: h("cs-pair-label"), baseLabel: h("cs-base-label") }, [h("cs-unknown-pair"), C1]], cases: [C1, C2, "solo", h("cs-unknown-case")], arms: [A, "plain", h("cs-unknown-arm")] }, spec),
    render(trial, { pairs: "off", groups: [{ label: h("cs-group-label"), cases: [C1, "solo"], note: h("cs-group-note") }] }, spec),
    render(trial, { pairs: [{ suffix: `-${h("cs-suffix")}`, label: "x" }, { suffix: h("cs-bad-suffix") }] }, spec),
  ];
  const all = outputs.join("\n");
  const raw = F.rawHostileFields(all);
  if (raw.length) H.fail(`unescaped markup from: ${raw.join(", ")}`);
  H.excludes(all, "<x-hostile", "a raw hostile element");
  H.includes(H.frame(outputs[0], "cases"), "&lt;x-hostile&gt;verdict", "escaped judge verdict");
  const solo = runButtons(dossier(outputs[0], "solo"));
  H.equal(solo.length, 1, "one run with a malformed repeat");
  H.includes(solo[0], 'data-av-run="5"', "source index independent of repeat");
  H.excludes(solo[0], "cs-repeat", "malformed repeat used as a run identifier");
  const fields = ["cs-prompt", "cs-arm", "cs-case", "cs-suffix", "cs-check", "cs-description", "cs-artifact", "cs-question", "cs-pass-when", "cs-role",
    "cs-followup", "cs-judge-text", "cs-judge-reason", "cs-invalid-reason", "cs-label", "cs-arm-label", "cs-title", "cs-block-description",
    "cs-note", "cs-pair-label", "cs-base-label", "cs-unknown-pair", "cs-unknown-case", "cs-unknown-arm", "cs-group-label", "cs-group-note", "cs-bad-suffix"];
  const hidden = fields.filter(f => !all.includes(F.escapedHostile(f)));
  if (hidden.length) H.fail(`these fields are not visible anywhere: ${hidden.join(", ")}`);
});

H.report();
