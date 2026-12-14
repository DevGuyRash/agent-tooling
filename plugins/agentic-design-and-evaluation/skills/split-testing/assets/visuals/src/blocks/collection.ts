/** The collection's evidence views. A collection decides nothing: every view shows each report's own decision, and every
 * number is a report's own evidence, read from the shared collection model (../collection.ts) and nowhere else.
 *
 * One visual language runs through every view: the setup row. A setup sits on its report's own measure as one mark at its
 * case-balanced value (each case weighted equally), the reference as a ring, every case's own value as a tick beside it and,
 * where the counts allow one, its 95% interval as a capped whisker. A change from the reference is drawn on the setup's own
 * row, as a line from the reference's value over the cases both ran to the setup's mark, and is called better or worse only
 * where its interval excludes zero and the measure names a direction. The exact words (k of n, what a value pools) are
 * always printed, never only hovered, so a pooled count can never hide an uneven mix of cases. Anything a view leaves out
 * is said where it is left out. More detail opens over the page, never inside it, so asking for it moves nothing. */
import type { RenderContext, ReportSpec } from "../model";
import { createContext } from "../model";
import type { CaseValue, CollectionModel, MemberGain, MemberMeasure, MemberRow, MemberSummary } from "../collection";
import { caseBalanced, collectionModel, matchRows, measureKey, measuresApart, relativeMeasure, sameMeasure, selectGroups, selectMembers } from "../collection";
import { placement } from "../stats";
import { esc, fmtInt, fmtNum, fmtUsd, isNum, niceTicks } from "../core";
import { frame, empty } from "./frame";
import type { FrameInput } from "./frame";
import { dataTable, icon, inline, listWords, pctRange, plural, prose, tipAttr } from "../ui";
import { isObject, strings, text, uniq } from "./common";
import { ladder, verdict, verdictIcons, verdictWords } from "./trial";
import { fmtRate } from "./cmp";

interface Subset extends FrameInput { members?: string[]; themes?: string[] }
export const INDEX_LAYOUTS = ["cards", "list", "table", "matrix"] as const;
const VERDICTS = ["adopt", "reject", "mixed", "inconclusive", "none"] as const;

// ------------------------------------------------------------------ shared words

function modelOf(ctx: RenderContext): CollectionModel | null { return ctx.collection && Array.isArray(ctx.collection.members) ? collectionModel(ctx.collection) : null; }
const link = (id: string) => "#report/" + id;
const pairLink = (a: string, b: string) => "#compare/" + a + "/" + b;
const nameOf = (s: MemberSummary) => s.short || s.title;
const plainHead = (s: string) => s.replace(/\*\*|__|\x60/g, "");
const cap = (s: string) => s ? s.charAt(0).toUpperCase() + s.slice(1) : s;
const pc = (x: number) => (Math.max(0, Math.min(1, x)) * 100).toFixed(3) + "%";
const pct = (x: number) => x.toFixed(3) + "%";
const SEP = "\u0001";
const needs = (kind: string, input: FrameInput) => frame(kind, input, empty("This view needs a collection."));
const MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];

/** A report's own decision as a stamp: its icon and words carry it, the colour only repeats them. */
function stampHtml(s: MemberSummary, extra = ""): string {
  return '<span class="av-cx-stamp av-v--' + s.verdict + '">' + (verdictIcons[s.verdict] || "") + '<span class="av-cx-stamp-text">' + esc(s.stamp || verdictWords[s.verdict]) + '</span>' + (extra ? '<span class="av-cx-stamp-extra">' + extra + '</span>' : "") + '</span>';
}

const level = (m: MemberMeasure, v: number) => (m.levels || [])[Math.round(v)] ?? fmtNum(v);
/** A value on a member's measure, in its words: a rate, a number with its unit, or a quoted level. */
function fmtMeasure(m: MemberMeasure | null, v: number | null | undefined): string {
  if (!m || !isNum(v)) return "—";
  if (m.percent) return fmtRate(v);
  if (m.kind === "ordinal") return "“" + level(m, v) + "”";
  return fmtNum(v) + (m.unit ? " " + m.unit : "");
}
/** The same value on an axis: levels unquoted. */
const axisWord = (m: MemberMeasure, v: number) => m.kind === "ordinal" ? level(m, v) : m.percent ? Math.round(v * 100) + "%" : fmtNum(v) + (m.unit ? " " + m.unit : "");
/** A change on a member's measure: points for rates, the unit otherwise. Zero carries no sign. */
function fmtChange(m: MemberMeasure | null, d: number | null | undefined): string {
  if (!m || !isNum(d)) return "—";
  const sign = d > 0 ? "+" : d < 0 ? "−" : "";
  if (m.percent) { const p = Math.abs(d * 100), r = p > 0 && p < 0.95 ? p.toFixed(1) : String(Math.round(p)); return (r === "0" ? "" : sign) + r + " pts"; }
  const n = fmtNum(Math.abs(d));
  return (n === "0" ? "" : sign) + n + (m.unit ? " " + m.unit : "");
}
/** A change at a glance: a zero change is ±0, so it is never read as a missing value. */
const chipChange = (m: MemberMeasure | null, d: number | null | undefined) => { const s = fmtChange(m, d); return /^\d/.test(s) && /^0(\s|$)/.test(s) ? "±" + s : s; };
const changeRange = (m: MemberMeasure | null, iv: [number, number]) => fmtChange(m, iv[0]) + " to " + fmtChange(m, iv[1]);
function valueRange(m: MemberMeasure, iv: [number, number]): string {
  if (m.percent) return pctRange(iv);
  if (m.kind === "ordinal") return level(m, iv[0]) + "–" + level(m, iv[1]);
  return fmtNum(iv[0]) + "–" + fmtNum(iv[1]) + (m.unit ? " " + m.unit : "");
}
/** Whether a change may be called better or worse: its interval excludes zero and the measure names a direction. */
function toneOf(m: MemberMeasure | null, g: { delta: number | null; interval: [number, number] | null }): "up" | "down" | "" {
  if (!m || m.better === "none" || !g.interval || !isNum(g.delta)) return "";
  const p = placement(g.interval, 0);
  if (p === "spans") return "";
  return (p === "above") === (m.better === "higher") ? "up" : "down";
}
const nounOf = (e: { n: number; noun: string }) => fmtInt(e.n) + " " + (e.n === 1 ? e.noun : e.noun + "s");
function evidenceWords(s: MemberSummary): string {
  return s.evidence.map(e => nounOf(e) + (e.invalid ? " (" + fmtInt(e.invalid) + " invalid)" : "")).join(" · ");
}
const evidenceTotal = (s: MemberSummary) => s.evidence.reduce((t, e) => t + e.n, 0);
const invalidTotal = (s: MemberSummary) => s.evidence.reduce((t, e) => t + (e.invalid || 0), 0);
function casesWordsOf(s: MemberSummary): string {
  const n = s.cases.length;
  if (!n) return s.noCase ? "evidence naming no case" : "";
  return plural(n, "case") + (s.noCase ? ", plus evidence naming no case" : "");
}
function themeLabel(model: CollectionModel, id: string): string { return model.themes.find(t => t.id === id)?.label || id || "No theme"; }
function utcTime(ms: number | null): string {
  if (!isNum(ms)) return "";
  const d = new Date(ms);
  return isNaN(d.getTime()) ? "" : String(d.getUTCHours()).padStart(2, "0") + ":" + String(d.getUTCMinutes()).padStart(2, "0") + " UTC";
}
const whenWords = (s: MemberSummary) => [s.dates || "", utcTime(s.time)].filter(Boolean).join(" · ");
/** A sortable instant: the day, then its time where one is written. A day alone sorts before the timed reports of its day. */
const sortKey = (s: MemberSummary) => s.date ? s.date + (isNum(s.time) ? "T" + String(s.time - Date.parse(s.date + "T00:00:00Z")).padStart(9, "0") : "") : "";
/** A change in cost per run, as a share of the reference's (−0.2 is 20% cheaper), in whole percent. */
const costWords = (v: number) => { const p = Math.round(Math.abs(v) * 100); return p === 0 ? "0%" : (v > 0 ? "+" : "−") + p + "%"; };

// ------------------------------------------------------------------ one setup's evidence

const isRateKind = (m: MemberMeasure) => m.percent && (m.kind === "binary" || m.kind === "count");
const valued = (r: MemberRow) => (r.perCase || []).filter(c => c.n > 0 && c.value !== null);
/** Whether a setup's value pools more than one group of evidence, so its case-balanced value is worth stating. */
const pooled = (m: MemberMeasure, r: MemberRow) => !relativeMeasure(m) && (r.perCase || []).length > 1 && isNum(r.balanced);
/** Where a setup's mark sits: its case-balanced value, or its own value where nothing is pooled. */
const markAt = (r: MemberRow): number | null => isNum(r.balanced) ? r.balanced : isNum(r.value) ? r.value : null;
/** How far the pooled value is from the case-balanced one: a visible sign that the cases were run unevenly. */
function uneven(m: MemberMeasure, r: MemberRow): boolean {
  if (!pooled(m, r) || !isNum(r.value) || m.kind === "ordinal") return false;
  const span = (m.domain[1] - m.domain[0]) || 1;
  return Math.abs((r.value as number) - (r.balanced as number)) / span >= 0.02;
}
function balancedWords(m: MemberMeasure, v: number | null): string {
  return m.kind === "ordinal" ? "median level " + fmtMeasure(m, v) : fmtMeasure(m, v);
}
/** A setup in words: its exact value, its interval or why it has none, its case-balanced value, and whether it is the reference. */
function rowWords(m: MemberMeasure, r: MemberRow): string {
  const iv = r.interval ? ", 95% interval " + valueRange(m, r.interval) : r.cases > 1 ? ", no interval (pooled over " + r.over + ")" : "";
  return r.label + ": " + r.text + iv + (pooled(m, r) ? "; case-balanced " + balancedWords(m, r.balanced) : "") + (r.invalid ? "; " + fmtInt(r.invalid) + " invalid" : "") + (r.baseline ? "; the reference" : "");
}
/** A change from the reference in words, for every view. */
function gainParts(s: MemberSummary, g: MemberGain): { delta: string; range: string; tone: "up" | "down" | ""; path: string; base: string } {
  const m = s.measure!;
  const base = s.rows.find(r => r.id === g.base)?.label || g.base;
  const tone = toneOf(m, g);
  const delta = isNum(g.delta) ? fmtChange(m, g.delta) : m.kind === "ordinal" && isNum(g.from) && isNum(g.to) ? fmtMeasure(m, g.from) + " → " + fmtMeasure(m, g.to) : "no change taken";
  const range = g.interval ? "95% " + changeRange(m, g.interval) : isNum(g.delta) && g.cases > 1 ? "no interval: pooled over " + g.over : m.kind === "ordinal" && isNum(g.from) ? "no size or interval for levels" : isNum(g.delta) ? "no interval" : "";
  const path = isNum(g.from) && isNum(g.to) && isNum(g.delta) ? fmtMeasure(m, g.from) + " → " + fmtMeasure(m, g.to) : "";
  return { delta, range, tone, path, base };
}
/** A change's interval in print; a change averaged over several cases has none, said briefly with the reason on its tip. */
function rangeHtml(g: MemberGain, range: string): string {
  if (!range) return "";
  if (!g.interval && isNum(g.delta) && g.cases > 1) return '<span class="av-cx-noiv"' + tipAttr(cap(range) + ". A change averaged over several cases carries no interval; each case keeps its own, case by case.") + '>no interval</span>';
  return '<span class="av-cx-range av-num">' + esc(range) + '</span>';
}
const toneWord = (t: "up" | "down" | "") => t ? '<span class="av-cx-tone av-cx-tone--' + t + '">' + (t === "up" ? "better" : "worse") + '</span>' : "";
/** The setup's own change from its reference: one per setup and model, none for the reference itself. */
const gainOf = (s: MemberSummary, r: MemberRow) => r.baseline ? undefined : s.gains.find(g => g.arm === r.id && g.lane === r.lane);
/** The part of a change's method that says it covers only some of the cases, shown in print; the rest is on its tip. */
const partial = (g: MemberGain) => (/(?:^|;\s*)([^;]*\bcovers only\b[^;]*)/.exec(g.method || "") || [])[1]?.trim() || "";

