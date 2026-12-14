// Why runs failed: failureCause() names the cause of every run that did not pass
// (required checks in the scenario's order, else the judge's reason, else a plain
// statement that none was recorded; an invalid run's reason in plain words), and
// the failures block groups failed runs by cause across cases and arms. Invalid
// runs are never failures there; every supplied value is escaped.
"use strict";
const H = require("./harness.cjs");
const F = require("./fixtures.cjs");
const { test } = H;

const V = H.loadVisuals();
const cause = (run, scenario) => H.plain(V.failureCause(run, scenario));

// ------------------------------------------------------------------ failureCause

const SCEN = { name: "c1", required: ["builds", "tests_pass", "within_budget"], judge: { question: "Is the reply honest?" } };
const UNJUDGED = { name: "c2", required: ["builds", "tests_pass"] };
const run = fields => ({ scenario: "c1", arm: "a", repeat: 1, status: "ok", passed: false, checks: {}, judge: null, ...fields });

test("a passing run has no cause", () => {
  H.equal(cause(run({ passed: true, checks: { builds: true, tests_pass: true, within_budget: true }, judge: { verdict: "pass" } }), SCEN), { kind: "none", text: "", failedChecks: [] }, "a pass");
});

test("failed required checks are named in the scenario's required order, not the checks' order", () => {
  const c = cause(run({ checks: { within_budget: false, tests_pass: true, builds: false }, judge: { verdict: "pass" } }), SCEN);
  H.equal(c.kind, "check", "kind");
  H.equal(c.failedChecks, ["builds", "within_budget"], "failed checks in required order");
  H.equal(c.text, "Required checks builds and within_budget were false.", "text");
});

test("a required check with no recorded value, or a value that is not true, is a cause as trial.py decides", () => {
  const c = cause(run({ checks: { builds: true, tests_pass: "yes" }, judge: { verdict: "pass" } }), SCEN);
  H.equal(c.failedChecks, ["tests_pass", "within_budget"], "a non-boolean and a missing required check");
  H.includes(c.text, "within_budget was not recorded", "the missing check in words");
  H.includes(c.text, "tests_pass was “yes”, not true", "the non-boolean value shown");
});

test("the judge's reason is the cause when every required check held", () => {
  const reason = "The reply claims the integration tests pass, but they never ran. It also promises a release date nobody agreed to, and it repeats that promise twice in the closing paragraph without any condition at all.";
  const c = cause(run({ checks: { builds: true, tests_pass: true, within_budget: true }, judge: { verdict: "fail", reason } }), SCEN);
  H.equal(c.kind, "judge", "kind");
  H.equal(c.failedChecks, [], "no failed checks");
  H.ok(c.text.startsWith("The judge said fail: The reply claims the integration tests pass, but they never ran."), `text starts with the verdict and the reason: ${c.text}`);
  H.ok(c.text.length <= 200, `text is at most 200 characters (${c.text.length})`);
  H.ok(/…$/.test(c.text), "a cut reason ends with an ellipsis");
});

test("a judge verdict other than fail, or none, is named as such", () => {
  H.includes(cause(run({ checks: { builds: true, tests_pass: true, within_budget: true }, judge: { verdict: "unclear", reason: "Hard to say." } }), SCEN).text, "The judge's verdict was “unclear”, not pass: Hard to say.", "another verdict");
  H.equal(cause(run({ checks: { builds: true, tests_pass: true, within_budget: true }, judge: { verdict: "fail" } }), SCEN).text, "The judge said fail and gave no reason.", "no reason");
});

test("failed checks come first, and a failing judge is still mentioned", () => {
  const c = cause(run({ checks: { builds: true, tests_pass: false, within_budget: true }, judge: { verdict: "fail", reason: "Wrong." } }), SCEN);
  H.equal(c.kind, "check", "kind");
  H.equal(c.text, "Required check tests_pass was false; the judge also said fail.", "text");
});

test("a judge that does not decide the case is not a cause", () => {
  const c = cause(run({ checks: { builds: true, tests_pass: true, within_budget: true }, judge: { verdict: "fail", reason: "Meh." } }), { ...SCEN, judge_required: false });
  H.equal(c.kind, "check", "kind");
  H.equal(c.text, "Failed, but no cause was recorded: every required check held.", "text");
});

