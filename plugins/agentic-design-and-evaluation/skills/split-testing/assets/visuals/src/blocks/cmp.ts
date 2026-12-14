/** Shared reading of a comparison for its views: which data and filter a view reads, how a metric's value is worded by
 * its kind, its direction, and its scale. One owner for each, so every view words and places a value the same way. */
import type { RenderContext } from "../model";
import type { Comparison, ComparisonFilter, Metric, MetricDifference, MetricSummary } from "../comparison-model";
import { alternativeIds, caseKey, difference as diffOf, groupPath, metricOf, NO_CASE, NO_CASE_WORDS } from "../comparison-stats";
import { placement } from "../stats";
import { icon, listWords } from "../ui";
import { esc, fmtNum, fmtUsd, isNum, niceTicks } from "../core";
import { isObject, strings, text } from "./common";

/** Fewer values than this are flagged as a small sample and shown as counts first. */
export const SMALL_N = 10;
export type Center = "mean" | "median";

/** The comparison a view reads: its own data, else the report's. Alternatives of a view's own data join the identities. */
export function cmpOf(input: { data?: unknown } | undefined, ctx: RenderContext): Comparison | undefined {
  const own = input && isObject(input.data) ? (input.data as unknown as Comparison) : undefined;
  const d = own || ctx.comparison;
  if (!d || !Array.isArray(d.metrics)) return undefined;
  if (own) for (const a of Array.isArray(own.alternatives) ? own.alternatives : []) if (a && typeof a.id === "string") ctx.arms.add(a.id, { label: a.label, note: a.note });
  return d;
}

export function filterOf(input: { alternatives?: unknown; cases?: unknown; groups?: unknown; caseGroups?: unknown }): ComparisonFilter {
  const f: ComparisonFilter = {};
  const alts = strings(input.alternatives), cases = strings(input.cases), groups = strings(input.groups), caseGroups = strings(input.caseGroups);
  if (alts.length) f.alternatives = alts;
  if (cases.length) f.cases = cases;
  if (groups.length) f.groups = groups;
  if (caseGroups.length) f.caseGroups = caseGroups;
  return f;
}

/** Alternatives in the view's order: as the view lists them, else the comparison's, with any others the evidence names. */
export function altOrder(data: Comparison, f: ComparisonFilter, extra: string[] = []): string[] {
  const base = f.alternatives && f.alternatives.length ? f.alternatives : alternativeIds(data);
  return [...new Set([...base, ...extra.filter(x => !f.alternatives || f.alternatives.includes(x))])];
}

export function metricName(m: Metric | undefined, id = ""): string { return m ? text(m.label) || m.id : id; }
export function caseLabel(data: Comparison, ctx: RenderContext, id: string): string {
  if (caseKey(id) === NO_CASE) return "No case named";
  const c = (Array.isArray(data.cases) ? data.cases : []).find(x => x && x.id === id);
  return (c && text(c.label)) || ctx.caseLabels[id] || id;
}
/** The cases a comparison declares, then any its evidence names, in that order; evidence naming none comes last. */
export function caseIds(data: Comparison, f: ComparisonFilter = {}): string[] {
  const declared = (Array.isArray(data.cases) ? data.cases : []).filter(c => c && typeof c.id === "string").map(c => c.id);
  const named = [...(Array.isArray(data.observations) ? data.observations : []), ...(Array.isArray(data.aggregates) ? data.aggregates : [])].filter(isObject).map(o => (o as { case?: unknown }).case);
  const out: string[] = [...declared];
  let none = false;
  for (const c of named) { const k = caseKey(c); if (k === NO_CASE) { none = true; continue; } if (!out.includes(k)) out.push(k); }
  // Selectors are read as evidence is: a blank one selects the evidence naming no case.
  const want = f.cases && f.cases.length ? f.cases.map(caseKey) : null;
  let list = want ? out.filter(c => want.includes(c)) : out;
  if (f.caseGroups && f.caseGroups.length) { const pre = f.caseGroups; list = list.filter(id => { const c = (data.cases || []).find(x => x && x.id === id); const p = groupPath(c?.group); return pre.every((g, i) => p[i] === g); }); }
  return none && (!want || want.includes(NO_CASE)) && !(f.caseGroups && f.caseGroups.length) ? [...list, NO_CASE] : list;
}

/** +1 when higher is better, −1 when lower is, 0 when the metric gives no direction. A rank's 1 is first place and a
 * preference counts wins, so their direction is part of what they are. */
