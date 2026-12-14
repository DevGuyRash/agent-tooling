/** Why runs failed, one group per pass condition that did not hold: each required check, and the deciding judge. A run
 * that missed several conditions appears under each, so every group keeps its own denominator (the valid runs that
 * condition applied to) and says how far it overlaps the others. Invalid runs are not failures: they are counted beside,
 * by recorded reason. Most frequent condition first; failures no condition explains come last. */
import type { RenderContext } from "../model";
import type { TrialRun, TrialScenario } from "../trial-model";
import { invalidReason, scenarioOf, selection, trialAxes } from "../trial-model";
import { clip, failedConditions, failureCause, failureDetail, judgeDecides, oneLine, plainText } from "../failure";
import type { CheckState } from "../failure";
import { esc, fmtInt } from "../core";
import { frame, empty } from "./frame";
import type { FrameInput } from "./frame";
import { icon, listWords, meter, outcomeMark, plural, tipAttr, traceRuns } from "../ui";
import { caseName, runsOf, trialOf } from "./common";
import { caseAnchor } from "./cases";

export interface FailuresInput extends FrameInput { cases?: string[]; arms?: string[]; by?: "cause" | "case"; reasons?: number }

/** One pass condition that did not hold: its failed runs, and the valid runs it applied to. */
interface Condition { key: string; kind: "check" | "judge" | "none"; check?: string; runs: TrialRun[]; eligible: TrialRun[]; states: Map<string, number> }

/** Quotes shown beyond `reasons` on request, at most. */
const MORE_QUOTES = 60;
/** Run marks drawn beside one quote; the group's link opens every run. */
const MARKS_PER_QUOTE = 24;
const STATE_WORDS: Record<Exclude<CheckState, "held">, string> = { false: "false", missing: "not recorded", other: "another value than true" };

const isValid = (r: TrialRun) => r.passed === true || r.passed === false;
const repeatOf = (r: TrialRun) => typeof r.repeat === "number" && Number.isFinite(r.repeat) ? String(r.repeat) : "unknown";

/** The pass conditions behind a set of failed runs, each with its eligible valid runs: those of cases that require the
 * check, or whose judge decides. */
function conditionsOf(failed: TrialRun[], valid: TrialRun[], scenario: (r: TrialRun) => TrialScenario | undefined): Condition[] {
  const groups = new Map<string, Condition>();
  const get = (key: string, kind: Condition["kind"], check: string | undefined, applies: (r: TrialRun) => boolean) => {
    let g = groups.get(key);
    if (!g) { g = { key, kind, check, runs: [], eligible: valid.filter(applies), states: new Map() }; groups.set(key, g); }
    return g;
  };
  for (const r of failed) {
    const sc = scenario(r), cond = failedConditions(r, sc);
    for (const u of cond.checks) {
      const g = get("check:" + u.name, "check", u.name, v => (scenario(v)?.required || []).includes(u.name));
      g.runs.push(r); g.states.set(u.state, (g.states.get(u.state) || 0) + 1);
    }
    if (cond.judge) {
      const g = get("judge", "judge", undefined, v => judgeDecides(v, scenario(v)));
      g.runs.push(r);
      const v = oneLine(r.judge?.verdict) || "none";
      g.states.set(v, (g.states.get(v) || 0) + 1);
    }
    if (!cond.checks.length && !cond.judge) get("none", "none", undefined, () => true).runs.push(r);
  }
  return [...groups.values()].sort((a, b) => Number(a.kind === "none") - Number(b.kind === "none") || b.runs.length - a.runs.length || (a.key < b.key ? -1 : a.key > b.key ? 1 : 0));
}

