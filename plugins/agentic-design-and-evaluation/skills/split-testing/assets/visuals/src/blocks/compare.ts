/** Results of a comparison: one metric across alternatives, cases or groups; every alternative × metric at once;
 * differences with their intervals; and nested groups. Values are worded by their kind (cmp.ts), never averaged
 * across ordinal levels, and pooled values carry no interval. */
import type { RenderContext } from "../model";
import type { Comparison, Metric, MetricDifference, MetricSummary } from "../comparison-model";
import { alternativeIds, difference as diffOf, evidenceAs, groupComparison, groupPath, metricOf, ordinalLevels, pooledWords, summarize, summarizeGroups } from "../comparison-stats";
import { esc, fmtInt, isNum } from "../core";
import { frame, empty } from "./frame";
import type { FrameInput } from "./frame";
import { axisRow, dataTable, gridStyle, icon, intervalMark, listWords, plural, refLine, scale, tipAttr, traceObs } from "../ui";
import type { Scale } from "../ui";
import { strings, text } from "./common";
import { againstBaseline, altOrder, caseIds, caseLabel, centerOf, cmpOf, diffAt, dirWords, direction, domainOf, evidenceWarnings, filterOf, fmtDiffVal, fmtVal, headline, identicalGroups, identicalOf, intervalOf, isRate, metricName, metricsOf, pickMetric, selectionNotes, SMALL_N, thresholdOf, verdict } from "./cmp";
import type { Center } from "./cmp";

type Threshold = number | { value: number; label?: string } | null;
export interface CompareInput extends FrameInput { data?: Comparison; metric?: string; alternatives?: string[]; cases?: string[]; groups?: string[]; caseGroups?: string[]; baseline?: string }
export interface MetricInput extends CompareInput { by?: "alternative" | "case" | "group"; depth?: number; sort?: "identity" | "value"; threshold?: Threshold; center?: Center; method?: boolean }
export interface ScorecardInput extends CompareInput { metrics?: string[]; orient?: "columns" | "rows"; center?: Center }
export interface DifferenceInput extends CompareInput { metrics?: string[]; pairs?: "baseline" | "all" | string[][]; threshold?: Threshold; identical?: string[][] | false; sort?: "identity" | "difference"; center?: Center; method?: boolean }
export interface HierarchyInput extends CompareInput { depth?: number; between?: boolean; center?: Center; method?: boolean }

/** A share as a percentage: whole points ("64%"), with "<1%" and ">99%" so the ends never read as all or none; one
 * decimal when round is false. */
export function fmtShare(p: number | null | undefined, round = true): string {
  if (!isNum(p)) return "—";
  if (!round) return (p * 100).toFixed(1) + "%";
  if (p > 0 && p < 0.005) return "<1%";
  if (p < 1 && p > 0.995) return ">99%";
  return Math.round(p * 100) + "%";
}

const pc = (s: Scale, x: number) => (s.at(x) * 100).toFixed(3) + "%";
const ordShade = (i: number, n: number) => "--ord:" + (n <= 1 ? 60 : Math.round(18 + (i / (n - 1)) * 70)) + "%";

/** A distribution over ordered levels as one bar: shares, never an average. */
function levelsBar(levels: string[], counts: number[], median: string | null | undefined, cls = ""): string {
  const n = counts.reduce((a, b) => a + b, 0);
  if (!n) return '<span class="av-track-empty">no valid ratings</span>';
  return '<span class="av-ordbar' + (cls ? " " + cls : "") + '" role="img" aria-label="' + esc(levels.map((l, i) => l + " " + counts[i]).join(", ") + (median ? "; median " + median : "")) + '">' + levels.map((l, i) => counts[i] ? '<span class="av-ordseg' + (l === median ? " is-median" : "") + '" style="flex-grow:' + counts[i] + ';' + ordShade(i, levels.length) + '"' + tipAttr(l + ": " + counts[i] + " of " + n + " (" + fmtShare(counts[i] / n) + ")") + '><b>' + (counts[i] / n >= 0.12 ? esc(counts[i]) : "") + '</b></span>' : "").join("") + '</span>';
}
function levelsLegend(levels: string[], m: Metric): string {
  return '<span class="av-lg av-lg--levels">' + levels.map((l, i) => '<span class="av-lg"><i class="av-lg-ord" style="' + ordShade(i, levels.length) + '"></i>' + esc(l) + '</span>').join("") + (direction(m) ? '<span class="av-lg av-lg--note">' + esc(dirWords(m)) + '</span>' : "") + '</span>';
}

function methodLine(sums: MetricSummary[], extra = "", m?: Metric, center: Center = "mean"): string {
  // A median carries no interval here: the mean's interval is never described as if it were the median's.
  const medianLed = center === "median" && !!m && (m.kind === "numeric" || m.kind === "rank");
  const methods = medianLed ? [] : [...new Set(sums.map(s => s.intervalMethod).filter((x): x is string => !!x))];
  if (medianLed) extra = ["Medians are shown without an interval; the mean beside each is for reference", extra].filter(Boolean).join(". ");
  const pooled = sums.some(s => s.cases && s.cases > 1 && !s.interval && s.n);
  const parts = methods.filter(x => !/^none for values pooled/.test(x)).map(x => x.charAt(0).toUpperCase() + x.slice(1));
  if (pooled) parts.push("Values pooled over several cases repeat each case rather than sample new ones, so they carry no interval; each case’s own value does");
  if (extra) parts.push(extra);
  return parts.length ? '<p class="av-chart-note">' + icon("ruler") + esc(parts.join(". ") + ".") + '</p>' : "";
}

function smallFlag(n: number): string { return n > 0 && n < SMALL_N ? '<span class="av-flag av-flag--small"' + tipAttr("Only " + n + " values: a small sample, read the counts") + '>n = ' + n + '</span>' : ""; }

// ------------------------------------------------------------------ metric

interface MRow { key: string; head: string; plain: string; alt?: string; s: MetricSummary; members?: string[]; ticks: Array<{ x: number; tip: string }>; trace: string; base: boolean; ident: string[]; vs?: { word: string; good: number; tip: string } }

