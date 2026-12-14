/** General views any report can use, with or without trial or comparison data: prose, notes, lists, facts, tables,
 * requirement matrices, values with intervals, parts of a whole, small samples as counts, change across stages,
 * recorded excerpts, text differences and diagrams. */
import type { RenderContext } from "../model";
import { esc, fmtInt, fmtNum, fmtPct, isNum, wilson, axisTicks, niceTicks, Outcome, hash, numText, exactSum, pctDigits, fmtExact } from "../core";
import { armCases } from "../trial-model";
import { countPooling, validCount, casesWords } from "../stats";
import { lineDiff, diffStats } from "../diff";
import { mermaidDiagram } from "../figures";
import { frame, empty } from "./frame";
import type { FrameInput } from "./frame";
import { diffBody } from "./diff-view";
import { cellFit, tableMeasure } from "../markdown";
import { axisRow, dataTable, gridStyle, icon, inline, intervalMark, kn, message, meter, outcomeBadge, outcomeMark, prose, refLine, scale, tipAttr, toneOf, Tone, copyButton } from "../ui";
import { isObject, num, percentTicks, text, trialOf, units as unitSquares, invalidCount, wholeCounts } from "./common";

const TONE_ICON: Record<string, string> = { neutral: "info", note: "info", accent: "spark", pass: "check", fail: "x", invalid: "slash", warn: "alert", limit: "alert" };
const TONE_WORD: Record<string, string> = { pass: "Met", fail: "Not met", invalid: "Invalid", warn: "Partly", missing: "Not assessed", neutral: "", accent: "", note: "", limit: "" };

// ------------------------------------------------------------------ text, callout, list, facts

export interface TextInput extends FrameInput { text: string | string[] }
export function text_(input: TextInput): string {
  const body = prose(input.text, "av-prose av-prose--body");
  return frame("text", input, body || empty("No text was given."), { "data-av-plain": !text(input.title) });
}
export { text_ as text };

export interface CalloutInput extends FrameInput { tone?: Tone | "note" | "limit"; label?: string; text: string | string[] }
export function callout(input: CalloutInput): string {
  const tone = toneOf(input.tone, "note");
  const label = text(input.label) || (tone === "limit" ? "Limit" : tone === "warn" ? "Caution" : tone === "pass" ? "Holds" : tone === "fail" ? "Does not hold" : "Note");
  const body = '<div class="av-callout av-callout--' + tone + '"><span class="av-callout-icon">' + icon(TONE_ICON[tone] || "info") + '</span><div class="av-callout-main"><p class="av-callout-label">' + esc(label) + '</p>' + prose(input.text, "av-prose") + '</div></div>';
  return frame("callout", input, body, { "data-av-plain": !text(input.title) });
}

export interface ListInput extends FrameInput { items: Array<string | number | { text: string; tone?: Tone; detail?: string }>; ordered?: boolean }
export function list(input: ListInput): string {
  const items = (Array.isArray(input.items) ? input.items : []).map(it => isObject(it) ? { text: text(it.text), tone: typeof it.tone === "string" ? toneOf(it.tone) : null, detail: text(it.detail) } : { text: text(it), tone: null, detail: "" }).filter(it => it.text);
  if (!items.length) return frame("list", input, empty("The list is empty."));
  const tag = input.ordered ? "ol" : "ul";
  const body = '<' + tag + ' class="av-list' + (items.some(i => i.tone) ? " has-tones" : "") + '">' + items.map(it => '<li' + (it.tone ? ' class="av-li--' + it.tone + '"' : "") + '>' + (it.tone ? '<span class="av-li-mark av-li-tone--' + it.tone + '">' + icon(TONE_ICON[it.tone] || "dot") + '</span>' : "") + '<div><span class="av-li-text">' + inline(it.text) + '</span>' + (it.detail ? '<span class="av-li-detail">' + inline(it.detail) + '</span>' : "") + '</div></li>').join("") + '</' + tag + '>';
  return frame("list", input, body, { "data-av-plain": !text(input.title) });
}

export interface FactsInput extends FrameInput { items: Array<{ label: string; value: string | number | null; mono?: boolean }> }
export function facts(input: FactsInput): string {
  const items = (Array.isArray(input.items) ? input.items : []).filter(it => isObject(it) && text(it.label));
  if (!items.length) return frame("facts", input, empty("No facts were given."));
  const val = (v: unknown, mono: boolean) => v === true ? '<span class="av-yes">' + icon("check") + 'Yes</span>' : v === false ? '<span class="av-no">' + icon("x") + 'No</span>' : v === null || v === undefined || v === "" ? '<span class="av-muted">not recorded</span>' : mono ? '<code>' + esc(text(v)) + '</code>' : inline(text(v));
  const body = '<dl class="av-facts">' + items.map(it => '<div class="av-fact"><dt>' + esc(text(it.label)) + '</dt><dd>' + val(it.value, it.mono === true) + (it.mono === true && text(it.value) ? copyButton(text(it.value), "Copy " + text(it.label)) : "") + '</dd></div>').join("") + '</dl>';
  return frame("facts", input, body);
}

// ------------------------------------------------------------------ table

export type Cell = string | number | boolean | null | { value: string | number | boolean | null; status?: Tone | Outcome; note?: string; mono?: boolean };
export interface TableInput extends FrameInput { columns: string[]; rows: Cell[][]; numeric?: number[]; rowHeader?: boolean }