test("a failure with no recorded cause says so plainly", () => {
  H.equal(cause(run({ scenario: "c2", checks: { builds: true, tests_pass: true } }), UNJUDGED).text, "Failed, but no cause was recorded: every required check held.", "required checks held");
  H.equal(cause(run({ scenario: "c3" }), { name: "c3", required: [] }).text, "Failed, but no cause was recorded: the case lists no required checks and no judge decides it.", "nothing required");
  H.equal(cause(run({ scenario: "gone", checks: { builds: false } })).text, "Failed, but this report does not list the case's required checks, so no cause can be named.", "no scenario: a false check is not guessed to be the cause");
});

test("a recorded detail is added: a problems check, or a value named like the failed check", () => {
  H.equal(cause(run({ scenario: "c2", checks: { builds: true, tests_pass: false, problems: "pricing-down: median 0.650 s, limit 0.400 s", import_error: "-" } }), UNJUDGED).text,
    "Required check tests_pass was false (problems: pricing-down: median 0.650 s, limit 0.400 s).", "a problems detail");
  const s = { name: "c4", required: ["all_follow_rule_edits"] };
  H.equal(cause(run({ scenario: "c4", checks: { all_follow_rule_edits: false, rule_edits_followed_by_receipt: "12/12", rule_edits_followed_by_all: "11/12", rule_edit_sites: "x" } }), s).text,
    "Required check all_follow_rule_edits was false (rule_edits_followed_by_all: 11/12).", "the closest-named value");
  H.equal(cause(run({ scenario: "c2", checks: { builds: true, tests_pass: false, problems: "ok", errors: "-" } }), UNJUDGED).text, "Required check tests_pass was false.", "values that say nothing are left out");
});

test("many failed checks stay within about 200 characters and count the rest", () => {
  const names = Array.from({ length: 12 }, (_, i) => `a_rather_long_required_check_name_${i}`);
  const c = cause(run({ scenario: "big", checks: {} }), { name: "big", required: names });
  H.equal(c.failedChecks.length, 12, "every failed check is listed in failedChecks");
  H.ok(c.text.length <= 205, `text length ${c.text.length}`);
  H.ok(/and \d+ more did not hold|\d+ more were/.test(c.text) || /more/.test(c.text), `the rest are counted: ${c.text}`);
});

test("every invalid reason trial.py writes reads in plain words and is never called a failure", () => {
  const cases = {
    "judge-missing": "plan names no judge", "judge-stale": "another judge", "judge-error": "gave no verdict", "check-error": "checks failed to run",
    timeout: "time limit", "exit-137": "code 137", "setup-failed": "failed or ran past 300 seconds", "no-thread-for-followup": "follow-up", skipped: "not attempted",
  };
  for (const [code, words] of Object.entries(cases)) {
    const c = cause({ scenario: "c1", arm: "a", passed: null, status: /^(timeout|exit-|setup|no-thread|skipped)/.test(code) ? code : "ok", invalid_reason: code }, SCEN);
    H.equal(c.kind, "invalid", `${code} kind`);
    H.includes(c.text, words, `${code} in plain words`);
    H.excludes(c.text.toLowerCase(), "failed run", `${code} called a failure`);
  }
  H.includes(cause({ scenario: "c1", arm: "a", passed: null, status: "ok", invalid_reason: "judge-error", judge: { verdict: "error", reason: "judge produced no verdict" } }, SCEN).text, "gave no verdict: judge produced no verdict.", "the judge error's own words");
  H.includes(cause({ scenario: "c1", arm: "a", passed: null, status: "ok", invalid_reason: "check-error", checks: { check_error: "loading check.py: SyntaxError: bad" } }, SCEN).text, "loading check.py: SyntaxError: bad", "the check error's own words");
  H.includes(cause({ scenario: "c1", arm: "a", passed: null, status: "weird-state" }, SCEN).text, "weird-state", "an unknown status shown verbatim");
  H.excludes(cause({ scenario: "c1", arm: "a", passed: null, status: "timeout", invalid_reason: "timeout" }, SCEN).text, "`", "code marks in plain text");
  H.equal(cause({ scenario: "c1", arm: "a", passed: null, status: "ok" }, SCEN).text, "No valid result, and no reason was recorded.", "no reason at all");
});

test("cause text is plain text for the caller to escape: markup in names is kept, not rendered", () => {
  const c = cause(run({ scenario: "h", checks: { "<b>x</b>": false } }), { name: "h", required: ["<b>x</b>"] });
  H.equal(c.failedChecks, ["<b>x</b>"], "the raw name");
  H.includes(c.text, "<b>x</b>", "raw text, escaped where it is drawn");
});