export function metric(input: MetricInput, ctx: RenderContext): string {
  input = input || {};
  const data = cmpOf(input, ctx);
  if (!data) return frame("metric", input, empty("This view needs a comparison."));
  const { m, missing } = pickMetric(data, input.metric);
  if (!m) return frame("metric", input, empty(missing ? "The comparison names no metric “" + missing + "”." : "The comparison names no metric."));
  const f = filterOf(input), ev = evidenceAs(data, f);
  const center: Center = input.center === "median" ? "median" : "mean";
  const by = input.by === "case" || input.by === "group" ? input.by : "alternative";
  const baseline = text(input.baseline) || (typeof data.baseline === "string" ? data.baseline : "");
  const identical = identicalGroups(data);
  const thr = thresholdOf(input.threshold, m);
  const levels = m.kind === "ordinal" ? ordinalLevels(data, m) : [];
  const title = Object.assign({}, input, { title: input.title ?? metricName(m) });
  const desc = text(m.description);
  if (desc && !input.description && input.title === undefined) (title as MetricInput).description = desc;

  if (by === "case") return frame("metric", title, selectionNotes(data, ctx, f, [], "") + caseLanes(data, ev, m, f, ctx, center, thr, levels, input));
  const altSums = summarize(ev, m.id, f);

  let rows: MRow[] = [];
  if (by === "group") {
    const depth = isNum(input.depth) ? Math.max(0, Math.floor(input.depth)) : 0;
    const gs = summarizeGroups(ev, m.id, depth, f);
    rows = gs.map(g => ({ key: g.group, head: '<span class="av-grouptag">' + icon("layers") + esc(g.path.join(" › ")) + '</span>', plain: g.path.join(" › "), s: g, members: g.members, ticks: [], trace: traceObs({ alt: g.members, metric: m.id }, metricName(m) + ": " + g.path.join(" › ")), base: false, ident: [] }));
    if (!rows.length) return frame("metric", title, empty("No alternative has a group at depth " + (depth + 1) + "."));
  } else {
    const sums = altSums;
    const order = altOrder(data, f, sums.map(s => s.alternative));
    const cs = caseIds(data, f);
    const perCase = cs.length > 1 && m.kind !== "ordinal" ? cs.map(c => ({ c, sums: summarize(ev, m.id, { ...f, cases: [c] }) })) : [];
    rows = order.map(a => sums.find(s => s.alternative === a)).filter((s): s is MetricSummary => !!s).map(s => {
      const pooled = !!s.cases && s.cases > 1 && !s.interval;
      const ticks = pooled ? perCase.map(pcs => { const x = pcs.sums.find(z => z.alternative === s.alternative); const v = x ? centerOf(x, m, center) : null; return v === null ? null : { x: v, tip: caseLabel(data, ctx, pcs.c) + ": " + fmtVal(m, v) + " (" + x!.n + ")" }; }).filter((t): t is { x: number; tip: string } => !!t) : [];
      const vs = order.includes(baseline) ? againstBaseline(ev, m, s.alternative, baseline, f, center) : undefined;
      return { key: s.alternative, head: ctx.arms.tag(s.alternative), plain: ctx.arms.label(s.alternative), alt: s.alternative, s, ticks, trace: traceObs({ alt: s.alternative, metric: m.id }, metricName(m) + ": " + ctx.arms.label(s.alternative)), base: s.alternative === baseline, ident: identicalOf(identical, s.alternative), vs };
    });
  }
  if (!rows.length) return frame("metric", title, empty("No evidence for this metric."));
  if (input.sort === "value" && m.kind !== "ordinal") {
    const d = direction(m) || 1;
    rows = rows.slice().sort((x, y) => { const a = centerOf(x.s, m, center), b = centerOf(y.s, m, center); return a === null ? 1 : b === null ? -1 : (b - a) * d; });
  }

  // Scale
  const vals: number[] = [];
  for (const r of rows) { const c = centerOf(r.s, m, center), iv = intervalOf(r.s, m, center); if (c !== null) vals.push(c); if (iv) vals.push(iv[0], iv[1]); for (const t of r.ticks) vals.push(t.x); if (m.kind === "numeric" && r.s.values && r.s.values.length <= 400) vals.push(...r.s.values); }
  const dom = domainOf(m, vals, thr ? [thr.value] : []);
  const s = scale(dom.lo, dom.hi);
  const baseRow = rows.find(r => r.base);
  const baseVal = baseRow ? centerOf(baseRow.s, m, center) : null;
  const bands = identical.map(g => rows.filter(r => r.alt && g.includes(r.alt)).map(r => centerOf(r.s, m, center)).filter((v): v is number => v !== null)).filter(v => v.length > 1).map(v => [Math.min(...v), Math.max(...v)] as [number, number]);
  const extras = (m.kind === "ordinal" ? "" : bands.map(b => '<span class="av-band" style="left:' + pc(s, b[0]) + ';width:' + (Math.max(0.002, s.at(b[1]) - s.at(b[0])) * 100).toFixed(3) + '%"' + tipAttr("Spread between identical copies: chance alone") + '></span>').join("") +
    (baseVal !== null ? refLine(s, baseVal, "Baseline " + (baseRow!.alt ? ctx.arms.label(baseRow!.alt) : "") + ": " + fmtVal(m, baseVal), "av-ref--base") : "") +
    (thr ? refLine(s, thr.value, thr.label, "av-ref--threshold") : ""));

  const rowHtml = rows.map(r => {
    const h = headline(r.s, m, center);
    const c = centerOf(r.s, m, center), iv = intervalOf(r.s, m, center);
    let track: string;
    if (m.kind === "ordinal") track = levelsBar(r.s.levels || levels, r.s.counts || [], r.s.medianLevel);
    else if (c === null) track = '<span class="av-track-empty">no valid values</span>';
    else {
      const strip = m.kind === "numeric" && r.s.values && r.s.values.length && r.s.values.length <= 400 ? r.s.values.map(v => '<span class="av-strip" style="left:' + pc(s, v) + '"' + tipAttr(r.plain + ": " + fmtVal(m, v)) + '></span>').join("") : "";
      const ticks = r.ticks.map(t => '<span class="av-casetick" style="left:' + pc(s, t.x) + '"' + tipAttr(t.tip) + '></span>').join("");
      track = extras + strip + ticks + intervalMark(s, { lo: iv?.[0], hi: iv?.[1], est: c, mark: r.alt ? ctx.arms.glyph(r.alt) : '<i class="av-dot"></i>', hollow: h.pooled, style: r.alt ? "--c:" + ctx.arms.color(r.alt) : "", tip: r.plain + ": " + h.main + (iv ? " (95% " + fmtVal(m, iv[0]) + " to " + fmtVal(m, iv[1]) + ")" : "") });
    }
    const sub = iv ? '95% ' + esc(fmtVal(m, iv[0])) + ' to ' + esc(fmtVal(m, iv[1])) : h.pooled ? esc("pooled over " + pooledWords(r.s) + ": no interval") : "";
    const label = r.plain + ": " + h.main + ", " + h.sub + (r.vs && r.vs.word ? ", " + r.vs.word : "") + (sub ? ", " + sub.replace(/<[^>]+>/g, "") : "") + (r.s.invalid ? ", " + plural(r.s.invalid, "invalid value") + " not counted" : "");
    return '<div class="av-lrow' + (r.base ? " is-baseline" : "") + ' is-traceable"' + (r.alt ? ' data-arm="' + esc(r.alt) + '"' : "") + r.trace + ' role="button" tabindex="0" aria-label="' + esc(label + ". Open the evidence.") + '">' +
      '<div class="av-lrow-label">' + r.head + (r.base ? '<span class="av-flag av-flag--base">baseline</span>' : "") + (r.ident.length ? '<span class="av-flag av-flag--ident"' + tipAttr("Identical to " + listWords(r.ident.map(x => ctx.arms.label(x))) + ": the gap between them is chance") + '>identical copy</span>' : "") + smallFlag(h.small ? r.s.n : 0) + (r.vs && r.vs.word ? '<span class="av-flag av-vsbase' + (r.vs.good > 0 ? " is-up" : r.vs.good < 0 ? " is-down" : "") + '"' + tipAttr(r.vs.tip) + '>' + esc(r.vs.word) + '</span>' : "") +
      (r.members ? '<span class="av-lrow-note">' + esc(listWords(r.members.map(x => ctx.arms.label(x)))) + '</span>' : "") + '</div>' +
      '<div class="av-lrow-track av-track' + (m.kind === "ordinal" ? " av-track--ord" : "") + '" dir="ltr">' + track + '</div>' +
      '<div class="av-lrow-value"><span class="av-rate"><span class="av-rate-main">' + esc(h.main) + '</span><span class="av-rate-sub">' + esc(h.sub) + '</span>' + (sub ? '<span class="av-rate-sub">' + sub + '</span>' : "") + (r.s.invalid ? '<span class="av-rate-sub av-inv-count"' + tipAttr(Object.entries(r.s.invalidReasons || {}).map(([k, v]) => k + ": " + v).join("; ") || "Invalid values") + '>' + plural(r.s.invalid, "invalid") + '</span>' : "") + '</span></div></div>';
  }).join("");
  const axis = m.kind === "ordinal" ? "" : '<div class="av-lrow av-lrow--axis" aria-hidden="true"><span></span>' + axisRow(s, dom.ticks, x => fmtVal(m, x)) + '<span></span></div>';
  const legend = [
    m.kind === "ordinal" ? levelsLegend(levels, m) : '<span class="av-lg"><i class="av-lg-iv"></i>95% interval</span>',
    m.kind !== "ordinal" && rows.some(r => headline(r.s, m, center).pooled) ? '<span class="av-lg"><i class="av-lg-ring"></i>pooled over cases: no interval</span>' : "",
    rows.some(r => r.ticks.length) ? '<span class="av-lg"><i class="av-lg-tick"></i>each case’s own value</span>' : "",
    m.kind === "numeric" && rows.some(r => r.s.values && r.s.values.length) ? '<span class="av-lg"><i class="av-lg-strip"></i>each value</span>' : "",
    baseVal !== null && m.kind !== "ordinal" ? '<span class="av-lg"><i class="av-lg-base"></i>baseline</span>' : "",
    bands.length && m.kind !== "ordinal" ? '<span class="av-lg"><i class="av-lg-band"></i>spread between identical copies</span>' : "",
    thr && m.kind !== "ordinal" ? '<span class="av-lg"><i class="av-lg-thr"></i>' + esc(thr.label) + '</span>' : "",
    m.kind !== "ordinal" && direction(m) ? '<span class="av-lg av-lg--note">' + esc(dirWords(m)) + '</span>' : "",
    input.sort === "value" && m.kind !== "ordinal" ? '<span class="av-lg av-lg--note">' + icon("sort") + 'sorted by value' + (direction(m) ? ", best first" : "") + '</span>' : "",
  ].filter(Boolean).join("");
  const table = dataTable(metricName(m), [by === "group" ? "Group" : "Alternative", { label: "Valid", numeric: true }, { label: "Invalid", numeric: true }, "Value", "95% interval", "Detail"],
    rows.map(r => { const h = headline(r.s, m, center), iv = intervalOf(r.s, m, center); return [r.plain, r.s.n, r.s.invalid, h.main, iv ? fmtVal(m, iv[0]) + " to " + fmtVal(m, iv[1]) : h.pooled ? "none: pooled over " + pooledWords(r.s) : "", m.kind === "ordinal" ? (r.s.levels || levels).map((l, i) => l + " " + ((r.s.counts || [])[i] || 0)).join(", ") : h.sub]; }), { hidden: true });
  const head = '<div class="av-chart-head" aria-hidden="true"><span>' + (by === "group" ? "Group" : "Alternative") + '</span><span class="av-chart-head-track">' + esc(metricName(m)) + (m.unit && !isRate(m) ? " (" + esc(m.unit) + ")" : "") + '</span><span class="av-chart-head-value">' + (m.kind === "ordinal" ? "Median" : m.kind === "rank" ? "Mean rank" : m.kind === "preference" ? "Won" : isRate(m) ? "Rate" : center === "median" ? "Median" : "Mean") + '</span></div>';
  const body = '<div class="av-chart av-metric av-metric--' + m.kind + '" style="' + (m.kind === "ordinal" ? "" : gridStyle(s, dom.ticks, [])) + '" data-av-reveal>' + head + rowHtml + axis + '</div><div class="av-legend">' + legend + '</div>' + (input.method === false ? "" : methodLine(rows.map(r => r.s), m.kind === "ordinal" ? "Ordinal levels are counted, never averaged; the median is the level reached by half the ratings" : "", m, center)) + table;
  const shownAlts = by === "group" ? rows.flatMap(r => r.members || []) : rows.map(r => r.alt!).filter(Boolean);
  return frame("metric", title, selectionNotes(data, ctx, f, by === "group" ? shownAlts.concat(baseline) : shownAlts, by === "group" ? "" : baseline) + evidenceWarnings(data, ctx, [{ m, sums: altSums }], shownAlts) + body);
}