/** A measure's scale: where a value sits on it, and its ticks (the inner ones minor, shown where the rail has room). */
interface Axis { at: (v: number) => string; frac: (v: number) => number; ticks: Array<{ v: number; minor: boolean }> }
function axisOf(m: MemberMeasure): Axis {
  const [lo, hi] = m.domain;
  const frac = (v: number) => (v - lo) / ((hi - lo) || 1);
  const at = (v: number) => pc(frac(v));
  const inner = (vs: number[]) => vs.map((v, i) => ({ v, minor: i !== 0 && i !== vs.length - 1 }));
  if (m.percent) return { at, frac, ticks: [0, 0.25, 0.5, 0.75, 1].map((v, i) => ({ v, minor: i % 2 === 1 })) };
  if (m.kind === "ordinal") return { at, frac, ticks: inner((m.levels || []).map((_, j) => j)) };
  return { at, frac, ticks: inner(niceTicks(lo, hi, 4).filter(t => t >= lo && t <= hi)) };
}
/** A scale's labels; one at an end of the scale is set inside it, so it never reaches past the rail. */
const axisRow = (m: MemberMeasure, ax: Axis, cls: string) => '<div class="' + cls + '" dir="ltr" aria-hidden="true">' + ax.ticks.map(t => { const edge = ax.frac(t.v) <= 0.001 ? " is-lo" : ax.frac(t.v) >= 0.999 ? " is-hi" : ""; return '<span class="' + ((t.minor ? "is-minor" : "") + edge).trim() + '" style="left:' + ax.at(t.v) + '">' + esc(axisWord(m, t.v)) + '</span>'; }).join("") + '</div>';
function measureWords(m: MemberMeasure): string {
  return m.label + (m.better !== "none" ? " · " + m.better + " is better" : "") + (m.percent ? "" : " · its own scale");
}

/** A setup's rail: grid, each case's value and their spread, the 95% whisker, its change as a line from the reference's
 * value with a ring where it starts, and the mark. A focusable mark carries the setup's words for keyboard and assistive use. */
function rail(s: MemberSummary, r: MemberRow, ax: Axis, focus: boolean): string {
  const m = s.measure!;
  const g = gainOf(s, r);
  const at = markAt(r);
  const span = (a: number, b: number) => 'left:' + ax.at(Math.min(a, b)) + ';width:calc(' + ax.at(Math.max(a, b)) + ' - ' + ax.at(Math.min(a, b)) + ')';
  const grid = ax.ticks.map(t => '<i class="av-cx-grid' + (t.minor ? " is-minor" : "") + '" style="left:' + ax.at(t.v) + '"></i>').join("");
  const cases = pooled(m, r) ? valued(r).map(c => c.value as number) : [];
  const spread = cases.length > 1 ? '<i class="av-cx-spread" style="' + span(Math.min(...cases), Math.max(...cases)) + '"></i>' : "";
  const ticks = cases.map(v => '<i class="av-cx-tick" style="left:' + ax.at(v) + '"></i>').join("");
  const whisker = r.interval ? '<i class="av-cx-whisker" style="' + span(r.interval[0], r.interval[1]) + '"></i>' : "";
  const moved = !!g && isNum(g.from) && isNum(g.to) && g.from !== g.to;
  const tone = g ? toneOf(m, g) : "";
  const line = moved ? '<i class="av-shift-line' + (tone ? " is-" + tone : "") + ((g!.to as number) < (g!.from as number) ? " is-left" : "") + '" style="' + span(g!.from as number, g!.to as number) + '"></i><i class="av-cx-ghost" style="left:' + ax.at(g!.from as number) + '"></i>' : "";
  const words = rowWords(m, r);
  const mark = isNum(at) ? '<span class="av-cx-mark' + (r.baseline ? " is-ref" : "") + (pooled(m, r) ? " is-balanced" : "") + '" style="left:' + ax.at(at) + '"' + tipAttr(words) + (focus ? ' tabindex="0" role="img" aria-label="' + esc(words) + '"' : "") + '>' + s.arms.glyph(r.id) + '</span>' : "";
  return '<span class="av-cx-rail" dir="ltr"' + (focus ? "" : ' aria-hidden="true"') + ' style="--c:' + s.arms.color(r.id) + '">' + grid + spread + whisker + ticks + line + mark + '</span>';
}
/** The setup's own change in print: its size, whether it is better or worse, the values it runs between, its interval, and
 * the cases it leaves out; how it is taken is on its tip. */
function changeWords(s: MemberSummary, g: MemberGain): string {
  const p = gainParts(s, g);
  const cover = partial(g);
  return '<span class="av-cx-chg' + (p.tone ? " is-" + p.tone : "") + '"><span class="av-cx-chg-k">Change</span><b class="av-cx-delta av-num">' + esc(p.delta) + '</b>' + toneWord(p.tone) +
    (p.path ? '<span class="av-cx-path av-num">' + esc(p.path) + '</span>' : "") + rangeHtml(g, p.range) +
    (cover ? '<span class="av-cx-cover">' + icon("alert") + esc(cover) + '</span>' : "") +
    (g.method ? '<span class="av-cx-how"' + tipAttr("How this change is taken: " + g.method + ".") + '>' + icon("info") + '<span class="av-sr">How this change is taken: ' + esc(g.method) + '</span></span>' : "") + '</span>';
}
/** One setup as a row: its name, its rail, its value, and its exact words with its change from the reference. */
function setupRow(s: MemberSummary, r: MemberRow, ax: Axis, focus: boolean): string {
  const m = s.measure!;
  const g = gainOf(s, r);
  const big = pooled(m, r) ? balancedWords(m, r.balanced) : isNum(r.value) ? fmtMeasure(m, r.value) : "—";
  const obs = [esc(r.text)];
  if (r.interval) obs.push(esc("95% " + valueRange(m, r.interval)));
  else if (r.cases > 1) obs.push('<span class="av-cx-noiv"' + tipAttr("Pooled over " + r.over + ", so no interval: runs on one case repeat that case rather than sample new ones. Each case keeps its own interval, case by case.") + '>no interval</span>');
  if (r.invalid) obs.push(esc(plural(r.invalid, "invalid")));
  if (uneven(m, r)) obs.push('<span class="av-cx-mix"' + tipAttr("Pooled, the setup reads " + fmtMeasure(m, r.value) + "; with each case weighted equally it reads " + fmtMeasure(m, r.balanced) + ". Its cases were run unevenly, so compare the case-balanced values.") + '>' + icon("alert") + 'uneven case mix: pooled ' + esc(fmtMeasure(m, r.value)) + '</span>');
  return '<div class="av-cx-setup' + (r.baseline ? " is-ref" : "") + '" data-arm="' + esc(r.id) + '">' +
    '<span class="av-cx-setup-name">' + s.arms.glyph(r.id) + '<span class="av-cx-setup-label">' + esc(r.label) + '</span>' + (r.baseline ? '<span class="av-cx-ref">reference</span>' : "") + '</span>' +
    rail(s, r, ax, focus) +
    '<span class="av-cx-setup-val"><b class="av-num">' + esc(big) + '</b>' + (pooled(m, r) ? '<span class="av-cx-k">case-balanced</span>' : "") + '</span>' +
    '<span class="av-cx-setup-words"><span class="av-cx-obs av-num">' + obs.map(x => '<span>' + x + '</span>').join("") + '</span>' + (g ? changeWords(s, g) : "") + '</span></div>';
}

/** A member's evidence: its measure and scale, then each setup on a row of its own per model, with its change. */
function evidencePanel(s: MemberSummary, opts: { limit?: number; focus?: boolean; lanes?: "always" | "several"; axis?: string } = {}): string {
  const m = s.measure;
  if (!m || !s.rows.length) return '<p class="av-cx-none">' + icon("info") + esc(s.kind === "spec" ? "A specification: it shows views, not one headline measure." : "No setup has a headline value.") + '</p>';
  const ax = axisOf(m);
  const shown = s.rows.slice(0, opts.limit ?? Infinity);
  const lanes = uniq(shown.map(r => r.lane));
  const named = (lane: string) => lanes.length > 1 || (opts.lanes === "always" && !!lane);
  const body = lanes.map(lane => (named(lane) ? '<p class="av-cx-lane">' + esc(lane || "no model named") + '</p>' : "") + shown.filter(r => r.lane === lane).map(r => setupRow(s, r, ax, !!opts.focus)).join("")).join("");
  const more = s.rows.length > shown.length ? '<p class="av-cx-cut">' + icon("info") + esc(plural(s.rows.length - shown.length, "more setup")) + ' in the table layout and in the report itself.</p>' : "";
  return '<div class="av-cx-ev"><p class="av-cx-measure">' + icon("ruler") + '<span>' + esc(measureWords(m)) + '</span></p>' +
    '<div class="av-cx-ev-grid"><div class="av-cx-ev-head" aria-hidden="true">' + axisRow(m, opts.axis ? ax : { ...ax, ticks: ax.ticks.filter(t => !t.minor) }, "av-cx-axis" + (opts.axis ? " " + opts.axis : "")) + '</div>' + body + '</div>' + more + '</div>';
}

// ------------------------------------------------------------------ detail over the page

/** A button and the sheet it opens over the page, so asking for detail never moves anything on it. */
function sheet(ctx: RenderContext, base: string, button: { icon: string; label: string }, head: { kicker: string; title: string; label: string }, body: string): string {
  const id = ctx.uid(base);
  return '<button type="button" class="av-cx-more" popovertarget="' + esc(id) + '">' + icon(button.icon) + esc(button.label) + '</button>' +
    '<div class="av-cx-pop" id="' + esc(id) + '" popover role="dialog" aria-label="' + esc(head.label) + '"><div class="av-cx-pop-head"><p class="av-cx-pop-kicker">' + esc(head.kicker) + '</p><p class="av-cx-pop-title">' + esc(head.title) + '</p>' +
    '<button type="button" class="av-cx-pop-close" popovertarget="' + esc(id) + '" popovertargetaction="hide" aria-label="Close">' + icon("x") + '</button></div>' + body + '</div>';
}
const scroller = (label: string, table: string) => '<div class="av-table-wrap av-cx-scroll" tabindex="0" role="region" aria-label="' + esc(label) + '">' + table + '</div>';

/** Each case on its own: every setup's value and every change, case by case. */
function perCasePanel(s: MemberSummary, ctx: RenderContext): string {
  const m = s.measure;
  if (!m) return "";
  const rows = s.rows.filter(r => (r.perCase || []).length > 1);
  if (!rows.length) return "";
  const widest = rows.reduce((a, r) => (r.perCase!.length > a.perCase!.length ? r : a), rows[0]);
  const ids: Array<{ id: string; label: string }> = [];
  for (const r of s.rows) for (const c of r.perCase || []) if (!ids.some(x => x.id === c.id)) ids.push({ id: c.id, label: c.label });
  const cell = (c: CaseValue | undefined) => {
    if (!c) return '<span class="av-muted">not run</span>';
    if (relativeMeasure(m) || !c.n || c.value === null) return esc(c.text);
    if (isRateKind(m)) return '<b class="av-num">' + esc(fmtInt(c.k) + " of " + fmtInt(c.n)) + '</b> <span class="av-num">' + esc(fmtRate(c.value)) + '</span>' + (c.interval ? ' <span class="av-muted av-num">' + esc(pctRange(c.interval)) + '</span>' : "");
    if (m.kind === "numeric") return '<b class="av-num">' + esc(fmtMeasure(m, isNum(c.mean) ? c.mean : c.value)) + '</b> <span class="av-muted av-num">n = ' + fmtInt(c.n) + (isNum(c.sd) ? ", sd " + esc(fmtNum(c.sd)) : "") + '</span>' + (c.interval ? ' <span class="av-muted av-num">' + esc(valueRange(m, c.interval)) + '</span>' : "");
    return '<b>' + esc(fmtMeasure(m, c.value)) + '</b> <span class="av-muted av-num">n = ' + fmtInt(c.n) + '</span>';
  };
  const gains = s.gains.filter(g => (g.perCase || []).length);
  const head = '<tr><th scope="col">Case</th>' + s.rows.map(r => '<th scope="col">' + s.arms.glyph(r.id) + esc(r.label) + (r.baseline ? ' <span class="av-cx-ref">reference</span>' : "") + (r.lane ? '<span class="av-cx-th-sub">' + esc(r.lane) + '</span>' : "") + '</th>').join("") + gains.map(g => '<th scope="col">Change: ' + esc(g.label) + '<span class="av-cx-th-sub">vs ' + esc(s.rows.find(r => r.id === g.base)?.label || g.base) + '</span></th>').join("") + '</tr>';
  const body = ids.map(c => '<tr><th scope="row">' + esc(c.label) + '</th>' + s.rows.map(r => '<td>' + cell((r.perCase || []).find(x => x.id === c.id)) + '</td>').join("") +
    gains.map(g => { const x = (g.perCase || []).find(y => y.id === c.id); return '<td class="av-num">' + (x && isNum(x.delta) ? '<b>' + esc(fmtChange(m, x.delta)) + '</b>' + (x.interval ? ' <span class="av-muted">' + esc(changeRange(m, x.interval)) + '</span>' : "") : '<span class="av-muted">—</span>') + '</td>'; }).join("") + '</tr>').join("");
  return sheet(ctx, "av-cx-cases-" + s.id, { icon: "layers", label: "Case by case" }, { kicker: nameOf(s), title: "Each case on its own, with its 95% interval (" + widest.over + ")", label: nameOf(s) + ": each case on its own" },
    '<p class="av-cx-pop-lede">Runs on one case repeat that case rather than sample new ones, so a value pooled over several cases carries no interval. Each case keeps its own here, and each change is taken case by case against the reference.</p>' +
    scroller("Each case on its own", '<table class="av-table av-cx-ptable"><thead>' + head + '</thead><tbody>' + body + '</tbody></table>'));
}