export function direction(m: Metric | undefined): 1 | -1 | 0 {
  if (!m) return 0;
  if (m.better === "higher") return 1;
  if (m.better === "lower") return -1;
  if (m.better === "none") return 0;
  return m.kind === "rank" ? -1 : m.kind === "preference" ? 1 : 0;
}
export function dirWords(m: Metric | undefined): string {
  const d = direction(m);
  return m?.kind === "rank" ? (d === -1 ? "1 is first place" : d === 1 ? "higher rank number is better" : "") : d === 1 ? "higher is better" : d === -1 ? "lower is better" : "no better direction";
}
export const isRate = (m: Metric | undefined) => !!m && (m.kind === "binary" || m.kind === "count" || m.kind === "preference");

/** A rate with enough digits that a small one does not read as zero. */
export function fmtRate(p: number | null | undefined): string {
  if (!isNum(p)) return "—";
  const x = p * 100, a = Math.abs(x);
  return (a > 0 && a < 1 ? x.toFixed(2).replace(/0$/, "") : a > 0 && a < 10 ? x.toFixed(1).replace(/\.0$/, "") : Math.round(x).toString()) + "%";
}
/** A value of a metric in its own unit. */
export function fmtVal(m: Metric | undefined, x: number | null | undefined): string {
  if (!isNum(x)) return "—";
  if (isRate(m)) return fmtRate(x);
  const u = m && typeof m.unit === "string" ? m.unit : "";
  if (/^usd$/i.test(u)) return fmtUsd(x);
  return fmtNum(x) + (u ? (u.length <= 3 && /^[%‰°]|^[a-zµ]+$/i.test(u) && !/\s/.test(u) ? " " + u : " " + u) : "");
}
/** A difference of a metric in its own unit, signed. */
export function fmtDiffVal(m: Metric | undefined, x: number | null | undefined): string {
  if (!isNum(x)) return "—";
  const sign = x > 0 ? "+" : x < 0 ? "−" : "";
  if (!m) return sign + fmtNum(Math.abs(x));
  if (isRate(m)) { const p = Math.abs(x * 100), r = p > 0 && p < 0.95 ? p.toFixed(1) : String(Math.round(p)); return (r === "0" ? "" : sign) + r + " pts"; }
  if (m.kind === "ordinal") return sign + Math.abs(x).toFixed(2);
  if (m.kind === "rank") return sign + fmtNum(Math.abs(x)) + (Math.abs(x) === 1 ? " place" : " places");
  const u = typeof m.unit === "string" ? m.unit : "";
  if (/^usd$/i.test(u)) return sign + fmtUsd(Math.abs(x));
  return sign + fmtNum(Math.abs(x)) + (u ? " " + u : "");
}

/** The value a summary is placed at: a rate, a mean or median, a mean rank; ordinal summaries have no single number. */
export function centerOf(s: MetricSummary, m: Metric | undefined, center: Center = "mean"): number | null {
  if (!m) return null;
  if (isRate(m)) return isNum(s.rate) ? s.rate : null;
  if (m.kind === "numeric") return center === "median" ? (isNum(s.median) ? s.median : null) : isNum(s.mean) ? s.mean : null;
  if (m.kind === "rank") return center === "median" ? (isNum(s.median) ? s.median : null) : isNum(s.meanRank) ? s.meanRank : null;
  return null;
}
/** The interval drawn with that value: none around a median, which carries no interval of its own here. */
export function intervalOf(s: MetricSummary, m: Metric | undefined, center: Center = "mean"): [number, number] | null {
  if (!m || m.kind === "ordinal") return null;
  if ((m.kind === "numeric" || m.kind === "rank") && center === "median") return null;
  return s.interval || null;
}

/** The headline of one summary: the value, counts for small samples, and what qualifies it. Plain text: every caller
 * escapes it, so a supplied unit or level never becomes markup. */