/** One metric case by case: a row per case with a lane per alternative on one shared scale. */
function caseLanes(data: Comparison, ev: Comparison, m: Metric, f: ReturnType<typeof filterOf>, ctx: RenderContext, center: Center, thr: { value: number; label: string } | null, levels: string[], input: MetricInput): string {
  const cs = caseIds(data, f);
  if (!cs.length) return empty("The evidence names no case.");
  const per = cs.map(c => ({ c, sums: summarize(ev, m.id, { ...f, cases: [c] }) }));
  const order = altOrder(data, f, per.flatMap(p => p.sums.map(s => s.alternative)));
  const vals: number[] = [];
  for (const p of per) for (const s of p.sums) { const v = centerOf(s, m, center), iv = intervalOf(s, m, center); if (v !== null) vals.push(v); if (iv) vals.push(iv[0], iv[1]); }
  const dom = domainOf(m, vals, thr ? [thr.value] : []);
  const s = scale(dom.lo, dom.hi);
  const lanes = order.length <= 24;
  const rowHtml = per.map(p => {
    const present = order.map(a => p.sums.find(x => x.alternative === a)).filter((x): x is MetricSummary => !!x && (x.n > 0 || x.invalid > 0));
    if (!present.length) return "";
    const laneHtml = present.map((x, i) => {
      const v = centerOf(x, m, center), iv = intervalOf(x, m, center), h = headline(x, m, center);
      const inner = m.kind === "ordinal" ? levelsBar(x.levels || levels, x.counts || [], x.medianLevel, "av-ordbar--lane")
        : v === null ? "" : intervalMark(s, { lo: iv?.[0], hi: iv?.[1], est: v, mark: ctx.arms.glyph(x.alternative), hollow: h.pooled, style: "--c:" + ctx.arms.color(x.alternative), tip: caseLabel(data, ctx, p.c) + " · " + ctx.arms.label(x.alternative) + ": " + h.main + " (" + h.sub + ")" + (iv ? ", 95% " + fmtVal(m, iv[0]) + " to " + fmtVal(m, iv[1]) : "") });
      return '<span class="av-lane" data-arm="' + esc(x.alternative) + '" style="--i:' + (lanes ? i : 0) + '">' + inner + '</span>';
    }).join("");
    const values = present.map(x => { const h = headline(x, m, center); return '<span class="av-lane-val" data-arm="' + esc(x.alternative) + '"' + tipAttr(caseLabel(data, ctx, p.c) + " · " + ctx.arms.label(x.alternative) + ": " + h.main + ", " + h.sub) + '>' + ctx.arms.glyph(x.alternative) + '<b class="av-num">' + esc(h.main) + '</b></span>'; }).join("");
    return '<div class="av-lrow av-lrow--lanes is-traceable" style="--lanes:' + (lanes ? present.length : 1) + '"' + traceObs({ metric: m.id, case: p.c, alt: order }, metricName(m) + ": " + caseLabel(data, ctx, p.c)) + ' role="button" tabindex="0" aria-label="' + esc(caseLabel(data, ctx, p.c) + ": " + present.map(x => ctx.arms.label(x.alternative) + " " + headline(x, m, center).main).join(", ") + ". Open the evidence.") + '">' +
      '<div class="av-lrow-label"><span class="av-case">' + esc(caseLabel(data, ctx, p.c)) + '</span></div>' +
      '<div class="av-lrow-track av-track av-track--lanes' + (m.kind === "ordinal" ? " av-track--ord" : "") + '" dir="ltr">' + (m.kind === "ordinal" ? "" : (thr ? refLine(s, thr.value, thr.label, "av-ref--threshold") : "")) + laneHtml + '</div>' +
      '<div class="av-lrow-value av-lane-vals">' + values + '</div></div>';
  }).join("");
  const legend = '<div class="av-legend">' + order.filter(a => per.some(p => p.sums.some(x => x.alternative === a && x.n))).map(a => '<span class="av-lg">' + ctx.arms.glyph(a) + esc(ctx.arms.label(a)) + '</span>').join("") + (m.kind === "ordinal" ? levelsLegend(levels, m) : '<span class="av-lg"><i class="av-lg-iv"></i>95% interval within the case</span>') + (thr && m.kind !== "ordinal" ? '<span class="av-lg"><i class="av-lg-thr"></i>' + esc(thr.label) + '</span>' : "") + '</div>';
  const axis = m.kind === "ordinal" ? "" : '<div class="av-lrow av-lrow--axis" aria-hidden="true"><span></span>' + axisRow(s, dom.ticks, x => fmtVal(m, x)) + '<span></span></div>';
  const table = dataTable(metricName(m) + " by case", ["Case", "Alternative", { label: "Valid", numeric: true }, "Value", "95% interval"], per.flatMap(p => p.sums.filter(x => x.n || x.invalid).map(x => { const h = headline(x, m, center), iv = intervalOf(x, m, center); return [caseLabel(data, ctx, p.c), ctx.arms.label(x.alternative), x.n, h.main, iv ? fmtVal(m, iv[0]) + " to " + fmtVal(m, iv[1]) : ""]; })), { hidden: true });
  return '<div class="av-chart av-metric av-metric--lanes" style="' + (m.kind === "ordinal" ? "" : gridStyle(s, dom.ticks, [])) + '" data-av-reveal><div class="av-chart-head" aria-hidden="true"><span>Case</span><span class="av-chart-head-track">' + esc(metricName(m)) + '</span><span class="av-chart-head-value">Values</span></div>' + rowHtml + axis + '</div>' + legend + (input.method === false ? "" : methodLine(per.flatMap(p => p.sums), "", m, center)) + table;
}