const KN = /^\s*(\d+)\s*\/\s*(\d+)\s*$/;
/** A status the library knows, or "": only a known word ever reaches a class name. */
const knownStatus = (s: unknown, extra: string[] = []): string => typeof s === "string" && (toneOf(s) === s || extra.includes(s)) ? s : "";
/** A status the library does not know, kept as visible text beside the value it was given with. */
const strayStatus = (s: unknown, known: string): string => typeof s === "string" && s.trim() && !known ? '<span class="av-muted"> (' + esc(s) + ')</span>' : "";

/** A data table shows every column name, value and note exactly as supplied: Markdown, addresses and markup in them
 * are characters of the data, never formatting or links. */
export function table(input: TableInput): string {
  const rows = (Array.isArray(input.rows) ? input.rows : []).filter(Array.isArray);
  const given: unknown[] = Array.isArray(input.columns) ? input.columns : [];
  // Every cell keeps its column: a column named by a number shows that number, and a column with no usable name, or a
  // cell past the named columns, shows under "Column N" rather than shifting or disappearing.
  const cols = Array.from({ length: Math.max(given.length, ...rows.map(r => r.length)) }, (_, i) => text(given[i]) || "Column " + (i + 1));
  if (!cols.length) return frame("table", input, empty("The table has no columns."));
  // The frame's id, which its footnotes share so each table's references reach its own notes.
  const id = typeof input.id === "string" && /^[A-Za-z][A-Za-z0-9_.:-]*$/.test(input.id) ? input.id : "av-table-" + hash(cols.join("\u0000") + "\u0000" + rows.length);
  const numericCols = new Set((Array.isArray(input.numeric) ? input.numeric : []).filter(isNum));
  const valueOf = (c: Cell) => isObject(c) ? (c as { value: unknown }).value : c;
  // A column of counts written k/n gets small meters beside the text; the text stays as written.
  const knCols = new Set(cols.map((_, i) => i).filter(i => { const vs = rows.map(r => valueOf(r[i])).filter(v => v !== null && v !== undefined && v !== ""); return vs.length > 0 && vs.filter(v => typeof v === "string" && KN.test(v)).length >= Math.max(1, Math.ceil(vs.length * 0.6)); }));
  const isNumCol = (i: number) => numericCols.has(i) || (rows.length > 0 && rows.every(r => { const v = valueOf(r[i]); return v === null || v === undefined || v === "" || typeof v === "number" || (typeof v === "string" && /^[\s$€£¥+−-]*[\d.,]+\s*(%|x|×|s|ms|k|M)?\s*$/.test(v)); }) && rows.some(r => valueOf(r[i]) !== null && valueOf(r[i]) !== undefined && valueOf(r[i]) !== ""));
  const notes: string[] = [];
  // A number shows exactly as supplied: every digit, no grouping, so a year stays 2025 and 0.58 stays 0.58.
  const shownOf = (v: unknown): string => v === true ? "Yes" : v === false ? "No" : v === null || v === undefined || v === "" ? "" : typeof v === "number" ? (isNum(v) ? numText(v) : "") : String(v);
  const cell = (c: Cell, i: number, header: boolean) => {
    const obj = isObject(c) ? c as { value: unknown; status?: string; note?: string; mono?: boolean } : null;
    const v = obj ? obj.value : c;
    const status = knownStatus(obj?.status);
    const note = obj ? text(obj.note) : "";
    let shown = shownOf(v);
    // The dash is what the eye reads, and what a copied table holds; a screen reader hears what it means.
    let html = shown === "" ? '<span class="av-muted" role="img" aria-label="nothing recorded">—</span>' : obj?.mono ? '<code>' + esc(shown) + '</code>' : esc(shown);
    if (knCols.has(i) && typeof v === "string" && KN.test(v)) { const m = KN.exec(v)!; const k = Number(m[1]), n = Number(m[2]); if (n > 0 && k <= n) html = '<span class="av-knc">' + meter(k, n, "accent") + '<span>' + esc(shown) + '</span></span>'; }
    html += strayStatus(obj?.status, status);
    if (status) html = '<span class="av-status av-status--' + status + '">' + (TONE_ICON[status] ? icon(TONE_ICON[status]) : status === "pass" || status === "fail" || status === "invalid" ? outcomeMark(status as Outcome) : "") + html + (TONE_WORD[status] ? '<span class="av-sr"> (' + TONE_WORD[status] + ')</span>' : "") + '</span>';
    if (note) { notes.push(note); html += '<sup class="av-fn"><a href="#' + esc(id) + '-fn-' + notes.length + '" id="' + esc(id) + '-fnref-' + notes.length + '" data-av-fn="' + notes.length + '"' + tipAttr(note) + '>' + notes.length + '</a></sup>'; }
    const tag = header ? "th" : "td";
    const fit = isNumCol(i) || knCols.has(i) ? { cls: "is-num", vars: "" } : cellFit(shown);
    return '<' + tag + (header ? ' scope="row"' : "") + ' class="' + [fit.cls, status ? "has-status av-cell--" + status : ""].filter(Boolean).join(" ") + '"' + (fit.vars ? ' style="' + fit.vars + '"' : "") + '>' + html + '</' + tag + '>';
  };
  const head = '<thead><tr>' + cols.map((c, i) => '<th scope="col"' + (isNumCol(i) || knCols.has(i) ? ' class="is-num"' : "") + '>' + esc(c) + '</th>').join("") + '</tr></thead>';
  // The first column names its row unless the author says otherwise.
  const rowHeader = input.rowHeader !== false;
  const body = '<tbody>' + rows.map(r => '<tr>' + cols.map((_, i) => cell(r[i] === undefined ? null : r[i], i, i === 0 && rowHeader)).join("") + '</tr>').join("") + '</tbody>';
  const wide = cols.length > 5;
  const html = '<div class="av-table-wrap' + (rowHeader ? " has-rowheader" : "") + '" data-av-scroll="' + esc(text(input.title) || "Table") + '"><table class="av-table av-table--data' + (wide ? " is-wide" : "") + '" data-av-datatable' + tableMeasure(cols, rows.map(r => cols.map((_, i) => shownOf(valueOf(r[i])))), i => isNumCol(i) || knCols.has(i)) + '>' + head + body + '</table></div>' +
    (notes.length ? '<ol class="av-footnotes">' + notes.map((n, i) => '<li id="' + esc(id) + '-fn-' + (i + 1) + '">' + esc(n) + '</li>').join("") + '</ol>' : "");
  return frame("table", { ...input, id }, rows.length ? html : empty("The table has no rows."));
}