export function headline(s: MetricSummary, m: Metric | undefined, center: Center = "mean"): { main: string; sub: string; small: boolean; pooled: boolean } {
  const small = s.n > 0 && s.n < SMALL_N;
  const pooled = !!s.cases && s.cases > 1 && !s.interval && !(m && m.kind === "ordinal");
  if (!m || !s.n) return { main: "—", sub: s.invalid ? s.invalid + " invalid" : "no valid values", small: false, pooled: false };
  if (m.kind === "binary" || m.kind === "count") {
    const k = s.k ?? 0;
    return small ? { main: k + " of " + s.n, sub: fmtRate(s.rate), small, pooled } : { main: fmtRate(s.rate), sub: k.toLocaleString("en-US") + " of " + s.n.toLocaleString("en-US"), small, pooled };
  }
  if (m.kind === "preference") {
    const d = (s.wins ?? 0) + (s.losses ?? 0);
    return { main: d ? fmtRate(s.rate) : "—", sub: (s.wins ?? 0) + " won of " + d + " decisive" + (s.ties ? " · " + s.ties + (s.ties === 1 ? " tie" : " ties") : ""), small: d > 0 && d < SMALL_N, pooled };
  }
  if (m.kind === "numeric") {
    const c = centerOf(s, m, center);
    return { main: fmtVal(m, c), sub: (center === "median" ? "median" : "mean") + " of " + s.n + (center === "median" && isNum(s.mean) ? " · mean " + fmtVal(m, s.mean) : isNum(s.median) && center !== "median" ? " · median " + fmtVal(m, s.median) : ""), small, pooled };
  }
  if (m.kind === "rank") {
    const c = centerOf(s, m, center);
    return { main: isNum(c) ? fmtNum(c) : "—", sub: (center === "median" ? "median rank" : "mean rank") + " of " + s.n + (isNum(s.firstShare) ? " · first in " + fmtRate(s.firstShare) : ""), small, pooled };
  }
  return { main: s.medianLevel ? s.medianLevel : "—", sub: "median level of " + s.n, small, pooled: false };
}

/** A scale for values of one metric: rates from zero, ranks over their places, numbers over what is drawn. */
export function domainOf(m: Metric | undefined, values: number[], extra: number[] = []): { lo: number; hi: number; ticks: number[] } {
  const all = [...values, ...extra].filter(isNum);
  if (isRate(m)) {
    const max = Math.max(0.0001, ...all);
    if (max >= 0.6 || m!.kind === "preference") return { lo: 0, hi: 1, ticks: [0, 0.25, 0.5, 0.75, 1] };
    const t = niceTicks(0, max * 1.08, 4);
    return { lo: 0, hi: t[t.length - 1], ticks: t };
  }
  if (!all.length) return { lo: 0, hi: 1, ticks: [0, 1] };
  let lo = Math.min(...all), hi = Math.max(...all);
  if (m && m.kind === "rank") { lo = Math.min(1, lo); hi = Math.max(hi, lo + 1); const t = niceTicks(lo, hi, Math.min(6, Math.ceil(hi - lo))).filter(x => x >= lo - 1e-9 && x <= hi + 1e-9 && Number.isInteger(x)); return { lo, hi, ticks: t.length >= 2 ? t : [lo, hi] }; }
  if (lo === hi) { const p = Math.abs(lo) * 0.1 || 1; lo -= p; hi += p; }
  if (lo > 0 && lo / hi < 0.35) lo = 0;
  const t = niceTicks(lo, hi, 4);
  return { lo: Math.min(lo, t[0]), hi: Math.max(hi, t[t.length - 1]), ticks: t };
}

/** A threshold given to a view, else the metric's own; null hides it. */
export function thresholdOf(given: unknown, m: Metric | undefined): { value: number; label: string } | null {
  if (given === null) return null;
  if (isNum(given)) return { value: given, label: "Threshold " + fmtVal(m, given) };
  if (isObject(given) && isNum(given.value)) return { value: given.value, label: text(given.label) || "Threshold " + fmtVal(m, given.value) };
  if (given === undefined && m && isNum(m.threshold)) return { value: m.threshold, label: "Threshold " + fmtVal(m, m.threshold) };
  return null;
}

export function metricsOf(data: Comparison, ids: unknown): Metric[] {
  const want = strings(ids);
  const all = (Array.isArray(data.metrics) ? data.metrics : []).filter(m => m && typeof m.id === "string");
  return want.length ? want.map(id => metricOf(data, id)).filter((m): m is Metric => !!m) : all;
}

/** Where an alternative sits among identical copies: the group's other members, or none. */
export function identicalOf(groups: string[][], id: string): string[] { const g = groups.find(x => x.includes(id)); return g ? g.filter(x => x !== id) : []; }
export function identicalGroups(data: Comparison, given?: unknown): string[][] {
  if (given === false) return [];
  const src = Array.isArray(given) ? given : data.identical;
  return (Array.isArray(src) ? src : []).map(strings).filter(g => g.length > 1);
}

/** The metric a single-metric view shows: the one it names, else the primary, else the first. A named metric the
 * comparison lacks is reported, never replaced by another. */
export function pickMetric(data: Comparison, asked: unknown): { m?: Metric; missing: string } {
  const id = text(asked);
  if (id) { const m = metricOf(data, id); return m ? { m, missing: "" } : { missing: id }; }
  const all = (Array.isArray(data.metrics) ? data.metrics : []).filter(x => x && typeof x.id === "string");
  return { m: all.find(x => x.primary === true) || all[0], missing: "" };
}