// ------------------------------------------------------------------ scorecard

/** More alternatives than this turn the scorecard so alternatives run down the rows. */
const ACROSS_MAX = 8;

export function scorecard(input: ScorecardInput, ctx: RenderContext): string {
  input = input || {};
  const data = cmpOf(input, ctx);
  if (!data) return frame("scorecard", input, empty("This view needs a comparison."));
  const f = filterOf(input), ev = evidenceAs(data, f);
  const named = strings(input.metrics), unknownMetrics = named.filter(id => !metricOf(data, id));
  const ms = metricsOf(data, input.metrics);
  const metricNote = unknownMetrics.length ? '<p class="av-chart-note">' + icon("alert") + 'The comparison names no metric ' + listWords(unknownMetrics.map(x => '<code>' + esc(x) + '</code>')) + '.</p>' : "";
  if (!ms.length) return frame("scorecard", input, empty("The comparison has no metrics" + (named.length ? " by those names" : "") + ".") + metricNote);
  const center: Center = input.center === "median" ? "median" : "mean";
  const baseline = text(input.baseline) || (typeof data.baseline === "string" ? data.baseline : "");
  const sums = new Map<string, MetricSummary[]>(ms.map(m => [m.id, summarize(ev, m.id, f)]));
  const alts = altOrder(data, f, [...sums.values()].flatMap(x => x.map(s => s.alternative))).filter(a => (data.alternatives || []).some(x => x && x.id === a) || [...sums.values()].some(x => x.some(s => s.alternative === a)));
  const withBase = alts.includes(baseline) ? baseline : "";
  const doms = new Map(ms.map(m => { const vs: number[] = []; for (const s of sums.get(m.id) || []) { const v = centerOf(s, m, center); if (v !== null) vs.push(v); } return [m.id, domainOf(m, vs)]; }));
  const cell = (m: Metric, a: string) => {
    const s = (sums.get(m.id) || []).find(x => x.alternative === a);
    if (!s || (!s.n && !s.invalid)) return '<td class="av-sc-cell is-missing" data-arm="' + esc(a) + '" data-metric="' + esc(m.id) + '"><span class="av-muted"' + tipAttr("No evidence: missing, not zero") + '>—</span></td>';
    const h = headline(s, m, center), v = centerOf(s, m, center), d = doms.get(m.id)!;
    const viz = m.kind === "ordinal" ? levelsBar(s.levels || [], s.counts || [], s.medianLevel, "av-ordbar--mini")
      : v !== null ? '<span class="av-sc-meter" style="--c:' + ctx.arms.color(a) + ';--v:' + (Math.max(0, Math.min(1, (v - d.lo) / ((d.hi - d.lo) || 1))) * 100).toFixed(1) + '%"></span>' : "";
    const iv = intervalOf(s, m, center);
    const vs = withBase ? againstBaseline(ev, m, a, withBase, f, center) : { word: "", good: 0, tip: "" };
    return '<td class="av-sc-cell' + (vs.good > 0 ? " is-up" : vs.good < 0 ? " is-down" : "") + '" data-arm="' + esc(a) + '" data-metric="' + esc(m.id) + '"' + (v !== null ? ' data-sort-value="' + v + '"' : "") + '><button type="button" class="av-cellbtn av-sc-btn"' + traceObs({ alt: a, metric: m.id }, metricName(m) + ": " + ctx.arms.label(a)) + ' aria-label="' + esc(ctx.arms.label(a) + ", " + metricName(m) + ": " + h.main + ", " + h.sub + (iv ? ", 95% " + fmtVal(m, iv[0]) + " to " + fmtVal(m, iv[1]) : h.pooled ? ", pooled, no interval" : "") + (vs.word ? ", " + vs.word : "")) + '"><span class="av-sc-val av-num">' + esc(h.main) + (h.pooled ? '<i class="av-sc-pooled"' + tipAttr("Pooled over " + pooledWords(s) + ": no interval") + '>○</i>' : "") + '</span>' + viz + '<span class="av-sc-sub">' + esc(iv ? fmtVal(m, iv[0]) + "–" + fmtVal(m, iv[1]) : h.sub) + '</span>' + (h.small ? '<span class="av-sc-small">n = ' + s.n + '</span>' : "") + (s.invalid ? '<span class="av-sc-inv">' + s.invalid + ' invalid</span>' : "") + (vs.word ? '<span class="av-flag av-vsbase' + (vs.good > 0 ? " is-up" : vs.good < 0 ? " is-down" : "") + '"' + tipAttr(vs.tip) + '>' + esc(vs.word) + '</span>' : "") + '</button></td>';
  };
  const mHead = (m: Metric) => '<span class="av-sc-mname">' + esc(metricName(m)) + (m.primary ? '<span class="av-flag av-flag--primary">primary</span>' : "") + '</span><span class="av-sc-mkind">' + esc(m.kind + (m.unit && !isRate(m) ? " · " + m.unit : "") + (direction(m) ? " · " + dirWords(m) : "")) + '</span>';
  const groupOf = (a: string) => { const g = (data.alternatives || []).find(x => x && x.id === a)?.group; return Array.isArray(g) ? g.map(String) : typeof g === "string" && g ? [g] : []; };
  const aHead = (a: string) => ctx.arms.tag(a) + (a === withBase ? '<span class="av-flag av-flag--base">baseline</span>' : "") + (groupOf(a).length ? '<span class="av-sc-group">' + icon("layers") + esc(groupOf(a).join(" › ")) + '</span>' : "");
  // Alternatives run across by default; many alternatives, or orient "rows", run them down.
  const down = input.orient === "rows" || (input.orient !== "columns" && alts.length > ACROSS_MAX);
  const table = !down
    ? '<table class="av-table av-scorecard" data-av-scorecard="across"><caption class="av-sr">Scorecard: a row per metric, a column per alternative</caption><thead><tr><th scope="col">Metric</th>' + alts.map(a => '<th scope="col" data-arm="' + esc(a) + '"' + (a === withBase ? ' class="is-baseline"' : "") + '>' + aHead(a) + '</th>').join("") + '</tr></thead><tbody>' + ms.map(m => '<tr data-metric="' + esc(m.id) + '"><th scope="row">' + mHead(m) + '</th>' + alts.map(a => cell(m, a)).join("") + '</tr>').join("") + '</tbody></table>'
    : '<table class="av-table av-scorecard" data-av-scorecard="down"><caption class="av-sr">Scorecard: a row per alternative, a column per metric</caption><thead><tr><th scope="col">Alternative</th>' + ms.map(m => '<th scope="col" data-metric="' + esc(m.id) + '">' + mHead(m) + '</th>').join("") + '</tr></thead><tbody>' + alts.map(a => '<tr data-arm="' + esc(a) + '"' + (a === withBase ? ' class="is-baseline"' : "") + '><th scope="row">' + aHead(a) + '</th>' + ms.map(m => cell(m, a)).join("") + '</tr>').join("") + '</tbody></table>';
  const anyPooled = [...sums.values()].some(x => x.some(s => headline(s, metricOf(data, s.metric), center).pooled));
  const note = '<p class="av-chart-note">' + esc("Each cell is the alternative’s value on the metric: a rate, a " + center + ", a mean rank or the median level, with its 95% interval underneath where it has one. Bars place values within each metric’s own range; they are not scores. Order is the comparison’s, not a ranking." + (withBase ? " “Better” or “worse” than the baseline appears only where the metric names a direction and the difference’s 95% interval excludes zero." : "") + (anyPooled ? " ○ marks a value pooled over several cases, which carries no interval." : "") + " A dash is missing evidence, never zero.") + '</p>';
  return frame("scorecard", input, selectionNotes(data, ctx, f, alts, baseline) + metricNote + evidenceWarnings(data, ctx, ms.map(m => ({ m, sums: sums.get(m.id) || [] })), alts) + '<div class="av-table-wrap av-sc-wrap" tabindex="0" role="region" aria-label="Scorecard">' + table + '</div>' + note);
}