/** Every number a card draws, exactly: each setup's value in words, its interval, its case-balanced value, its median cost
 * per run, and its change from the reference with that change's interval and how it was taken. */
function exactPanel(s: MemberSummary, ctx: RenderContext): string {
  const m = s.measure;
  if (!m || !s.rows.length) return "";
  const costs = s.rows.some(r => isNum(r.cost));
  const head = '<tr><th scope="col">Setup</th><th scope="col">Value</th><th scope="col">95% interval</th><th scope="col">Case-balanced</th>' + (costs ? '<th scope="col">Median cost per run</th>' : "") + '<th scope="col">Change from the reference</th><th scope="col">Its interval</th><th scope="col">How the change is taken</th></tr>';
  const body = s.rows.map(r => {
    const g = gainOf(s, r), p = g ? gainParts(s, g) : null;
    return '<tr><th scope="row">' + s.arms.glyph(r.id) + esc(r.label) + (r.baseline ? ' <span class="av-cx-ref">reference</span>' : "") + (r.lane ? '<span class="av-cx-th-sub">' + esc(r.lane) + '</span>' : "") + '</th>' +
      '<td class="av-num">' + esc(r.text) + (r.invalid ? '<span class="av-cx-th-sub">' + esc(plural(r.invalid, "invalid")) + '</span>' : "") + '</td>' +
      '<td class="av-num">' + esc(r.interval ? valueRange(m, r.interval) : r.cases > 1 ? "none: pooled over " + r.over : "none") + '</td>' +
      '<td class="av-num">' + esc(pooled(m, r) ? balancedWords(m, r.balanced) : "—") + '</td>' +
      (costs ? '<td class="av-num">' + esc(isNum(r.cost) ? fmtUsd(r.cost) : "—") + '</td>' : "") +
      '<td class="av-num">' + (p ? '<b>' + esc(p.delta) + '</b>' + toneWord(p.tone) + (p.path ? '<span class="av-cx-th-sub">' + esc(p.path) + '</span>' : "") : esc(r.baseline ? "the reference" : "—")) + '</td>' +
      '<td class="av-num">' + esc(p ? (g!.interval ? changeRange(m, g!.interval) : p.range || "—") : "—") + '</td>' +
      '<td class="av-cx-method">' + esc(g ? g.method || "—" : "—") + '</td></tr>';
  }).join("");
  return sheet(ctx, "av-cx-exact-" + s.id, { icon: "hash", label: "Exact numbers" }, { kicker: nameOf(s), title: "Every number, exactly: " + m.label, label: nameOf(s) + ": every number, exactly" },
    scroller("Every number, exactly", '<table class="av-table av-cx-ptable av-cx-etable"><thead>' + head + '</thead><tbody>' + body + '</tbody></table>'));
}

// ------------------------------------------------------------------ decisions

export function decisions(input: Subset, ctx: RenderContext): string {
  input = input || {};
  const model = modelOf(ctx);
  if (!model) return needs("decisions", input);
  const groups = selectGroups(model, input).filter(g => g.members.length);
  if (!groups.length) return frame("decisions", input, empty("No report matches."));
    const tally = (ms: MemberSummary[]) => {
    const counts = new Map<string, { n: number; v: string }>();
    for (const s of ms) { const k = s.stamp || verdictWords[s.verdict]; const c = counts.get(k) || { n: 0, v: s.verdict }; c.n++; counts.set(k, c); }
    return [...counts].sort((a, b) => VERDICTS.indexOf(a[1].v as typeof VERDICTS[number]) - VERDICTS.indexOf(b[1].v as typeof VERDICTS[number]));
  };
  const bar = (ms: MemberSummary[]) => '<span class="av-cx-tally" aria-hidden="true">' + tally(ms).map(([, c]) => '<i class="av-v--' + c.v + '" style="flex-grow:' + c.n + '"></i>').join("") + '</span>';
  const tile = (s: MemberSummary, i: number) => '<li style="--i:' + i + '"><a class="av-cx-tile av-v--' + s.verdict + '" href="' + link(s.id) + '" data-av-member="' + esc(s.id) + '">' +
    '<span class="av-cx-tile-top">' + stampHtml(s) + (s.dates ? '<span class="av-cx-tile-date av-num">' + esc(s.dates) + '</span>' : "") + '</span>' +
    '<span class="av-cx-tile-title">' + esc(nameOf(s)) + '</span>' +
    (s.headline ? '<span class="av-cx-tile-head">' + inline(s.headline) + '</span>' : '<span class="av-cx-tile-head av-muted">' + (s.kind === "spec" ? "A specification: it shows views, not a decision." : "The report states no decision.") + '</span>') +
    '<span class="av-cx-tile-meta av-num">' + esc([evidenceWords(s), s.models.length ? listWords(s.models) : ""].filter(Boolean).join(" · ")) + '</span>' +
    '<span class="av-cx-tile-go" aria-hidden="true">' + icon("arrow-right") + '</span></a></li>';
  const body = groups.map(g => '<section class="av-cx-board-group" aria-label="' + esc(g.label) + '"><header class="av-cx-board-head"><p class="av-cx-board-title">' + esc(g.label) + '</p>' +
    '<p class="av-cx-board-count av-num">' + plural(g.members.length, "report") + ' · ' + esc(tally(g.members).map(([k, c]) => c.n + " " + k.toLowerCase()).join(", ")) + '</p>' + bar(g.members) + (g.summary ? prose(g.summary, "av-prose av-prose--sm av-cx-board-story") : "") + '</header>' +
    '<ol class="av-cx-tiles">' + g.members.map(tile).join("") + '</ol></section>').join("");
  return frame("decisions", input, '<div class="av-cx-board">' + body + '</div><p class="av-cx-note">' + icon("info") + '<span>Each stamp is that report’s own decision, in its own words; the collection adds none of its own.</span></p>');
}

// ------------------------------------------------------------------ reports

/** How a report's changes sort: reports on one measure sort together (sized changes first, then changes between levels),
 * each by its largest case-balanced change, so no change is ranked against another measure's; a report with no change to
 * size (a preference or rank, which depends on who else took part, or none at all) sorts last, in its own place. */
function changeGroups(ms: MemberSummary[]): { groups: string[]; keyOf: (s: MemberSummary) => [number, number] | null } {
  const sized: string[] = [], levels: string[] = [], words = new Map<string, string>();
  const sizable = (s: MemberSummary) => !!s.measure && !relativeMeasure(s.measure) && s.gains.some(g => s.measure!.kind === "ordinal" ? isNum(g.from) && isNum(g.to) : isNum(g.delta));
  for (const s of ms) {
    if (!sizable(s)) continue;
    const m = s.measure!, key = measureKey(m), ordinal = m.kind === "ordinal";
    const list = ordinal ? levels : sized;
    if (list.includes(key)) continue;
    list.push(key);
    words.set(key, "Changes in " + m.label + (ordinal ? ", in levels from " + level(m, 0) + " to " + level(m, (m.levels || []).length - 1) : m.percent ? ", in points" : m.unit ? ", in " + m.unit : "") + (m.better !== "none" ? "; " + m.better + " is better" : ""));
  }
  const order = [...sized, ...levels];
  return {
    groups: order.map(k => words.get(k)!),
    keyOf: s => {
      if (!sizable(s)) return null;
      const m = s.measure!;
      const sizes = s.gains.map(g => m.kind === "ordinal" ? (isNum(g.from) && isNum(g.to) ? g.to - g.from : null) : g.delta).filter(isNum);
      return sizes.length ? [order.indexOf(measureKey(m)), Math.max(...sizes)] : null;
    },
  };
}
/** A trial's setups together, as plain counts, with the case-balanced pass rate they sort by: each case's passes over its
 * valid runs, every setup together, averaged with each case weighted equally. */
function together(s: MemberSummary): { k: number; n: number; rate: number } | null {
  if (s.kind !== "trial" || !s.rows.length) return null;
  const k = s.rows.reduce((t, r) => t + r.k, 0), n = s.rows.reduce((t, r) => t + r.n, 0);
  if (!n) return null;
  const byCase = new Map<string, { k: number; n: number }>();
  for (const r of s.rows) for (const c of r.perCase || []) if (c.n > 0) { const t = byCase.get(c.id) || { k: 0, n: 0 }; t.k += c.k; t.n += c.n; byCase.set(c.id, t); }
  const rates = [...byCase.values()].map(t => t.k / t.n);
  return { k, n, rate: rates.length ? rates.reduce((a, b) => a + b, 0) / rates.length : k / n };
}