/** What a difference's interval says about the first against the second: above, below or spanning zero, and in the
 * metric's direction better or worse. Better and worse need both a direction and an interval excluding zero. */
export function verdict(m: Metric | undefined, iv: [number, number] | null | undefined): { place: "above" | "below" | "spans" | null; good: number; word: string } {
  const place = iv && isNum(iv[0]) && isNum(iv[1]) ? placement(iv, 0) as "above" | "below" | "spans" : null;
  const dir = direction(m);
  const good = place === "above" ? dir : place === "below" ? -dir : 0;
  const word = place === "spans" ? "includes 0" : place && dir ? (good > 0 ? "better" : "worse") : place ? (place === "above" ? "higher" : "lower") : "";
  return { place, good, word };
}
/** The estimate and interval of a difference for the centre shown: the median's own when the view leads with medians
 * (none when the metric has no median difference), else the headline difference. */
export function diffAt(d: MetricDifference, center: Center = "mean"): { est: number | null; iv: [number, number] | null; method: string } {
  if (center === "median" && d.median) return { est: d.median.estimate, iv: d.median.interval, method: d.median.method };
  if (center === "median" && (d.kind === "numeric" || d.kind === "rank")) return { est: null, iv: null, method: "no difference in medians is computed here" };
  return { est: d.estimate, iv: d.interval, method: d.method };
}
/** One alternative against the baseline on one metric: a flag only where the difference's interval excludes zero. */
export function againstBaseline(ev: Comparison, m: Metric, alt: string, baseline: string, f: ComparisonFilter, center: Center = "mean"): { word: string; good: number; tip: string } {
  if (!baseline || alt === baseline) return { word: "", good: 0, tip: "" };
  const d = diffAt(diffOf(ev, m.id, alt, baseline, f), center);
  const v = verdict(m, d.iv);
  if (!v.place || v.place === "spans") return { word: "", good: 0, tip: "" };
  return { word: v.word + " than baseline", good: v.good, tip: fmtDiffVal(m, d.est) + " against the baseline (95% " + fmtDiffVal(m, d.iv![0]) + " to " + fmtDiffVal(m, d.iv![1]) + ")" };
}

/** Notes on what a view was asked to show and could not, or shows only part of: alternatives the comparison does not
 * list, a baseline left out of view, and the filters in force. Escaped; empty when there is nothing to say. */
export function selectionNotes(data: Comparison, ctx: RenderContext, f: ComparisonFilter, shown: string[], baseline: string): string {
  const known = alternativeIds(data), out: string[] = [];
  const unknown = (f.alternatives || []).filter(a => !known.includes(a));
  if (unknown.length) out.push("Not alternatives of this comparison, so left out: " + listWords(unknown.map(a => "<code>" + esc(a) + "</code>")) + ".");
  if (baseline && !shown.includes(baseline)) out.push("The baseline, " + esc(ctx.arms.label(baseline)) + (ctx.arms.label(baseline) !== baseline ? " (<code>" + esc(baseline) + "</code>)" : "") + ", is " + (known.includes(baseline) ? "not among the alternatives shown" : "not an alternative of this comparison") + ", so nothing here is set against it.");
  if (f.groups && f.groups.length) out.push("Only the group " + esc(f.groups.join(" › ")) + ".");
  if (f.caseGroups && f.caseGroups.length) out.push("Only the cases in " + esc(f.caseGroups.join(" › ")) + ".");
  if (f.cases && f.cases.length) {
    const named = caseIds(data);
    const keys = [...new Set(f.cases.map(caseKey))];
    const absent = keys.filter(c => !named.includes(c));
    out.push("Only " + (keys.length === 1 && keys[0] === NO_CASE ? "the " : keys.length === 1 ? "the case " : "the cases ") + esc(listWords(keys.map(c => (c === NO_CASE ? NO_CASE_WORDS : caseLabel(data, ctx, c))))) + "." + (absent.length ? " No evidence names " + esc(listWords(absent.map(c => caseKey(c) === NO_CASE ? NO_CASE_WORDS : c))) + "." : ""));
  }
  return out.length ? '<div class="av-selnote">' + out.map(x => '<p class="av-chart-note">' + icon("filter") + '<span>' + x + '</span></p>').join("") + '</div>' : "";
}

/** Warnings that the values do not compare like with like: an alternative with no data for a case others have data
 * for, and cases weighing differently in different alternatives' pooled values (where a pooled gap can come from the
 * mix of cases rather than the alternatives). Both read the summaries' own case lists and weights, after the filter. */