// ------------------------------------------------------------------ difference

/** The pairs a difference view compares: those it names (each a first and a second alternative), every pair, or each
 * alternative against the baseline. Named pairs that cannot be compared are returned with the reason. */
function pairsFor(alts: string[], given: DifferenceInput["pairs"], baseline: string): { pairs: Array<[string, string]>; refused: string[] } {
  const refused: string[] = [];
  if (Array.isArray(given)) {
    const pairs: Array<[string, string]> = [];
    for (const raw of given) {
      const p = strings(raw);
      if (p.length !== 2) { refused.push((p.length ? listWords(p.map(x => "<code>" + esc(x) + "</code>")) : "an empty pair") + " (a pair needs two different alternatives)"); continue; }
      if (p[0] === p[1]) { refused.push("<code>" + esc(p[0]) + "</code> against itself (a pair needs two different alternatives)"); continue; }
      const off = p.filter(x => !alts.includes(x));
      if (off.length) { refused.push("<code>" + esc(p[0]) + "</code> against <code>" + esc(p[1]) + "</code> (" + listWords(off.map(x => "<code>" + esc(x) + "</code>")) + " not among the alternatives shown)"); continue; }
      if (!pairs.some(([a, b]) => a === p[0] && b === p[1])) pairs.push([p[0], p[1]]);
    }
    return { pairs, refused };
  }
  if (given === "all" || (!baseline && given !== "baseline")) { const out: Array<[string, string]> = []; for (let i = 0; i < alts.length; i++) for (let j = i + 1; j < alts.length; j++) out.push([alts[j], alts[i]]); return { pairs: out, refused }; }
  return { pairs: baseline && alts.includes(baseline) ? alts.filter(a => a !== baseline).map(a => [a, baseline] as [string, string]) : [], refused };
}