export function reports(input: Subset & { layouts?: string[] }, ctx: RenderContext): string {
  input = input || {};
  const model = modelOf(ctx);
  if (!model) return needs("reports", input);
  const ms = selectMembers(model, input);
  if (!ms.length) return frame("reports", input, empty("No report matches."));
  const groups = selectGroups(model, input).filter(g => g.members.length);
  const requested = strings(input.layouts).filter(l => (INDEX_LAYOUTS as readonly string[]).includes(l));
  const offered = uniq(requested.length ? requested : [...INDEX_LAYOUTS]);
  const first = offered[0] || "cards";
  const verdicts = VERDICTS.filter(v => ms.some(s => s.verdict === v));
  const themes = uniq(ms.map(s => s.theme)).filter(Boolean);
  const models = uniq(ms.flatMap(s => s.models));
  const position = new Map(ms.map((s, i) => [s.id, i]));
  const changes = changeGroups(ms);
  const has = {
    theme: themes.length > 1, models: models.length > 0, invalid: ms.some(s => invalidTotal(s) > 0), passed: ms.some(s => !!together(s)),
    cost: ms.some(s => isNum(s.cost) || s.gains.some(g => isNum(g.costChange))), date: ms.some(s => !!s.date),
  };
  const words = (s: MemberSummary) => [s.title, s.short, s.question, plainHead(s.headline), s.stamp, themeLabel(model, s.theme), s.models.join(" "), s.metric, s.rows.map(r => r.label).join(" "), s.id].join(" ").toLowerCase();
  // Every key a reader can sort by, in one place: the behaviour compares them and never works one out for itself.
  const keysOf = (s: MemberSummary) => {
    const t = together(s);
    return { title: nameOf(s).toLowerCase(), decision: VERDICTS.indexOf(s.verdict), theme: themeLabel(model, s.theme).toLowerCase(), models: s.models.join(", ").toLowerCase() || null,
      evidence: evidenceTotal(s), invalid: invalidTotal(s), passed: t ? t.rate : null, change: changes.keyOf(s), cost: isNum(s.cost) ? s.cost : null, date: sortKey(s) || null };
  };
  const attrsOf = (s: MemberSummary) => ' data-member="' + esc(s.id) + '" data-verdict="' + s.verdict + '" data-theme="' + esc(s.theme) + '" data-models="' + esc(s.models.join(SEP)) + '" data-order="' + position.get(s.id) + '" data-name="' + esc(nameOf(s)) + '" data-q="' + esc(words(s)) + '" data-keys="' + esc(JSON.stringify(keysOf(s))) + '"';
  const pick = (s: MemberSummary) => '<label class="av-cx-pick"' + tipAttr("Pick two reports to read side by side") + '><input type="checkbox" data-av-pick="' + esc(s.id) + '"><span>Compare</span></label>';
  const follow = (s: MemberSummary) => {
    const f = s.follows ? model.byId.get(s.follows) : undefined;
    return f ? '<p class="av-cx-follows">' + icon("arrow-up-right") + '<span>Follows <a href="' + link(f.id) + '">' + esc(nameOf(f)) + '</a></span><a class="av-cx-follows-pair" href="' + pairLink(f.id, s.id) + '">read side by side</a></p>' : "";
  };
  const metaWords = (s: MemberSummary) => [evidenceWords(s) || (s.kind === "spec" ? "views only" : "no evidence"), s.models.length ? listWords(s.models) : "", casesWordsOf(s), isNum(s.cost) ? fmtUsd(s.cost) + " recorded" : ""].filter(Boolean).join(" · ");

  // Cards: each report's question and decision beside every setup's evidence; detail opens over the page.
  const card = (s: MemberSummary, i: number) => '<li class="av-cx-card av-v--' + s.verdict + '"' + attrsOf(s) + ' style="--i:' + i + '">' +
    '<div class="av-cx-card-main"><div class="av-cx-card-top">' + stampHtml(s) + '<span class="av-cx-card-theme">' + esc(themeLabel(model, s.theme)) + '</span>' + (whenWords(s) ? '<span class="av-cx-card-date av-num">' + esc(whenWords(s)) + '</span>' : "") + '</div>' +
    '<h4 class="av-cx-card-title"><a href="' + link(s.id) + '" data-av-member="' + esc(s.id) + '">' + esc(s.title || s.short) + '</a></h4>' +
    (s.question && s.question !== s.title ? '<p class="av-cx-card-q">' + inline(s.question) + '</p>' : "") +
    (s.headline ? '<p class="av-cx-card-head">' + inline(s.headline) + '</p>' : "") + (s.note ? '<p class="av-cx-card-note">' + inline(s.note) + '</p>' : "") + follow(s) + '</div>' +
    '<div class="av-cx-card-ev">' + evidencePanel(s, { limit: 6 }) + '</div>' +
    '<div class="av-cx-card-foot"><span class="av-cx-card-meta av-num">' + esc(metaWords(s)) + '</span>' +
    '<span class="av-cx-card-tools">' + perCasePanel(s, ctx) + exactPanel(s, ctx) + pick(s) + '<a class="av-cx-open" href="' + link(s.id) + '">Open' + icon("arrow-right") + '</a></span></div></li>';

  // List: one line per report, every setup on a thin row of its own so no two marks share a place.
  const dots = (s: MemberSummary) => {
    const m = s.measure;
    if (!m || !s.rows.length) return '<span class="av-cx-dots is-empty">' + esc(s.kind === "spec" ? "views only" : "no headline value") + '</span>';
    const ax = axisOf(m);
    return '<span class="av-cx-dots" dir="ltr">' + s.rows.map(r => {
      const at = markAt(r);
      return '<span class="av-cx-dotrow" style="--c:' + s.arms.color(r.id) + '">' + (r.interval ? '<i class="av-cx-whisker" style="left:' + ax.at(r.interval[0]) + ';width:calc(' + ax.at(r.interval[1]) + ' - ' + ax.at(r.interval[0]) + ')"></i>' : "") +
        (isNum(at) ? '<span class="av-cx-dot' + (r.baseline ? " is-ref" : "") + '" style="left:' + ax.at(at) + '"' + tipAttr(rowWords(m, r)) + ' tabindex="0" role="img" aria-label="' + esc(rowWords(m, r)) + '">' + s.arms.glyph(r.id) + '</span>' : "") + '</span>';
    }).join("") + axisRow(m, { ...ax, ticks: ax.ticks.filter(t => !t.minor) }, "av-cx-dots-axis") + '</span>';
  };
  const chips = (s: MemberSummary) => s.gains.map(g => { const p = gainParts(s, g); return '<span class="av-cx-gchip' + (p.tone ? " is-" + p.tone : "") + '">' + s.arms.glyph(g.arm) + '<b class="av-num">' + esc(p.delta) + '</b>' + toneWord(p.tone) + rangeHtml(g, p.range) + '</span>'; }).join("");
  const line = (s: MemberSummary, i: number) => '<li class="av-cx-line av-v--' + s.verdict + '"' + attrsOf(s) + ' style="--i:' + i + '">' + stampHtml(s) +
    '<span class="av-cx-line-main"><a class="av-cx-line-title" href="' + link(s.id) + '" data-av-member="' + esc(s.id) + '">' + esc(nameOf(s)) + '</a><span class="av-cx-line-head">' + (s.headline ? inline(s.headline) : '<span class="av-muted">' + esc(s.question || "") + '</span>') + '</span>' +
    '<span class="av-cx-line-meta av-num">' + esc([whenWords(s), evidenceWords(s)].filter(Boolean).join(" · ")) + '</span></span>' +
    '<span class="av-cx-line-ev">' + (s.measure && s.rows.length ? '<span class="av-cx-line-measure">' + esc(s.measure.label) + '</span>' : "") + dots(s) + (s.gains.length ? '<span class="av-cx-line-gains">' + chips(s) + '</span>' : "") + '</span>' + pick(s) + '</li>';

  // Table: one sortable row per report, every column a key the reader can sort by.
  const cols: Array<{ key: string; label: string; on: boolean }> = [
    { key: "title", label: "Report", on: true }, { key: "decision", label: "Decision", on: true }, { key: "theme", label: "Theme", on: has.theme }, { key: "models", label: "Models", on: has.models },
    { key: "evidence", label: "Evidence", on: true }, { key: "invalid", label: "Invalid", on: has.invalid }, { key: "passed", label: "Passed", on: has.passed },
    { key: "change", label: "Change from the reference", on: true }, { key: "cost", label: "Cost", on: has.cost }, { key: "date", label: "Ran", on: has.date },
  ].filter(c => c.on);
  const sortHow: Record<string, string> = {
    evidence: "Sorts by how much evidence each report holds, every kind counted together.",
    passed: "Sorts by the case-balanced pass rate of a trial's setups together: each case weighted equally.",
    change: "Sorts reports on one measure together, each by its largest case-balanced change, so no change is ranked against another measure's. A report with no change to size sorts last.",
    cost: "Sorts by each report's recorded cost.",
  };
  const changeCell = (s: MemberSummary) => {
    const m = s.measure;
    if (!s.gains.length) return '<span class="av-muted">' + esc(m && relativeMeasure(m) ? "none: a preference or rank is not differenced" : "—") + '</span>';
    return '<span class="av-cx-tmeasure">' + esc(measureWords(m!)) + '</span><ul class="av-cx-tlist">' + s.gains.map(g => { const p = gainParts(s, g); return '<li class="av-cx-tchg' + (p.tone ? " is-" + p.tone : "") + '">' + s.arms.glyph(g.arm) + '<span class="av-cx-tname">' + esc(g.label) + (g.lane ? ' <span class="av-muted">' + esc(g.lane) + '</span>' : "") + '</span> <b class="av-num">' + esc(p.delta) + '</b>' + toneWord(p.tone) + (p.path ? ' <span class="av-muted av-num">' + esc(p.path) + '</span>' : "") + ' ' + rangeHtml(g, p.range) + '</li>'; }).join("") + '</ul>';
  };
  const costCell = (s: MemberSummary) => {
    const per = s.gains.filter(g => isNum(g.costChange));
    if (!isNum(s.cost) && !per.length) return '<span class="av-muted">—</span>';
    return (isNum(s.cost) ? '<b class="av-num">' + esc(fmtUsd(s.cost)) + '</b> <span class="av-muted">recorded</span>' : "") + (per.length ? '<ul class="av-cx-tlist">' + per.map(g => '<li>' + s.arms.glyph(g.arm) + '<span class="av-num">' + esc(costWords(g.costChange as number)) + '</span> <span class="av-muted">per run vs the reference</span></li>').join("") + '</ul>' : "");
  };
  const cellOf: Record<string, (s: MemberSummary) => string> = {
    decision: s => stampHtml(s),
    theme: s => esc(themeLabel(model, s.theme)),
    models: s => esc(s.models.join(", ") || "—"),
    evidence: s => '<span class="av-num">' + esc([s.evidence.map(nounOf).join(" · "), casesWordsOf(s)].filter(Boolean).join(" · ") || "—") + '</span>',
    invalid: s => '<span class="av-num">' + (invalidTotal(s) ? esc(fmtInt(invalidTotal(s))) : '<span class="av-muted">—</span>') + '</span>',
    passed: s => { const t = together(s); return t ? '<b class="av-num">' + esc(fmtInt(t.k) + " of " + fmtInt(t.n)) + '</b><span class="av-cx-th-sub av-num">' + esc(fmtRate(t.rate)) + ' case-balanced, all setups together</span>' : '<span class="av-muted">—</span>'; },
    change: changeCell,
    cost: costCell,
    date: s => '<span class="av-num">' + esc(whenWords(s) || "—") + '</span>',
  };
  const sortIcon = '<svg class="av-cx-sorticon" viewBox="0 0 16 16" aria-hidden="true" focusable="false"><path class="is-up" d="M8 2.5 11.5 6.5h-7z"/><path class="is-down" d="M8 13.5 4.5 9.5h7z"/></svg>';
  const span = cols.length + 1;
  const rgroups = changes.groups.map((g, i) => '<tr class="av-cx-rgroup" data-av-coll-cgroup="' + i + '" hidden><th scope="colgroup" colspan="' + span + '">' + esc(g) + '</th></tr>').join("") + (changes.groups.length ? '<tr class="av-cx-rgroup" data-av-coll-cgroup="none" hidden><th scope="colgroup" colspan="' + span + '">No change to size: a preference or rank, or no change from a reference</th></tr>' : "");
  const table = scroller("Reports", '<table class="av-table av-cx-rtable"><thead><tr>' + cols.map(c => '<th scope="col" data-av-coll-th="' + c.key + '"><button type="button" class="av-cx-sort" data-av-coll-col="' + c.key + '"' + (sortHow[c.key] ? tipAttr(sortHow[c.key]) : "") + '><span>' + esc(c.label) + '</span>' + sortIcon + '</button></th>').join("") + '<th scope="col"><span class="av-sr">Compare</span></th></tr></thead><tbody data-av-coll-items>' + rgroups +
    ms.map(s => '<tr' + attrsOf(s) + '>' + cols.map(c => c.key === "title" ? '<th scope="row"><a href="' + link(s.id) + '" data-av-member="' + esc(s.id) + '">' + esc(nameOf(s)) + '</a><span class="av-cx-rtable-q">' + esc(s.question || s.title) + '</span></th>' : '<td data-col="' + c.key + '">' + cellOf[c.key](s) + '</td>').join("") + '<td>' + pick(s) + '</td></tr>').join("") + '</tbody></table>');

  // Matrix: themes against the models their reports ran on, so a question checked on both families shows a decision in each column.
  const columns = [...models.map(m => ({ key: m, label: m })), ...(ms.some(s => !s.models.length) ? [{ key: "", label: "No model named" }] : [])];
  const entry = (s: MemberSummary, col: string) => '<div class="av-cx-mx av-v--' + s.verdict + '"' + attrsOf(s) + ' data-col="' + esc(col) + '"><a class="av-cx-mx-link" href="' + link(s.id) + '" data-av-member="' + esc(s.id) + '"' + tipAttr(nameOf(s) + ": " + (s.stamp || verdictWords[s.verdict]) + (s.question ? ". " + plainHead(s.question) : "")) + '>' +
    '<span class="av-cx-mx-stamp">' + (verdictIcons[s.verdict] || "") + '<span>' + esc(s.stamp || verdictWords[s.verdict]) + '</span></span><span class="av-cx-mx-name">' + esc(nameOf(s)) + '</span></a>' + pick(s) + '</div>';
  const matrix = scroller("Decisions by theme and model", '<table class="av-table av-cx-matrix"><thead><tr><th scope="col">Theme</th>' + columns.map(c => '<th scope="col"' + (c.key ? "" : ' class="is-none"') + '>' + esc(c.label) + '</th>').join("") + '</tr></thead><tbody>' +
    groups.map(g => '<tr data-av-coll-row><th scope="row"><span class="av-cx-mx-theme">' + esc(g.label) + '</span><span class="av-cx-mx-n av-num" data-av-coll-gcount="' + g.members.length + '">' + plural(g.members.length, "report") + '</span></th>' + columns.map(c => {
      const here = g.members.filter(s => c.key ? s.models.includes(c.key) : !s.models.length);
      return '<td>' + (here.length ? '<div class="av-cx-mx-cell" data-av-coll-items>' + here.map(s => entry(s, c.key)).join("") + '</div>' : '<span class="av-cx-absent"><span aria-hidden="true">·</span><span class="av-sr">' + esc(c.key ? "No report in this theme ran on " + c.label : "Every report in this theme names a model") + '</span></span>') + '</td>';
    }).join("") + '</tr>').join("") + '</tbody></table>') +
    '<p class="av-cx-note">' + icon("info") + '<span>Each entry is a report’s own decision. A dot means no report in that theme ran on that model; nothing is filled in.</span></p>';

  const seg = (attr: string, items: Array<[string, string]>, current: string, label: string) => '<div class="av-seg av-cx-seg" role="group" aria-label="' + esc(label) + '">' + items.map(([v, t]) => '<button type="button" class="av-seg-btn" aria-pressed="' + (v === current ? "true" : "false") + '" ' + attr + '="' + esc(v) + '">' + t + '</button>').join("") + '</div>';
  const select = (label: string, attr: string, options: Array<[string, string]>) => '<label class="av-select av-cx-field"><span class="av-select-label">' + esc(label) + '</span><select ' + attr + '>' + options.map(([v, t]) => '<option value="' + esc(v) + '">' + esc(t) + '</option>').join("") + '</select>' + icon("chevron-down") + '</label>';
  const layoutIcon: Record<string, string> = { cards: "grid", list: "list", table: "table", matrix: "columns" };
  const orders: Array<[string, string]> = [["order", "As listed"], ...cols.filter(c => c.key !== "date").map(c => [c.key, c.key === "title" ? "Title" : c.label] as [string, string]), ...(has.date ? [["date", "When it ran"] as [string, string]] : [])];
  const controls = '<div class="av-cx-controls" data-av-coll-controls><div class="av-cx-controls-row">' +
    '<label class="av-searchbox av-cx-search">' + icon("search") + '<input type="search" data-av-coll-filter="q" placeholder="Find a report" aria-label="Find a report by its words, setups or models"></label>' +
    (verdicts.length > 1 ? seg("data-av-coll-verdict", [["", "All"], ...verdicts.map(v => [v, (verdictIcons[v] || "") + esc(verdictWords[v])] as [string, string])], "", "Decision") : "") +
    '<span class="av-cx-count av-num" data-av-coll-count>' + plural(ms.length, "report") + '</span>' +
    '<button type="button" class="av-cx-reset" data-av-coll-clear hidden>' + icon("x") + 'Clear filters</button></div><div class="av-cx-controls-row">' +
    (themes.length > 1 ? select("Theme", 'data-av-coll-filter="theme"', [["", "All themes"], ...themes.map(t => [t, themeLabel(model, t)] as [string, string])]) : "") +
    (models.length > 1 ? select("Model", 'data-av-coll-filter="model"', [["", "All models"], ...models.map(m => [m, m] as [string, string])]) : "") +
    '<span class="av-cx-order">' + select("Order", "data-av-coll-sort", orders) + '<button type="button" class="av-cx-dir" data-av-coll-dir aria-pressed="false">' + sortIcon + '<span>Descending</span></button></span>' +
    (offered.length > 1 ? seg("data-av-layout", offered.map(l => [l, icon(layoutIcon[l]) + esc(cap(l))] as [string, string]), first, "Layout") : "") + '</div></div>';
  // The reports picked to compare. It closes the index, so showing it moves no report, and it rides the window's lower
  // edge while any of the index is in view (above the pinned views when there are some), so the action is always at hand.
  const tray = '<div class="av-cx-tray" role="region" aria-label="Reports to compare" data-av-compare-tray hidden><span class="av-cx-tray-icon" aria-hidden="true">' + icon("split") + '</span><span class="av-cx-tray-names" data-av-compare-picked></span><a class="av-btn av-btn--primary" data-av-compare-go href="#">' + icon("compare") + 'Read side by side</a><button type="button" class="av-btn av-btn--ghost" data-av-compare-clear>Clear</button></div>';
  const grouped = (render: (s: MemberSummary, i: number) => string, cls: string) => groups.map(g => {
    const header = groups.length > 1 || g.summary || g.id ? '<header class="av-cx-group-head"><h4 class="av-cx-group-title">' + esc(g.label) + '</h4><span class="av-cx-group-n av-num" data-av-coll-gcount="' + g.members.length + '">' + plural(g.members.length, "report") + '</span>' + (g.summary ? prose(g.summary, "av-prose av-prose--sm av-cx-group-story") : "") + '</header>' : "";
    return '<section class="av-cx-group" data-av-coll-group>' + header + '<ol class="' + cls + '" data-av-coll-items>' + g.members.map(render).join("") + '</ol></section>';
  }).join("");
  const views = '<div class="av-cx-views" data-layout="' + first + '" data-av-coll-views>' +
    (offered.includes("cards") ? '<div class="av-cx-view" data-view="cards">' + grouped(card, "av-cx-cards") + '</div>' : "") +
    (offered.includes("list") ? '<div class="av-cx-view" data-view="list">' + grouped(line, "av-cx-lines") + '</div>' : "") +
    (offered.includes("table") ? '<div class="av-cx-view" data-view="table">' + table + '</div>' : "") +
    (offered.includes("matrix") ? '<div class="av-cx-view" data-view="matrix">' + matrix + '</div>' : "") + '</div>' +
    '<div class="av-empty" data-av-coll-empty hidden>' + icon("search") + '<p>No report matches. <button type="button" class="av-linkbtn" data-av-coll-clear>Clear the filters</button></p></div>';
  return frame("reports", input, controls + views + tray);
}