// ------------------------------------------------------------------ matrix

export interface MatrixInput extends FrameInput {
  columns: Array<{ id: string; label: string; arm?: boolean }>;
  rows: Array<{ id: string; label: string; detail?: string }>;
  cells: Array<{ row: string; column: string; status?: Tone | Outcome | "missing"; text?: string; note?: string }>;
}
export function matrix(input: MatrixInput, ctx: RenderContext): string {
  const cols = (Array.isArray(input.columns) ? input.columns : []).filter(c => isObject(c) && text(c.id));
  const rows = (Array.isArray(input.rows) ? input.rows : []).filter(r => isObject(r) && text(r.id));
  const cells = (Array.isArray(input.cells) ? input.cells : []).filter(c => isObject(c));
  if (!cols.length || !rows.length) return frame("matrix", input, empty("The matrix needs rows and columns."));
  const at = (r: string, c: string) => cells.find(x => x.row === r && x.column === c);
  const head = '<thead><tr><th scope="col">Requirement</th>' + cols.map(c => '<th scope="col" class="av-mx-col">' + (c.arm ? ctx.arms.tag(c.id) : esc(text(c.label) || c.id)) + '</th>').join("") + '</tr></thead>';
  const body = '<tbody>' + rows.map(r => '<tr><th scope="row"><span class="av-mx-label">' + esc(text(r.label) || r.id) + '</span>' + (text(r.detail) ? '<span class="av-mx-detail">' + esc(text(r.detail)) + '</span>' : "") + '</th>' + cols.map(c => {
    const x = at(r.id, c.id);
    const given = x ? knownStatus(x.status, ["missing"]) : "missing";
    const status = given || "neutral";
    const word = TONE_WORD[status] || "";
    const mark = status === "missing" ? '<span class="av-mx-mark">' + icon("minus") + '</span>' : TONE_ICON[status] ? '<span class="av-mx-mark">' + icon(TONE_ICON[status]) + '</span>' : "";
    return '<td class="av-mx av-mx--' + status + '"' + (x && text(x.note) ? tipAttr(text(x.note)) : "") + '>' + (status === "neutral" || status === "accent" ? "" : mark) + '<span class="av-mx-text">' + (x && text(x.text) ? esc(text(x.text)) : word ? esc(word) : status === "missing" ? "Not assessed" : "") + strayStatus(x?.status, given) + '</span>' + (x && text(x.note) ? '<span class="av-mx-note">' + esc(text(x.note)) + '</span>' : "") + '</td>';
  }).join("") + '</tr>').join("") + '</tbody>';
  return frame("matrix", input, '<div class="av-table-wrap" data-av-scroll="' + esc(text(input.title) || "Requirements") + '"><table class="av-table av-matrix" data-av-datatable>' + head + body + '</table></div>');
}

// ------------------------------------------------------------------ intervals

/** Why a count written by hand has no interval, from countPooling's answer: it pools several cases, or nothing says how
 * it was sampled. Empty when the count may carry an interval. */
const noInterval = (pooled: number): string => pooled > 1 ? "pooled over " + casesWords(pooled, false) + ", no interval" : pooled === -1 ? "sampling not stated, no interval" : "";