export function difference(input: DifferenceInput, ctx: RenderContext): string {
  input = input || {};
  const data = cmpOf(input, ctx);
  if (!data) return frame("difference", input, empty("This view needs a comparison."));
  const f = filterOf(input), ev = evidenceAs(data, f);
  // A difference reads one metric unless the view names several: the one it names, else the primary.
  const named = strings(input.metrics).length ? strings(input.metrics) : text(input.metric) ? [text(input.metric)] : [];
  const unknownMetrics = named.filter(id => !metricOf(data, id));
  const ms = named.length ? metricsOf(data, named) : [pickMetric(data, undefined).m].filter((m): m is Metric => !!m);
  const metricNote = unknownMetrics.length ? '<p class="av-chart-note">' + icon("alert") + 'The comparison names no metric ' + listWords(unknownMetrics.map(x => '<code>' + esc(x) + '</code>')) + '.</p>' : "";
  if (!ms.length) return frame("difference", input, empty(named.length ? "The comparison names none of the metrics this view asks for." : "The comparison has no metrics.") + metricNote);
  const center: Center = input.center === "median" ? "median" : "mean";
  const baseline = text(input.baseline) || (typeof data.baseline === "string" ? data.baseline : "");
  const alts = altOrder(data, f).filter(a => alternativeIds(data).includes(a));
  const identical = identicalGroups(data, input.identical);
  const chosen = pairsFor(alts, input.pairs, baseline);
  let pairs = chosen.pairs;
  // Identical copies against each other, for chance, when not already among the pairs.
  const chancePairs = identical.flatMap(g => g.slice(1).map(x => [x, g[0]] as [string, string])).filter(([x, y]) => alts.includes(x) && alts.includes(y));
  const extra = chancePairs.filter(([x, y]) => !pairs.some(([p, q]) => (p === x && q === y) || (p === y && q === x)));
  pairs = [...pairs, ...extra];
  const refusedNote = chosen.refused.length ? '<p class="av-chart-note">' + icon("alert") + 'Left out ' + (chosen.refused.length === 1 ? "a pair" : chosen.refused.length + " pairs") + ': ' + chosen.refused.join("; ") + '.</p>' : "";
  const notes = selectionNotes(data, ctx, f, alts, Array.isArray(input.pairs) || input.pairs === "all" ? "" : baseline) + metricNote + refusedNote;
  if (!pairs.length) return frame("difference", input, notes + empty(alts.length < 2 ? "A difference needs two alternatives." : "Name a baseline or pairs to compare."));
  if (pairs.length > 120) return frame("difference", input, notes + empty(fmtInt(pairs.length) + " pairs are too many to read at once; name a baseline or the pairs to compare."));
  const same = (a: string, b: string) => identical.some(g => g.includes(a) && g.includes(b));
  // A threshold is in one metric's units, so it is drawn only when the view shows one metric.
  const thrGiven = input.threshold !== undefined && input.threshold !== null;
  const thrNote = thrGiven && ms.length > 1 ? '<p class="av-chart-note">' + icon("alert") + 'A threshold is in the units of one metric, and this view shows ' + ms.length + ', so it is not drawn; show one metric to set it against.</p>' : "";
  const inPairs = uniqIds(pairs.flat());
  const sections = ms.map(m => {
    let ds = pairs.map(([a, b]) => { const d = diffOf(ev, m.id, a, b, f) as MetricDifference; return { a, b, d, at: diffAt(d, center) }; });
    if (input.sort === "difference") ds = ds.slice().sort((x, y) => (y.at.est ?? -Infinity) - (x.at.est ?? -Infinity));
    const thr = m.kind === "ordinal" || ms.length > 1 ? null : thresholdOf(input.threshold === undefined ? undefined : input.threshold, undefined);
    const chance = Math.max(0, ...ds.filter(x => same(x.a, x.b)).map(x => Math.abs(x.at.est ?? 0)));
    const vals: number[] = [0];
    for (const x of ds) { const e = x.at.est, iv = x.at.iv; if (isNum(e)) vals.push(e); if (iv) vals.push(iv[0], iv[1]); }
    if (chance) vals.push(chance, -chance);
    if (thr) vals.push(thr.value);
    let lo = Math.min(...vals), hi = Math.max(...vals);
    const span = hi - lo || (isRate(m) ? 0.2 : m.kind === "ordinal" ? 0.5 : 1);
    lo -= span * 0.06; hi += span * 0.06;
    if (isRate(m)) { lo = Math.max(-1, lo); hi = Math.min(1, hi); }
    if (m.kind === "ordinal") { lo = Math.max(-0.5, lo); hi = Math.min(0.5, hi); }
    const dom = domainOf(undefined, [lo, hi]);
    const s = scale(Math.min(dom.lo, lo), Math.max(dom.hi, hi));
    const dir = direction(m);
    const rows = ds.map(x => {
      const e = x.at.est, iv = x.at.iv, ident = same(x.a, x.b);
      const v = verdict(m, iv);
      const word = ident ? '<span class="av-dword av-dword--chance">chance</span>' : v.word ? '<span class="av-dword av-dword--' + (v.place === "spans" ? "flat" : v.good > 0 ? "up" : v.good < 0 ? "down" : "flat") + '">' + esc(v.word) + '</span>' : "";
      const tone = ident ? " is-chance" : v.good > 0 ? " is-up" : v.good < 0 ? " is-down" : "";
      const pooled = isNum(e) && !iv;
      const band = chance && !ident ? '<span class="av-band av-band--chance" style="left:' + pc(s, -chance) + ';width:' + (Math.max(0.002, s.at(chance) - s.at(-chance)) * 100).toFixed(3) + '%"' + tipAttr("Identical copies differed by up to " + fmtDiffVal(m, chance) + ": chance alone") + '></span>' : "";
      const bar = isNum(e) ? '<span class="av-dbar' + tone + '" style="left:' + pc(s, Math.min(0, e)) + ';width:' + (Math.abs(s.at(e) - s.at(0)) * 100).toFixed(3) + '%"></span>' : "";
      const plain = ctx.arms.label(x.a) + " vs " + ctx.arms.label(x.b);
      const track = isNum(e) ? band + (thr ? refLine(s, thr.value, thr.label, "av-ref--threshold") : "") + bar + intervalMark(s, { lo: iv?.[0], hi: iv?.[1], est: e, mark: ctx.arms.glyph(x.a), hollow: pooled, cls: tone.trim() || undefined, style: "--c:" + ctx.arms.color(x.a), tip: metricName(m) + ", " + plain + ": " + fmtDiffVal(m, e) + (iv ? " (95% " + fmtDiffVal(m, iv[0]) + " to " + fmtDiffVal(m, iv[1]) + ")" : pooled ? ", no interval" : "") + (x.d.n ? ", n " + x.d.n[0] + " vs " + x.d.n[1] : "") }) : '<span class="av-track-empty">' + esc(x.at.method) + '</span>';
      return '<div class="av-drow is-head' + (ident ? " is-identical" : "") + ' is-traceable" data-arm="' + esc(x.a) + '" data-versus="' + esc(x.b) + '"' + (isNum(e) ? ' data-sort-value="' + e + '"' : "") + traceObs({ alt: [x.a, x.b], metric: m.id }, metricName(m) + ": " + plain) + ' role="button" tabindex="0" aria-label="' + esc(plain + ": " + fmtDiffVal(m, e) + (iv ? ", 95% interval " + fmtDiffVal(m, iv[0]) + " to " + fmtDiffVal(m, iv[1]) : "") + (ident ? ", identical copies: chance" : v.word ? ", " + v.word : "") + ". Open the evidence.") + '">' +
        '<div class="av-drow-label">' + ctx.arms.tag(x.a) + '<span class="av-vs">vs</span>' + ctx.arms.tag(x.b, { id: false }) + (ident ? '<span class="av-flag av-flag--ident">identical copies</span>' : "") + '</div>' +
        '<div class="av-drow-track av-track" dir="ltr">' + track + '</div>' +
        '<div class="av-drow-value"><span class="av-dval av-num">' + esc(fmtDiffVal(m, e)) + '</span>' + word + (iv ? '<span class="av-dsub av-num">95% ' + esc(fmtDiffVal(m, iv[0])) + ' to ' + esc(fmtDiffVal(m, iv[1])) + '</span>' : pooled ? '<span class="av-dsub">no interval</span>' : "") + (x.d.n ? '<span class="av-dcounts av-num">n ' + x.d.n[0] + ' vs ' + x.d.n[1] + '</span>' : "") + '</div></div>';
    }).join("");
    const methods = [...new Set(ds.map(x => x.at.method).filter(Boolean))];
    const what = m.kind === "ordinal" ? "Probability of superiority minus one half: how often a rating of the first beats one of the second, ties counting half; 0 means neither tends higher." : m.kind === "preference" ? "Net share of decisive head-to-head judgments: wins minus losses over decisive ones." : m.kind === "rank" ? "Difference in " + (center === "median" ? "median" : "mean") + " rank: negative means placed nearer first." : isRate(m) ? "Difference in rates, in percentage points." : "Difference in " + (center === "median" ? "medians" : "means") + (m.unit ? ", in " + m.unit : "") + ".";
    const ticks = domainOf(undefined, [s.lo, s.hi]).ticks.filter(t => t >= s.lo && t <= s.hi);
    // Each metric's set is a named group within the view, not a landmark: two difference views of one metric would
    // otherwise put two landmarks of the same name on the page.
    return '<section class="av-diffset" data-metric="' + esc(m.id) + '" role="group" aria-label="' + esc(metricName(m)) + '"><header class="av-diffset-head"><p class="av-diffset-title">' + esc(metricName(m)) + '</p><p class="av-diffset-sub">' + esc(what + (dir ? " " + dirWords(m).charAt(0).toUpperCase() + dirWords(m).slice(1) + "." : " This metric names no better direction, so differences are higher or lower, never better or worse.")) + '</p></header>' +
      '<div class="av-chart av-contrast" style="' + gridStyle(s, ticks, [0]) + '" data-av-reveal>' + rows + '<div class="av-drow av-drow--axis" aria-hidden="true"><span></span>' + axisRow(s, ticks, x => (x === 0 ? "0" : fmtDiffVal(m, x))) + '<span></span></div></div>' +
      (input.method === false ? "" : '<p class="av-chart-note">' + icon("ruler") + esc(methods.map(x => x.charAt(0).toUpperCase() + x.slice(1)).join(". ") + ".") + '</p>') + '</section>';
  }).join("");
  const legend = '<div class="av-legend"><span class="av-lg"><i class="av-lg-iv"></i>95% interval</span><span class="av-lg"><i class="av-lg-ring"></i>no interval</span>' + (identical.length ? '<span class="av-lg"><i class="av-lg-band"></i>spread between identical copies (chance alone)</span>' : "") + '<span class="av-lg av-lg--note">first minus second · “better” and “worse” only where the interval excludes zero and the metric names a direction</span>' + (input.sort === "difference" ? '<span class="av-lg av-lg--note">' + icon("sort") + 'sorted by difference</span>' : "") + '</div>';
  const table = dataTable("Differences", ["Metric", "First", "Second", "Difference", "95% interval", "Method"], ms.flatMap(m => pairs.map(([a, b]) => { const at = diffAt(diffOf(ev, m.id, a, b, f), center); return [metricName(m), ctx.arms.label(a), ctx.arms.label(b), fmtDiffVal(m, at.est), at.iv ? fmtDiffVal(m, at.iv[0]) + " to " + fmtDiffVal(m, at.iv[1]) : "", at.method]; })), { hidden: true });
  return frame("difference", input, notes + thrNote + evidenceWarnings(data, ctx, ms.map(m => ({ m, sums: summarize(ev, m.id, f) })), inPairs) + sections + legend + (extra.length ? '<p class="av-chart-note">Identical copies are compared with each other too: their difference is what chance alone produces.</p>' : "") + table);
}
const uniqIds = (xs: string[]) => [...new Set(xs)];