export function evidenceWarnings(data: Comparison, ctx: RenderContext, sets: Array<{ m: Metric; sums: MetricSummary[] }>, shown: string[]): string {
  const caseWords = (c: string) => (c === NO_CASE ? NO_CASE_WORDS : caseLabel(data, ctx, c));
  const many = sets.length > 1;
  const gaps: string[] = [], mixes: string[] = [];
  for (const { m, sums } of sets) {
    const here = sums.filter(s => shown.includes(s.alternative));
    // A case an alternative never ran has no data; one it ran without a valid value (every observation invalid, every
    // judgment tied or unreached) has no valid result there. Both are named apart, where another alternative has more.
    const ran = new Map(here.map(s => [s.alternative, new Set((s.casesRun || []).map(caseKey))]));
    const valued = new Map(here.map(s => [s.alternative, new Set((s.caseWeights || []).filter(e => e[1] > 0).map(e => caseKey(e[0])))]));
    const all = uniqOrder(here.flatMap(s => [...ran.get(s.alternative)!]));
    const on = many ? "On " + esc(metricName(m)) + ": " : "";
    if (all.length) for (const s of here) {
      const mine = ran.get(s.alternative)!, missing = all.filter(c => !mine.has(c));
      const unvalued = all.filter(c => mine.has(c) && !valued.get(s.alternative)!.has(c) && here.some(o => o !== s && valued.get(o.alternative)!.has(c)));
      if (!mine.size) { gaps.push(on + esc(ctx.arms.label(s.alternative)) + " has no data at all, while others have data for " + esc(listWords(all.map(caseWords))) + "."); continue; }
      const said = [missing.length ? "has no data for " + esc(listWords(missing.map(caseWords))) : "", unvalued.length ? "ran " + esc(listWords(unvalued.map(caseWords))) + " with no valid result" : ""].filter(Boolean);
      if (said.length) gaps.push(on + esc(ctx.arms.label(s.alternative)) + " " + said.join(", and ") + ".");
    }
    // Case weights: each case's share of an alternative's values. A case whose shares differ by more than 10 percentage
    // points between two alternatives is named with both shares, compared exactly from the unrounded weights
    // (w₁/t₁ − w₂/t₂ > 1/10 as 10·(w₁t₂ − w₂t₁) > t₁t₂), so a gap of exactly 10 points is never flagged by float error.
    const weights = here.map(s => { const w = (s.caseWeights || []).filter(e => e[1] > 0), t = w.reduce((a, e) => a + e[1], 0); return { a: s.alternative, t, weight: new Map(w.map(e => [caseKey(e[0]), e[1]])), share: new Map(w.map(e => [caseKey(e[0]), t ? e[1] / t : 0])) }; }).filter(x => x.t > 0);
    const cases = uniqOrder(weights.flatMap(x => [...x.share.keys()]));
    if (weights.length < 2 || cases.length < 2) continue;
    for (const c of cases) {
      const by = weights.map(x => ({ a: x.a, p: x.share.get(c) || 0, w: x.weight.get(c) || 0, t: x.t }));
      const hi = by.reduce((x, y) => (y.p > x.p ? y : x)), lo = by.reduce((x, y) => (y.p < x.p ? y : x));
      if (10 * (hi.w * lo.t - lo.w * hi.t) > hi.t * lo.t) mixes.push(on + esc(caseWords(c)) + " carries " + fmtRate(hi.p) + " of " + esc(ctx.arms.label(hi.a)) + "'s data but " + fmtRate(lo.p) + " of " + esc(ctx.arms.label(lo.a)) + "'s.");
    }
  }
  const box = (title: string, lines: string[], lead: string) => '<div class="av-evwarn" role="note"><p class="av-evwarn-title">' + icon("alert") + esc(title) + '</p><p class="av-evwarn-lead">' + esc(lead) + '</p><ul class="av-evwarn-list">' + lines.map(l => '<li>' + l + '</li>').join("") + '</ul></div>';
  return (gaps.length ? box("Unequal cases", gaps, "Not every alternative has valid values for the same cases, so pooled values cover different ground. Filter to the shared cases to compare like with like.") : "") +
    (mixes.length ? box("Uneven case mix", mixes, "Pooled values weigh each case by how much data it gave, and those weights differ between alternatives, so a gap between pooled values can come from the mix of cases rather than the alternatives. Read the values case by case.") : "");
}
const uniqOrder = (xs: string[]) => [...new Set(xs)];
