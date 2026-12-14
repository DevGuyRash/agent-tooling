/** Trial behaviours: one run opened whole in the inspector, the runs behind any number, the run ledger's filters,
 * search and pages, and the runs as CSV. The CSV is a public format (runsCsv in PACKAGING.md): its header, column
 * order, labels and number forms do not change. */
import type { RenderContext } from "../model";
import type { TrialReport, TrialRun, TrialScenario } from "../trial-model";
import { costUsd, displayPath, invalidReason, judgeFor, judgeRole, outcomeOf, recordPath, scenarioOf } from "../trial-model";
import { checkState, failureCause, failureDetail, judgeDecides, oneLine } from "../failure";
import type { CheckState } from "../failure";
import { exactSum, fmtExact, fmtInt, fmtSeconds, fmtUsd, isNum, keysIn, numText, outcomeLabel } from "../core";
import type { Outcome } from "../core";
import { copyButton, icon, inline, kn, message, outcomeBadge, outcomeMark, plural, prose } from "../ui";
import { runCard } from "../blocks/frame";
import { LEDGER_PAGE, ledgerColumns, ledgerRow } from "../blocks/trial";
import { announce, decodeOnce, download, esc, qs, qsa, readQuery, toast, copyText, writeQuery } from "./dom";
import type { Inspector } from "./inspector";

const caseName = (ctx: RenderContext, id: string) => ctx.caseLabels[id] || id;
const isObj = (v: unknown): v is Record<string, unknown> => !!v && typeof v === "object" && !Array.isArray(v);
const own = (o: Record<string, unknown>, k: string) => Object.prototype.hasOwnProperty.call(o, k);

// ------------------------------------------------------------------ export

/** One CSV field (RFC 4180). Text that a spreadsheet would run as a formula
 * (starting with =, +, -, @, tab or carriage return) gets a leading apostrophe;
 * numbers and booleans are written as themselves. */
