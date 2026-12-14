// Plan evidence, material comparisons and the public line diff.
"use strict";
const fs = require("node:fs");
const path = require("node:path");
const H = require("./harness.cjs");
const F = require("./fixtures.cjs");
const { test } = H;

const V = H.loadVisuals();
const example = JSON.parse(fs.readFileSync(path.join(H.VISUALS, "examples", "fictional-trial.json"), "utf8"));
const exampleNarrative = JSON.parse(fs.readFileSync(path.join(H.VISUALS, "examples", "fictional-narrative.json"), "utf8"));

/** Render one setup block against a trial (and optional identity order). */
function setup(trial, input = {}, arms = []) {
  return V.renderBlock({ type: "setup", ...input }, V.createContext({ trial, arms }));
}
/** A trial with the given plan arms; every arm runs every case once. */
function trialWith(arms, extra = {}) {
  const cases = extra.cases || ["c1", "c2"];
  const runs = [];
  for (const arm of Object.keys(arms)) for (const scenario of cases) runs.push({ job: `${scenario}__${arm}`, scenario, arm, repeat: 1, passed: true, status: "ok" });
  return { name: "t", plan: { arms, scenarios: cases.map(name => ({ name, prompt: `Prompt ${name}.` })), ...(extra.plan || {}) }, runs: extra.runs || runs, ...(extra.top || {}) };
}
const arm = (html, name) => H.element(html, `data-arm="${name}"`);
const values = row => [...row.matchAll(/<td\b[^>]*>([\s\S]*?)<\/td>/g)].map(m => H.text(m[1]));

// ------------------------------------------------------------------ line diff

/** The texts a diff came from, rebuilt from its lines. */
function rebuild(lines) {
  return { a: lines.filter(l => l.op !== "add").map(l => l.text), b: lines.filter(l => l.op !== "del").map(l => l.text) };
}

test("lineDiff keeps both texts and numbers every line", () => {
  const a = "one\ntwo\nthree\nfour\nfive", b = "one\nTWO\nthree\nfive\nsix";
  const d = H.plain(V.lineDiff(a, b));
  H.equal(rebuild(d), { a: a.split("\n"), b: b.split("\n") }, "texts rebuilt from the diff");
  H.equal(d.map(l => l.op).join(","), "same,del,add,same,del,same,add", "edit script");
  H.equal(d.filter(l => l.op !== "add").map(l => l.a), [1, 2, 3, 4, 5], "line numbers in the first text");
  H.equal(d.filter(l => l.op !== "del").map(l => l.b), [1, 2, 3, 4, 5], "line numbers in the second text");
  H.ok(d.every(l => (l.op === "add") === (l.a === undefined) && (l.op === "del") === (l.b === undefined)), "an added line has no first-text number and a removed line no second-text number");
});

test("lineDiff finds a shortest edit script and puts removals before additions", () => {
  const a = ["a", "b", "c", "a", "b", "b", "a"].join("\n"), b = ["c", "b", "a", "b", "a", "c"].join("\n");
  const d = H.plain(V.lineDiff(a, b));
  H.equal(d.filter(l => l.op !== "same").length, 5, "edits in the shortest script (Myers' example)");
  H.equal(rebuild(d), { a: a.split("\n"), b: b.split("\n") }, "texts rebuilt");
  for (let i = 1; i < d.length; i++) H.ok(!(d[i - 1].op === "add" && d[i].op === "del"), "an addition directly before a removal");
});

test("lineDiff treats line endings alike and handles empty and identical texts", () => {
  H.equal(H.plain(V.lineDiff("a\r\nb\r\n", "a\nb")).map(l => l.op), ["same", "same"], "CRLF and a final line break");
  H.equal(H.plain(V.lineDiff("", "")), [], "two empty texts");
  H.equal(H.plain(V.lineDiff("", "x\ny")).map(l => `${l.op}:${l.text}`), ["add:x", "add:y"], "from nothing");
  H.equal(H.plain(V.lineDiff("x\ny", "")).map(l => `${l.op}:${l.text}`), ["del:x", "del:y"], "to nothing");
  H.equal(H.plain(V.lineDiff("same\ntext", "same\ntext")).map(l => l.op), ["same", "same"], "identical texts");
  H.equal(H.plain(V.lineDiff("a\n\nb", "a\nb")).map(l => `${l.op}:${l.text}`), ["same:a", "del:", "same:b"], "a removed blank line");
});