export interface IntervalsInput extends FrameInput {
  rows: Array<{ label: string; arm?: string; k?: number; n?: number; cases?: number; value?: number | null; lo?: number | null; hi?: number | null; note?: string }>;
  independent?: boolean; domain?: [number, number]; unit?: string; percent?: boolean; reference?: { value: number; label: string };
}
export function intervals(input: IntervalsInput, ctx: RenderContext): string {
  const data = trialOf(ctx);
  const raw = (Array.isArray(input.rows) ? input.rows : []).filter(r => isObject(r));
  const rows = raw.map((r, i) => {
    const arm = typeof r.arm === "string" && r.arm ? r.arm : undefined;
    if (isNum(r.k) && isNum(r.n)) {
      if (!validCount(r.k, r.n)) return { i, r, arm, value: null, lo: null, hi: null, kn: null as null | [number, number], pooled: 0, why: "", bad: true };
      const perCase = arm && data ? armCases(data, arm) : null;
      const pooling = countPooling(perCase ? perCase.values() : null, r.cases, input.independent);
      const iv = pooling === 0 ? wilson(r.k, r.n) : null;
      return { i, r, arm, value: r.k / r.n, lo: iv ? iv[0] : null, hi: iv ? iv[1] : null, kn: [r.k, r.n] as [number, number], pooled: pooling ?? -1, why: noInterval(pooling ?? -1), bad: false };
    }
    return { i, r, arm, value: num(r.value), lo: num(r.lo), hi: num(r.hi), kn: null, pooled: 0, why: "", bad: false };
  });
  if (!rows.length) return frame("intervals", input, empty("No rows were given."));
  const percent = input.percent === true || rows.some(r => r.kn);
  const vals = rows.flatMap(r => [r.value, r.lo, r.hi]).filter(isNum);
  let lo: number, hi: number;
  if (Array.isArray(input.domain) && input.domain.length === 2 && input.domain.every(isNum) && input.domain[1] > input.domain[0]) [lo, hi] = input.domain;
  else if (percent) [lo, hi] = [Math.min(0, ...vals), Math.max(1, ...vals)];
  else { const t = axisTicks(Math.min(0, ...vals, isNum(input.reference?.value) ? input.reference!.value : Infinity), Math.max(...vals, isNum(input.reference?.value) ? input.reference!.value : -Infinity), 4); [lo, hi] = [t[0], t[t.length - 1]]; }
  const ticks = percent && lo === 0 && hi === 1 ? percentTicks : niceTicks(lo, hi, 4).filter(t => t >= lo - 1e-9 && t <= hi + 1e-9);
  const s = scale(lo, hi);
  const unit = text(input.unit);
  const fmt = (x: number) => percent ? fmtPct(x, Math.abs(x) < 0.1 && x !== 0 ? 1 : 0) : fmtNum(x) + (unit ? " " + unit : "");
  const ref = isObject(input.reference) && isNum(input.reference.value) ? input.reference : null;
  const rowHtml = rows.map(x => {
    const head = x.arm ? ctx.arms.tag(x.arm) : '<span class="av-case-name">' + inline(text(x.r.label) || "Row " + (x.i + 1)) + '</span>';
    const sub = x.arm && text(x.r.label) && text(x.r.label) !== ctx.arms.label(x.arm) ? '<span class="av-lrow-note">' + inline(text(x.r.label)) + '</span>' : "";
    const pooled = x.pooled > 1;
    const track = x.bad ? '<span class="av-track-empty">unusable counts</span>' : (ref ? refLine(s, ref.value, text(ref.label) + ": " + fmt(ref.value), "av-ref--author") : "") + intervalMark(s, { lo: x.lo, hi: x.hi, est: x.value, mark: x.arm ? ctx.arms.glyph(x.arm) : undefined, hollow: pooled, style: x.arm ? "--c:" + ctx.arms.color(x.arm) : "" });
    const value = x.value === null ? '<span class="av-rate"><span class="av-rate-main">—</span><span class="av-rate-sub">' + (x.bad ? "unusable counts" : "no value") + '</span></span>'
      : '<span class="av-rate' + (pooled ? " is-pooled" : "") + '"><span class="av-rate-main av-num">' + esc(fmt(x.value)) + '</span><span class="av-rate-sub av-num">' + (x.kn ? kn(x.kn[0], x.kn[1]) + " " : "") + (isNum(x.lo) && isNum(x.hi) ? '<span class="av-ci">' + esc(fmt(x.lo) + "–" + fmt(x.hi)) + '</span>' : esc(x.why)) + '</span>' + (x.kn && !pooled ? unitSquares(x.kn[0], x.kn[1], 0, 16) : "") + '</span>';
    return '<div class="av-lrow"' + (x.arm ? ' data-arm="' + esc(x.arm) + '"' : "") + '><div class="av-lrow-label">' + head + sub + (text(x.r.note) ? '<span class="av-lrow-note">' + inline(text(x.r.note)) + '</span>' : "") + '</div><div class="av-lrow-track av-track" dir="ltr">' + track + '</div><div class="av-lrow-value">' + value + '</div></div>';
  }).join("");
  const table = dataTable("Values", ["Row", { label: "Value", numeric: true }, "95% interval", { label: "Counts", numeric: true }, "Note"], rows.map(x => [x.arm ? ctx.arms.label(x.arm) : text(x.r.label) || "Row " + (x.i + 1), x.value === null ? "" : fmt(x.value), isNum(x.lo) && isNum(x.hi) ? fmt(x.lo) + "–" + fmt(x.hi) : x.why, x.kn ? x.kn[0] + " of " + x.kn[1] + (x.pooled > 1 ? " across " + casesWords(x.pooled, false) : "") : "", text(x.r.note)]), { hidden: true });
  const body = '<div class="av-chart av-ladder" style="' + gridStyle(s, ticks, lo < 0 && hi > 0 ? [0] : []) + '" data-av-reveal>' + rowHtml + '<div class="av-lrow av-lrow--axis" aria-hidden="true"><span></span>' + axisRow(s, ticks, fmt) + '<span></span></div></div>' +
    '<div class="av-legend"><span class="av-lg"><i class="av-lg-iv"></i>95% interval</span>' + (ref ? '<span class="av-lg"><i class="av-lg-ref"></i>' + esc(text(ref.label)) + '</span>' : "") + (rows.some(x => x.pooled > 1) ? '<span class="av-lg"><i class="av-lg-ring"></i>pooled over cases: no interval</span>' : "") + '</div>' + table;
  return frame("intervals", input, body);
}

// ------------------------------------------------------------------ bars

