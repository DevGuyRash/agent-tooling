/** Helpers the block families share: reading untrusted fields, naming cases and arms, counting runs and drawing a
 * count the same way everywhere. Each derived fact keeps one owner: counts come from trial-model.ts, comparison
 * statistics from comparison-stats.ts, and this module only words and draws them. */
import type { RenderContext } from "../model";
import type { TrialReport, TrialRun, Tally } from "../trial-model";
import { CasePair, outcomeOf, tally } from "../trial-model";
import { esc, fmtInt, fmtPct, isNum, stripText } from "../core";
import { kn, pctRange, tipAttr } from "../ui";

export const isObject = (v: unknown): v is Record<string, unknown> => !!v && typeof v === "object" && !Array.isArray(v);
export const text = (v: unknown): string => typeof v === "string" ? stripText(v) : typeof v === "number" && Number.isFinite(v) ? String(v) : "";
export const strings = (v: unknown): string[] => Array.isArray(v) ? v.filter((x): x is string => typeof x === "string") : [];
export const said = (v: unknown): boolean => (typeof v === "string" && !!stripText(v)) || (Array.isArray(v) && v.some(x => typeof x === "string" && !!stripText(x)));
export const uniq = <T>(xs: T[]): T[] => [...new Set(xs)];

/** A case's readable name: the narrative's label, the comparison's, or its id. */
export function caseName(ctx: RenderContext, id: string): string {
  return ctx.caseLabels[id] || ctx.comparison?.cases?.find(c => c && c.id === id)?.label || id;
}

/** A case as a tag: its name, its id where a label replaces it, and the variant it is, if any, with the pair's note. */
export function caseTag(ctx: RenderContext, id: string, pairs: CasePair[] = []): string {
  const name = caseName(ctx, id);
  const v = pairs.find(p => p.variant === id);
  const note = v ? text(v.note) : "";
  return '<span class="av-case"><span class="av-case-name">' + esc(name) + '</span>' + (name !== id ? '<code class="av-case-id">' + esc(id) + '</code>' : "") + (v ? '<span class="av-variant-tag"' + tipAttr("A variant of " + caseName(ctx, v.base) + (note ? ": " + note : "")) + '>' + esc(text(v.label) || "variant") + '</span>' : "") + '</span>';
}

export function trialOf(ctx: RenderContext): TrialReport | null {
  return ctx.trial && Array.isArray(ctx.trial.runs) ? ctx.trial : null;
}

/** Runs of the given arms and cases (all when a filter is absent). */
export function runsOf(ctx: RenderContext, arms?: string[] | null, cases?: string[] | null): TrialRun[] {
  const a = arms && arms.length ? new Set(arms) : null, c = cases && cases.length ? new Set(cases) : null;
  return ctx.runs.filter(r => r && (!a || a.has(r.arm)) && (!c || c.has(r.scenario)));
}

/** k of n as counts a view can draw: whole numbers with 0 ≤ k ≤ n. n may be 0, a row with no valid runs, which stays
 * visible as such; anything else is unusable and is never rounded into a count. */
export const wholeCounts = (k: unknown, n: unknown): boolean => isNum(k) && isNum(n) && Number.isInteger(k) && Number.isInteger(n) && k >= 0 && k <= n;
/** An invalid-run count as drawn: none when absent, else a whole number of 0 or more, or null when unusable. */
export const invalidCount = (v: unknown): number | null => v === undefined || v === null ? 0 : isNum(v) && Number.isInteger(v) && v >= 0 ? v : null;

/** Unit squares for a small count: filled passed, open failed, slashed invalid. */
export function units(k: number, n: number, invalid = 0, cap = 24): string {
  if (n + invalid > cap || n + invalid <= 0) return "";
  let s = "";
  for (let i = 0; i < n; i++) s += '<i class="av-u ' + (i < k ? "is-pass" : "is-fail") + '"></i>';
  for (let i = 0; i < invalid; i++) s += '<i class="av-u is-invalid"></i>';
  return '<span class="av-units" aria-hidden="true">' + s + '</span>';
}

/** A tally in words for screen readers and tables. */
export function tallyWords(t: Tally): string {
  if (!t.valid) return t.invalid ? "no valid runs; " + fmtInt(t.invalid) + " invalid" : "no runs";
  return fmtInt(t.pass) + " of " + fmtInt(t.valid) + " valid runs passed" + (t.cases > 1 ? " across " + t.over : "") + (t.interval ? " (" + fmtPct(t.rate) + ", 95% interval " + pctRange(t.interval) + ")" : t.cases > 1 ? " (pooled over cases: no interval)" : "") + (t.invalid ? "; " + fmtInt(t.invalid) + " invalid" : "");
}

/** A rate's value cell: the rate, its counts and interval, and invalid runs beside it. */
export function rateCell(t: Tally, opts: { units?: boolean } = {}): string {
  if (!t.valid) return '<span class="av-rate av-rate--none"><span class="av-rate-main">—</span><span class="av-rate-sub">' + (t.invalid ? fmtInt(t.invalid) + " invalid" : "no runs") + '</span></span>';
  const pooled = !t.interval && t.cases > 1;
  return '<span class="av-rate' + (pooled ? " is-pooled" : "") + '"><span class="av-rate-main av-num">' + (pooled ? fmtInt(t.pass) + '<span class="av-rate-of"> of </span>' + fmtInt(t.valid) : fmtPct(t.rate)) + '</span><span class="av-rate-sub av-num">' +
    (pooled ? fmtPct(t.rate) + " · " + esc(t.over) : kn(t.pass, t.valid) + (t.interval ? ' <span class="av-ci">' + pctRange(t.interval) + '</span>' : "")) +
    (t.invalid ? ' <span class="av-inv-count"' + tipAttr("Invalid runs: no result, so neither passed nor failed") + '>+' + fmtInt(t.invalid) + ' invalid</span>' : "") + '</span>' + (opts.units !== false && !pooled ? units(t.pass, t.valid, t.invalid, 16) : "") + '</span>';
}

export const percentTicks = [0, 0.25, 0.5, 0.75, 1];
export const pctLabel = (x: number) => Math.round(x * 100) + "%";
/** A difference of rates in percentage points: whole points, or one decimal below one point so a small nonzero difference never reads as zero. */
export const ptsLabel = (x: number) => { const p = Math.abs(x * 100), r = p > 0 && p < 0.95 ? p.toFixed(1) : String(Math.round(p)); return (r === "0" ? "" : x > 0 ? "+" : x < 0 ? "−" : "") + r + " pts"; };

/** The group of identical arms an arm belongs to, or -1. */
export function identicalIndex(groups: string[][], id: string): number {
  return groups.findIndex(g => g.includes(id));
}

export function tallyOf(runs: TrialRun[]): Tally { return tally(runs); }
export { outcomeOf };

export function num(v: unknown): number | null { return isNum(v) ? v : null; }