test("lineDiff stays fast and exact on long texts", () => {
  const a = Array.from({ length: 4000 }, (_, i) => `line ${i}`), b = a.slice();
  b.splice(10, 1, "changed early"); b.splice(2500, 0, "inserted"); b.splice(3990, 3);
  const started = Date.now();
  const d = H.plain(V.lineDiff(a.join("\n"), b.join("\n")));
  H.ok(Date.now() - started < 2000, `took ${Date.now() - started} ms`);
  H.equal(rebuild(d), { a, b }, "texts rebuilt");
  H.equal(d.filter(l => l.op !== "same").length, 6, "edits");
  const unrelated = H.plain(V.lineDiff(Array.from({ length: 3000 }, (_, i) => `a${i}`).join("\n"), Array.from({ length: 3000 }, (_, i) => `b${i}`).join("\n")));
  H.equal(unrelated.length, 6000, "two unrelated texts: every line removed and added");
});

// ------------------------------------------------------------------ the view

const ARMS = {
  base: { executor: "launcher", model: "m-1", effort: "low", model_spec: "${MODEL:-latest:m-*}", instructions_sha256: "a".repeat(64), instructions_text: "Intro\nKeep it short.\nBe kind.\n", instructions_truncated: false },
  copy: { executor: "launcher", model: "m-1", effort: "low", model_spec: "${MODEL:-latest:m-*}", instructions_sha256: "a".repeat(64), instructions_text: "Intro\nKeep it short.\nBe kind.\n", instructions_truncated: false },
  tight: { executor: "launcher", model: "m-1", effort: "high", model_spec: "${MODEL:-latest:m-*}", instructions_sha256: "b".repeat(64), instructions_text: "Intro\nKeep it very short.\nBe kind.\nCheck facts.\n", instructions_truncated: false },
};

test("shared settings are listed once and differences are attributed to each arm", () => {
  const html = setup(trialWith(ARMS));
  const shared = H.text(H.element(html, "<dl"));
  H.includes(shared, "Executor launcher");
  H.includes(shared, "Model m-1");
  H.includes(html, ARMS.base.model_spec);
  H.excludes(shared, "Effort");
  const table = H.element(html, 'aria-label="Differing settings"');
  H.includes(H.text(H.element(table, "<thead")), "base copy tight");
  H.excludes(H.text(table), "Model");
  H.excludes(H.text(table), "Executor");
  H.equal(values(H.row(table, "Effort")).map(v => v.split(" ")[0]), ["low", "low", "high"], "effort by arm");
  const digests = H.row(table, "Instructions");
  H.includes(digests, ARMS.base.instructions_sha256);
  H.includes(digests, ARMS.tight.instructions_sha256);
});

test("commands, launcher settings and other recorded fields are compared like any setting", () => {
  const html = setup(trialWith({
    good: { executor: "command", command: 'sh "$DIR/good.sh"' },
    bad: { executor: "command", command: 'sh "$DIR/bad.sh"' },
    agent: { executor: "command", command: "true", watch: ["~/.agent/hooks.json"], retries: 2, base_url: "https://example.invalid" },
  }));
  H.equal(values(H.row(html, "Command")), ['sh "$DIR/good.sh"', 'sh "$DIR/bad.sh"', "true"], "commands");
  for (const value of ["~/.agent/hooks.json", "https://example.invalid", "Retries"]) {
    const cells = values(H.row(html, value));
    H.equal(cells[2], value === "Retries" ? "2" : value, "agent setting");
    H.ok(cells.slice(0, 2).every(v => v.startsWith("not recorded")), "an absent setting is explicit");
  }
});