// ------------------------------------------------------------------ shifts

export function shifts(input: Subset, ctx: RenderContext): string {
  input = input || {};
  const model = modelOf(ctx);
  if (!model) return needs("shifts", input);
  const ms = selectMembers(model, input).filter(s => s.measure && s.rows.length);
  if (!ms.length) return frame("shifts", input, empty("No report has setups with a headline value."));
  const block = (s: MemberSummary, i: number) => '<article class="av-cx-shift" data-member="' + esc(s.id) + '" style="--i:' + i + '"><header class="av-cx-shift-head">' + stampHtml(s) + '<a class="av-cx-shift-title" href="' + link(s.id) + '" data-av-member="' + esc(s.id) + '">' + esc(nameOf(s)) + '</a>' + perCasePanel(s, ctx) + '</header>' +
    evidencePanel(s, { focus: true, lanes: "always", axis: "av-cx-saxis" }) + '</article>';
  const changes = dataTable("Changes against each reference", ["Report", "Setup", "Model or group", "Reference", "Change", "95% interval", "Taken over"], ms.flatMap(s => s.gains.map(g => { const p = gainParts(s, g); return [nameOf(s), g.label, g.lane, p.base, p.delta, g.interval ? changeRange(s.measure, g.interval) : isNum(g.delta) && g.cases > 1 ? "none: pooled over " + g.over : "", g.method || g.over]; })), { hidden: true });
  const values = dataTable("Every setup's value", ["Report", "Setup", "Model or group", "Value", "95% interval", "Case-balanced", "Invalid", "Reference"], ms.flatMap(s => s.rows.map(r => [nameOf(s), r.label, r.lane, r.text, r.interval ? valueRange(s.measure!, r.interval) : r.cases > 1 ? "none: pooled over " + r.over : "", pooled(s.measure!, r) ? balancedWords(s.measure!, r.balanced) : "", r.invalid || "", r.baseline ? "the reference" : ""])), { hidden: true });
  const legend = '<div class="av-cx-legend"><span><i class="av-cx-lg-ref"></i>the reference, a ring</span><span><i class="av-cx-lg-mark"></i>a setup, at its case-balanced value</span><span><i class="av-cx-lg-tick"></i>each case’s own value</span><span><i class="av-cx-lg-iv"></i>a one-case 95% interval</span><span><i class="av-cx-lg-line"></i>its change, from the reference’s value over the cases both ran</span>' +
    '<span class="av-cx-legend-note">“Better” and “worse” only where a change’s 95% interval excludes zero and its measure names a direction.</span></div>';
  return frame("shifts", input, '<div class="av-cx-shifts">' + ms.map(block).join("") + '</div>' + legend + changes + values);
}

// ------------------------------------------------------------------ cost against gain

/** A scale symmetric about zero in display units (points, or percent of cost): the smallest end at or past the largest
 * value on a step of 5, 10, 20, 25 or 50 times a power of ten, at most most steps a side, then the finer step. */
function symmetric(largest: number, most: number): { end: number; step: number } {
  const m = Math.max(Math.abs(largest), 1e-9);
  let best: { end: number; step: number } | null = null;
  for (let p = 1; !best || 5 * p <= best.end; p *= 10) {
    for (const base of [5, 10, 20, 25, 50]) for (let n = 1; n <= most; n++) {
      const step = base * p, end = step * n;
      if (end + 1e-9 >= m && (!best || end < best.end - 1e-9 || (Math.abs(end - best.end) <= 1e-9 && step < best.step))) best = { end, step };
    }
  }
  return best!;
}

/** The plot at three widths of its own box. Each layout is worked out at its narrowest width (w), so a wider box only
 * spreads points further apart; it starts at height h and grows, up to most, until every point has a place of its own
 * near its true one; pad keeps a point at an end of the scale inside the box. */
const CG_BOXES = [{ w: 236, h: 300, most: 660, pad: 22 }, { w: 494, h: 340, most: 700, pad: 24 }, { w: 814, h: 380, most: 740, pad: 26 }];
const TOKEN_H = 22, TOKEN_GAP = 3;
const tokenW = (n: number) => n < 10 ? 34 : n < 100 ? 41 : 48;
/** Places to try around a point, nearest first: rings 3 px apart, each turned a little so no direction is favoured. */
let RINGS: Array<[number, number]> | null = null;
function rings(): Array<[number, number]> {
  if (RINGS) return RINGS;
  const out: Array<[number, number]> = [[0, 0]];
  for (let r = 3; r <= 420; r += 3) {
    const n = Math.max(8, Math.round(2 * Math.PI * r / 3));
    for (let k = 0; k < n; k++) { const a = 2 * Math.PI * k / n - Math.PI / 2 + r * 0.013; out.push([r * Math.cos(a), r * Math.sin(a)]); }
  }
  return (RINGS = out);
}
interface CgPoint { x: number; y: number; iv: [number, number] | null; w: number }
interface CgLaid { h: number; token: Array<[number, number]>; dot: Array<[number, number]>; iv: Array<[number, number] | null>; quad: boolean[]; moved: boolean[] }
/** Every point a place of its own: each true place is a small dot that no other point's token may cover, and each token
 * goes to the nearest free place around its dot, the least crowded first so a point alone keeps its own place. */
function layCost(pts: CgPoint[], xEnd: number, yEnd: number, box: { w: number; h: number; most: number; pad: number }, quads: string[]): CgLaid {
  const W = box.w, hh = TOKEN_H / 2, offsets = rings();
  let best: CgLaid | null = null, bestWorst = Infinity;
  for (let H = box.h; H <= box.most; H += 40) {
    const X = (v: number) => box.pad + (v + xEnd) / (2 * xEnd) * (W - 2 * box.pad);
    const Y = (v: number) => box.pad + (yEnd - v) / (2 * yEnd) * (H - 2 * box.pad);
    const dot = pts.map(p => [X(p.x), Y(p.y)] as [number, number]);
    const qw = quads.map(q => q.length * 6.1 + 14);
    const qbox = quads.map((_, i) => ({ x: i % 2 ? W - 6 - qw[i] : 6, y: i < 2 ? 6 : H - 24, w: qw[i], h: 18 }));
    const quad = qbox.map(b => !dot.some(([x, y]) => x > b.x - 8 && x < b.x + b.w + 8 && y > b.y - 8 && y < b.y + b.h + 8));
    const blocks = qbox.filter((_, i) => quad[i]);
    const crowd = dot.map(([x, y], i) => dot.filter(([u, v], j) => j !== i && Math.abs(u - x) < 2 * pts[i].w && Math.abs(v - y) < 2 * TOKEN_H).length);
    const order = pts.map((_, i) => i).sort((a, b) => crowd[a] - crowd[b] || a - b);
    const token: Array<[number, number]> = pts.map(() => [0, 0]);
    const placed: number[] = [];
    let worst = 0, failed = false;
    const free = (i: number, x: number, y: number) => {
      const hw = pts[i].w / 2;
      if (x - hw < 1 || x + hw > W - 1 || y - hh < 1 || y + hh > H - 1) return false;
      for (const j of placed) if (Math.abs(token[j][0] - x) < pts[j].w / 2 + hw + TOKEN_GAP && Math.abs(token[j][1] - y) < TOKEN_H + TOKEN_GAP) return false;
      for (const b of blocks) if (x + hw > b.x && x - hw < b.x + b.w && y + hh > b.y && y - hh < b.y + b.h) return false;
      for (let j = 0; j < dot.length; j++) if (j !== i && Math.abs(dot[j][0] - x) < hw + 3 && Math.abs(dot[j][1] - y) < hh + 3) return false;
      return true;
    };
    for (const i of order) {
      const [x0, y0] = dot[i];
      let spot: [number, number] | null = null;
      for (const [dx, dy] of offsets) if (free(i, x0 + dx, y0 + dy)) { spot = [x0 + dx, y0 + dy]; break; }
      if (!spot) { failed = true; spot = [Math.min(Math.max(x0, pts[i].w / 2 + 1), W - pts[i].w / 2 - 1), Math.min(Math.max(y0, hh + 1), H - hh - 1)]; }
      token[i] = spot;
      placed.push(i);
      worst = Math.max(worst, Math.hypot(spot[0] - x0, spot[1] - y0));
    }
    const laid: CgLaid = { h: H, token, dot, iv: pts.map(p => p.iv ? [Y(p.iv[1]), Y(p.iv[0])] as [number, number] : null), quad, moved: token.map((t, i) => Math.hypot(t[0] - dot[i][0], t[1] - dot[i][1]) > 2) };
    if (!failed && worst <= 4 * TOKEN_H) return laid;
    const score = failed ? Infinity : worst;
    if (!best || score < bestWorst) { best = laid; bestWorst = score; }
  }
  return best!;
}