export function failures(input: FailuresInput, ctx: RenderContext): string {
  input = input || {};
  const data = trialOf(ctx);
  if (!data) return frame("failures", input, empty("This view needs the trial's runs."));
  const axes = trialAxes(data);
  const armSel = selection(input.arms, axes.arms), caseSel = selection(input.cases, axes.cases);
  const arms = armSel.ids, cases = caseSel.ids;
  const unknown = (armSel.unknown.length ? '<p class="av-chart-note">' + icon("alert") + 'Not arms of this trial, so left out: ' + listWords(armSel.unknown.map(a => '<code>' + esc(a) + '</code>')) + '.</p>' : "") +
    (caseSel.unknown.length ? '<p class="av-chart-note">' + icon("alert") + 'Not cases of this trial, so left out: ' + listWords(caseSel.unknown.map(c => '<code>' + esc(c) + '</code>')) + '.</p>' : "");
  if (!arms.length || !cases.length) return frame("failures", input, empty("None of the " + (!arms.length ? "arms" : "cases") + " this view names ran in this trial, so it shows no runs.") + unknown);
  const scenario = (r: TrialRun) => scenarioOf(data, r.scenario);
  const runs = runsOf(ctx, arms, cases);
  const validRuns = runs.filter(isValid), failed = runs.filter(r => r.passed === false);
  const invalid = runs.filter(r => !isValid(r));
  if (!failed.length) return unknown ? frame("failures", input, empty(validRuns.length ? "No valid run failed." : "No valid run to judge.") + unknown) : "";
  const reasons = typeof input.reasons === "number" && Number.isFinite(input.reasons) && input.reasons >= 0 ? Math.floor(input.reasons) : 1;
  const multiArm = arms.length > 1;
  const caseWords = (ids: string[]) => listWords(ids.map(c => esc(caseName(ctx, c))));

  // Invalid runs by recorded reason: beside the failures, never among them.
  const codes = new Map<string, number>();
  for (const r of invalid) { const c = oneLine(r.invalid_reason) || (r.status && r.status !== "ok" ? oneLine(r.status) : ""); codes.set(c, (codes.get(c) || 0) + 1); }
  const invalidNote = invalid.length ? ' <span class="av-fail-invalid">' + plural(invalid.length, "invalid run") + ' had no valid result and ' + (invalid.length === 1 ? "is not counted as a failure" : "are not counted as failures") + ': ' +
    [...codes].sort((a, b) => b[1] - a[1]).map(([c, n]) => '<span class="av-fail-code"' + (c ? tipAttr(plainText(invalidReason(c).text)) + '><code>' + esc(c) + '</code>' : '>no reason recorded') + ' <b class="av-num">' + fmtInt(n) + '</b></span>').join(", ") + '.</span>' : "";

  /** A failed run's mark: what failed and why, for every reader. */
  const mark = (r: TrialRun) => {
    const i = ctx.runIndex.get(r), why = failureCause(r, scenario(r)).text;
    const who = ctx.arms.label(r.arm) + ", " + caseName(ctx, r.scenario) + ", repeat " + repeatOf(r);
    return '<button type="button" class="av-rd av-rd--fail"' + (i !== undefined ? ' data-av-run="' + i + '"' : "") + ' aria-label="' + esc("Open run: " + who + ". Failed: " + why) + '"' +
      tipAttr(ctx.arms.label(r.arm) + " · " + caseName(ctx, r.scenario) + " · #" + (repeatOf(r) === "unknown" ? "?" : repeatOf(r)) + " — Failed: " + why) + '>' + outcomeMark("fail") + '</button>';
  };
  const marks = (rs: TrialRun[], max: number) => rs.slice(0, max).map(mark).join("") + (rs.length > max ? '<span class="av-more av-num">+' + fmtInt(rs.length - max) + '</span>' : "");

  /** The words recorded about a run under one condition, or "" when none were. */
  const reasonOf = (g: Condition, r: TrialRun): string => {
    if (g.kind === "judge") return oneLine(r.judge?.reason);
    if (g.kind === "none") return failureCause(r, scenario(r)).text;
    const d = failureDetail(r, scenario(r), g.check);
    return d ? d.name + ": " + d.value : "";
  };
  /** Quotes of a condition's runs, the same words once with every run that recorded them: the first `reasons` shown,
   * up to MORE_QUOTES more on request, and the rest reachable through their marks and the group's link. */
  const quotes = (g: Condition, rs: TrialRun[]) => {
    const by = new Map<string, TrialRun[]>();
    for (const r of rs) { const t = clip(reasonOf(g, r), 240); by.set(t, [...(by.get(t) || []), r]); }
    const said = [...by].filter(([t]) => t).sort((a, b) => b[1].length - a[1].length);
    const silent = by.get("") || [];
    const none = g.kind === "judge" ? "The judge gave no reason." : "Nothing beyond the check was recorded.";
    const items = [...said.map(([t, xs]) => '<li><q class="av-fail-q">' + esc(t) + '</q><span class="av-fail-ex-runs">' + (xs.length > 1 ? '<span class="av-num av-muted">' + fmtInt(xs.length) + '×</span>' : "") + marks(xs, MARKS_PER_QUOTE) + '</span></li>'),
      ...(silent.length ? ['<li class="is-silent"><span class="av-muted">' + esc(none) + '</span><span class="av-fail-ex-runs">' + (silent.length > 1 ? '<span class="av-num av-muted">' + fmtInt(silent.length) + '×</span>' : "") + marks(silent, MARKS_PER_QUOTE) + '</span></li>'] : [])];
    const shown = items.slice(0, reasons), more = items.slice(reasons, reasons + MORE_QUOTES), rest = items.length - shown.length - more.length;
    const restRuns = [...said.map(x => x[1]), ...(silent.length ? [silent] : [])].slice(reasons + MORE_QUOTES).flat();
    return (shown.length ? '<ul class="av-fail-ex">' + shown.join("") + '</ul>' : "") +
      (more.length ? '<details class="av-fail-more"><summary>' + plural(items.length - shown.length, shown.length ? "more reason" : "reason") + '</summary><ul class="av-fail-ex">' + more.join("") + '</ul>' +
        (rest ? '<p class="av-chart-note">' + plural(rest, "more reason") + ' not quoted here; their runs: <span class="av-fail-ex-runs">' + marks(restRuns, MORE_QUOTES) + '</span></p>' : "") + '</details>' : "");
  };
  /** Each arm's failed runs of a condition out of the valid runs it applied to; only beside several arms. */
  const armSplit = (rs: TrialRun[], eligible: TrialRun[]) => multiArm ? '<ul class="av-fail-arms">' + arms.map(a => {
    const k = rs.filter(r => r.arm === a).length, n = eligible.filter(r => r.arm === a).length;
    return '<li class="av-fail-arm" data-arm="' + esc(a) + '" style="--c:' + ctx.arms.color(a) + '">' + ctx.arms.tag(a) + (n ? meter(k, n, "fail") : "") + '<span class="av-num">' + (n ? fmtInt(k) + " of " + fmtInt(n) : "no valid runs") + '</span></li>';
  }).join("") + '</ul>' : "";
  const titleOf = (g: Condition, plain = false) => {
    if (g.kind === "check") return "Required check " + (plain ? g.check! : '<code>' + esc(g.check!) + '</code>') + " did not hold";
    if (g.kind === "judge") return (plain ? "" : icon("judge")) + ([...g.states.keys()].every(v => v === "fail") ? "The judge said fail" : "The judge did not pass it");
    return "Failed with no recorded cause";
  };
  const conditionWord = (g: Condition) => g.kind === "check" ? '<code>' + esc(g.check!) + '</code>' : g.kind === "judge" ? "the judge" : "no recorded cause";
  const stateWords = (g: Condition) => {
    if ([...g.states.keys()].every(s => s === (g.kind === "check" ? "false" : "fail"))) return "";
    const parts = [...g.states].sort((a, b) => b[1] - a[1]).map(([s, n], i) => (g.kind === "check" ? STATE_WORDS[s as Exclude<CheckState, "held">] || s : s === "none" ? "no verdict" : s === "fail" ? "fail" : "“" + s + "”") + " in " + (i === 0 ? plural(n, "run") : fmtInt(n)));
    return parts.length ? '<p class="av-fail-states">' + esc((g.kind === "check" ? "It was " : "The verdict was ") + parts.join(", ") + ".") + '</p>' : "";
  };
  const conds = conditionsOf(failed, validRuns, scenario);
  const ids = new Map(conds.map(g => [g.key, ctx.uid((typeof input.id === "string" ? input.id : "failures") + "-" + (g.check || g.kind))]));

  if (input.by === "case") {
    const order = caseSel.asked ? cases : cases.slice().sort((a, b) => failed.filter(r => r.scenario === b).length - failed.filter(r => r.scenario === a).length || cases.indexOf(a) - cases.indexOf(b));
    const withFailures = order.filter(c => failed.some(r => r.scenario === c));
    const clean = order.filter(c => !failed.some(r => r.scenario === c) && validRuns.some(r => r.scenario === c));
    const noValid = order.filter(c => !validRuns.some(r => r.scenario === c));
    const items = withFailures.map(c => {
      const rs = failed.filter(r => r.scenario === c), vs = validRuns.filter(r => r.scenario === c);
      const sub = conditionsOf(rs, vs, scenario);
      return '<li class="av-fail">' +
        '<div class="av-fail-n"><b class="av-num" data-av-count="' + rs.length + '">' + fmtInt(rs.length) + '</b><span>of ' + fmtInt(vs.length) + ' valid</span></div>' +
        '<div class="av-fail-main"><h4 class="av-fail-title"><a href="#' + esc(caseAnchor(c)) + '" data-av-case-link>' + esc(caseName(ctx, c)) + '</a></h4>' + armSplit(rs, vs) +
        '<ul class="av-fail-causes">' + sub.map(g => '<li><p class="av-fail-cause"><span class="av-cause-n av-num">' + fmtInt(g.runs.length) + '×</span><span class="av-cause-text">' + titleOf(g) + '</span>' +
          (g.kind !== "none" ? ' <span class="av-muted av-num">of ' + fmtInt(g.eligible.length) + ' valid</span>' : "") + '</p>' + stateWords(g) + quotes(g, g.runs) + '</li>').join("") + '</ul>' +
        '<button type="button" class="av-btn av-btn--ghost av-btn--sm"' + traceRuns({ run: rs.map(r => ctx.runIndex.get(r)).filter((i): i is number => i !== undefined) }, "Failed runs: " + caseName(ctx, c)) + '>' + icon("list") + 'Open ' + (rs.length === 1 ? "the failed run" : "all " + fmtInt(rs.length) + " failed runs") + '</button></div></li>';
    }).join("");
    const intro = '<p class="av-fail-intro"><b class="av-num">' + fmtInt(failed.length) + '</b> of ' + fmtInt(validRuns.length) + ' valid runs failed' + (cases.length > 1 ? " in " + fmtInt(withFailures.length) + " of " + plural(cases.length, "case") : "") + '.' + invalidNote + '</p>';
    const tail = (clean.length ? '<p class="av-chart-note">' + icon("check") + 'No failed run in ' + caseWords(clean) + '.</p>' : "") + (noValid.length ? '<p class="av-chart-note">No valid run in ' + caseWords(noValid) + '.</p>' : "");
    return frame("failures", input, intro + '<ol class="av-fail-list">' + items + '</ol>' + tail + '<p class="av-chart-note">' + icon("sort") + (caseSel.asked ? "Cases in the order given." : "Cases with the most failed runs first.") + ' A run that missed several conditions is listed under each.</p>' + unknown);
  }

  const counted = conds.reduce((s, g) => s + g.runs.length, 0);
  const failedCases = cases.filter(c => failed.some(r => r.scenario === c));
  const intro = '<p class="av-fail-intro"><b class="av-num">' + fmtInt(failed.length) + '</b> of ' + fmtInt(validRuns.length) + ' valid runs failed' + (cases.length > 1 ? " across " + fmtInt(failedCases.length) + " of " + plural(cases.length, "case") : "") +
    ', for ' + plural(conds.length, "cause") + '.' + (counted > failed.length ? ' A run can fail for more than one cause and is counted under each, so the causes hold ' + fmtInt(counted) + ' runs between them.' : "") + invalidNote + '</p>';
  const index = conds.length >= 3 ? '<ol class="av-fail-toc" aria-label="Causes">' + conds.map(g => '<li><a href="#' + esc(ids.get(g.key)!) + '">' + esc(titleOf(g, true)) + '</a> <span class="av-num av-muted">' + fmtInt(g.runs.length) + '</span></li>').join("") + '</ol>' : "";
  const items = conds.map(g => {
    const eligibleCases = cases.filter(c => g.eligible.some(r => r.scenario === c));
    const quiet = eligibleCases.filter(c => !g.runs.some(r => r.scenario === c));
    const where = g.kind === "check" ? (eligibleCases.length === 1 ? "the case that requires it" : "the " + fmtInt(eligibleCases.length) + " cases that require it")
      : g.kind === "judge" ? (eligibleCases.length === 1 ? "the case its judge decides" : "the " + fmtInt(eligibleCases.length) + " cases their judge decides") : "";
    const basis = '<p class="av-fail-meta">' + (where ? "Counted over the " + fmtInt(g.eligible.length) + " valid runs in " + where + ": " + caseWords(eligibleCases) + "." : "Counted over every valid run here; " + (g.runs.length === 1 ? "this run's" : "these runs'") + " records name no check or judge that failed.") +
      (quiet.length && g.kind !== "none" ? " No run failed it in " + caseWords(quiet) + "." : "") + '</p>';
    const others = conds.filter(o => o !== g).map(o => [o, g.runs.filter(r => o.runs.includes(r)).length] as [Condition, number]).filter(x => x[1] > 0);
    const overlap = others.length ? '<p class="av-fail-overlap">' + icon("layers") + 'Of these, ' + others.map(([o, n]) => fmtInt(n) + " of " + fmtInt(g.runs.length) + " also failed " + conditionWord(o)).join("; ") + '.</p>' : "";
    const runIds = g.runs.map(r => ctx.runIndex.get(r)).filter((i): i is number => i !== undefined);
    return '<li class="av-fail av-fail--' + g.kind + '">' +
      '<div class="av-fail-n"><b class="av-num" data-av-count="' + g.runs.length + '">' + fmtInt(g.runs.length) + '</b><span>of ' + fmtInt(g.eligible.length) + '</span></div>' +
      '<div class="av-fail-main"><h4 class="av-fail-title" id="' + esc(ids.get(g.key)!) + '">' + titleOf(g) + '</h4>' + basis + stateWords(g) + overlap + armSplit(g.runs, g.eligible) + quotes(g, g.runs) +
      '<button type="button" class="av-btn av-btn--ghost av-btn--sm"' + traceRuns({ run: runIds }, "Failed: " + titleOf(g, true)) + '>' + icon("list") + 'Open ' + (g.runs.length === 1 ? "the run" : "all " + fmtInt(g.runs.length) + " runs") + '</button></div></li>';
  }).join("");
  return frame("failures", input, intro + index + '<ol class="av-fail-list">' + items + '</ol><p class="av-chart-note">' + icon("sort") + 'Most frequent cause first; each counts its failed runs out of the valid runs it applied to.</p>' + unknown);
}