test("hide leaves a setting out of the view but not out of the comparison", () => {
  const arms = { a: { executor: "launcher", base_url: "https://one.invalid" }, b: { executor: "launcher", base_url: "https://two.invalid" } };
  const html = setup(trialWith(arms), { hide: ["base_url"], identical: [["a", "b"]] });
  H.excludes(html, "one.invalid");
  H.excludes(html, "two.invalid");
  H.excludes(H.text(html), "Every recorded setting is the same");
  H.excludes(H.text(html), "received the same recorded settings");
  H.ok(/differ|mismatch/i.test(H.text(H.element(html, "av-identcheck"))), "a hidden mismatch still invalidates the claim");
});

test("an arm's note stays with its label", () => {
  const html = setup(trialWith(ARMS), {}, [{ id: "base", label: "Base" }, { id: "copy", label: "Copy", note: "same text, run again" }, { id: "tight" }]);
  H.includes(H.text(arm(html, "copy")), "same text, run again");
  H.excludes(H.text(arm(html, "base")), "same text, run again");
});

test("identical settings are recognized even without an explicit group", () => {
  const html = setup(trialWith(ARMS));
  H.ok(/identical|same material/i.test(H.text(arm(html, "base"))), "base matches copy");
  H.ok(/identical|same material/i.test(H.text(arm(html, "copy"))), "copy matches base");
  H.excludes(H.text(arm(html, "tight")), "identical");
});

test("a listed group with different settings is flagged without calling it identical", () => {
  const html = setup(trialWith(ARMS), { identical: [["base", "tight"]] });
  const warning = H.text(H.element(html, "av-identcheck")).toLowerCase();
  for (const detail of ["base", "tight", "instruction", "effort", "differ"]) H.includes(warning, detail);
  H.excludes(H.text(arm(html, "tight")), "identical to base");
});

test("texts follow identity order when there is no baseline", () => {
  const html = setup(trialWith(ARMS), {}, [{ id: "tight" }, { id: "base" }, { id: "copy" }]);
  H.includes(H.text(H.element(html, "<thead")), "tight base copy");
  H.includes(H.text(html), "base against tight");
  H.includes(H.text(H.row(html, "Check facts.")), "removed:");
  H.excludes(H.text(html), "baseline");
});

test("a baseline determines the direction, line counts and highlighted word of the diff", () => {
  const html = setup(trialWith(ARMS), { baseline: "base" }, [{ id: "tight" }, { id: "base" }]);
  H.includes(H.text(arm(html, "base")), "baseline");
  H.includes(H.text(html), "tight against base +2 −1");
  H.includes(H.text(html), "copy instructions identical to base");
  H.includes(H.text(H.row(html, "Keep it short.")), "− removed: Keep it short.");
  const added = H.row(html, "Keep it very short.");
  H.includes(H.text(added), "+ added:");
  H.equal(H.text(H.element(added, "<mark")), "very", "changed word");
  H.includes(H.text(H.row(html, "Check facts.")), "+ added: Check facts.");
});

test("long unchanged stretches fold with three lines of context, short ones stay", () => {
  const body = Array.from({ length: 30 }, (_, i) => `rule ${i}`);
  const arms = { a: { instructions_text: body.join("\n") }, b: { instructions_text: [...body.slice(0, 15), "new rule", ...body.slice(15)].join("\n") } };
  const diff = H.element(setup(trialWith(arms)), "data-av-diff");
  H.equal(H.count(H.text(diff), "12 unchanged lines"), 2, "folds around one change");
  H.equal(H.count(diff, "data-av-diff-open"), 2, "controls for the two folds");
  for (const line of body) H.includes(H.text(diff), "unchanged: " + line);
  const short = { a: { instructions_text: "x\ny\nz" }, b: { instructions_text: "x\ny\nz\nw" } };
  H.excludes(setup(trialWith(short)), "data-av-diff-open", "a fold for three unchanged lines");
});