export interface BarsInput extends FrameInput {
  segments: Array<{ id: string; label: string; tone?: Tone }>;
  rows: Array<{ label?: string; arm?: string; values: Record<string, number | null>; note?: string }>;
  scale?: "count" | "percent";
}
export function bars(input: BarsInput, ctx: RenderContext): string {
  const segs = (Array.isArray(input.segments) ? input.segments : []).filter(s => isObject(s) && text(s.id));
  const rows = (Array.isArray(input.rows) ? input.rows : []).filter(r => isObject(r) && isObject(r.values));
  if (!segs.length || !rows.length) return frame("bars", input, empty("The view needs segments and rows."));
  const percent = input.scale === "percent";
  // A part is a number of 0 or more. A part left out is not recorded; anything else recorded there cannot be drawn and
  // says so, rather than passing for a missing or a zero part.
  const usable = (v: unknown): v is number => isNum(v) && v >= 0;
  const totals = rows.map(r => exactSum(segs.map(s => r.values[s.id]).filter(usable)));
  // A row with no part recorded has no known total, which is not a total of zero.
  const known = rows.map(r => segs.some(s => usable(r.values[s.id])));
  const max = Math.max(0, ...totals) || 1;
  // One precision for every share in the view: the fewest decimals that keep different shares apart and keep a part
  // that is neither none nor all from reading as 0% or 100%.
  const digits = pctDigits(rows.flatMap((r, ri) => totals[ri] > 0 ? segs.map(s => r.values[s.id]).filter(usable).map(v => v / totals[ri]) : []));
  const share = (v: number, total: number) => fmtPct(v / total, digits);
  const color = (s: typeof segs[number], i: number) => s.tone ? "var(--av-seg-" + toneOf(s.tone) + ")" : "var(--av-id-" + (i % 8) + ")";
  const rowHtml = rows.map((r, ri) => {
    const total = totals[ri];
    const head = typeof r.arm === "string" && r.arm ? ctx.arms.tag(r.arm) : '<span class="av-case-name">' + inline(text(r.label) || "Row " + (ri + 1)) + '</span>';
    const parts = segs.map((s, i) => {
      const v = r.values[s.id];
      if (!usable(v) || v === 0) return "";
      const w = percent ? (total ? v / total : 0) : v / max;
      return '<span class="av-seg-part' + (s.tone === "invalid" ? " is-invalid" : "") + '" style="width:' + (w * 100).toFixed(3) + '%;--c:' + color(s, i) + '"' + tipAttr(text(s.label) + ": " + fmtExact(v) + (total ? " (" + share(v, total) + ")" : "")) + '>' + (w > 0.06 ? '<b class="av-num">' + (percent ? share(v, total) : fmtNum(v)) + '</b>' : "") + '</span>';
    }).join("");
    const missing = segs.filter(s => r.values[s.id] === null || r.values[s.id] === undefined).map(s => text(s.label));
    const unusable = segs.filter(s => r.values[s.id] !== null && r.values[s.id] !== undefined && !usable(r.values[s.id])).map(s => text(s.label));
    const gaps = [missing.length ? esc(missing.join(", ")) + " not recorded" : "", unusable.length ? esc(unusable.join(", ")) + " not usable" : ""].filter(Boolean).join("; ");
    return '<div class="av-brow"' + (typeof r.arm === "string" ? ' data-arm="' + esc(r.arm) + '"' : "") + '><div class="av-brow-label">' + head + (typeof r.arm === "string" && text(r.label) ? '<span class="av-lrow-note">' + inline(text(r.label)) + '</span>' : "") + (text(r.note) ? '<span class="av-lrow-note">' + inline(text(r.note)) + '</span>' : "") + '</div><div class="av-brow-bar" dir="ltr">' + parts + '</div><div class="av-brow-value av-num">' + (known[ri] ? fmtExact(total) : "—") + (gaps ? '<span class="av-rate-sub">' + gaps + '</span>' : "") + '</div></div>';
  }).join("");
  const legend = '<div class="av-legend">' + segs.map((s, i) => '<span class="av-lg"><i class="av-lg-seg' + (s.tone === "invalid" ? " is-invalid" : "") + '" style="--c:' + color(s, i) + '"></i>' + esc(text(s.label)) + '</span>').join("") + (percent ? '<span class="av-lg av-lg--note">each row as 100%</span>' : "") + '</div>';
  const table = dataTable("Parts of each row", ["Row", ...segs.map(s => ({ label: text(s.label), numeric: true })), { label: "Total", numeric: true }], rows.map((r, ri) => [typeof r.arm === "string" ? ctx.arms.label(r.arm) : text(r.label) || "Row " + (ri + 1), ...segs.map(s => { const v = r.values[s.id]; return usable(v) ? numText(v) : v === null || v === undefined ? null : "not usable"; }), known[ri] ? numText(totals[ri]) : null]), { hidden: true });
  return frame("bars", input, '<div class="av-bars" data-av-reveal>' + rowHtml + '</div>' + legend + table);
}

// ------------------------------------------------------------------ units