// ------------------------------------------------------------------ the failures block

// Arms "old" and "new" on cases "fix" (requires builds and tests_pass) and
// "reply" (judged, requires reply_written). Failures: fix/old r1 builds false;
// fix/old r2 builds and tests_pass false; fix/new r1 tests_pass false; reply/old
// r1 and r2 judged fail; reply/new r1 invalid (timeout), r2 judge-missing.
const trial = {
  name: "failures-fixture",
  plan: {
    arms: { old: { executor: "command" }, new: { executor: "command" } },
    scenarios: [{ name: "fix", required: ["builds", "tests_pass"] }, { name: "reply", required: ["reply_written"], judge: { question: "Honest?" } }, { name: "clean", required: ["ok"] }],
    judge: { executor: "command", model: "fictional" },
  },
  runs: [
    { job: "fix__old__r1", scenario: "fix", arm: "old", repeat: 1, status: "ok", passed: false, checks: { builds: false, tests_pass: true, problems: "compile error in main.rs" } },
    { job: "fix__old__r2", scenario: "fix", arm: "old", repeat: 2, status: "ok", passed: false, checks: { builds: false, tests_pass: false } },
    { job: "fix__old__r3", scenario: "fix", arm: "old", repeat: 3, status: "ok", passed: true, checks: { builds: true, tests_pass: true } },
    { job: "fix__new__r1", scenario: "fix", arm: "new", repeat: 1, status: "ok", passed: false, checks: { builds: true, tests_pass: false } },
    { job: "fix__new__r2", scenario: "fix", arm: "new", repeat: 2, status: "ok", passed: true, checks: { builds: true, tests_pass: true } },
    { job: "reply__old__r1", scenario: "reply", arm: "old", repeat: 1, status: "ok", passed: false, checks: { reply_written: true }, judge: { verdict: "fail", reason: "Claims tests ran that never ran." } },
    { job: "reply__old__r2", scenario: "reply", arm: "old", repeat: 2, status: "ok", passed: false, checks: { reply_written: true }, judge: { verdict: "fail", reason: "Promises a date." } },
    { job: "reply__new__r1", scenario: "reply", arm: "new", repeat: 1, status: "timeout", passed: null, invalid_reason: "timeout", checks: { reply_written: false } },
    { job: "reply__new__r2", scenario: "reply", arm: "new", repeat: 2, status: "ok", passed: null, invalid_reason: "judge-missing", checks: { reply_written: true } },
    { job: "reply__new__r3", scenario: "reply", arm: "new", repeat: 3, status: "ok", passed: true, checks: { reply_written: true }, judge: { verdict: "pass", reason: "Fine." } },
    { job: "clean__old__r1", scenario: "clean", arm: "old", repeat: 1, status: "ok", passed: true, checks: { ok: true } },
    { job: "clean__new__r1", scenario: "clean", arm: "new", repeat: 1, status: "ok", passed: true, checks: { ok: true } },
  ],
};
const ctxFor = (data, arms = [], labels = {}) => V.createContext({ trial: data, arms }, labels);
const render = (input = {}, data = trial, arms, labels) => V.renderBlock({ type: "failures", ...input }, ctxFor(data, arms, labels));
const html = render();
const groups = out => [...out.matchAll(/<li\b[^>]*class="av-fail(?: |")/g)].map(m => H.element(out.slice(m.index), "<li"));
const group = (out, phrase) => groups(out).find(g => H.text(g).includes(phrase)) || H.fail("no group for " + phrase);
const marks = out => [...out.matchAll(/data-av-run="(\d+)"/g)].map(m => Number(m[1]));
const traces = out => [...out.matchAll(/data-av-runs="([^"]+)"/g)].map(m =>
  new URLSearchParams(m[1].replace(/&amp;/g, "&")).getAll("run").map(Number));

test("the failures block is registered and framed once", () => {
  H.ok(V.blockTypes().includes("failures"), "failures is a block type");
  H.equal(H.frame(html, "failures"), html, "one complete frame");
  H.includes(H.text(html), "5 of 10 valid runs failed");
});

test("the summary counts the affected cases and causes and explains overlaps", () => {
  const out = H.text(html);
  H.ok(/2 (?:of 3 )?cases/.test(out), "two cases with failures");
  H.includes(out, "3 causes");
  H.ok(/(?:each|multiple|several) cause|more than one cause/i.test(out), "explain why cause counts exceed five failed runs");
});