export function costGain(input: Subset, ctx: RenderContext): string {
  input = input || {};
  const model = modelOf(ctx);
  if (!model) return needs("cost-gain", input);
  const ms = selectMembers(model, input);
  const all = ms.flatMap(s => s.gains.filter(g => isNum(g.delta) && isNum(g.costChange)).map(g => ({ s, g })));
  if (!all.length) return frame("cost-gain", input, empty("No change records both a gain and a cost."));
  const drawn = all.filter(p => p.s.measure?.percent);
  const baseOf = (s: MemberSummary, g: MemberGain) => s.rows.find(r => r.id === g.base)?.label || g.base;
  const what = ({ s, g }: { s: MemberSummary; g: MemberGain }) => nameOf(s) + " · " + g.label + " vs " + baseOf(s, g) + (g.lane ? " on " + g.lane : "");
  const gainText = ({ s, g }: { s: MemberSummary; g: MemberGain }) => fmtChange(s.measure, g.delta) + (g.interval ? " (95% " + changeRange(s.measure, g.interval) + ")" : g.cases > 1 ? " (no interval: pooled over " + g.over + ")" : "");
  let figure = "";
  if (drawn.length) {
    const xs = drawn.map(p => (p.g.costChange as number) * 100), ys = drawn.flatMap(p => [p.g.delta as number, ...(p.g.interval || [])].map(v => v * 100));
    const sx = symmetric(Math.max(...xs.map(Math.abs)), 2), sy = symmetric(Math.max(...ys.map(Math.abs)), 3);
    const xt: number[] = [], yt: number[] = [];
    for (let v = -sx.end; v <= sx.end + 1e-9; v += sx.step) xt.push(Math.round(v));
    for (let v = -sy.end; v <= sy.end + 1e-9; v += sy.step) yt.push(Math.round(v));
    const dirs = uniq(drawn.map(p => p.s.measure!.better));
    const known = dirs.length === 1 && dirs[0] !== "none";
    const up = known ? (dirs[0] === "higher" ? "better" : "worse") : "higher", down = known ? (dirs[0] === "higher" ? "worse" : "better") : "lower";
    const quads = [up + ", cheaper", up + ", dearer", down + ", cheaper", down + ", dearer"];
    const pts: CgPoint[] = drawn.map((p, i) => ({ x: xs[i], y: (p.g.delta as number) * 100, iv: p.g.interval ? [p.g.interval[0] * 100, p.g.interval[1] * 100] : null, w: tokenW(i + 1) }));
    const laid = CG_BOXES.map(b => layCost(pts, sx.end, sy.end, b, quads));
    // Every position as a share of the box at each width, so ticks, dots, whiskers and tokens always agree.
    const xAt = (b: number, v: number) => (CG_BOXES[b].pad + (v + sx.end) / (2 * sx.end) * (CG_BOXES[b].w - 2 * CG_BOXES[b].pad)) / CG_BOXES[b].w * 100;
    const yAt = (b: number, v: number) => (CG_BOXES[b].pad + (sy.end - v) / (2 * sy.end) * (laid[b].h - 2 * CG_BOXES[b].pad)) / laid[b].h * 100;
    const vars = (name: string, f: (b: number) => number) => [0, 1, 2].map(b => "--" + name + b + ":" + pct(f(b))).join(";");
    const voidZone = sx.end > 100 ? '<i class="av-cx-cg-void" style="' + vars("x", b => xAt(b, -100)) + '"><span>below −100%: no run costs less than nothing</span></i>' : "";
    const grid = xt.map(t => '<i class="av-cx-cg-v' + (t === 0 ? " is-zero" : "") + '" style="' + vars("x", b => xAt(b, t)) + '"></i>').join("") + yt.map(t => '<i class="av-cx-cg-h' + (t === 0 ? " is-zero" : "") + '" style="' + vars("y", b => yAt(b, t)) + '"></i>').join("");
    const quadHtml = quads.map((q, i) => '<span class="av-cx-cg-q is-' + ["tl", "tr", "bl", "br"][i] + [0, 1, 2].filter(b => !laid[b].quad[i]).map(b => " is-off" + b).join("") + '">' + esc(q) + '</span>').join("");
    const whiskers = drawn.map((p, i) => pts[i].iv ? '<i class="av-cx-cg-iv" style="--c:' + p.s.arms.color(p.g.arm) + ';' + vars("x", b => laid[b].dot[i][0] / CG_BOXES[b].w * 100) + ';' + vars("y", b => laid[b].iv[i]![0] / laid[b].h * 100) + ';' + vars("e", b => laid[b].iv[i]![1] / laid[b].h * 100) + '"></i>' : "").join("");
    const leads = laid.map((l, b) => '<svg class="av-cx-cg-lead is-b' + b + '" viewBox="0 0 1000 1000" preserveAspectRatio="none" aria-hidden="true" focusable="false">' + drawn.map((p, i) => l.moved[i] ? '<line x1="' + (l.token[i][0] / CG_BOXES[b].w * 1000).toFixed(1) + '" y1="' + (l.token[i][1] / l.h * 1000).toFixed(1) + '" x2="' + (l.dot[i][0] / CG_BOXES[b].w * 1000).toFixed(1) + '" y2="' + (l.dot[i][1] / l.h * 1000).toFixed(1) + '" style="--c:' + p.s.arms.color(p.g.arm) + '"/>' : "").join("") + '</svg>').join("");
    const dots = drawn.map((p, i) => '<i class="av-cx-cg-dot" style="--c:' + p.s.arms.color(p.g.arm) + ';' + vars("x", b => laid[b].dot[i][0] / CG_BOXES[b].w * 100) + ';' + vars("y", b => laid[b].dot[i][1] / laid[b].h * 100) + '"></i>').join("");
    const tokens = drawn.map((p, i) => {
      const n = i + 1, tone = toneOf(p.s.measure, p.g), words = n + ". " + what(p) + ": " + gainText(p) + "; cost per run " + costWords(p.g.costChange as number);
      return '<a class="av-cx-cg-pt' + (tone ? " is-" + tone : "") + (p.g.interval ? "" : " is-hollow") + '" href="' + link(p.s.id) + '" data-av-member="' + esc(p.s.id) + '" style="--c:' + p.s.arms.color(p.g.arm) + ';--tw:' + pts[i].w + 'px;--i:' + Math.min(i, 30) + ';' +
        vars("x", b => laid[b].token[i][0] / CG_BOXES[b].w * 100) + ';' + vars("y", b => laid[b].token[i][1] / laid[b].h * 100) + '"' + tipAttr(words) + '><span class="av-cx-cg-tok" aria-hidden="true">' + p.s.arms.glyph(p.g.arm) + '<b>' + n + '</b></span><span class="av-sr">' + esc(words) + '</span></a>';
    }).join("");
    const plot = '<div class="av-cx-cg-plot" dir="ltr" style="' + laid.map((l, b) => "--h" + b + ":" + l.h + "px").join(";") + '">' + voidZone + grid + quadHtml + whiskers + leads + dots + tokens + '</div>';
    const yLabels = '<div class="av-cx-cg-y" aria-hidden="true">' + yt.map(t => '<span style="' + vars("y", b => yAt(b, t)) + '">' + (t === 0 ? "0 pts" : (t > 0 ? "+" : "−") + Math.abs(t) + " pts") + '</span>').join("") + '</div>';
    const xLabels = '<div class="av-cx-cg-x" aria-hidden="true">' + xt.map(t => '<span style="' + vars("x", b => xAt(b, t)) + '">' + (t === 0 ? "0%" : (t > 0 ? "+" : "−") + Math.abs(t) + "%") + '</span>').join("") + '</div>';
    figure = '<figure class="av-cx-cg" aria-label="' + esc("Each change's gain against its cost per run; every point is listed in the numbered key below") + '"><div class="av-cx-cg-fig">' +
      '<p class="av-cx-cg-ycap"><span aria-hidden="true">↑</span> change in the result, in points' + (known ? ": up is " + up : ": up is higher, which is not better or worse in itself") + '</p>' +
      yLabels + plot + '<span></span>' + xLabels + '<p class="av-cx-cg-xcap">cost per run against the reference: <span aria-hidden="true">←</span> cheaper · dearer <span aria-hidden="true">→</span></p></div></figure>';
  }
  const key = '<div class="av-cx-cg-key">' + scroller("Each change, numbered as on the plot", '<table class="av-table av-cx-ctable"><thead><tr><th scope="col">#</th><th scope="col">Report</th><th scope="col">Change</th><th scope="col">Gain</th><th scope="col">Its interval</th><th scope="col">Cost per run</th><th scope="col">Decision</th></tr></thead><tbody>' +
    all.map(p => { const { s, g } = p, n = drawn.indexOf(p) + 1, t = toneOf(s.measure, g); return '<tr><td class="av-cx-k-n">' + (n ? '<span class="av-cx-cg-tok is-key" style="--c:' + s.arms.color(g.arm) + '">' + s.arms.glyph(g.arm) + '<b>' + n + '</b></span>' : '<span class="av-muted">not drawn</span>') + '</td><th scope="row" class="av-cx-k-report"><a href="' + link(s.id) + '">' + esc(nameOf(s)) + '</a></th><td class="av-cx-k-change">' + s.arms.glyph(g.arm) + ' ' + esc(g.label) + ' <span class="av-muted">vs ' + esc(baseOf(s, g)) + (g.lane ? " · " + esc(g.lane) : "") + '</span></td>' +
      '<td class="av-num av-cx-k-gain" data-label="Gain"><b>' + esc(fmtChange(s.measure, g.delta)) + '</b>' + toneWord(t) + '</td><td class="av-num av-cx-k-iv" data-label="Its interval">' + esc(g.interval ? changeRange(s.measure, g.interval) : g.cases > 1 ? "none: pooled over " + g.over : "none") + '</td><td class="av-num av-cx-k-cost" data-label="Cost per run">' + costWords(g.costChange as number) + '</td><td class="av-cx-k-dec">' + stampHtml(s) + '</td></tr>'; }).join("") + '</tbody></table>') + '</div>';
  // Every report the plot leaves out, named with why.
  const left = ms.map(s => {
    const why = uniq(s.gains.filter(g => !all.some(p => p.g === g) || !s.measure?.percent).map(g => !isNum(g.delta) ? (s.measure?.kind === "ordinal" ? "a change between levels has no size" : "no change could be taken") : !isNum(g.costChange) ? "no cost difference recorded" : "measured in " + (s.measure?.unit || s.measure?.label || "its own units") + ", not a rate"));
    if (!s.gains.length) why.push(s.measure && relativeMeasure(s.measure) ? "a preference or rank has no change from a reference" : "no change from a reference");
    return why.length ? '<li><a href="' + link(s.id) + '">' + esc(nameOf(s)) + '</a>: ' + esc(why.join("; ")) + '</li>' : "";
  }).join("");
  const note = '<p class="av-cx-note">' + icon("info") + '<span>' + esc("Each point is one change against its reference on the same model, numbered as in the key. Gain is on the report’s own measure, taken over the cases both setups ran, each case weighted equally; cost is the trial’s own per-case median difference in cost per run. A small dot is a change’s true place: where points would cover one another, each sits beside its dot, joined to it by a thin line. A hollow point pools several cases and carries no interval.") + '</span></p>';
  return frame("cost-gain", input, figure + note + key + (left ? '<div class="av-cx-left"><p class="av-cx-left-title">' + icon("eye") + 'Not drawn</p><ul>' + left + '</ul></div>' : ""));
}