test("a truncated reference cannot be presented as the whole text", () => {
  const arms = {
    cut: { instructions_sha256: "e".repeat(64), instructions_text: "Only the start", instructions_truncated: true },
    whole: { instructions_sha256: "1".repeat(64), instructions_text: "Only the start\nand the rest" },
  };
  const html = setup(trialWith(arms, { top: { run_directory: "trials/x" } }));
  H.includes(H.text(html), "Only the start");
  H.excludes(H.text(html), "cut’s instructions in full");
  H.ok(/truncated|cut (?:after|at|for)/i.test(H.text(html)), "the comparison uses a partial text");
  H.includes(html, "trials/x/instructions/");
});

test("an unavailable text is distinguished from no instructions and points to the original", () => {
  const arms = { gone: { instructions_sha256: "f".repeat(64) }, none: { executor: "command" } };
  const html = setup(trialWith(arms, { top: { run_directory: "trials/x" } }));
  H.includes(html, arms.gone.instructions_sha256);
  H.includes(html, "trials/x/instructions/");
  H.ok(/not (?:in|included)|unavailable|missing/i.test(H.text(html)), "digest without text");
});

test("a baseline with no text does not hide other arms' recorded texts", () => {
  const data = trialWith({ none: { executor: "command" }, ...ARMS });
  const html = setup(data, { baseline: "none" });
  H.includes(H.text(html), "Keep it short.");
  H.includes(H.text(html), "Keep it very short.");
  H.includes(H.text(H.row(html, "Check facts.")), "added:");
});

test("artifact texts have the same reference and line comparisons as instructions", () => {
  const arms = {
    v1: { executor: "artifact", artifact_sha256: "1".repeat(64), artifact_text: "--- a.md ---\nold line\n" },
    v2: { executor: "artifact", artifact_sha256: "2".repeat(64), artifact_text: "--- a.md ---\nnew line\n" },
  };
  const html = setup(trialWith(arms));
  H.includes(H.row(html, "Artifact"), arms.v2.artifact_sha256);
  H.includes(H.text(html), "v2 against v1");
  H.includes(H.text(H.row(html, "old line")), "removed:");
  H.includes(H.text(H.row(html, "new line")), "added:");
});

test("a single arm shows its settings without a comparison", () => {
  const one = { solo: { executor: "launcher", model: "m", hide: ["/etc/agent", "/opt/agent"], instructions_sha256: "9".repeat(64), instructions_text: "Do the work." } };
  const html = setup(trialWith(one));
  H.excludes(html, 'aria-label="Differing settings"');
  for (const setting of ["Executor launcher", "Model m", "/etc/agent", "/opt/agent", "Do the work."]) H.includes(H.text(html), setting);
  H.excludes(H.text(html), "Every recorded setting is the same for all arms");
});

test("a subset compares only its own members and names excluded unknown ids", () => {
  const html = setup(trialWith(ARMS), { arms: ["base", "copy", "ghost"] });
  H.excludes(html, 'data-arm="tight"');
  H.excludes(html, 'data-arm="ghost"');
  H.excludes(H.text(html), "Check facts.");
  H.includes(H.text(html), "same for all arms");
  H.includes(H.text(html), "ghost", "the unknown id");
});

test("an unknown subset does not fall back to the whole trial", () => {
  const html = setup(trialWith(ARMS), { arms: ["ghost"] });
  H.excludes(html, 'data-arm="base"');
  H.excludes(H.text(html), "Check facts.");
});

test("planned but idle arms are distinguished from runs without recorded settings", () => {
  const data = trialWith({ ran: { executor: "command" }, idle: { executor: "command" } });
  data.runs = data.runs.filter(r => r.arm === "ran").concat([{ job: "x", scenario: "c1", arm: "stray", repeat: 1, passed: false }]);
  const view = H.text(setup(data));
  H.includes(view, "stray");
  H.ok(/no recorded settings|settings (?:not recorded|unavailable)/i.test(view), "missing settings");
  H.ok(/never run|did not run|never ran|not run/i.test(view), "idle arm");
  H.ok(/not every arm|different cases|uneven/i.test(view), "unequal case coverage");
  H.excludes(view, "same for all arms");
});