export function csvCell(value: unknown): string {
  let text: string;
  if (value === null || value === undefined) text = "";
  else if (typeof value === "number") text = Number.isFinite(value) ? String(value) : "";
  else if (typeof value === "boolean") text = value ? "true" : "false";
  else {
    if (typeof value === "string") text = value;
    else { try { text = JSON.stringify(value) ?? ""; } catch { text = ""; } }
    if (/^[=+\-@\t\r]/.test(text)) text = "'" + text;
  }
  return /[",\r\n]/.test(text) ? `"${text.replace(/"/g, '""')}"` : text;
}

/** One CSV field from text a view displays: a plain decimal number keeps its exact digits as a number, the empty
 * placeholder is an empty field, and any other text is quoted and guarded as csvCell does. */
export function shownCell(shown: string): string {
  const s = shown.replace(/\s+/g, " ").trim();
  if (!s || s === "\u2014") return "";
  return /^-?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?$/.test(s) ? s : csvCell(s);
}

/** The plan's scenario for a run, read defensively: a plan whose scenarios are not a list has none. */
const planScenario = (data: TrialReport, run: TrialRun): TrialScenario | undefined =>
  (Array.isArray(data.plan?.scenarios) ? data.plan!.scenarios : []).find(s => !!s && s.name === run.scenario);

/** The given runs (indexes into data.runs, in that order) as CSV: one row per
 * run with its outcome, cause, judge, timing and usage, then one column per
 * recorded check. Labels default to the raw ids. */
export function runsCsv(data: TrialReport, indexes?: number[], labels: { arm?: (id: string) => string; case?: (id: string) => string } = {}): string {
  const runs = Array.isArray(data?.runs) ? data.runs : [];
  const picked = (indexes || runs.map((_, i) => i)).filter(i => Number.isInteger(i) && !!runs[i]);
  const checkNames: string[] = [];
  const seen = new Set<string>();
  for (const i of picked) for (const k of keysIn(runs[i].checks && typeof runs[i].checks === "object" ? runs[i].checks! : {})) if (!seen.has(k)) { seen.add(k); checkNames.push(k); }
  const usage = (r: TrialRun, k: string) => { const v = r.usage && typeof r.usage === "object" ? r.usage[k] : undefined; return isNum(v) ? v : null; };
  const head = ["n", "job", "case", "case_label", "arm", "arm_label", "repeat", "outcome", "cause", "invalid_reason", "judge_verdict", "judge_reason",
    "seconds", "output_tokens", "input_tokens", "total_cost_usd", "commands", "record_path", ...checkNames.map(k => `check.${k}`)];
  const lines = [head.map(csvCell).join(",")];
  for (const i of picked) {
    const r = runs[i], o = outcomeOf(r);
    let cause = "";
    try { cause = failureCause(r, planScenario(data, r)).text; } catch { cause = ""; }
    const scenario = String(r.scenario ?? ""), arm = String(r.arm ?? "");
    lines.push([
      i + 1, r.job ?? "", scenario, labels.case ? labels.case(scenario) : scenario, arm, labels.arm ? labels.arm(arm) : arm,
      isNum(r.repeat) ? r.repeat : "", o, cause, o === "invalid" ? (r.invalid_reason || r.status || "") : "",
      r.judge?.verdict ?? "", r.judge?.reason ?? "", isNum(r.seconds) ? r.seconds : "", usage(r, "output_tokens"), usage(r, "input_tokens"),
      costUsd(r) ?? "", isNum(r.commands) ? r.commands : "", recordPath(data, r) ?? "",
      ...checkNames.map(k => r.checks && Object.prototype.hasOwnProperty.call(r.checks, k) ? r.checks[k] : null),
    ].map(csvCell).join(","));
  }
  return lines.join("\r\n") + "\r\n";
}

/** A file name from a trial name: lowercase letters, digits and hyphens. */
export function fileStem(name: unknown): string {
  return String(name || "trial").toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "").slice(0, 60) || "trial";
}

// ------------------------------------------------------------------ one run, whole

/** Every field trial.py writes on a run. Anything else a run carries is listed under "Also recorded", so a newer
 * runtime's fields reach the reader too. */
const RUN_FIELDS = new Set(["job", "scenario", "arm", "repeat", "status", "passed", "valid", "invalid_reason", "checks", "judge", "usage", "commands",
  "seconds", "setup_seconds", "checks_seconds", "judge_seconds", "confined", "artifact_missing", "final_message_excerpt", "mixed_conditions"]);

/** Text short enough to read inline: one line of at most this many characters. */
const INLINE = 120;
const fitsInline = (s: string) => s.length <= INLINE && !/[\r\n]/.test(s);
const json = (v: unknown): string => { try { return JSON.stringify(v, null, 2) ?? String(v); } catch { return String(v); } };

/** A recorded value exactly as written, never cut: true, false and nothing in words, a number with every digit, empty
 * text as empty, short text inline, and long or structured text as a message with its exact source a switch away and a
 * copy of the original. */
function recorded(v: unknown, label: string, title: string): string {
  if (v === true) return '<span class="av-cv av-cv--true">' + outcomeMark("pass") + 'true</span>';
  if (v === false) return '<span class="av-cv av-cv--false">' + outcomeMark("fail") + 'false</span>';
  if (v === undefined || v === null) return '<span class="av-cv av-cv--none av-muted">not recorded</span>';
  if (typeof v === "number") return '<span class="av-cv av-cv--num"><code>' + esc(fmtExact(v)) + '</code></span>';
  if (typeof v === "string") {
    if (!v) return '<span class="av-cv av-cv--empty av-muted">empty text</span>';
    return fitsInline(v) ? '<span class="av-cv av-cv--text"><code>' + esc(v) + '</code></span>' : message(v, { label, title, clamp: 8, cls: "av-cv-msg" });
  }
  const text = json(v);
  return fitsInline(text) ? '<span class="av-cv av-cv--json"><code>' + esc(text) + '</code></span>' : message(text, { label: label + " (JSON)", title, clamp: 8, verbatim: true, cls: "av-cv-msg" });
}

/** One part of the record: a heading and its evidence. */
const part = (cls: string, glyph: string, title: string, body: string) =>
  '<section class="av-rv-part ' + cls + '"><h3 class="av-dim-title">' + icon(glyph) + esc(title) + '</h3>' + body + '</section>';
/** Terms and their recorded values; each value is HTML its caller escaped. */
const facts = (rows: Array<[string, string]>) =>
  rows.length ? '<dl class="av-rv-facts">' + rows.map(([k, v]) => '<div class="av-rv-fact"><dt>' + esc(k) + '</dt><dd>' + v + '</dd></div>').join("") + '</dl>' : "";
const code = (s: unknown) => '<code>' + esc(String(s)) + '</code>';
/** Seconds in words, with the recorded number beside them when the words round it. */
const seconds = (v: number) => { const w = fmtSeconds(v), raw = numText(v) + " s"; return esc(w) + (w === raw ? "" : ' <span class="av-rv-exact av-muted av-num">' + esc(raw) + '</span>'); };
const yesNo = (v: unknown, yes: string, no: string) => v === true ? yes : v === false ? no : '<span class="av-muted">not recorded</span>';

/** A check as this run recorded it, and what it meant for the run's outcome. */
interface CheckRow { name: string; value: unknown; required: boolean; state: CheckState }
function checkRows(r: TrialRun, sc: TrialScenario | undefined): CheckRow[] {
  const checks = isObj(r.checks) ? r.checks : {};
  const required = [...new Set(Array.isArray(sc?.required) ? sc!.required.filter((x): x is string => typeof x === "string") : [])];
  const rows: CheckRow[] = required.map(name => { const value = own(checks, name) ? checks[name] : undefined; return { name, value, required: true, state: checkState(value) }; });
  for (const name of keysIn(checks)) if (!required.includes(name)) rows.push({ name, value: checks[name], required: false, state: checkState(checks[name]) });
  return rows;
}
/** What a check meant: a required check decides a valid run; on an invalid run it decided nothing. */
function checkRole(row: CheckRow, o: Outcome): { words: string; cls: string } {
  if (!row.required) return { words: "recorded", cls: "" };
  if (o === "invalid") return { words: "required · not scored", cls: "" };
  if (row.state === "held") return { words: "required · held", cls: "av-flag--req" };
  const how = row.state === "false" ? "did not hold" : row.state === "missing" ? "not recorded" : "not true";
  return { words: "required · " + how + (o === "pass" ? ", though the run passed" : ""), cls: "av-flag--warn" };
}

/** The opening sentence: what happened to this run, in words that never call an invalid run a failure. A failure's
 * cause in full follows under "Why it failed"; this says only which conditions did not hold. */
function lede(o: Outcome, rows: CheckRow[], decides: boolean, verdict: string): string {
  const req = rows.filter(x => x.required), held = req.filter(x => x.state === "held").length;
  if (o === "invalid") return "No valid result, so this run counts neither as a pass nor as a failure.";
  if (o === "fail") {
    const unmet = req.length - held, said: string[] = [];
    if (unmet) said.push(req.length === 1 ? "its required check did not hold" : unmet + " of " + req.length + " required checks did not hold");
    if (decides && verdict !== "pass") said.push("the judge " + (verdict === "fail" ? "said fail" : verdict ? "said \u201c" + verdict + "\u201d" : "recorded no verdict"));
    return said.length ? "Failed: " + said.join(" and ") + "." : "Failed, with no recorded cause.";
  }
  const parts: string[] = [];
  if (req.length) parts.push(req.length === 1 ? "its required check held" : held === req.length ? "all " + req.length + " required checks held" : held + " of " + req.length + " required checks held");
  if (decides) parts.push(verdict === "pass" ? "the judge said pass" : "the judge's verdict was " + (verdict ? "\u201c" + verdict + "\u201d" : "not recorded"));
  return parts.length ? "Passed: " + parts.join(" and ") + "." : "Passed, as trial.py recorded it.";
}

/** One run, whole: its outcome and why, every check with its full value, the judge, the final message, time and
 * usage, the conditions it ran under, where its native record lives, anything else it carries, and the record itself
 * as JSON. Every value is shown as recorded; nothing is cut. */
export function runView(ctx: RenderContext, i: number, opts: { link?: string } = {}): { kicker: string; title: string; body: string } | null {
  const data = ctx.trial, r = ctx.runs[i];
  if (!data || !r) return null;
  const sc = scenarioOf(data, r.scenario), o = outcomeOf(r) as Outcome;
  const fc = failureCause(r, sc);
  const rows = checkRows(r, sc);
  const decides = judgeDecides(r, sc);
  const verdict = typeof r.judge?.verdict === "string" ? r.judge.verdict : "";
  const where = (what: string) => what + " · run " + fmtInt(i + 1);
  const parts: string[] = [];

  // The head: outcome, arm, case and repeat, the sentence that says what happened, and where the record lives.
  const path = recordPath(data, r);
  parts.push('<header class="av-rv-head"><div class="av-rv-tags">' + outcomeBadge(o) + ctx.arms.tag(r.arm) + '<span class="av-rv-case">' + icon("target") + esc(caseName(ctx, r.scenario)) + '</span>' +
    (isNum(r.repeat) ? '<span class="av-rv-rep av-num">repeat ' + esc(numText(r.repeat)) + '</span>' : "") +
    (opts.link ? copyButton(opts.link, "Copy a link to this run", "av-rv-link") : "") + '</div>' +
    '<p class="av-rv-lede">' + esc(lede(o, rows, decides, verdict)) + '</p>' +
    '<p class="av-rv-path">' + icon("folder") + (path ? code(displayPath(path)) + copyButton(path, "Copy the full record path") : '<span class="av-muted">This run names no job, so its native record cannot be located.</span>') + '</p></header>');

  // Why: a failure's unmet conditions with their recorded values, or why a run has no valid result.
  if (o === "invalid") {
    const reason = oneLine(r.invalid_reason) || (r.status && r.status !== "ok" ? oneLine(r.status) : "");
    const why = invalidReason(reason);
    const extra = reason === "judge-error" && r.judge?.reason ? message(r.judge.reason, { label: "What the judge returned", clamp: 8, title: where("Judge error") })
      : reason === "check-error" && isObj(r.checks) && own(r.checks, "check_error") ? '<p class="av-rv-detail">Recorded as ' + code("check_error") + ': ' + recorded(r.checks.check_error, "check_error", where("check_error")) + '</p>' : "";
    parts.push(part("av-rv-why is-invalid", "slash", "No valid result", '<p class="av-rv-notfail"><b>Not a failure.</b> An invalid run has no result: the report counts it beside the valid runs, never as a pass or a failure.</p>' +
      (reason ? '<p class="av-rv-code">Recorded reason ' + code(reason) + '</p><p>' + inline(why.text) + '</p>' : '<p>No reason was recorded.</p>') + extra +
      (why.remedy ? '<div class="av-rv-remedy">' + icon("info") + prose(why.remedy, "av-prose") + '</div>' : "")));
  } else if (o === "fail") {
    const unmet = rows.filter(x => x.required && x.state !== "held");
    const judged = decides && verdict !== "pass";
    const detail = failureDetail(r, sc);
    const conds = [
      ...unmet.map(x => '<li class="av-rv-cond">' + code(x.name) + ' <span class="av-rv-cond-how">' + (x.state === "false" ? "did not hold" : x.state === "missing" ? "was not recorded" : "was not true") + '</span>' + (x.state === "other" ? ': ' + recorded(x.value, x.name, where(x.name)) : "") + '</li>'),
      ...(judged ? ['<li class="av-rv-cond">' + icon("judge") + 'The judge ' + (verdict ? 'said ' + code(verdict) : 'recorded no verdict') + (r.judge?.reason ? ': <q>' + esc(oneLine(r.judge.reason)) + '</q>' : "") + '</li>'] : []),
    ];
    const raw = detail && isObj(r.checks) && own(r.checks, detail.name) ? r.checks[detail.name] : detail?.value;
    parts.push(part("av-rv-why is-fail", "x", "Why it failed", '<p class="av-rv-cause">' + esc(fc.text || "Failed, with no recorded cause.") + '</p>' +
      (conds.length ? '<ul class="av-rv-conds">' + conds.join("") + '</ul>' : "") +
      (detail ? '<div class="av-rv-detail">Recorded beside it, ' + code(detail.name) + ': ' + recorded(raw, detail.name, where(detail.name)) + '</div>' : "") +
      (r.status && r.status !== "ok" ? '<p class="av-chart-note">The run ended with status ' + code(r.status) + '.</p>' : "")));
  }

  // Checks: unmet first on a failure, then the other required checks, then everything else recorded.
  if (rows.length) {
    const rank = (x: CheckRow) => x.required ? (o === "fail" && x.state !== "held" ? 0 : 1) : 2;
    const sorted = rows.map((x, k) => ({ x, k })).sort((a, b) => rank(a.x) - rank(b.x) || a.k - b.k).map(e => e.x);
    const req = rows.filter(x => x.required), held = req.filter(x => x.state === "held").length, others = rows.length - req.length;
    const sum = (req.length ? (o === "invalid" ? plural(req.length, "required check") + ", not scored" : fmtInt(held) + " of " + plural(req.length, "required check") + " held") : "No required check") + (others ? " · " + fmtInt(others) + " more recorded" : "");
    parts.push(part("av-rv-checks-part", "check", "Checks", '<p class="av-rv-sum av-num">' + esc(sum) + '</p>' +
      (o === "invalid" ? '<p class="av-chart-note">This run has no valid result, so its checks decided nothing.</p>' : "") +
      '<div class="av-table-wrap" tabindex="0" role="region" aria-label="Checks this run recorded"><table class="av-table av-table--mini av-rv-checks"><thead><tr><th scope="col">Check</th><th scope="col">Value</th><th scope="col">Role</th></tr></thead><tbody>' +
      sorted.map(x => { const role = checkRole(x, o); return '<tr class="av-rv-check is-' + x.state + (role.cls === "av-flag--warn" ? " is-unmet" : "") + '"><th scope="row">' + code(x.name) + '</th><td>' + recorded(x.value, x.name, where(x.name)) + '</td><td><span class="av-flag' + (role.cls ? " " + role.cls : "") + '">' + esc(role.words) + '</span></td></tr>'; }).join("") +
      '</tbody></table></div>'));
  } else parts.push(part("av-rv-checks-part", "check", "Checks", '<p class="av-muted">This run recorded no checks' + (o === "invalid" ? ", as runs without a valid result often do." : ".") + '</p>'));

  // The judge: its verdict as written, who judged, whether it decided the pass, and its whole reason.
  const judging = judgeRole(sc);
  if (r.judge || judging !== "none") {
    const j = judgeFor(data, r.arm);
    const who = j ? [j.executor, j.model, j.effort ? j.effort + " effort" : ""].filter((x): x is string => typeof x === "string" && !!x).join(" · ") : "";
    const role = judging === "advisory" ? "Advisory: the plan sets judge_required to false, so the verdict did not decide the pass."
      : !decides ? "Not asked to decide this case." : o === "invalid" ? "Would have decided the pass; this run has no valid result." : "Decided the pass, with any required checks.";
    parts.push(part("av-rv-judge", "judge", "Judge", facts([
      ["Verdict", verdict ? (verdict === "pass" ? outcomeMark("pass") : verdict === "fail" ? outcomeMark("fail") : "") + code(verdict) : '<span class="av-muted">none recorded</span>'],
      ["Judged by", who ? esc(who) : '<span class="av-muted">no judge is named for this arm</span>'],
      ["Role", esc(role)],
    ]) + (r.judge?.reason ? message(r.judge.reason, { label: "The judge\u2019s reason", clamp: 10, title: where("Judge\u2019s reason") }) : "")));
  }

  // The final message, as the record excerpts it: rendered where it is Markdown, its exact text a switch away.
  if (typeof r.final_message_excerpt === "string") parts.push(part("av-rv-final", "quote", "Final message", message(r.final_message_excerpt, { label: "Excerpt as recorded", clamp: 14, outcome: o === "invalid" ? undefined : o, title: where("Final message") })));

  // Time and usage: each recorded phase, in the order they ran, and every usage figure with all its digits.
  const phases = ([["Setup", r.setup_seconds], ["Executor", r.seconds], ["Checks", r.checks_seconds], ["Judging", r.judge_seconds]] as Array<[string, unknown]>).filter((p): p is [string, number] => isNum(p[1]));
  const timeRows: Array<[string, string]> = phases.map(([k, v]) => [k, seconds(v)]);
  if (phases.length > 1) timeRows.push(["Total recorded", seconds(exactSum(phases.map(p => p[1])))]);
  const usageRows: Array<[string, string]> = (isObj(r.usage) ? Object.entries(r.usage) : []).map(([k, v]) => [k.replace(/_/g, " "),
    isNum(v) ? (/usd|cost/i.test(k) ? esc(fmtUsd(v)) + (fmtUsd(v) === "$" + numText(v) ? "" : ' <span class="av-rv-exact av-muted av-num">' + esc(numText(v)) + '</span>') : esc(fmtExact(v))) : recorded(v, k, where(k))]);
  if (isNum(r.commands)) usageRows.push(["Commands run", esc(fmtExact(r.commands))]);
  if (timeRows.length || usageRows.length) parts.push(part("av-rv-cost", "clock", "Time and usage", facts([...timeRows, ...usageRows])));

  // The run: what identifies it and the conditions it ran under, each as recorded.
  const arm = data.plan?.arms && isObj(data.plan.arms) ? data.plan.arms[r.arm] : undefined;
  const ranWith = arm && isObj(arm) ? [arm.executor, arm.model, typeof arm.effort === "string" && arm.effort ? arm.effort + " effort" : ""].filter((x): x is string => typeof x === "string" && !!x).join(" · ") : "";
  const disagrees = (r.valid === true && o === "invalid") || (r.valid === false && o !== "invalid");
  const runRows: Array<[string, string]> = [
    ["Run", esc("#" + fmtInt(i + 1) + " of " + fmtInt(ctx.runs.length))],
    ["Job", r.job ? code(r.job) + copyButton(String(r.job), "Copy the job id") : '<span class="av-muted">not recorded</span>'],
    ["Arm", esc(ctx.arms.label(r.arm)) + (ctx.arms.label(r.arm) !== r.arm ? " " + code(r.arm) : "")],
    ["Case", esc(caseName(ctx, r.scenario)) + (caseName(ctx, r.scenario) !== r.scenario ? " " + code(r.scenario) : "")],
    ...(isNum(r.repeat) ? [["Repeat", esc(numText(r.repeat))] as [string, string]] : []),
    ...(ranWith ? [["Ran with", esc(ranWith)] as [string, string]] : []),
    ["Status", r.status === undefined || r.status === null ? '<span class="av-muted">not recorded</span>' : recorded(r.status, "status", where("status"))],
    ["Valid", yesNo(r.valid, "yes", "no") + (disagrees ? ' <span class="av-flag av-flag--warn">disagrees with its outcome, ' + esc(outcomeLabel[o].toLowerCase()) + '</span>' : "")],
    ...(r.invalid_reason !== undefined && r.invalid_reason !== null ? [["Invalid reason", recorded(r.invalid_reason, "invalid_reason", where("invalid_reason"))] as [string, string]] : []),
    ["Confined", yesNo(r.confined, "yes: the run could not touch anything outside its sandbox", "no")],
    ...(r.artifact_missing !== undefined ? [["Artifact", r.artifact_missing === true ? "missing: the run left no artifact to check" : r.artifact_missing === false ? "present" : recorded(r.artifact_missing, "artifact_missing", where("artifact_missing"))] as [string, string]] : []),
    ...(Array.isArray(r.mixed_conditions) && r.mixed_conditions.length ? [["Mixed conditions", r.mixed_conditions.map(code).join(" ") + ' <span class="av-muted">differ among the runs reported with this one</span>'] as [string, string]] : []),
  ];
  parts.push(part("av-rv-meta", "file", "The run", facts(runRows)));

  // Anything else the run carries, so a field this view does not know is still read.
  const extra = Object.keys(r).filter(k => !RUN_FIELDS.has(k));
  if (extra.length) parts.push(part("av-rv-extra", "layers", "Also recorded", facts(extra.map(k => [k, recorded((r as unknown as Record<string, unknown>)[k], k, where(k))]))));

  // The record itself.
  parts.push('<details class="av-rv-raw"><summary>' + icon("code") + 'The run as recorded (JSON)</summary>' + message(json(r), { label: "Run " + fmtInt(i + 1), clamp: 18, verbatim: true, title: where("Recorded JSON") }) + '</details>');

  return { kicker: "Run " + fmtInt(i + 1) + " of " + fmtInt(ctx.runs.length), title: ctx.arms.label(r.arm) + " \u00b7 " + caseName(ctx, r.scenario) + (isNum(r.repeat) ? " \u00b7 #" + numText(r.repeat) : ""), body: '<article class="av-rv av-rv--' + o + '" data-run="' + i + '" data-outcome="' + o + '">' + parts.join("") + '</article>' };
}

/** The run an address names: run/INDEX (the router's own, counted from 0), run-N (the number a reader sees, counted
 * from 1) or run-JOB (the run's job id, as earlier reports linked runs). Null when it names no run here. */
export function runAt(ctx: RenderContext, path: string | null): number | null {
  if (!path) return null;
  const index = /^run\/(\d+)$/.exec(path);
  if (index) return ctx.runs[Number(index[1])] ? Number(index[1]) : null;
  const named = /^run-(.+)$/.exec(path);
  if (!named) return null;
  const n = /^\d+$/.test(named[1]) ? Number(named[1]) : NaN;
  if (n >= 1 && ctx.runs[n - 1]) return n - 1;
  const job = decodeOnce(named[1]), k = ctx.runs.findIndex(r => !!r && r.job === job);
  return k >= 0 ? k : null;
}

// ------------------------------------------------------------------ the runs behind a number

export interface RunGroup { label: string; runs: number[] }
export function parseRunTrace(ctx: RenderContext, raw: string): RunGroup[] {
  return raw.split("|").map(part => {
    const f: Record<string, string[]> = {};
    for (const kv of part.split("&")) { const eq = kv.indexOf("="); if (eq <= 0) continue; const k = kv.slice(0, eq), v = decodeOnce(kv.slice(eq + 1)); (f[k] = f[k] || []).push(v); }
    const runs: number[] = [];
    if (f.run) for (const x of f.run) { const i = Number(x); if (Number.isInteger(i) && ctx.runs[i]) runs.push(i); }
    else ctx.runs.forEach((r, i) => { if (!r) return; if (f.arm && !f.arm.includes(r.arm)) return; if (f.case && !f.case.includes(r.scenario)) return; if (f.outcome && !f.outcome.includes(outcomeOf(r))) return; runs.push(i); });
    return { label: f.as ? f.as[0] : "", runs };
  });
}

export function traceView(ctx: RenderContext, groups: RunGroup[], title: string): { kicker: string; title: string; body: string; order: number[] } {
  const order: number[] = [];
  const body = groups.map(g => {
    const rs = g.runs.map(i => ctx.runs[i]);
    const pass = rs.filter(r => r.passed === true).length, valid = rs.filter(r => r.passed === true || r.passed === false).length, inv = rs.length - valid;
    order.push(...g.runs);
    const rank = (o: string) => (o === "fail" ? 0 : o === "invalid" ? 1 : 2);
    const sorted = g.runs.slice().sort((a, b) => rank(outcomeOf(ctx.runs[a])) - rank(outcomeOf(ctx.runs[b])) || a - b);
    const card = (i: number) => { const why = failureCause(ctx.runs[i], scenarioOf(ctx.trial, ctx.runs[i].scenario)).text; return runCard(ctx, ctx.runs[i], why ? [["", why.slice(0, 160)]] : []); };
    return '<section class="av-trace-group">' + (g.label ? '<p class="av-dim-title">' + esc(g.label) + '</p>' : "") + '<p class="av-trace-sum">' + (valid ? '<b class="av-num">' + kn(pass, valid) + '</b> valid runs passed' : "No valid run") + (inv ? ' \u00b7 <span class="av-inv-count">' + plural(inv, "invalid run") + ', counted apart from the results</span>' : "") + '</p><div class="av-trace-list">' +
      sorted.slice(0, 600).map(card).join("") + (sorted.length > 600 ? '<p class="av-chart-note">The first 600 of ' + fmtInt(sorted.length) + ' runs; the ledger lists them all.</p>' : "") + '</div></section>';
  }).join("");
  return { kicker: "The runs behind this", title, body: '<div class="av-trace">' + body + '</div>', order };
}

// ------------------------------------------------------------------ ledger

interface LedgerState { o: string; arm: string; case: string; q: string; sort: string; dir: "asc" | "desc" }
const EMPTY: LedgerState = { o: "", arm: "", case: "", q: "", sort: "", dir: "asc" };
const OUTCOMES = ["pass", "fail", "invalid"];
/** Words a reader may use for an outcome in a search. */
const OUTCOME_WORDS: Record<string, string> = { pass: "pass", passed: "pass", fail: "fail", failed: "fail", failure: "fail", invalid: "invalid" };

/** One part of a ledger search. Words and "quoted phrases" match anywhere in a run's evidence; field:value narrows to
 * one field (outcome, arm, case, judge, status, job, run, or any check by name); a leading minus excludes. */
interface Term { neg: boolean; field: string; value: string }
function terms(q: string, fields: Set<string>): Term[] {
  const out: Term[] = [];
  const re = /(-(?=[^\s\d]))?(?:([^\s:"]+):(?=\S))?(?:"([^"]*)"?|(\S+))/g;
  for (let m = re.exec(q); m; m = re.exec(q)) {
    if (!m[0]) { re.lastIndex++; continue; }
    const key = (m[2] || "").toLowerCase(), value = (m[3] ?? m[4] ?? "").toLowerCase();
    if (key && fields.has(key)) out.push({ neg: !!m[1], field: key, value });
    else { const whole = (m[2] ? m[2] + ":" : "") + (m[3] ?? m[4] ?? ""); if (whole) out.push({ neg: !!m[1], field: "", value: whole.toLowerCase() }); }
  }
  return out;
}
const valueText = (v: unknown): string => v === undefined || v === null ? "" : typeof v === "string" ? v : json(v);

export class Ledger {
  private state: LedgerState = { ...EMPTY };
  private shown = 0;
  private list: number[] = [];
  private cols: ReturnType<typeof ledgerColumns>;
  private more: HTMLButtonElement;
  private io: IntersectionObserver | null = null;
  private search: Map<number, string> = new Map();
  /** Check names across the runs, lowercased, each with the names as recorded. */
  private checks = new Map<string, string[]>();
  constructor(readonly el: HTMLElement, private ctx: RenderContext, private root: HTMLElement, private onState: (q: string) => void) {
    this.cols = ledgerColumns(ctx);
    for (const r of ctx.runs) if (r && isObj(r.checks)) for (const k of keysIn(r.checks)) { const lk = k.toLowerCase(), names = this.checks.get(lk) || []; if (!names.includes(k)) names.push(k); this.checks.set(lk, names); }
    const doc = el.ownerDocument;
    this.more = doc.createElement("button");
    this.more.type = "button"; this.more.className = "av-btn av-btn--ghost av-ledger-more"; this.more.hidden = true;
    qs(el, "[data-av-ledger-scroll]")!.after(this.more);
    qsa(el, ".av-nojs-note").forEach(n => n.remove());
    const box = qs<HTMLInputElement>(el, "[data-av-filter=q]");
    if (box && !box.title) box.title = "Words and \u201cquoted phrases\u201d match anything a run recorded: its cause, checks and their values, judge, status, output, job and record path. Narrow with field:value (outcome:invalid, judge:fail, status:timeout, or a check by name, such as within_budget:false); a leading minus excludes.";
    this.more.addEventListener("click", () => this.page());
    const W = doc.defaultView as (Window & typeof globalThis) | null;
    if (W && "IntersectionObserver" in W) { this.io = new W.IntersectionObserver(es => { if (es.some(e => e.isIntersecting) && !this.more.hidden) this.page(); }, { rootMargin: "400px 0px" }); this.io.observe(this.more); }
    el.addEventListener("click", ev => {
      const t = ev.target as Element;
      const seg = t.closest<HTMLElement>("[data-av-filter-o]");
      if (seg) { this.set({ o: seg.dataset.avFilterO || "" }); return; }
      const sort = t.closest<HTMLElement>("[data-av-sort]");
      if (sort) { const id = sort.dataset.avSort || ""; this.set({ sort: id, dir: this.state.sort === id && this.state.dir === "asc" ? "desc" : "asc" }); return; }
      if (t.closest("[data-av-csv]")) this.csv();
      if (t.closest("[data-av-csv-copy]")) this.csv(true);
      if (t.closest("[data-av-ledger-clear]")) { this.set({ o: "", arm: "", case: "", q: "" }); qs<HTMLElement>(el, "[data-av-filter=q]")?.focus(); }
      const row = t.closest<HTMLElement>("tr[data-av-run]"); if (row) this.rove(row);
    });
    el.addEventListener("focusin", ev => { const row = (ev.target as Element).closest<HTMLElement>("tr[data-av-run]"); if (row) this.rove(row); });
    el.addEventListener("input", ev => { const t = ev.target as HTMLInputElement; if (t.matches("[data-av-filter=q]")) this.set({ q: t.value }); });
    el.addEventListener("change", ev => { const t = ev.target as HTMLSelectElement; if (t.matches("select[data-av-filter]")) this.set({ [t.dataset.avFilter as "arm" | "case"]: t.value } as Partial<LedgerState>); });
    el.addEventListener("keydown", ev => this.keys(ev as KeyboardEvent));
    this.apply();
  }
  /** The state as an address query (outcome=fail&arm=…&case=…&q=…, then any sort), empty when nothing is filtered. */
  query(): string {
    const s = this.state;
    return writeQuery([["outcome", s.o], ["arm", s.arm], ["case", s.case], ["q", s.q], ["sort", s.sort], ["dir", s.sort && s.dir === "desc" ? "desc" : ""]]);
  }
  /** A state from an address. A value this ledger cannot show (an outcome, arm, case or column it does not have) is
   * dropped rather than kept as a filter no control displays. */
  fromQuery(q: string): void {
    const p = readQuery(q), get = (k: string) => p.get(k) || "";
    const s: LedgerState = { o: get("outcome") || get("o"), arm: get("arm"), case: get("case"), q: get("q"), sort: get("sort"), dir: get("dir") === "desc" ? "desc" : "asc" };
    if (!OUTCOMES.includes(s.o)) s.o = "";
    if (s.arm && !this.ctx.runs.some(r => r && r.arm === s.arm)) s.arm = "";
    if (s.case && !this.ctx.runs.some(r => r && r.scenario === s.case)) s.case = "";
    if (!this.cols.some(c => c.id === s.sort)) s.sort = "";
    if (s.dir !== "desc") s.dir = "asc";
    this.state = s; this.sync(); this.apply();
  }
  visible(): number[] { return this.list.slice(); }
  private set(p: Partial<LedgerState>): void { this.state = { ...this.state, ...p }; this.sync(); this.apply(); this.onState(this.query()); }
  private sync(): void {
    qsa<HTMLButtonElement>(this.el, "[data-av-filter-o]").forEach(b => b.setAttribute("aria-pressed", String((b.dataset.avFilterO || "") === this.state.o)));
    qsa<HTMLSelectElement>(this.el, "select[data-av-filter]").forEach(s => { const v = this.state[s.dataset.avFilter as "arm" | "case"] || ""; if (s.value !== v) s.value = v; });
    const q = qs<HTMLInputElement>(this.el, "[data-av-filter=q]"); if (q && q.value !== this.state.q) q.value = this.state.q;
    const clear = qs<HTMLElement>(this.el, "[data-av-ledger-clear]"); if (clear) clear.hidden = !(this.state.o || this.state.arm || this.state.case || this.state.q);
    qsa<HTMLElement>(this.el, "th[data-col]").forEach(th => th.setAttribute("aria-sort", th.dataset.col === this.state.sort ? (this.state.dir === "asc" ? "ascending" : "descending") : "none"));
  }
  /** Everything a run recorded, as one lowercase text a search reads. */
  private text(i: number): string {
    let s = this.search.get(i);
    if (s === undefined) {
      const r = this.ctx.runs[i], o = outcomeOf(r), path = this.ctx.trial ? recordPath(this.ctx.trial, r) : null;
      const checks = isObj(r.checks) ? Object.entries(r.checks).map(([k, v]) => k + " " + k + ":" + valueText(v)) : [];
      s = ["#" + (i + 1), "run " + (i + 1), this.ctx.arms.label(r.arm), r.arm, caseName(this.ctx, r.scenario), r.scenario, outcomeLabel[o], o,
        failureCause(r, scenarioOf(this.ctx.trial, r.scenario)).text, valueText(r.final_message_excerpt), valueText(r.judge?.verdict), valueText(r.judge?.reason),
        valueText(r.invalid_reason), valueText(r.status), valueText(r.job), path || "", ...checks].join(" \u0001 ").toLowerCase();
      this.search.set(i, s);
    }
    return s;
  }
  /** Whether a run meets one search term. */
  private meets(i: number, t: Term): boolean {
    const r = this.ctx.runs[i], has = (x: unknown) => valueText(x).toLowerCase().includes(t.value);
    switch (t.field) {
      case "": return this.text(i).includes(t.value);
      case "outcome": case "is": return outcomeOf(r) === (OUTCOME_WORDS[t.value] || t.value);
      case "arm": return has(r.arm) || has(this.ctx.arms.label(r.arm));
      case "case": return has(r.scenario) || has(caseName(this.ctx, r.scenario));
      case "judge": case "verdict": return t.value === "none" ? !r.judge?.verdict : has(r.judge?.verdict);
      case "status": return has(r.status) || has(r.invalid_reason);
      case "job": return has(r.job);
      case "run": return String(i + 1) === t.value.replace(/^#/, "");
      default: {
        const names = this.checks.get(t.field) || [], checks = isObj(r.checks) ? r.checks : {};
        const present = names.filter(n => own(checks, n));
        if (["none", "missing", "unrecorded"].includes(t.value)) return !present.some(n => checks[n] !== null && checks[n] !== undefined);
        return present.some(n => { const v = valueText(checks[n]).toLowerCase(); return t.value === "true" || t.value === "false" ? v === t.value : v.includes(t.value); });
      }
    }
  }
  private apply(): void {
    const { o, arm, q } = this.state, c = this.state.case;
    const want = terms(q, new Set(["outcome", "is", "arm", "case", "judge", "verdict", "status", "job", "run", ...this.checks.keys()]));
    let list = this.ctx.runs.map((_, i) => i).filter(i => { const r = this.ctx.runs[i]; return !!r && (!o || outcomeOf(r) === o) && (!arm || r.arm === arm) && (!c || r.scenario === c) && want.every(t => this.meets(i, t) !== t.neg); });
    const col = this.cols.find(x => x.id === this.state.sort);
    if (col) {
      const dir = this.state.dir === "desc" ? -1 : 1;
      const val = (i: number) => col.get(this.ctx.runs[i]);
      list = list.slice().sort((a, b) => { const x = val(a), y = val(b); if (x === null && y === null) return a - b; if (x === null) return 1; if (y === null) return -1; const d = typeof x === "number" && typeof y === "number" ? x - y : String(x).localeCompare(String(y), undefined, { numeric: true }); return d * dir || a - b; });
    }
    this.list = list;
    this.shown = 0;
    qs(this.el, "[data-av-ledger-body]")!.innerHTML = "";
    this.stop = null;
    this.page();
    const first = qs<HTMLElement>(this.el, "tr[data-av-run]");
    if (first) this.rove(first);
    const total = this.ctx.runs.filter(Boolean).length;
    qs(this.el, "[data-av-ledger-count]")!.textContent = list.length === total ? plural(total, "run") : fmtInt(list.length) + " of " + plural(total, "run");
    (qs<HTMLElement>(this.el, "[data-av-ledger-empty]")!).hidden = list.length > 0;
  }
  private page(all = false): void {
    const body = qs(this.el, "[data-av-ledger-body]")!;
    const next = all ? this.list.length : Math.min(this.list.length, this.shown + LEDGER_PAGE);
    if (next > this.shown) body.insertAdjacentHTML("beforeend", this.list.slice(this.shown, next).map(i => ledgerRow(this.ctx, this.ctx.runs[i], this.cols)).join(""));
    this.shown = next;
    const left = this.list.length - this.shown;
    this.more.hidden = left <= 0;
    this.more.textContent = left > 0 ? "Show " + fmtInt(Math.min(LEDGER_PAGE, left)) + " more of " + fmtInt(left) : "";
  }
  /** Before printing: every run, unfiltered, so the paper copy is complete. */
  printAll(): () => void {
    const saved = { ...this.state };
    this.state = { ...EMPTY }; this.apply(); this.page(true);
    return () => { this.state = saved; this.sync(); this.apply(); };
  }
  /** The rows in view, filtered and sorted as shown, every one of them (not only the page drawn so far), as CSV. A
   * byte-order mark leads the file so spreadsheets read its text as UTF-8. */
  private csv(copy = false): void {
    const data = this.ctx.trial;
    if (!data) return;
    const name = fileStem(data.name) + "-runs.csv";
    const text = runsCsv(data, this.list, { arm: id => this.ctx.arms.label(id), case: id => caseName(this.ctx, id) });
    const total = this.ctx.runs.filter(Boolean).length, n = this.list.length;
    const what = n === total ? "all " + plural(n, "run") : fmtInt(n) + " of " + plural(total, "run") + ", as filtered";
    if (copy) { void copyText(this.el.ownerDocument, text).then(ok => toast(this.root, ok ? "Copied the CSV of " + what : "This browser blocked the clipboard. Use Download CSV, or the data embedded in this file as JSON.", ok ? "ok" : "warn")); return; }
    if (download(this.el.ownerDocument, name, "\ufeff" + text, "text/csv;charset=utf-8")) toast(this.root, "Saved " + name + ": " + what);
    else void copyText(this.el.ownerDocument, text).then(ok => toast(this.root, ok ? "This browser blocked the download, so the CSV of " + what + " was copied to the clipboard. The full data is also embedded in this file as JSON." : "This browser blocked the download and the clipboard. The full data is embedded in this file as JSON (the av-trial script).", "warn"));
  }
  /** The rows are one tab stop: the row last reached keeps it. */
  private stop: HTMLElement | null = null;
  private rove(row: HTMLElement): void {
    if (this.stop === row) return;
    if (this.stop) this.stop.tabIndex = -1;
    row.tabIndex = 0;
    this.stop = row;
  }
  private keys(ev: KeyboardEvent): void {
    const row = (ev.target as Element).closest<HTMLElement>("tr[data-av-run]");
    if (!row) { if ((ev.key === "ArrowDown") && (ev.target as Element).matches("[data-av-ledger-scroll]")) { (this.stop || qs<HTMLElement>(this.el, "tr[data-av-run]"))?.focus(); ev.preventDefault(); } return; }
    const body = row.parentElement!;
    if (ev.key === "End" && this.shown < this.list.length) this.page(true);
    const to = ev.key === "ArrowDown" ? row.nextElementSibling : ev.key === "ArrowUp" ? row.previousElementSibling
      : ev.key === "Home" ? body.firstElementChild : ev.key === "End" ? body.lastElementChild : null;
    if (to instanceof HTMLElement) { this.rove(to); to.focus(); ev.preventDefault(); }
    else if ((ev.key === "Enter" || ev.key === " ") && ev.target === row) { row.click(); ev.preventDefault(); }
  }
  cleanup(): void { this.io?.disconnect(); this.more.remove(); }
  announce(): void { announce(this.root, qs(this.el, "[data-av-ledger-count]")!.textContent || ""); }
}

/** Open run i in the inspector, stepping through order (or every run) with Previous and Next. link gives the address
 * a reader can copy for a run. */
export function openRun(ins: Inspector, ctx: RenderContext, i: number, order: number[] | null, opts: { push?: boolean; invoker?: HTMLElement | null; onNav?: (i: number) => void; onClose?: () => void; link?: (i: number) => string } = {}): boolean {
  const view = runView(ctx, i, { link: opts.link?.(i) });
  if (!view) return false;
  const seq = order && order.includes(i) ? order : ctx.runs.map((_, k) => k);
  const go = (j: number) => { opts.onNav?.(j); const v2 = runView(ctx, j, { link: opts.link?.(j) }); if (!v2) return; ins.show(build(j, v2), { replace: true }); };
  const build = (k: number, v: { kicker: string; title: string; body: string }) => { const p = seq.indexOf(k); return { ...v, key: "run/" + k, onClose: opts.onClose, nav: { prev: p > 0 ? () => go(seq[p - 1]) : undefined, next: p < seq.length - 1 ? () => go(seq[p + 1]) : undefined, label: (p + 1) + " / " + seq.length } }; };
  ins.show(build(i, view), { push: opts.push, invoker: opts.invoker });
  return true;
}