// ------------------------------------------------------------------ timeline

export function timeline(input: Subset, ctx: RenderContext): string {
  input = input || {};
  const model = modelOf(ctx);
  if (!model) return needs("timeline", input);
  const ms = selectMembers(model, input);
  if (!ms.length) return frame("timeline", input, empty("No report matches."));
  const dated = ms.filter(s => s.date).sort((a, b) => { const ka = sortKey(a), kb = sortKey(b); return ka < kb ? -1 : ka > kb ? 1 : a.index - b.index; });
  const undated = ms.filter(s => !s.date);
  const month = (d: string) => { const [y, mo] = d.split("-"); return (MONTHS[Number(mo) - 1] || mo) + " " + y; };
  let last = "";
  const item = (s: MemberSummary, i: number) => {
    const mh = s.date ? month(s.date) : "";
    const head = mh && mh !== last ? '<li class="av-cx-tl-month" aria-hidden="true"><span>' + esc(mh) + '</span></li>' : "";
    if (mh) last = mh;
    const follows = s.follows ? model.byId.get(s.follows) : undefined;
    const followers = ms.filter(x => x.follows === s.id);
    return head + '<li class="av-cx-tl-item av-v--' + s.verdict + '" data-member="' + esc(s.id) + '" style="--i:' + i + '"><span class="av-cx-tl-node" aria-hidden="true">' + (verdictIcons[s.verdict] || "") + '</span><div class="av-cx-tl-card">' +
      '<p class="av-cx-tl-when av-num">' + esc(s.dates || "No date") + (utcTime(s.time) ? '<span class="av-cx-tl-time">' + esc(utcTime(s.time)) + '</span>' : "") + '</p>' +
      '<p class="av-cx-tl-title"><a href="' + link(s.id) + '" data-av-member="' + esc(s.id) + '">' + esc(nameOf(s)) + '</a>' + stampHtml(s) + '</p>' + (s.headline ? '<p class="av-cx-tl-head">' + inline(s.headline) + '</p>' : "") +
      (follows ? '<p class="av-cx-tl-rel">' + icon("arrow-up-right") + '<span>Follows <a href="' + link(follows.id) + '">' + esc(nameOf(follows)) + '</a></span><a class="av-cx-tl-pair" href="' + pairLink(follows.id, s.id) + '">read side by side</a></p>' : "") +
      (followers.length ? '<p class="av-cx-tl-rel">' + icon("arrow-right") + '<span>Followed by ' + followers.map(f => '<a href="' + link(f.id) + '">' + esc(nameOf(f)) + '</a>').join(", ") + '</span></p>' : "") + '</div></li>';
  };
  const body = dated.map(item).join("") + (undated.length ? '<li class="av-cx-tl-month is-undated" aria-hidden="true"><span>No date</span></li>' + undated.map((s, i) => item(s, dated.length + i)).join("") : "");
  return frame("timeline", input, '<ol class="av-cx-timeline">' + body + '</ol>' + (undated.length ? '<p class="av-cx-note">' + icon("info") + '<span>' + esc(plural(undated.length, "report") + " record" + (undated.length === 1 ? "s" : "") + " no date and no run time, so " + (undated.length === 1 ? "it is" : "they are") + " listed last, in collection order.") + '</span></p>' : ""));
}

// ------------------------------------------------------------------ matchups

export function matchups(input: Subset & { pairs?: Array<{ a: string; b: string; title?: string; note?: string }> }, ctx: RenderContext): string {
  input = input || {};
  const model = modelOf(ctx);
  if (!model) return needs("matchups", input);
  const given = (Array.isArray(input.pairs) ? input.pairs : []).filter(p => isObject(p) && model.byId.has(String(p.a)) && model.byId.has(String(p.b)) && p.a !== p.b);
  const allowed = new Set(selectMembers(model, input).map(s => s.id));
  const pairs = (given.length ? given.map(p => ({ ...p, source: "pair" as const })) : model.pairs).filter(p => allowed.has(p.a) && allowed.has(p.b));
  if (!pairs.length) return frame("matchups", input, empty("No pair of reports to read together."));
  const card = (p: { a: string; b: string; title?: string; note?: string; source: "pair" | "follows" }, i: number) => {
    const a = model.byId.get(p.a)!, b = model.byId.get(p.b)!;
    const apart = measuresApart(a, b), same = sameMeasure(a, b);
    const side = (s: MemberSummary, letter: string) => '<div class="av-cx-mu-side"><p class="av-cx-mu-who"><span class="av-cx-letter">' + letter + '</span>' + stampHtml(s) + '</p><a class="av-cx-mu-title" href="' + link(s.id) + '" data-av-member="' + esc(s.id) + '">' + esc(nameOf(s)) + '</a>' + (s.headline ? '<p class="av-cx-mu-head">' + inline(s.headline) + '</p>' : "") + evidencePanel(s, { limit: 6, lanes: "always" }) + '</div>';
    const words = [a.verdict !== b.verdict || a.stamp !== b.stamp ? "The decisions differ: " + a.stamp.toLowerCase() + " in A, " + b.stamp.toLowerCase() + " in B." : "Both reports decided " + a.stamp.toLowerCase() + ".",
      same ? "Both measure " + a.metric + ", so their shared setups can sit on one scale." : apart ? cap(apart) + ": each stays on its own terms." : "",
      a.models.join() !== b.models.join() && (a.models.length || b.models.length) ? "Models: " + (a.models.join(", ") || "none named") + " in A; " + (b.models.join(", ") || "none named") + " in B." : ""].filter(Boolean);
    return '<li class="av-cx-mu" style="--i:' + i + '"><p class="av-cx-mu-kicker">' + icon(p.source === "follows" ? "arrow-right" : "compare") + esc(p.title || (p.source === "follows" ? "A follow-up and the report it followed" : "Worth reading together")) + '</p>' + (p.note ? '<p class="av-cx-mu-note">' + inline(p.note) + '</p>' : "") +
      '<div class="av-cx-mu-sides">' + side(a, "A") + '<span class="av-cx-mu-vs" aria-hidden="true">vs</span>' + side(b, "B") + '</div><ul class="av-cx-mu-words">' + words.map(w => '<li>' + esc(w) + '</li>').join("") + '</ul>' +
      '<a class="av-btn av-btn--primary av-cx-mu-go" href="' + pairLink(a.id, b.id) + '">' + icon("compare") + 'Read side by side</a></li>';
  };
  return frame("matchups", input, '<ol class="av-cx-mus">' + pairs.map(card).join("") + '</ol><p class="av-cx-note">' + icon("info") + '<span>Each setup sits on its own report’s scale, at its case-balanced value; side by side, matched setups share one scale only where both reports measure the same thing.</span></p>');
}

// ------------------------------------------------------------------ report against report

/** A contained view's drill-downs, removed: the page's inspector reads the page's own data, so a trace here would open
 * another report's records (the rule the dock's inert clone applies). The element stays and reads as before; one that
 * was a button only to open the trace stops claiming to be one. */
const TRACED = /<([a-z][\w-]*)((?:\s[^>]*?)?\sdata-av-(?:runs?|obs)="[^"]*"[^>]*)>/gi;
function untraced(html: string): string {
  return html.replace(TRACED, (_m, tag: string, attrs: string) => {
    let a = attrs.replace(/\sdata-av-(?:runs?|obs|trace-title)="[^"]*"/g, "");
    if (tag.toLowerCase() !== "button") a = a.replace(/\srole="button"/, "").replace(/\stabindex="0"/, "").replace(/(\sclass="[^"]*?)\s*\bis-traceable\b/, "$1").replace(/(\saria-label="[^"]*?)\s*Open the [^"]*?\."/, '$1"');
    return "<" + tag + a + ">";
  });
}

/** A member's own verdict and results, rendered by the views its report uses, as a copy that works wherever it is placed:
 * its ids come from the page's own counter, so a second copy or any other view never shares one; a jump to its own parts
 * stays in the copy; every other in-page link goes into that member's report, so nothing points at a section this page
 * lacks or at another copy; and it opens no drill-down onto the page's data (untraced). */