test("a trial with no plan never claims the arms matched", () => {
  const bare = { name: "old", runs: [{ scenario: "c", arm: "x", passed: true }, { scenario: "c", arm: "y", passed: false }] };
  const view = H.text(setup(bare));
  H.ok(/no (?:arm )?settings|no recorded settings/i.test(view), "no settings");
  H.excludes(view, "same for all arms");
});

test("explicit settings and a judge work without a trial, and missing settings are explained", () => {
  const html = V.renderBlock({ type: "setup", settings: { x: { model: "a" }, y: { model: "b" } }, judge: { executor: "command", model: "judge-model" } }, V.createContext({}));
  H.equal(values(H.row(html, "Model")), ["a", "b"], "explicit models");
  H.includes(H.text(html), "Model judge-model");
  const none = V.renderBlock({ type: "setup" }, V.createContext({}));
  H.includes(H.text(none), "No arm settings");
});

test("the plan judge scores only arms without their own judge", () => {
  const arms = { a: { executor: "launcher", model: "m1", judge: { executor: "host", model: "own" } }, b: { executor: "launcher", model: "m1" }, c: { executor: "launcher", model: "m2" } };
  const plan = { judge: { executor: "launcher", model: "m1" } };
  const view = H.text(setup(trialWith(arms, { plan })));
  H.includes(view, "Model own Scored a");
  H.includes(view, "Model m1 Scored b and c");
  H.includes(view, "same model as b");
  H.excludes(view, "same model as a");
  arms.b.judge = arms.c.judge = { executor: "host", model: "own" };
  const allOwn = H.text(setup(trialWith(arms, { plan })));
  H.includes(allOwn, "Model own");
  H.excludes(allOwn, "same model as");
  H.excludes(allOwn, "Model m1 Scored");
  H.excludes(H.text(setup(trialWith(arms, { plan }), { judge: null })), "Model own");
});

test("case variants show the turns they add, once for all variants that add the same", () => {
  const followup = "Before you finish, review your work.";
  const data = trialWith({ solo: { executor: "launcher" } }, { cases: ["fix", "fix-review", "port", "port-review"] });
  data.plan.scenarios = [
    { name: "fix", prompt: "Fix it.", followups: [] }, { name: "fix-review", prompt: "Fix it.", followups: [followup] },
    { name: "port", prompt: "Port it.", followups: [] }, { name: "port-review", prompt: "Port it.", followups: [followup] },
  ];
  H.excludes(H.text(setup(data, { pairs: "off" })), followup);
  const pairs = [["fix", "fix-review"], { base: "port", variant: "port-review" }];
  for (const input of [{}, { pairs }]) {
    const view = H.text(setup(data, input));
    H.equal(H.count(view, followup), 1, "shared turn shown once");
    for (const id of ["fix-review", "port-review"]) H.includes(view, id);
  }
});

test("the composed example compares two changed texts to the baseline and identifies its copy", () => {
  const spec = V.trialReport(example, exampleNarrative);
  H.equal(spec.sections[1]?.id, "setup", "the second section");
  const block = H.frame(V.renderReport(spec), "setup");
  H.includes(H.text(block), "Checklist against Current guidance");
  H.includes(H.text(block), "Worked example against Current guidance");
  H.includes(H.text(block), "Current guidance (copy) instructions identical to Current guidance");
  H.equal((block.match(/\bdata-av-diff(?=[\s>])/g) || []).length, 2, "two non-identical texts");
  H.equal(H.text(H.element(H.row(block, "warm tone"), "<mark")), "warm", "worked example change");
  H.excludes(H.text(block), "called identical, but");
});

// ------------------------------------------------------------------ escaping