// ------------------------------------------------------------------ hierarchy

export function hierarchy(input: HierarchyInput, ctx: RenderContext): string {
  input = input || {};
  const data = cmpOf(input, ctx);
  if (!data) return frame("hierarchy", input, empty("This view needs a comparison."));
  const { m, missing } = pickMetric(data, input.metric);
  if (!m) return frame("hierarchy", input, empty(missing ? "The comparison names no metric “" + missing + "”." : "The comparison has no metric to group."));
  const f = filterOf(input), ev = evidenceAs(data, f);
  const center: Center = input.center === "median" ? "median" : "mean";
  const titled = Object.assign({}, input, { title: input.title ?? "Groups: " + metricName(m) });
  const levels = m.kind === "ordinal" ? ordinalLevels(data, m) : [];
  const altSums = summarize(ev, m.id, f);
  const shown = altSums.map(s => s.alternative);
  const notes = selectionNotes(data, ctx, f, shown, "") + evidenceWarnings(data, ctx, [{ m, sums: altSums }], shown);
  const maxDepth = Math.max(0, ...(data.alternatives || []).map(a => groupPath(a && a.group).length));
  const depthCap = maxDepth ? (isNum(input.depth) ? Math.max(1, Math.min(maxDepth, Math.floor(input.depth))) : maxDepth) : 0;
  // Every node: groups at each depth, then the alternatives under the deepest group shown.
  type HNode = { depth: number; path: string[]; s: MetricSummary; members: string[]; alt?: string };
  const nodes: HNode[] = [];
  const groupsAt = Array.from({ length: depthCap }, (_, d) => summarizeGroups(ev, m.id, d, f));
  const walk = (prefix: string[], d: number) => {
    if (d >= depthCap) return;
    for (const g of groupsAt[d].filter(x => prefix.every((p, i) => x.path[i] === p) && x.path.length === d + 1)) {
      nodes.push({ depth: d, path: g.path, s: g, members: g.members });
      walk(g.path, d + 1);
      // Members not inside a deeper group shown sit directly under this one.
      const deeper = d + 1 < depthCap ? groupsAt[d + 1].filter(x => g.path.every((p, i) => x.path[i] === p)).flatMap(x => x.members) : [];
      for (const a of g.members) { if (deeper.includes(a)) continue; const s = altSums.find(x => x.alternative === a); if (s) nodes.push({ depth: d + 1, path: [...g.path, a], s, members: [a], alt: a }); }
    }
  };
  walk([], 0);
  const ungrouped = altSums.filter(s => !nodes.some(n => n.alt === s.alternative));
  const vals: number[] = [];
  for (const n of nodes) { const v = centerOf(n.s, m, center), iv = intervalOf(n.s, m, center); if (v !== null) vals.push(v); if (iv) vals.push(iv[0], iv[1]); }
  for (const s0 of ungrouped) { const v = centerOf(s0, m, center), iv = intervalOf(s0, m, center); if (v !== null) vals.push(v); if (iv) vals.push(iv[0], iv[1]); }
  const dom = domainOf(m, vals);
  const s = scale(dom.lo, dom.hi);
  // A row opens its evidence, so it is a button, and a button carries no level: its place in the tree is said in its
  // name instead ("Bus 14, in Transit"), and a group's name says how many members it pools.
  const row = (n: HNode, loose = false) => {
    const h = headline(n.s, m, center), v = centerOf(n.s, m, center), iv = intervalOf(n.s, m, center);
    const track = m.kind === "ordinal" ? levelsBar(n.s.levels || levels, n.s.counts || [], n.s.medianLevel) : v === null ? '<span class="av-track-empty">no valid values</span>' : intervalMark(s, { lo: iv?.[0], hi: iv?.[1], est: v, mark: n.alt ? ctx.arms.glyph(n.alt) : '<i class="av-dot av-dot--group"></i>', hollow: h.pooled, style: n.alt ? "--c:" + ctx.arms.color(n.alt) : "", tip: h.main + (iv ? " (95% " + fmtVal(m, iv[0]) + " to " + fmtVal(m, iv[1]) + ")" : "") });
    const head = n.alt ? ctx.arms.tag(n.alt) : '<span class="av-grouptag">' + icon("layers") + esc(n.path[n.path.length - 1]) + '<span class="av-muted av-num">' + n.members.length + '</span></span>';
    const sub = iv ? "95% " + fmtVal(m, iv[0]) + " to " + fmtVal(m, iv[1]) : h.pooled ? "pooled over " + pooledWords(n.s) + ": no interval" : h.sub;
    return '<div class="av-lrow av-hrow is-traceable' + (n.alt ? " is-leaf" : " is-group") + (loose ? " is-loose" : "") + '" style="--d:' + n.depth + '"' + (n.alt ? ' data-arm="' + esc(n.alt) + '"' : ' data-group="' + esc(n.path.join(" › ")) + '"') + traceObs({ alt: n.members, metric: m.id }, metricName(m) + ": " + (n.alt ? ctx.arms.label(n.alt) : n.path.join(" › "))) + ' role="button" tabindex="0" aria-label="' + esc((n.alt ? ctx.arms.label(n.alt) + (n.path.length > 1 ? ", in " + n.path.slice(0, -1).join(" › ") : "") : "Group " + n.path.join(" › ") + ", " + plural(n.members.length, "member")) + ": " + h.main + ", " + h.sub + ". Open the evidence.") + '">' +
      '<div class="av-lrow-label av-hrow-label">' + head + smallFlag(h.small ? n.s.n : 0) + '</div><div class="av-lrow-track av-track' + (m.kind === "ordinal" ? " av-track--ord" : "") + '" dir="ltr">' + track + '</div>' +
      '<div class="av-lrow-value"><span class="av-rate"><span class="av-rate-main">' + esc(h.main) + '</span><span class="av-rate-sub">' + esc(sub) + '</span></span></div></div>';
  };
  const chart = (inner: string) => '<div class="av-chart av-metric av-hier" style="' + (m.kind === "ordinal" ? "" : gridStyle(s, dom.ticks, [])) + '" data-av-reveal><div class="av-chart-head" aria-hidden="true"><span>' + (nodes.length ? "Group" : "Alternative") + '</span><span class="av-chart-head-track">' + esc(metricName(m)) + '</span><span class="av-chart-head-value">Value</span></div>' + inner + (m.kind === "ordinal" ? "" : '<div class="av-lrow av-lrow--axis" aria-hidden="true"><span></span>' + axisRow(s, dom.ticks, x => fmtVal(m, x)) + '<span></span></div>') + '</div>';
  const looseRows = ungrouped.map(u => row({ depth: 0, path: [u.alternative], s: u, members: [u.alternative], alt: u.alternative }, true)).join("");
  if (!nodes.length) return frame("hierarchy", titled, notes + empty("No alternative names a group" + (maxDepth ? " among those shown" : "") + ", so there is nothing to nest; the alternatives are listed as they are.") + (looseRows ? chart(looseRows) : ""));
  const between = input.between === false ? "" : betweenSiblings(ev, m, f, center, depthCap);
  const body = chart(nodes.map(n => row(n)).join("") + looseRows) +
    '<div class="av-legend">' + (m.kind === "ordinal" ? levelsLegend(levels, m) : '<span class="av-lg"><i class="av-lg-iv"></i>95% interval</span><span class="av-lg"><i class="av-dot av-dot--group av-lg-dot"></i>a group: its members’ evidence pooled</span>') + (ungrouped.length ? '<span class="av-lg av-lg--note">' + plural(ungrouped.length, "alternative") + ' without a group listed last</span>' : "") + '</div>' +
    (input.method === false ? "" : methodLine(nodes.map(n => n.s), "A group pools its members’ evidence: its value is not an average of member values", m, center)) + between;
  return frame("hierarchy", titled, notes + body);
}