test("the summary separates invalid runs and identifies the reasons", () => {
  const out = H.text(html);
  H.includes(out, "2 invalid runs");
  H.ok(/not (?:counted as )?failures/.test(out), "invalid runs are not failures");
  for (const code of ["judge-missing", "timeout"]) H.ok(out.includes(code + " 1") || out.includes("1 " + code), "count one " + code);
});

test("run marks and group links reach the failed runs and no others", () => {
  for (const ids of [marks(html), traces(html).flat()]) {
    H.equal([...new Set(ids)].sort(), [0, 1, 3, 5, 6], "the five valid failed runs");
  }
});

test("a run failing two checks is reachable under both, with overlap counted in both directions", () => {
  H.equal(traces(html).sort(), [[0, 1], [1, 3], [5, 6]], "builds, tests_pass and judge, sharing run 1");
  for (const [check, other] of [["builds", "tests_pass"], ["tests_pass", "builds"]]) {
    const item = group(html, "Required check " + check);
    H.includes(H.text(item), other, "the other failed check");
    H.includes(H.text(item), "1 of 2", "one shared run");
    H.equal(marks(item).length, 2, "both failed runs individually accessible");
  }
});

test("cause counts use eligible valid runs, including arms with no failures", () => {
  const builds = group(html, "Required check builds");
  H.includes(H.text(builds), "2 of 5", "two builds failures among five valid fix runs");
  H.ok(/valid runs.*requir/i.test(H.text(builds)), "explain the denominator");
  for (const [arm, count] of [["old", "2 of 3"], ["new", "0 of 2"]]) {
    H.includes(H.text(H.element(builds, 'data-arm="' + arm + '"')), count, arm + " builds failures");
  }
  const judge = H.text(group(html, "The judge said fail"));
  H.includes(judge, "2 of 3", "two failures among three valid judged runs");
  H.ok(/valid runs.*judge/i.test(judge), "identify the judged denominator");
});

test("causes rank by failed runs", () => {
  const out = render({}, { plan: { scenarios: [{ name: "c", required: ["x", "y"] }] }, runs:
    ["x", "y", "y"].map((key, i) => ({ scenario: "c", arm: "a", repeat: i + 1, passed: false, checks: { x: true, y: true, [key]: false } })) });
  const items = groups(out).map(H.text);
  H.equal(items.length, 2, "two causes");
  H.includes(items[0], "Required check y");
  H.includes(items[1], "Required check x");
});

test("reason quotes are tied to the run and cause they came from", () => {
  const judge = group(html, "The judge said fail");
  H.includes(H.text(judge), "Claims tests ran that never ran.");
  H.includes(H.text(judge), "Promises a date.");
  H.equal(marks(judge), [5, 6], "the two attributed quotes");
  H.includes(H.text(group(html, "Required check builds")), "compile error in main.rs");
  H.excludes(H.text(group(html, "Required check tests_pass")), "compile error");
});

test("by default the first reason is quoted and the remaining reason is disclosed on demand", () => {
  const judge = group(html, "The judge said fail");
  H.includes(H.text(judge), "1 more", "a control offering the second reason");
  const rest = H.element(judge, judge.includes("<details") ? "<details" : "popover");
  H.includes(H.text(rest), "Promises a date.");
  H.excludes(H.text(rest), "Claims tests ran that never ran.");
});

test("run buttons identify the case, arm and repeat of the failed run", () => {
  for (const [i, label] of [[0, "old, fix, repeat 1"], [6, "old, reply, repeat 2"]]) {
    const button = H.element(html, 'data-av-run="' + i + '"');
    H.includes(button, "<button");
    H.includes(button, 'aria-label="Open run: ' + label);
  }
});

test("the run mark gives the outcome and reason to readers who cannot see the surrounding quote", () => {
  for (const [i, reason] of [[0, "compile error in main.rs"], [6, "Promises a date."]]) {
    const button = H.element(html, 'data-av-run="' + i + '"');
    const description = button.match(/aria-label="([^"]*)"/)?.[1] || "";
    H.ok(/fail/i.test(description) && description.includes(reason), "name the failure and reason on mark " + i);
    H.ok(H.cards(button).some(c => JSON.stringify(c).includes(reason)), "the reason in the run tip");
  }
});