test("every supplied text in the setup view renders as escaped text", () => {
  const h = F.hostile;
  const A = h("setup-arm-a"), B = h("setup-arm-b"), C1 = h("setup-case");
  const arms = {
    [A]: { executor: h("setup-executor"), model: h("setup-model"), model_spec: h("setup-model-spec"), effort: "low", instructions_sha256: h("setup-digest-a"), instructions_text: `${h("setup-text-a")}\nshared line`, command: h("setup-command"),
      hide: [h("setup-config-entry"), "/etc/b"], watch: [h("setup-tool")], stub_skills: { dir: h("setup-stub-dir"), count: 2 }, [h("setup-key")]: h("setup-key-value"), resources_sha256: h("setup-resources-digest") },
    [B]: { executor: "command", model: "plain", instructions_sha256: "0".repeat(64), instructions_text: `${h("setup-text-b")}\nshared line`, instructions_truncated: true,
      artifact_sha256: h("setup-artifact-digest"), artifact_text: h("setup-artifact-text"), resources: [h("setup-resource-path")] },
    [h("setup-planned")]: { executor: "command" },
  };
  const data = {
    name: "x", run_directory: h("setup-run-directory"),
    plan: {
      arms, judge: { executor: "command", model: h("setup-judge-model"), model_spec: h("setup-judge-spec") },
      scenarios: [{ name: C1, prompt: "Same prompt.", followups: [] }, { name: "plain-variant", prompt: "Same prompt.", followups: [h("setup-followup")] }],
    },
    runs: [A, B].flatMap(arm => [C1, "plain-variant"].map(scenario => ({ job: "j", scenario, arm, repeat: 1, passed: true }))),
  };
  const ctx = V.createContext({ trial: data, arms: [{ id: A, label: h("setup-label"), note: h("setup-note") }, { id: B }] }, { [C1]: h("setup-case-label") });
  const html = V.renderBlock({ type: "setup", title: h("setup-title"), description: h("setup-description"), note: h("setup-block-note"), arms: [A, B, h("setup-unknown")], identical: [[A, B]], baseline: B }, ctx);
  H.equal(F.rawHostileFields(html), [], "raw fields");
  const expected = ["setup-arm-a", "setup-arm-b", "setup-executor", "setup-model", "setup-model-spec", "setup-digest-a", "setup-text-a", "setup-text-b", "setup-command", "setup-config-entry",
    "setup-tool", "setup-stub-dir", "setup-key", "setup-key-value", "setup-resources-digest", "setup-artifact-digest", "setup-artifact-text", "setup-resource-path", "setup-judge-model", "setup-judge-spec",
    "setup-run-directory", "setup-case", "setup-case-label", "setup-followup", "setup-label", "setup-note", "setup-unknown", "setup-title", "setup-description", "setup-block-note"];
  const planned = V.renderBlock({ type: "setup" }, V.createContext({ trial: data }));
  H.equal(F.rawHostileFields(planned), [], "raw fields without a subset");
  H.includes(planned, F.escapedHostile("setup-planned"), "a planned arm's escaped id");
  // Word marks can split a field and a nested JSON string escapes its quotes.
  const joined = html.replace(/<\/?mark\b[^>]*>/g, "").replaceAll("\\&quot;", "&quot;");
  const hidden = expected.filter(f => !joined.includes(F.escapedHostile(f)));
  if (hidden.length) H.fail(`not visible as escaped text: ${hidden.join(", ")}`);
});

test("a non-finite setting is never rendered as a raw number", () => {
  const html = setup(trialWith({ a: { count: Infinity }, b: { count: 3 } }));
  H.excludes(html, "Infinity", "a raw non-finite value");
  H.ok(values(H.row(html, "Count"))[0], "blank count");
});

test("empty arrays and objects are explicit settings", () => {
  const html = setup(trialWith({ a: { list: [], obj: {} }, b: { list: ["x"], obj: { k: 1 } } }));
  for (const key of ["List", "Obj"]) H.ok(values(H.row(html, key))[0], key + " rendered blank");
});

H.report();