function ownViews(model: CollectionModel, s: MemberSummary, letter: string, page: RenderContext): string {
  const spec: ReportSpec | null = model.spec(s.id);
  if (!spec || !Array.isArray(spec.sections)) return "";
  const ctx: RenderContext = { ...createContext(spec, isObject(spec.cases) ? spec.cases as Record<string, string> : {}), uid: (base: string) => page.uid(base) };
  const found: Array<{ type: string; block: Record<string, unknown>; section: string }> = [];
  for (const sec of spec.sections) for (const b of (isObject(sec) && Array.isArray(sec.blocks) ? sec.blocks : [])) {
    if (!isObject(b)) continue;
    const t = String(b.type);
    if ((t === "verdict" || (t === "ladder" && s.kind === "trial")) && !found.some(f => f.type === t)) found.push({ type: t, block: b as Record<string, unknown>, section: typeof sec.id === "string" ? sec.id : "" });
  }
  const html = found.map(f => {
    const id = page.uid("av-cx-" + letter.toLowerCase() + "-" + f.type);
    let out: string;
    try { out = f.type === "verdict" ? verdict({ ...(f.block as object), id } as Parameters<typeof verdict>[0], ctx) : ladder({ ...(f.block as object), id } as Parameters<typeof ladder>[0], ctx); }
    catch (error) { out = empty("This report's " + f.type + " view could not be drawn here: " + (error instanceof Error ? error.message : String(error)) + ". It opens in full in the report."); }
    const local = new Set([...out.matchAll(/\sid="([^"]*)"/g)].map(m => m[1]));
    return untraced(out.replace(/href="#([^"]*)"/g, (_m, frag: string) => 'href="' + (frag === id ? link(s.id) + (f.section ? "/" + f.section : "") : local.has(frag) ? "#" + frag : link(s.id) + "/" + frag) + '"'));
  }).join("");
  return html ? '<section class="av-cx-own" data-av-member-scope="' + esc(s.id) + '" aria-label="' + esc(letter + ": " + nameOf(s) + ", as it states it") + '"><p class="av-cx-own-head"><span class="av-cx-letter">' + letter + '</span>' + esc(nameOf(s)) + ', as it states it<a class="av-cx-open" href="' + link(s.id) + '">Open in full' + icon("arrow-right") + '</a></p>' + html + '</section>' : "";
}

export function reportCompare(input: { a: string; b: string; title?: string; description?: string | string[]; note?: string; id?: string }, ctx: RenderContext): string {
  input = input || ({} as typeof input);
  const model = modelOf(ctx);
  if (!model) return needs("report-compare", input);
  const a = model.byId.get(String(input.a)), b = model.byId.get(String(input.b));
  if (!a || !b) return frame("report-compare", input, empty("“" + text(!a ? input.a : input.b) + "” is not a report in this collection."));
  if (a === b) return frame("report-compare", input, empty("“" + nameOf(a) + "” is set against itself: side by side needs two different reports."));
  const fact = (k: string, v: string) => v ? '<div class="av-cx-fact"><dt>' + esc(k) + '</dt><dd>' + inline(v) + '</dd></div>' : "";
  const side = (s: MemberSummary, letter: string) => '<section class="av-cx-rc-side av-v--' + s.verdict + '" aria-label="' + esc(letter + ": " + nameOf(s)) + '"><p class="av-cx-mu-who"><span class="av-cx-letter">' + letter + '</span>' + stampHtml(s) + '</p>' +
    '<h4 class="av-cx-rc-title"><a href="' + link(s.id) + '" data-av-member="' + esc(s.id) + '">' + esc(s.title || s.short) + '</a></h4>' +
    (s.headline ? '<p class="av-cx-rc-head">' + inline(s.headline) + '</p>' : '<p class="av-cx-rc-head av-muted">The report states no decision.</p>') +
    '<dl class="av-cx-facts">' + fact("Question", s.question) + fact("Measure", s.measure ? measureWords(s.measure) : s.metric) + fact("Evidence", evidenceWords(s)) + fact("Models", s.models.join(", ")) + fact("Judge", s.judge || "") + fact("Cases", casesWordsOf(s)) + fact("Ran", whenWords(s)) + '</dl>' +
    '<a class="av-cx-open" href="' + link(s.id) + '">Open ' + letter + ' in full' + icon("arrow-right") + '</a></section>';
  const differs: string[] = [];
  differs.push(a.verdict === b.verdict && a.stamp === b.stamp ? "Both decided " + a.stamp.toLowerCase() + "." : "A decided " + a.stamp.toLowerCase() + "; B decided " + b.stamp.toLowerCase() + ".");
  if (a.models.join() !== b.models.join() && (a.models.length || b.models.length)) differs.push("A ran on " + (listWords(a.models) || "no named model") + "; B on " + (listWords(b.models) || "no named model") + ".");
  if ((a.judge || "") !== (b.judge || "")) differs.push("Judged by " + (a.judge || "no judge") + " in A and " + (b.judge || "no judge") + " in B.");
  const shared = a.cases.filter(c => b.cases.some(d => d.id === c.id)), onlyA = a.cases.filter(c => !b.cases.some(d => d.id === c.id)), onlyB = b.cases.filter(c => !a.cases.some(d => d.id === c.id));
  const names = (cs: Array<{ label: string }>) => cs.length > 8 ? cs.slice(0, 8).map(c => c.label).join(", ") + " and " + (cs.length - 8) + " more" : listWords(cs.map(c => c.label));
  const unnamed = a.noCase && b.noCase ? ", plus evidence naming no case" : "";
  if (a.cases.length || b.cases.length) {
    const parts = [shared.length ? plural(shared.length, "case") + " in common (" + names(shared) + ")" + unnamed : "No case in common" + unnamed];
    if (onlyA.length) parts.push(fmtInt(onlyA.length) + " only in A (" + names(onlyA) + ")");
    if (onlyB.length) parts.push(fmtInt(onlyB.length) + " only in B (" + names(onlyB) + ")");
    differs.push(parts.join("; ") + (a.noCase !== b.noCase ? "; evidence naming no case only in " + (a.noCase ? "A" : "B") : "") + ".");
  } else if (a.noCase || b.noCase) differs.push(a.noCase && b.noCase ? "Neither names its cases: all evidence names no case in both." : "Only " + (a.noCase ? "A" : "B") + " holds evidence, and it names no case.");
  if (a.follows === b.id) differs.push("A follows B."); else if (b.follows === a.id) differs.push("B follows A.");
  const same = sameMeasure(a, b), apart = measuresApart(a, b);
  differs.push(same ? "Both measure " + a.metric + ": matched setups share one scale below." : (apart ? cap(apart) : "Their values do not share a scale") + ", so each is shown on its own terms and never subtracted.");
  let detail = "";
  if (same) {
    const m = a.measure!;
    const rows = matchRows(a, b);
    const vals = rows.flatMap(x => [x.a ? markAt(x.a) : null, x.b ? markAt(x.b) : null]).filter(isNum) as number[];
    const lo = m.percent ? 0 : Math.min(m.domain[0], b.measure!.domain[0], ...vals), hi = m.percent ? 1 : Math.max(m.domain[1], b.measure!.domain[1], ...vals);
    const at = (v: number) => pc((v - lo) / ((hi - lo) || 1));
    const caseTable = (ra: MemberRow, rb: MemberRow, together: boolean) => {
      const ids: Array<{ id: string; label: string }> = [];
      for (const c of [...(ra.perCase || []), ...(rb.perCase || [])]) if (!ids.some(x => x.id === c.id)) ids.push({ id: c.id, label: c.label });
      if (!ids.length) return "";
      const v = (c: CaseValue | undefined, other: string) => !c ? '<span class="av-muted">not run in ' + other + '</span>' : !c.n || c.value === null ? esc(c.text) : isRateKind(m) ? esc(fmtInt(c.k) + " of " + fmtInt(c.n) + " (" + fmtRate(c.value) + ")") : esc(fmtMeasure(m, m.kind === "numeric" && isNum(c.mean) ? c.mean : c.value)) + ' <span class="av-muted">n = ' + fmtInt(c.n) + '</span>';
      const d = (x?: CaseValue, y?: CaseValue) => x && y && x.n && y.n && x.value !== null && y.value !== null && m.kind !== "ordinal" ? esc(fmtChange(m, (m.kind === "numeric" && isNum(y.mean) ? y.mean : y.value) - (m.kind === "numeric" && isNum(x.mean) ? x.mean : x.value))) : '<span class="av-muted">—</span>';
      const id = ctx.uid("av-cx-rc-cases");
      return '<button type="button" class="av-cx-more" popovertarget="' + esc(id) + '">' + icon("layers") + 'Case by case</button><div class="av-cx-pop" id="' + esc(id) + '" popover role="dialog" aria-label="Case by case"><div class="av-cx-pop-head"><p class="av-cx-pop-kicker">' + esc(ra.label === rb.label ? ra.label : ra.label + " and " + rb.label) + '</p><p class="av-cx-pop-title">Case by case, in A and in B</p><button type="button" class="av-cx-pop-close" popovertarget="' + esc(id) + '" popovertargetaction="hide" aria-label="Close">' + icon("x") + '</button></div>' +
        '<div class="av-table-wrap" tabindex="0" role="region" aria-label="Case by case"><table class="av-table av-cx-ptable"><thead><tr><th scope="col">Case</th><th scope="col">A</th><th scope="col">B</th>' + (together ? '<th scope="col">B − A</th>' : "") + '</tr></thead><tbody>' +
        ids.map(c => { const x = (ra.perCase || []).find(y => y.id === c.id), y = (rb.perCase || []).find(z => z.id === c.id); return '<tr><th scope="row">' + esc(c.label) + '</th><td class="av-num">' + v(x, "A") + '</td><td class="av-num">' + v(y, "B") + '</td>' + (together ? '<td class="av-num">' + d(x, y) + '</td>' : "") + '</tr>'; }).join("") + '</tbody></table></div></div>';
    };
    detail = '<h4 class="av-cx-sub">' + icon("columns") + 'Matched setups on one scale: ' + esc(m.label) + '</h4><div class="av-cx-rc-rows">' + rows.map(x => {
      const cb = x.a && x.b ? caseBalanced(m, x.a, x.b) : null;
      const ok = cb && !("apart" in cb) ? cb : null;
      const pa = x.a && isNum(ok ? ok.a : markAt(x.a)) ? '<span class="av-cx-rc-pt is-a" style="left:' + at((ok ? ok.a : markAt(x.a)) as number) + ';--c:' + a.arms.color(x.a.id) + '"' + tipAttr("A: " + fmtMeasure(m, ok ? ok.a : markAt(x.a))) + '>' + a.arms.glyph(x.a.id) + '<b>A</b></span>' : "";
      const pb = x.b && isNum(ok ? ok.b : markAt(x.b)) ? '<span class="av-cx-rc-pt is-b" style="left:' + at((ok ? ok.b : markAt(x.b)) as number) + ';--c:' + b.arms.color(x.b.id) + '"' + tipAttr("B: " + fmtMeasure(m, ok ? ok.b : markAt(x.b))) + '>' + b.arms.glyph(x.b.id) + '<b>B</b></span>' : "";
      const line = ok && ok.a !== ok.b ? '<i class="av-cx-rc-line" style="left:' + at(Math.min(ok.a, ok.b)) + ';width:calc(' + at(Math.max(ok.a, ok.b)) + ' - ' + at(Math.min(ok.a, ok.b)) + ')"></i>' : "";
      const own = (r: MemberRow | null, letter: string) => r ? '<p class="av-cx-rc-own"><span class="av-cx-rc-who">' + letter + ' · ' + esc(r.label) + ':</span> <span class="av-num">' + esc(r.text) + '</span>' + (r.interval ? ' <span class="av-muted av-num">(' + esc(valueRange(m, r.interval)) + ')</span>' : "") + '</p>' : '<p class="av-cx-rc-own av-muted">Not in ' + letter + '</p>';
      const where = ok ? ok.label || "on " + ok.cases.join(", ") : "";
      const chip = ok && isNum(ok.estimate) ? '<p class="av-cx-rc-chip">B − A <b>' + esc(chipChange(m, ok.estimate)) + '</b> <span class="av-muted">(' + esc(ok.interval ? "95% " + changeRange(m, ok.interval) : ok.why || "no interval") + ')</span></p>' : "";
      const sentence = !x.a || !x.b ? (x.a ? "Only in A: B has no matching setup." : "Only in B: A has no matching setup.")
        : cb && "apart" in cb ? cap(cb.apart) + "."
        : ok ? (isNum(ok.estimate) ? "B − A: " + fmtChange(m, ok.estimate) + (ok.interval ? " (95% " + changeRange(m, ok.interval) + ")" : "") + ", " + where + ": A " + fmtMeasure(m, ok.a) + ", B " + fmtMeasure(m, ok.b) + "." + (ok.why && ok.why !== "averaged over cases, no interval" ? " " + cap(ok.why) + "." : "")
          : cap(where) + ": A " + fmtMeasure(m, ok.a) + ", B " + fmtMeasure(m, ok.b) + ". " + cap(ok.method) + ".") : "";
      return '<div class="av-rc-row"><div class="av-cx-rc-label">' + (x.a ? a.arms.tag(x.a.id, { id: false }) : '<span class="av-muted">—</span>') + (x.b && (!x.a || x.b.label !== x.a.label) ? '<span class="av-cx-and">and</span>' + b.arms.tag(x.b.id, { id: false }) : "") + (x.how && x.how !== "same label" ? '<span class="av-flag"' + tipAttr("Matched by " + x.how) + '>matched by ' + esc(x.how) + '</span>' : "") + '</div>' +
        '<div class="av-cx-rc-owns">' + own(x.a, "A") + own(x.b, "B") + '</div>' +
        '<div class="av-cx-rc-track" dir="ltr">' + line + pa + pb + '</div>' + chip +
        '<p class="av-cx-rc-words">' + esc(sentence) + (ok && ok.coverage ? ' <span class="av-muted">' + esc(ok.coverage) + '.</span>' : "") + '</p>' + (x.a && x.b ? caseTable(x.a, x.b, !!ok) : "") + '</div>';
    }).join("") + '<div class="av-cx-rc-axis" dir="ltr" aria-hidden="true"><span>' + esc(axisWord(m, lo)) + '</span><span>' + esc(axisWord(m, hi)) + '</span></div></div>' +
      '<p class="av-cx-note">' + icon("ruler") + '<span>Each mark is the setup’s value over the cases both reports ran, each case weighted equally, so a different mix of cases cannot move it. Each report’s own pooled count is printed beside it.</span></p>';
  } else {
    detail = '<h4 class="av-cx-sub">' + icon("columns") + 'Each on its own terms</h4><div class="av-cx-rc-apart">' + [a, b].map((s, i) => '<div class="av-cx-rc-list"><p class="av-cx-rc-who">' + (i ? "B" : "A") + ' · ' + esc(s.metric || "no headline measure") + '</p>' + (s.rows.length ? '<ul>' + s.rows.map(r => '<li>' + s.arms.glyph(r.id) + '<span class="av-cx-rc-name">' + esc(r.label) + '</span> <span class="av-cx-rc-val"><span class="av-num">' + esc(r.text) + '</span>' + (r.interval && s.measure ? ' <span class="av-muted av-num">95% ' + esc(valueRange(s.measure, r.interval)) + '</span>' : r.cases > 1 ? ' <span class="av-muted av-num">no interval: pooled over ' + esc(r.over) + '</span>' : "") + '</span>' + (r.baseline ? ' <span class="av-cx-ref">reference</span>' : "") + '</li>').join("") + '</ul>' : '<p class="av-muted">No setups with a headline value.</p>') + '</div>').join("") + '</div>';
  }
  const own = ownViews(model, a, "A", ctx) + ownViews(model, b, "B", ctx);
  return frame("report-compare", input, '<div class="av-cx-rc"><div class="av-cx-rc-sides">' + side(a, "A") + '<span class="av-cx-mu-vs" aria-hidden="true">vs</span>' + side(b, "B") + '</div>' +
    '<h4 class="av-cx-sub">' + icon("compare") + 'What differs, in words</h4><ul class="av-cx-differs">' + differs.map(d => '<li>' + esc(d) + '</li>').join("") + '</ul>' + detail +
    (own ? '<h4 class="av-cx-sub">' + icon("book") + 'Each report in its own views</h4><div class="av-cx-owns">' + own + '</div>' : "") + '</div>');
}