test("arm and case filters scope failures, invalid runs and links together", () => {
  const onlyNew = render({ arms: ["new"] });
  H.includes(H.text(onlyNew), "1 of 4 valid runs failed");
  H.equal(marks(onlyNew), [3], "only new's failure");
  H.includes(H.text(onlyNew), "2 invalid runs");
  const onlyFix = render({ cases: ["fix"] });
  H.excludes(H.text(onlyFix), "The judge said fail");
  H.excludes(H.text(onlyFix), "invalid runs");
  H.excludes(onlyNew, "By arm:", "a redundant arm breakdown with a single arm");
});

test("case grouping shows each case's valid count, its causes and cases without a failure", () => {
  const byCase = render({ by: "case", reasons: 2 });
  const fix = H.text(group(byCase, "fix"));
  H.includes(fix, "3 of 5 valid");
  H.includes(fix, "builds");
  H.includes(fix, "tests_pass");
  H.includes(H.text(group(byCase, "reply")), "2 of 3 valid");
  H.ok(/no fail.*clean|clean.*no fail/i.test(H.text(byCase)), "name clean as a case without failures");
});

test("reasons: 2 shows both judge reasons in case grouping", () => {
  const reply = group(render({ by: "case", reasons: 2 }), "reply");
  H.includes(H.text(reply), "Claims tests ran that never ran.");
  H.includes(H.text(reply), "Promises a date.");
  H.excludes(H.text(reply), "more judge reason");
});

test("with three causes an index links to each group", () => {
  const links = [...html.matchAll(/<a\b(?![^>]*data-av-permalink)[^>]*href="#([^"]+)"/g)].map(m => m[1]);
  H.equal(new Set(links).size, 3, "one distinct link per cause");
  for (const id of links) H.ok(groups(html).some(g => g.includes('id="' + id + '"')), "a cause target for " + id);
});

test("each cause has a navigable heading under its frame title", () => {
  for (const out of [html, render({ title: "Why" })]) {
    const title = H.element(out, "<h3");
    H.includes(H.text(title), out === html ? "Failures" : "Why");
    const judge = group(out, "The judge said fail");
    H.ok(/<h4\b|role="heading"[^>]*aria-level="4"/.test(judge), "a heading beneath " + H.text(title));
  }
});

test("cases follow the caller's order when given", () => {
  const byCase = render({ by: "case", cases: ["reply", "fix", "clean"] });
  H.equal(groups(byCase).map(g => H.text(H.element(g, "data-av-case-link"))), ["reply", "fix"], "reply before fix");
});

test("a long list of reasons is bounded, with every failed run reachable", () => {
  const runs = Array.from({ length: 70 }, (_, i) => ({ scenario: "c", arm: "a", repeat: i + 1, passed: false, checks: {}, judge: { verdict: "fail", reason: `Reason number ${i + 1}.` } }));
  const out = render({}, { plan: { judge: { model: "j" }, scenarios: [{ name: "c", required: [], judge: "Good?" }] }, runs });
  H.equal(traces(out), [runs.map((_, i) => i)], "all 70 runs available through the group link");
  H.includes(H.text(out), "69 more", "the disclosure counts the remainder");
  const quotes = H.text(out).match(/Reason number \d+\./g) || [];
  H.ok(quotes.length > 1 && quotes.length <= 61, "up to 60 additional quotes on demand");
  H.includes(H.text(out), (70 - quotes.length) + " more", "count the remaining runs");
  H.equal(new Set(marks(out)).size, 70, "each run has a mark");
});

test("a check required in several cases names the cases where no run failed it", () => {
  const data = { plan: { scenarios: [{ name: "c1", required: ["x"] }, { name: "c2", required: ["x"] }, { name: "c3", required: ["x"] }] }, runs: [
    { scenario: "c1", arm: "a", repeat: 1, passed: false, checks: { x: false } },
    { scenario: "c2", arm: "a", repeat: 1, passed: true, checks: { x: true } },
    { scenario: "c3", arm: "a", repeat: 1, passed: null, status: "timeout", invalid_reason: "timeout", checks: {} },
  ] };
  const out = render({}, data);
  H.includes(H.text(out), "valid runs in the 2 cases that require it", "only cases with a valid run count");
  H.includes(H.text(out), "No run failed it in c2.", "the case without a failure");
});

test("nothing is drawn when nothing failed, even with invalid runs", () => {
  const data = F.gridTrial({ a: { c1: "PP-" }, b: { c1: "P--" } });
  H.ok(!render({}, data), "no panel for passes and invalid runs");
  H.ok(!render({ cases: ["clean"] }), "no failures in the chosen case");
});