export interface UnitsInput extends FrameInput { rows: Array<{ label?: string; arm?: string; k: number; n: number; invalid?: number; note?: string }>; unit?: string | number }
export function units(input: UnitsInput, ctx: RenderContext): string {
  const rows = (Array.isArray(input.rows) ? input.rows : []).filter(isObject);
  if (!rows.length) return frame("units", input, empty("No counts were given."));
  const unit = text(input.unit) || "run";
  const unitWord = (n: number) => esc(unit) + (n === 1 ? "" : "s");
  const rowHtml = rows.map((r, i) => {
    const head = typeof r.arm === "string" && r.arm ? ctx.arms.tag(r.arm) : '<span class="av-case-name">' + inline(text(r.label) || "Row " + (i + 1)) + '</span>';
    const label = '<div class="av-urow-label">' + head + (typeof r.arm === "string" && text(r.label) ? '<span class="av-lrow-note">' + inline(text(r.label)) + '</span>' : "") + (text(r.note) ? '<span class="av-lrow-note">' + inline(text(r.note)) + '</span>' : "") + '</div>';
    const inv = invalidCount(r.invalid);
    // Every row stays: one with no valid runs shows none, and counts that cannot be drawn say so instead of being
    // rounded or clipped into marks that misstate them.
    if (!wholeCounts(r.k, r.n) || inv === null) {
      return '<div class="av-urow"' + (typeof r.arm === "string" ? ' data-arm="' + esc(r.arm) + '"' : "") + '>' + label + '<div class="av-urow-squares"></div><div class="av-urow-value"><span class="av-rate av-rate--none"><span class="av-rate-main">—</span><span class="av-rate-sub">unusable counts</span></span></div></div>';
    }
    const k = r.k as number, n = r.n as number, total = n + inv;
    const big = total > 400;
    const squares = big ? '<span class="av-units-bar" style="--k:' + (k / total * 100).toFixed(2) + '%;--f:' + ((n - k) / total * 100).toFixed(2) + '%"></span>' : '<span class="av-ugrid' + (total > 60 ? " is-dense" : "") + '" aria-hidden="true">' + '<i class="av-u is-pass"></i>'.repeat(k) + '<i class="av-u is-fail"></i>'.repeat(n - k) + '<i class="av-u is-invalid"></i>'.repeat(inv) + '</span>';
    const invalid = inv ? '<span class="av-inv-count">+' + fmtInt(inv) + ' invalid</span>' : "";
    const value = n
      ? '<span class="av-rate"><span class="av-rate-main av-num">' + fmtInt(k) + '<span class="av-rate-of"> of </span>' + fmtInt(n) + '</span><span class="av-rate-sub">' + unitWord(n) + ' passed' + (invalid ? " · " + invalid : "") + '</span></span>'
      : '<span class="av-rate av-rate--none"><span class="av-rate-main">—</span><span class="av-rate-sub">' + (inv ? "no valid " + unitWord(0) + " · " + invalid : "no " + unitWord(0)) + '</span></span>';
    const words = n ? fmtInt(k) + " of " + fmtInt(n) + " passed" : "no valid " + unit + "s";
    return '<div class="av-urow"' + (typeof r.arm === "string" ? ' data-arm="' + esc(r.arm) + '"' : "") + '>' + label + '<div class="av-urow-squares">' + squares + '</div><div class="av-urow-value">' + value + '</div><span class="av-sr">' + esc(words + (inv ? ", " + fmtInt(inv) + " invalid" : "")) + '</span></div>';
  }).join("");
  return frame("units", input, '<div class="av-units-view">' + rowHtml + '</div><div class="av-legend"><span class="av-lg"><i class="av-u is-pass"></i>passed</span><span class="av-lg"><i class="av-u is-fail"></i>failed</span><span class="av-lg"><i class="av-u is-invalid"></i>invalid: no result</span><span class="av-lg av-lg--note">one square per ' + esc(unit) + '</span></div>');
}

// ------------------------------------------------------------------ trend