/** Differences between sibling groups at every depth shown: groups that share their parent, later minus earlier. */
function betweenSiblings(ev: Comparison, m: Metric, f: ReturnType<typeof filterOf>, center: Center, depthCap: number): string {
  const rows: string[] = [];
  for (let d = 0; d < depthCap; d++) {
    const g = groupComparison(ev, d, f);
    const ids = Object.keys(g.members);
    const parents = uniqIds(ids.map(id => g.paths[id].slice(0, d).join(" › ")));
    for (const parent of parents) {
      const sib = ids.filter(id => g.paths[id].slice(0, d).join(" › ") === parent);
      for (let i = 0; i < sib.length; i++) for (let j = i + 1; j < sib.length; j++) {
        const at = diffAt(diffOf(g, m.id, sib[j], sib[i]), center);
        const v = verdict(m, at.iv);
        rows.push('<tr data-depth="' + d + '"><th scope="row">' + esc(g.paths[sib[j]][d]) + ' <span class="av-vs">vs</span> ' + esc(g.paths[sib[i]][d]) + (parent ? ' <span class="av-muted">in ' + esc(parent) + '</span>' : "") + '</th><td class="av-num">' + esc(fmtDiffVal(m, at.est)) + (v.word ? ' <span class="av-dword av-dword--' + (v.good > 0 ? "up" : v.good < 0 ? "down" : "flat") + '">' + esc(v.word) + '</span>' : "") + '</td><td class="av-num">' + (at.iv ? esc(fmtDiffVal(m, at.iv[0]) + " to " + fmtDiffVal(m, at.iv[1])) : '<span class="av-muted">none</span>') + '</td><td class="av-muted">' + esc(at.method) + '</td></tr>');
      }
    }
  }
  if (!rows.length) return "";
  return '<div class="av-subhead">' + icon("compare") + 'Between sibling groups</div><div class="av-table-wrap" tabindex="0" role="region" aria-label="Differences between sibling groups"><table class="av-table av-table--mini"><thead><tr><th scope="col">Groups (later minus earlier)</th><th scope="col">Difference</th><th scope="col">95% interval</th><th scope="col">Method</th></tr></thead><tbody>' + rows.join("") + '</tbody></table></div>';
}