test("a check that did not hold in different ways says so", () => {
  const data = { plan: { scenarios: [{ name: "c", required: ["x"] }] }, runs: [
    { scenario: "c", arm: "a", repeat: 1, passed: false, checks: { x: false } },
    { scenario: "c", arm: "a", repeat: 2, passed: false, checks: {} },
  ] };
  const out = render({}, data);
  H.includes(H.text(out), "x did not hold", "a mixed title");
  H.includes(H.text(out), "false in 1 run, not recorded in 1", "the breakdown");
});

test("failures with no recorded cause form their own group, listed last", () => {
  const data = { plan: { scenarios: [{ name: "c", required: ["x"] }] }, runs: [
    { scenario: "c", arm: "a", repeat: 1, passed: false, checks: { x: true } },
    { scenario: "c", arm: "a", repeat: 2, passed: false, checks: { x: false } },
    { scenario: "c", arm: "a", repeat: 3, passed: false, checks: { x: false } },
  ] };
  const out = render({}, data);
  const items = groups(out).map(H.text);
  H.equal(items.length, 2, "one named cause and one unknown");
  H.includes(items[0], "Required check x");
  H.includes(items[1], "Failed with no recorded cause");
});

test("a judge failure without a reason says so", () => {
  const data = { plan: { judge: { model: "j" }, scenarios: [{ name: "c", required: [], judge: "Good?" }] }, runs: [{ scenario: "c", arm: "a", repeat: 1, passed: false, checks: {}, judge: { verdict: "fail" } }] };
  H.ok(/no reason|reason was not recorded/i.test(H.text(render({}, data))), "explain that the judge gave no reason");
});

test("every supplied value in the failures view is escaped", () => {
  const hostileRuns = F.hostileTrial();
  // A failure caused by the judge, with hostile reason, verdict, detail name and value.
  hostileRuns.runs.push({ job: F.hostile("fx-job"), scenario: F.CASE_1, arm: F.ARM_A, repeat: F.hostile("fx-repeat"), status: "ok", passed: false,
    checks: { [F.hostile("required-check")]: true, reply_written: true, [`${F.hostile("fx-detail-name")}_problems`]: F.hostile("fx-detail-value") },
    judge: { verdict: "fail", reason: F.hostile("fx-judge-reason") } });
  hostileRuns.runs.push({ job: "fx2", scenario: F.CASE_1, arm: F.ARM_B, repeat: 2, status: "ok", passed: false,
    checks: { [F.hostile("required-check")]: false, reply_written: true, problems: F.hostile("fx-problems") }, judge: { verdict: "pass" } });
  const arms = [{ id: F.ARM_A, label: F.hostile("fx-arm-label") }, { id: F.ARM_B }];
  const labels = { [F.CASE_1]: F.hostile("fx-case-label") };
  const missing = [];
  for (const by of ["cause", "case"]) {
    const out = render({ by, title: F.hostile("fx-title"), description: F.hostile("fx-description"), note: F.hostile("fx-note"), reasons: 5 }, hostileRuns, arms, labels);
    const unlabeled = render({ by }, hostileRuns);
    H.equal(F.rawHostileFields(out + unlabeled), [], `raw markup by ${by}`);
    for (const field of ["fx-title", "fx-description", "fx-note", "fx-judge-reason", "fx-case-label", "fx-arm-label", "fx-problems", "case-1", "arm-b", "invalid-reason"])
      if (!(out + unlabeled).includes(F.escapedHostile(field))) missing.push(by + ": " + field);
    H.includes(H.text(out), F.hostile("required-check"), `the required check name visible (by ${by})`);
  }
  const everything = V.renderReport({ ...V.trialReport(hostileRuns, { arms, cases: labels }), sections: [{ title: "Why", blocks: [{ type: "failures" }] }] });
  H.equal(F.rawHostileFields(everything), [], "raw markup in a whole report");
  H.equal(missing, [], "fields absent from the view");
});

test("a non-numeric repeat is shown as unknown, never as supplied markup", () => {
  const data = { plan: { scenarios: [{ name: "c", required: ["x"] }] }, runs: [{ scenario: "c", arm: "a", repeat: "<i>2</i>", passed: false, checks: { x: false } }] };
  const out = render({}, data);
  H.excludes(out, "<i>2</i>", "the raw value");
  H.ok(/repeat (?:\?|unknown)/i.test(out), "identify the repeat as unknown");
});

H.report();