export interface TrendInput extends FrameInput {
  stages: string[];
  series: Array<{ label: string; arm?: string; points: Array<{ stage: string; k?: number; n?: number; cases?: number; value?: number | null; lo?: number | null; hi?: number | null }> }>;
  independent?: boolean; percent?: boolean; unit?: string;
}
export function trend(input: TrendInput, ctx: RenderContext): string {
  const data = trialOf(ctx);
  // A stage named by a number (a year, a round) is that number as text, matched the same way in every point.
  const stages = (Array.isArray(input.stages) ? input.stages : []).map(text).filter(Boolean);
  const series = (Array.isArray(input.series) ? input.series : []).filter(s => isObject(s) && Array.isArray(s.points));
  if (stages.length < 1 || !series.length) return frame("trend", input, empty("The view needs stages and series."));
  const percent = input.percent === true || series.some(s => s.points.some(p => isObject(p) && isNum(p.k) && isNum(p.n)));
  const unit = text(input.unit);
  const pts = series.map((s, si) => ({ s, si, points: stages.map(st => {
    const p = s.points.find(q => isObject(q) && text(q.stage) === st);
    if (!p) return null;
    if (isNum(p.k) && isNum(p.n) && validCount(p.k, p.n)) {
      // The same rule as the intervals view: a series naming an arm of the attached trial takes that arm's cases.
      const perCase = typeof s.arm === "string" && s.arm && data ? armCases(data, s.arm) : null;
      const pooling = countPooling(perCase ? perCase.values() : null, p.cases, input.independent);
      const iv = pooling === 0 ? wilson(p.k, p.n) : null;
      return { v: p.k / p.n, lo: iv ? iv[0] : null, hi: iv ? iv[1] : null, kn: [p.k, p.n] as [number, number], why: noInterval(pooling ?? -1) };
    }
    return isNum(p.value) ? { v: p.value, lo: num(p.lo), hi: num(p.hi), kn: null, why: "" } : null;
  }) }));
  const vals = pts.flatMap(x => x.points.flatMap(p => p ? [p.v, p.lo, p.hi].filter(isNum) : []));
  if (!vals.length) return frame("trend", input, empty("No series has a usable value."));
  const [lo, hi] = percent ? [0, 1] : (() => { const t = axisTicks(Math.min(0, ...vals), Math.max(...vals), 4); return [t[0], t[t.length - 1]]; })();
  const ticks = percent ? percentTicks : niceTicks(lo, hi, 4).filter(t => t >= lo - 1e-9 && t <= hi + 1e-9);
  const fmt = (x: number) => percent ? fmtPct(x) : fmtNum(x) + (unit ? " " + unit : "");
  // Values as recorded, in the hover cards and the data table: every digit of a number, and shares to the precision
  // that keeps different values apart. The axis keeps its round labels.
  const digits = percent ? pctDigits(pts.flatMap(x => x.points.flatMap(p => p ? [p.v] : []))) : 0;
  const exact = (x: number) => percent ? fmtPct(x, digits) : fmtExact(x) + (unit ? " " + unit : "");
  const X = (i: number) => stages.length === 1 ? 50 : 6 + (i / (stages.length - 1)) * 88;
  const Y = (v: number) => 100 - ((v - lo) / ((hi - lo) || 1)) * 100;
  const color = (x: typeof pts[number]) => x.s.arm ? ctx.arms.color(x.s.arm) : "var(--av-id-" + (x.si % 8) + ")";
  const lines = pts.map(x => {
    const segs: string[] = [];
    let path = "";
    x.points.forEach((p, i) => { if (!p) { if (path) segs.push(path); path = ""; return; } path += (path ? " L " : "M ") + X(i).toFixed(2) + " " + Y(p.v).toFixed(2); });
    if (path) segs.push(path);
    return segs.map(d => '<path d="' + d + '" style="--c:' + color(x) + '" vector-effect="non-scaling-stroke"/>').join("");
  }).join("");
  const marks = pts.map(x => x.points.map((p, i) => {
    if (!p) return "";
    const tip = text(x.s.label) + " · " + stages[i] + ": " + exact(p.v) + (p.kn ? " (" + p.kn[0] + " of " + p.kn[1] + ")" : "") + (isNum(p.lo) && isNum(p.hi) ? ", 95% " + exact(p.lo) + "–" + exact(p.hi) : p.why ? ", " + p.why : "");
    return (isNum(p.lo) && isNum(p.hi) ? '<span class="av-tr-iv" style="left:' + X(i).toFixed(2) + '%;top:' + Y(p.hi).toFixed(2) + '%;height:' + (Y(p.lo) - Y(p.hi)).toFixed(2) + '%;--c:' + color(x) + '"></span>' : "") +
      '<span class="av-tr-pt" style="left:' + X(i).toFixed(2) + '%;top:' + Y(p.v).toFixed(2) + '%;--c:' + color(x) + '"' + tipAttr(tip) + '>' + (x.s.arm ? ctx.arms.glyph(x.s.arm) : '<i class="av-dot"></i>') + '</span>';
  }).join("")).join("");
  const ends = pts.map(x => { const last = [...x.points.keys()].reverse().find(i => x.points[i]); return last === undefined ? "" : '<span class="av-tr-end" style="top:' + Y(x.points[last]!.v).toFixed(2) + '%;--c:' + color(x) + '">' + esc(text(x.s.label)) + '</span>'; }).join("");
  const grid = ticks.map(t => '<span class="av-tr-gl" style="top:' + Y(t).toFixed(2) + '%"><span>' + esc(fmt(t)) + '</span></span>').join("");
  const xaxis = stages.map((st, i) => '<span class="av-tr-x" style="left:' + X(i).toFixed(2) + '%">' + inline(st) + '</span>').join("");
  const table = dataTable("Values by stage", ["Series", ...stages], pts.map(x => [text(x.s.label), ...x.points.map(p => p ? exact(p.v) + (isNum(p.lo) && isNum(p.hi) ? " (" + exact(p.lo) + "–" + exact(p.hi) + ")" : p.why ? " (" + p.why + ")" : "") : null)]), { hidden: true });
  const body = '<div class="av-trend" dir="ltr" data-av-reveal><div class="av-tr-plot">' + grid + '<svg class="av-tr-lines" viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">' + lines + '</svg>' + marks + '<div class="av-tr-ends">' + ends + '</div></div><div class="av-tr-xaxis">' + xaxis + '</div></div>' +
    '<div class="av-legend">' + pts.map(x => '<span class="av-lg" style="--c:' + color(x) + '">' + (x.s.arm ? ctx.arms.glyph(x.s.arm) : '<i class="av-dot"></i>') + esc(text(x.s.label)) + '</span>').join("") + '<span class="av-lg av-lg--note">stages in the order given</span></div>' + table;
  return frame("trend", input, body);
}

// ------------------------------------------------------------------ excerpts

export interface ExcerptsInput extends FrameInput { items: Array<{ text: string; source?: string; arm?: string; outcome?: Outcome; note?: string }> }

/** A source written "who · what" reads as a name over what it was; without a separator it is a name alone, and under
 * an arm's name it is what it was. The separator stays in the text, so the source reads and copies as written. */
const SOURCE_PARTS = /^(.+?)(\s+[·•|—–]\s+)(.+)$/s;
function sourceHead(source: string, underArm: boolean): string {
  const m = underArm ? null : SOURCE_PARTS.exec(source);
  return m ? '<span class="av-ex-who">' + esc(m[1]) + '</span><span class="av-ex-sep">' + esc(m[2]) + '</span><span class="av-ex-what">' + esc(m[3]) + '</span>'
    : '<span class="' + (underArm ? "av-ex-what" : "av-ex-who") + '">' + esc(source) + '</span>';
}

/** Recorded messages as a transcript: one turn per row in the order given, each with who said it and where, and each
 * as wide as its own content needs, so a one-word answer stays small and a table keeps its columns. */
export function excerpts(input: ExcerptsInput, ctx: RenderContext): string {
  const items = (Array.isArray(input.items) ? input.items : []).filter(it => isObject(it) && typeof it.text === "string");
  if (!items.length) return frame("excerpts", input, empty("No excerpts were given."));
  const heads = items.map(it => {
    const o = it.outcome === "pass" || it.outcome === "fail" || it.outcome === "invalid" ? it.outcome : undefined;
    const arm = typeof it.arm === "string" && it.arm ? it.arm : "";
    const source = text(it.source);
    return { o, arm, source, head: (arm ? ctx.arms.tag(arm) : "") + (source ? sourceHead(source, !!arm) : "") + (o ? outcomeBadge(o) : "") };
  });
  // When any turn says who spoke, every turn has that column, so all the messages start on one line.
  const attributed = heads.some(h => h.head);
  const turns = items.map((it, i) => {
    const { o, arm, source, head } = heads[i];
    return '<li class="av-ex"' + (arm ? ' data-arm="' + esc(arm) + '"' : "") + ' style="--i:' + i + (arm ? ";--c:" + ctx.arms.color(arm) : "") + '">' +
      message(it.text, { head: head || (attributed ? '<span class="av-ex-what">No source given</span>' : ""), outcome: o, title: source || (arm ? ctx.arms.label(arm) : "") || "Excerpt" }) +
      (text(it.note) ? '<p class="av-ex-note">' + inline(text(it.note)) + '</p>' : "") + '</li>';
  }).join("");
  return frame("excerpts", input, '<div class="av-transcript"><ol class="av-excerpts' + (attributed ? " is-attributed" : "") + '" role="list" data-av-reveal>' + turns + '</ol></div>');
}

// ------------------------------------------------------------------ diff

export interface DiffSide { text: string; label?: string | number; arm?: string; source?: string | number }
export interface DiffInput extends FrameInput { a: DiffSide; b: DiffSide }
export function diff(input: DiffInput, ctx: RenderContext): string {
  const a = isObject(input.a) && typeof input.a.text === "string" ? input.a : null, b = isObject(input.b) && typeof input.b.text === "string" ? input.b : null;
  if (!a || !b) return frame("diff", input, empty("A difference needs both texts."));
  // A side shows its arm, then its own label where it adds to the arm's, then its source: none of the three is dropped.
  const armOf = (s: DiffSide) => typeof s.arm === "string" && s.arm ? s.arm : "";
  const plainName = (s: DiffSide, fallback: string) => text(s.label) || (armOf(s) ? ctx.arms.label(armOf(s)) : fallback);
  const name = (s: DiffSide, fallback: string) => {
    const arm = armOf(s), label = text(s.label);
    return arm ? ctx.arms.tag(arm) + (label && label !== ctx.arms.label(arm) ? '<span class="av-case-name">' + esc(label) + '</span>' : "") : '<span class="av-case-name">' + esc(label || fallback) + '</span>';
  };
  const lines = lineDiff(a.text, b.text);
  const st = diffStats(lines);
  const view = diffBody(lines, "Line by line difference between " + plainName(a, "Before") + " and " + plainName(b, "After"));
  // Lines are compared without their line breaks, so texts whose lines all match can still differ in how the lines
  // end (LF, CRLF, CR) or in a final line break. Those differences are named, never reported as a match.
  const breaks = (s: string) => [...new Set((s.match(/\r\n|\r|\n/g) || []).map(x => x === "\r\n" ? "CRLF" : x === "\r" ? "CR" : "LF"))].join(" and ");
  const ends = (s: string) => /[\r\n]$/.test(s);
  const nameA = plainName(a, "Before"), nameB = plainName(b, "After");
  const breakNotes = [
    breaks(a.text) && breaks(b.text) && breaks(a.text) !== breaks(b.text) ? "line endings are " + breaks(a.text) + " in " + nameA + " and " + breaks(b.text) + " in " + nameB : "",
    ends(a.text) !== ends(b.text) ? (ends(a.text) ? nameA : nameB) + " ends with a newline and " + (ends(a.text) ? nameB : nameA) + " does not" : "",
  ].filter(Boolean);
  const same = a.text === b.text
    ? '<p class="av-callout-inline">' + icon("check") + '<span>The two texts are identical.</span></p>'
    : '<p class="av-callout-inline">' + icon("alert") + '<span>Every line matches, but the texts differ in their line breaks: ' + esc((breakNotes.length ? breakNotes : ["the line breaks are written differently"]).join("; ")) + '.</span></p>';
  const head = '<div class="av-diff-head"><span class="av-diff-side av-diff-side--a">' + icon("minus") + name(a, "Before") + (text(a.source) ? '<code class="av-diff-src">' + esc(text(a.source)) + '</code>' : "") + '</span><span class="av-diff-arrow">' + icon("arrow-right") + '</span><span class="av-diff-side av-diff-side--b">' + icon("plus") + name(b, "After") + (text(b.source) ? '<code class="av-diff-src">' + esc(text(b.source)) + '</code>' : "") + '</span><span class="av-diff-stats av-num"><span class="av-add">+' + st.added + '</span> <span class="av-del">−' + st.removed + '</span> <span class="av-muted">' + st.same + ' same</span></span></div>';
  return frame("diff", input, head + (st.added || st.removed ? view.html : same));
}

// ------------------------------------------------------------------ diagram

export interface DiagramInput extends FrameInput { source: string; caption?: string; config?: Record<string, unknown> }
export function diagram(input: DiagramInput): string {
  if (typeof input.source !== "string" || !input.source.trim()) return frame("diagram", input, empty("A diagram needs its Mermaid source."));
  const title = text(input.title) || "Diagram";
  const body = mermaidDiagram({ title, source: input.source, ...(text(input.caption) ? { caption: text(input.caption) } : {}), ...(isObject(input.config) ? { config: input.config } : {}) });
  return frame("diagram", input, body, { "data-av-has-diagram": true });
}
