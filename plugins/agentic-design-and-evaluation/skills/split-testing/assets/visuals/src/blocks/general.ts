/** General evidence views a report composes alongside, or instead of, trial
 * views: text, callouts, lists, facts, tables, requirement matrices, interval
 * comparisons, composition bars, counted marks, trends across rounds, excerpts,
 * a diff of two texts and diagrams. */
import { attrs, axisTicks, count, esc, fmtInt, fmtNum, fmtPct, inline, isNum, isOutcome, niceTicks, num, Outcome, outcomeBadge, outcomeMark, prose, stripText, textOf, ticksHtml, tipAttr, wilson } from "../core";
import { diffStats, lineDiff, splitLines } from "../diff";
import { diffBody } from "./diff-view";
import { mermaidDiagram } from "../figures";
import type { RenderContext } from "../model";
import { empty, frame, FrameInput, pos } from "./frame";
import { casesWords, countPooling } from "../stats";
import { armCases } from "../trial-model";

type Tone = "neutral" | "pass" | "fail" | "invalid" | "warn" | "accent";
const tones: Tone[] = ["neutral", "pass", "fail", "invalid", "warn", "accent"];
const tone = (t: unknown): Tone => tones.includes(t as Tone) ? t as Tone : "neutral";

// ------------------------------------------------------------------ text

export interface TextInput extends FrameInput { text: string | string[] }
export function text(input: TextInput): string {
  return frame("text", input, prose(input.text));
}

export interface CalloutInput extends FrameInput { tone?: Tone | "note" | "limit"; label?: string; text: string | string[] }
export function callout(input: CalloutInput): string {
  const t = input.tone === "note" ? "accent" : input.tone === "limit" ? "warn" : tone(input.tone);
  const label = input.label || ({ neutral: "Note", pass: "Holds", fail: "Problem", invalid: "Not measured", warn: "Limit", accent: "Note" } as Record<Tone, string>)[t];
  return frame("callout", { id: input.id }, `<div class="av-callout-box av-tone--${t}"><span class="av-eyebrow">${esc(label)}</span>${input.title ? `<p class="av-callout-title">${inline(input.title)}</p>` : ""}${prose(input.text)}</div>`);
}

export interface ListInput extends FrameInput { items: Array<string | number | { text: string; tone?: Tone; detail?: string }>; ordered?: boolean }
export function list(input: ListInput): string {
  const tag = input.ordered ? "ol" : "ul";
  const items = (input.items || []).map(i => typeof i !== "object" ? `<li>${inline(textOf(i))}</li>` : `<li class="av-tone--${tone(i.tone)}">${inline(i.text)}${i.detail ? `<span class="av-li-detail">${inline(i.detail)}</span>` : ""}</li>`).join("");
  return frame("list", input, `<${tag} class="av-list">${items}</${tag}>`);
}

export interface FactsInput extends FrameInput { items: Array<{ label: string; value: string | number | null; mono?: boolean }> }
export function facts(input: FactsInput): string {
  const rows = (input.items || []).map(i => `<div><dt>${esc(i.label)}</dt><dd>${i.value === null || i.value === undefined ? missing() : i.mono ? `<code>${esc(i.value)}</code>` : inline(String(i.value))}</dd></div>`).join("");
  return frame("facts", input, `<dl class="av-facts">${rows}</dl>`);
}

const missing = (why = "missing") => `<span class="av-missing" title="No value was recorded">${esc(why)}</span>`;

// ------------------------------------------------------------------ table

export type Cell = string | number | boolean | null | { value: string | number | boolean | null; status?: Tone | Outcome; note?: string; mono?: boolean };
export interface TableInput extends FrameInput { columns: string[]; rows: Cell[][]; numeric?: number[]; rowHeader?: boolean }
export function table(input: TableInput): string {
  const cols = input.columns || [], numeric = new Set(input.numeric || []);
  const cell = (c: Cell, i: number, header: boolean) => {
    const o = c !== null && typeof c === "object" ? c : { value: c };
    const status = o.status ? (o.status === "pass" || o.status === "fail" || o.status === "invalid" ? o.status : tone(o.status)) : undefined;
    const v = o.value === null || o.value === undefined ? missing() : typeof o.value === "boolean" ? (o.value ? "yes" : "no") : o.mono ? `<code>${esc(o.value)}</code>` : esc(o.value);
    const mark = status === "pass" || status === "fail" || status === "invalid" ? outcomeMark(status) : "";
    const tag = header ? "th" : "td";
    return `<${tag}${attrs({ scope: header ? "row" : undefined, class: [numeric.has(i) || typeof o.value === "number" ? "av-num" : "", status ? `av-cell--${status}` : ""].filter(Boolean).join(" ") || undefined })}>${mark}${v}${o.note ? `<span class="av-cell-note">${esc(o.note)}</span>` : ""}</${tag}>`;
  };
  const head = `<thead><tr>${cols.map((c, i) => `<th scope="col"${numeric.has(i) ? ' class="av-num"' : ""}>${esc(c)}</th>`).join("")}</tr></thead>`;
  const body = (input.rows || []).map(r => `<tr>${cols.map((_, i) => cell(r[i] === undefined ? null : r[i], i, input.rowHeader !== false && i === 0)).join("")}</tr>`).join("");
  return frame("table", input, (input.rows || []).length ? `<div class="av-scroll-x"><table class="av-table">${head}<tbody>${body}</tbody></table></div>` : empty("No rows."));
}

// ------------------------------------------------------------------ matrix

export interface MatrixInput extends FrameInput {
  columns: Array<{ id: string; label: string; arm?: boolean }>;
  rows: Array<{ id: string; label: string; detail?: string }>;
  cells: Array<{ row: string; column: string; status?: Tone | Outcome | "missing"; text?: string; note?: string }>;
}
export function matrix(input: MatrixInput, ctx: RenderContext): string {
  const find = (r: string, c: string) => (input.cells || []).find(x => x.row === r && x.column === c);
  const head = `<thead><tr><th scope="col" class="av-heat-corner"></th>${input.columns.map(c => `<th scope="col">${c.arm ? ctx.arms.tag(c.id, { id: false }) : esc(c.label)}</th>`).join("")}</tr></thead>`;
  const body = input.rows.map(r => `<tr><th scope="row">${esc(r.label)}${r.detail ? `<span class="av-cell-note">${esc(r.detail)}</span>` : ""}</th>${input.columns.map(c => {
    const x = find(r.id, c.id);
    if (!x || x.status === "missing") return `<td class="av-mx av-mx--missing">${missing("not established")}${x?.note ? `<span class="av-cell-note">${esc(x.note)}</span>` : ""}</td>`;
    const s = x.status === "pass" || x.status === "fail" || x.status === "invalid" ? x.status : tone(x.status);
    const mark = s === "pass" || s === "fail" || s === "invalid" ? outcomeMark(s) : "";
    return `<td class="av-mx av-mx--${s}">${mark}<span>${esc(x.text || "")}</span>${x.note ? `<span class="av-cell-note">${esc(x.note)}</span>` : ""}</td>`;
  }).join("")}</tr>`).join("");
  return frame("matrix", input, `<div class="av-scroll-x"><table class="av-matrix">${head}<tbody>${body}</tbody></table></div>`);
}

// ------------------------------------------------------------------ intervals

export interface IntervalsInput extends FrameInput {
  /** `cases`: how many cases a count pools (see countPooling). */
  rows: Array<{ label: string; arm?: string; k?: number; n?: number; cases?: number; value?: number | null; lo?: number | null; hi?: number | null; note?: string }>;
  /** Every count's n are independent samples, so each may carry an interval. */
  independent?: boolean;
  /** Value domain; rates default to [0, 1]. */
  domain?: [number, number];
  unit?: string;
  percent?: boolean;
  reference?: { value: number; label: string };
}
/** A count written by hand as a value: its rate, and its Wilson interval only where how it was sampled allows one
 * (countPooling); `pooled` is the cases it pools, or null when its sampling is not stated. */
function counted(k0: number, n0: number, pooling: number | null) {
  const n = count(n0), k = Math.min(count(k0), n), ci = pooling === 0 ? wilson(k, n) : null;
  return { k, n, value: n ? k / n : null, lo: ci?.[0] ?? null, hi: ci?.[1] ?? null, pooled: pooling };
}
/** How a pooled or unsampled count reads in place of its interval. */
const noInterval = (pooled: number | null | undefined) => pooled ? `across ${casesWords(pooled, false)}, no interval` : "no interval";

export function intervals(input: IntervalsInput, ctx: RenderContext): string {
  const rows = (input.rows || []).map(r => {
    if (isNum(r.k) && isNum(r.n)) return { ...r, ...counted(r.k, r.n, countPooling(armCases(ctx.trial, r.arm)?.values() ?? null, r.cases, input.independent)) };
    return { ...r, k: undefined, n: undefined, value: num(r.value), lo: num(r.lo), hi: num(r.hi), pooled: 0 as number | null };
  });
  const percent = input.percent ?? rows.every(r => r.k !== undefined || (isNum(r.value) && r.value >= 0 && r.value <= 1));
  const nums = rows.flatMap(r => [r.value, r.lo, r.hi]).filter(isNum);
  if (input.reference && isNum(input.reference.value)) nums.push(input.reference.value);
  // A measure that is not a share runs from zero (or its lowest value) to the round tick at or past its highest.
  const round = percent ? null : axisTicks(Math.min(0, ...nums), Math.max(...nums, 1e-9), 4);
  const domain = input.domain || (percent ? [0, 1] as [number, number] : [round![0], round![round!.length - 1]] as [number, number]);
  const x = (v: number) => (v - domain[0]) / Math.max(1e-12, domain[1] - domain[0]);
  const said = (v: number | null | undefined) => percent ? fmtPct(v) : `${fmtNum(v)}${input.unit ? " " + input.unit : ""}`;
  const f = (v: number | null | undefined) => esc(said(v));
  const ticks = (percent ? [0, .25, .5, .75, 1] : niceTicks(domain[0], domain[1], 4)).filter(t => t >= domain[0] - 1e-9 && t <= domain[1] + 1e-9);
  const tickList = ticks.map(t => ({ x: x(t), label: said(t) }));
  const axisRow = (top: boolean) => `<div class="av-ladder-axis${top ? "" : " av-ladder-axis--bottom"}" role="row" aria-hidden="true"><span class="av-axis-title">${esc(input.unit && !percent ? input.unit : percent ? "share" : "value")}</span>${ticksHtml(tickList, { top })}<span></span></div>`;
  const body = rows.map(r => {
    const color = r.arm ? ctx.arms.color(r.arm) : "var(--av-ink-2)";
    const has = isNum(r.value);
    const style = `--c:${color};${has ? `--p:${pos(x(r.value!))};` : ""}${isNum(r.lo) && isNum(r.hi) ? `--lo:${pos(x(r.lo))};--hi:${pos(x(r.hi))};` : ""}`;
    const frac = isNum(r.k) && isNum(r.n) ? `<span class="av-frac"><b>${r.k}</b>/${r.n}</span>` : "";
    // A count pooled over several cases reads as a share of its n, never as an estimate; one whose sampling is not stated keeps its rate.
    const across = has && r.k !== undefined && r.pooled !== 0, share = has && !!r.pooled;
    return `<div class="av-ladder-row" role="row"><div class="av-ladder-label" role="rowheader">${r.arm ? ctx.arms.tag(r.arm, { id: false }) : `<span class="av-arm-label">${esc(r.label)}</span>`}${r.arm && r.label && r.label !== ctx.arms.label(r.arm) ? `<span class="av-ladder-note">${esc(r.label)}</span>` : ""}${r.note ? `<span class="av-ladder-note">${esc(r.note)}</span>` : ""}</div><div class="av-ladder-track${has ? "" : " av-ladder-track--empty"}" role="cell" style="${style}"${tipAttr({ over: input.title || "", title: r.arm ? ctx.arms.label(r.arm) : String(r.label ?? ""), mark: r.arm ? ctx.arms.mark(r.arm) : undefined, rows: [["Value", share ? "" : has ? said(r.value) : "none"], ["Counts", isNum(r.k) && isNum(r.n) ? `${r.k} of ${r.n}` : ""], ["95% interval", isNum(r.lo) && isNum(r.hi) ? `${said(r.lo)} to ${said(r.hi)}` : across ? noInterval(r.pooled) : ""]], note: r.note })}>${isNum(r.lo) && isNum(r.hi) ? '<span class="av-ci"></span>' : ""}${has ? (share ? '<span class="av-share" data-av-tip-at></span>' : '<span class="av-pt" data-av-tip-at></span>') : '<span class="av-ladder-none">no value</span>'}</div><div class="av-ladder-num" role="cell">${frac}${share ? "" : `<span class="av-rate">${f(r.value)}</span>`}${isNum(r.lo) && isNum(r.hi) ? `<span class="av-ci-text">${f(r.lo)}–${f(r.hi)}</span>` : across ? `<span class="av-across">${noInterval(r.pooled)}</span>` : ""}</div></div>`;
  }).join("");
  const ref = input.reference && isNum(input.reference.value) ? `<div class="av-ladder-ref" aria-hidden="true" style="--x:${pos(x(input.reference.value))}"><span>${esc(input.reference.label)}</span></div>` : "";
  return frame("ladder", input, `<div class="av-ladder-grid${ref ? " av-ladder-grid--ref" : ""}" role="table">${axisRow(true)}${body}${ref}${rows.length > 4 ? axisRow(false) : ""}</div>`, {}, "intervals");
}

// ------------------------------------------------------------------ bars

export interface BarsInput extends FrameInput {
  segments: Array<{ id: string; label: string; tone?: Tone }>;
  rows: Array<{ label?: string; arm?: string; values: Record<string, number | null>; note?: string }>;
  /** "count" (the default) draws each bar as long as its total; "percent" draws every bar full and its parts as shares. */
  scale?: "count" | "percent";
}
export function bars(input: BarsInput, ctx: RenderContext): string {
  const segs = input.segments || [], percent = input.scale === "percent";
  const sum = (r: BarsInput["rows"][number]) => segs.reduce((n, s) => n + (isNum(r.values?.[s.id]) && r.values[s.id]! > 0 ? r.values[s.id]! : 0), 0);
  // As shares, parts print whole percents unless those would show alike two shares a decimal tells apart (61% for 173
  // of 284 and 252 of 411), or a part short of the whole (the 1) as 100%; then every share prints one decimal, shown in
  // its part only past 12% of the bar rather than 7%, as at 320 px 7.1% gets 20 px for a 24 px label.
  const shares = percent ? [1, ...(input.rows || []).flatMap(r => {
    const t = sum(r);
    return segs.flatMap(s => { const v = r.values?.[s.id]; return isNum(v) && v > 0 ? [v / t] : []; });
  })] : [];
  const digits = new Set(shares.map(p => fmtPct(p))).size < new Set(shares.map(p => fmtPct(p) + fmtPct(p, 1))).size ? 1 : 0;
  // Bars are drawn against the round tick at or past the longest, so the axis under them reads to its end; as shares,
  // every bar with a value runs the whole track.
  const scale = percent ? [0, .25, .5, .75, 1] : axisTicks(0, Math.max(1e-12, ...(input.rows || []).map(sum)), 4), maxTotal = percent ? 1 : scale[scale.length - 1] || 1;
  const rows = (input.rows || []).map(r => {
    r = { ...r, values: r.values || {} };
    const total = sum(r), name = r.arm ? r.label || ctx.arms.label(r.arm) : String(r.label ?? "");
    const part = (v: number) => percent ? fmtPct(v / total, digits) : fmtNum(v);
    // A part grows by its share of the row in hundredths, whatever the size of the values: growth factors summing
    // under one (0.2 and 0.3) would fill only that share of the bar.
    const parts = segs.map(s => { const v = r.values[s.id]; return isNum(v) && v > 0 ? `<span class="av-bar-seg av-on-fill av-tone--${tone(s.tone)}" style="flex:${(v / total * 100).toFixed(3)}"${tipAttr({ over: name, title: s.label, mark: r.arm ? ctx.arms.mark(r.arm) : undefined, rows: [["Value", fmtNum(v)], ["Share of the row", fmtPct(v / total, digits)], ["Row total", fmtNum(total)]] })}>${total && v / total > (digits ? .12 : .07) ? part(v) : ""}</span>` : ""; }).join("");
    const absent = segs.filter(s => !isNum(r.values[s.id])).map(s => s.label);
    const said = segs.map(s => { const v = r.values[s.id]; return `${s.label} ${isNum(v) ? `${v}${percent && total && v > 0 ? ` (${fmtPct(v / total, digits)})` : ""}` : "missing"}`; }).join(", ");
    return `<div class="av-bar-row"><div class="av-bar-label">${r.arm ? ctx.arms.tag(r.arm, { id: false }) : esc(r.label)}${r.arm && r.label && r.label !== ctx.arms.label(r.arm) ? `<span class="av-ladder-note">${esc(r.label)}</span>` : ""}${r.note ? `<span class="av-ladder-note">${esc(r.note)}</span>` : ""}</div><div class="av-bar-track"><div class="av-bar" style="width:${pos(percent ? (total ? 1 : 0) : total / maxTotal)}" role="img" aria-label="${esc(`${name}: ${said}`)}">${parts || '<span class="av-bar-empty">no values</span>'}</div></div><div class="av-bar-total">${percent ? `<span><span class="av-bar-of">of </span>${fmtNum(total)}</span>` : fmtNum(total)}${absent.length ? `<span class="av-missing" title="${esc(absent.join(", "))} not recorded">${absent.length} missing</span>` : ""}</div></div>`;
  }).join("");
  const legend = `<p class="av-legend">${segs.map(s => `<span><span class="av-sw av-tone--${tone(s.tone)}"></span>${esc(s.label)}</span>`).join("")}</p>`;
  // Bar length is the row's total (or, as shares, the whole row), on one scale for every row: its axis runs under the rows.
  const axis = scale.length > 1 ? `<div class="av-bar-row av-bar-axis" aria-hidden="true"><span class="av-axis-title">${percent ? "share of the row" : "total"}</span><div class="av-bar-track">${ticksHtml(scale.map(t => ({ x: t / maxTotal, label: percent ? fmtPct(t) : fmtNum(t) })))}</div><span></span></div>` : "";
  return frame("bars", input, legend + `<div class="av-bars${percent ? " av-bars--percent" : ""}">${rows}${axis}</div>`, {}, percent ? "bars-percent" : "bars");
}

// ------------------------------------------------------------------ units

export interface UnitsInput extends FrameInput {
  /** One row per setup or item: k of n valid runs passed, with the invalid runs counted apart. */
  rows: Array<{ label?: string; arm?: string; k: number; n: number; invalid?: number; note?: string }>;
  /** What one mark stands for, in the singular: "run" unless given. */
  unit?: string | number;
}
/** A row with more marks than this shows its counts alone: marks stop being countable by eye long before. */
const UNIT_LIMIT = 400;
export function units(input: UnitsInput, ctx: RenderContext): string {
  const unit = stripText(textOf(input.unit)) || "run";
  // Marks come in tens, so a row reads as a tally: passes first, then failures, then the invalid ones set apart.
  const tens = (marks: Outcome[]) => { let out = ""; for (let i = 0; i < marks.length; i += 10) out += `<span class="av-units-ten">${marks.slice(i, i + 10).map(o => `<span class="av-mark av-mark--${o}"></span>`).join("")}</span>`; return out; };
  const rows = (Array.isArray(input.rows) ? input.rows : []).filter(r => r && typeof r === "object").map(r => {
    const n = count(r.n), k = Math.min(count(r.k), n), bad = count(r.invalid);
    const name = r.arm ? r.label || ctx.arms.label(r.arm) : String(r.label ?? "");
    const words = `${fmtInt(k)} of ${fmtInt(n)} passed, ${fmtInt(n - k)} failed${bad ? `, ${fmtInt(bad)} invalid with no result` : ""}`;
    const marks = n + bad > UNIT_LIMIT
      ? `<span class="av-units-many">${esc(`Too many to draw one mark per ${unit}; the counts stand alone.`)}</span>`
      : n + bad ? `${tens([...Array<Outcome>(k).fill("pass"), ...Array<Outcome>(n - k).fill("fail")])}${bad ? `<span class="av-units-apart">${tens(Array<Outcome>(bad).fill("invalid"))}</span>` : ""}` : '<span class="av-units-many">nothing recorded</span>';
    const card = tipAttr({ over: input.title || "", title: name, mark: r.arm ? ctx.arms.mark(r.arm) : undefined, rows: [["Passed", `${fmtInt(k)} of ${fmtInt(n)}`], ["Failed", fmtInt(n - k)], ["Invalid", bad ? fmtInt(bad) : "none"]], note: r.note });
    return `<div class="av-units-row"><div class="av-units-label">${r.arm ? ctx.arms.tag(r.arm, { id: false }) : `<span class="av-arm-label">${esc(r.label)}</span>`}${r.arm && r.label && r.label !== ctx.arms.label(r.arm) ? `<span class="av-ladder-note">${esc(r.label)}</span>` : ""}${r.note ? `<span class="av-ladder-note">${esc(r.note)}</span>` : ""}</div><div class="av-units-marks" role="img" aria-label="${esc(`${name}: ${words}`)}"${card}>${marks}</div><div class="av-units-count"><span><b>${fmtInt(k)}</b> of ${fmtInt(n)}</span>${bad ? `<span class="av-units-inv">${esc(`+${fmtInt(bad)} invalid`)}</span>` : ""}</div></div>`;
  }).join("");
  const legend = `<p class="av-legend">${([["pass", "passed"], ["fail", "failed"], ["invalid", "invalid, no result"]] as const).map(([o, word]) => `<span>${outcomeMark(o)}${word}</span>`).join("")}<span class="av-units-key">${esc(`one mark per ${unit}, in tens`)}</span></p>`;
  return frame("units", input, rows ? legend + `<div class="av-units">${rows}</div>` : empty("No rows to count."));
}

// ------------------------------------------------------------------ trend

export interface TrendInput extends FrameInput {
  /** Ordered stages: rounds, revisions, dates. */
  stages: string[];
  /** `cases` on a point: how many cases its count pools (see countPooling). */
  series: Array<{ label: string; arm?: string; points: Array<{ stage: string; k?: number; n?: number; cases?: number; value?: number | null; lo?: number | null; hi?: number | null }> }>;
  /** Every count's n are independent samples, so each may carry an interval. */
  independent?: boolean;
  percent?: boolean;
  unit?: string;
}
export function trend(input: TrendInput, ctx: RenderContext): string {
  const stages = input.stages || [], W = 760, H = 300, L = 56, R = 150, T = 18, B = 40;
  const series = (input.series || []).map(s => ({ ...s, points: s.points.map(p => {
    if (isNum(p.k) && isNum(p.n)) return { ...p, ...counted(p.k, p.n, countPooling(armCases(ctx.trial, s.arm)?.values() ?? null, p.cases, input.independent)) };
    return { ...p, k: undefined, n: undefined, value: num(p.value), lo: num(p.lo), hi: num(p.hi), pooled: 0 as number | null };
  }) }));
  const vals = series.flatMap(s => s.points.flatMap(p => [p.value, p.lo, p.hi])).filter(isNum);
  if (!stages.length || !vals.length) return frame("trend", input, empty("No values to plot."));
  const percent = input.percent ?? series.every(s => s.points.every(p => p.k !== undefined || !isNum(p.value) || (p.value >= 0 && p.value <= 1)));
  const [d0, d1] = percent ? [0, 1] : [Math.min(0, ...vals), Math.max(...vals)];
  const ticks = percent ? [0, .25, .5, .75, 1] : niceTicks(d0, d1, 4);
  const top = Math.max(d1, ticks[ticks.length - 1]), bottom = Math.min(d0, ticks[0]);
  const X = (i: number) => L + (stages.length === 1 ? (W - L - R) / 2 : i * (W - L - R) / (stages.length - 1));
  const Y = (v: number) => T + (1 - (v - bottom) / Math.max(1e-12, top - bottom)) * (H - T - B);
  const f = (v: number) => percent ? fmtPct(v) : `${fmtNum(v)}${input.unit ? " " + input.unit : ""}`;
  // Both axes drawn as axes: a line with a tick mark at each labelled value or stage.
  const grid = ticks.map(t => `<line x1="${L}" x2="${W - R}" y1="${Y(t).toFixed(1)}" y2="${Y(t).toFixed(1)}" class="av-svg-grid"/><line x1="${L - 5}" x2="${L}" y1="${Y(t).toFixed(1)}" y2="${Y(t).toFixed(1)}" class="av-svg-axis"/><text x="${L - 9}" y="${(Y(t) + 4).toFixed(1)}" text-anchor="end" class="av-svg-tick">${esc(f(t))}</text>`).join("")
    + `<line x1="${L}" x2="${L}" y1="${T}" y2="${H - B}" class="av-svg-axis"/><line x1="${L}" x2="${W - R}" y1="${H - B}" y2="${H - B}" class="av-svg-axis"/>`;
  const xs = stages.map((s, i) => `<line x1="${X(i).toFixed(1)}" x2="${X(i).toFixed(1)}" y1="${H - B}" y2="${H - B + 5}" class="av-svg-axis"/><text x="${X(i).toFixed(1)}" y="${H - B + 20}" text-anchor="middle" class="av-svg-tick">${esc(s)}</text>`).join("");
  const labels: Array<{ y: number; html: string }> = [];
  const dodge = (si: number) => (si - (series.length - 1) / 2) * Math.min(7, 28 / Math.max(1, series.length));
  const lines = series.map((s, si) => {
    const Xs = (i: number) => X(i) + dodge(si);
    const color = s.arm ? ctx.arms.color(s.arm) : `var(--av-arm-${si % 8})`;
    const pts = stages.map((st, i) => ({ i, p: s.points.find(p => p.stage === st) })).filter(o => o.p && isNum(o.p.value)) as Array<{ i: number; p: { value: number; lo?: number | null; hi?: number | null; k?: number; n?: number; pooled?: number | null } }>;
    // A stage without a value breaks the line rather than bridging the gap.
    const path = pts.map((o, j) => `${j && pts[j - 1].i === o.i - 1 ? "L" : "M"}${Xs(o.i).toFixed(1)},${Y(o.p.value).toFixed(1)}`).join("");
    const whiskers = pts.filter(o => isNum(o.p.lo) && isNum(o.p.hi)).map(o => { const x = Xs(o.i).toFixed(1), cap = (v: number) => `<line x1="${(Xs(o.i) - 5).toFixed(1)}" x2="${(Xs(o.i) + 5).toFixed(1)}" y1="${Y(v).toFixed(1)}" y2="${Y(v).toFixed(1)}" class="av-svg-cap"/>`; return `<line x1="${x}" x2="${x}" y1="${Y(o.p.lo!).toFixed(1)}" y2="${Y(o.p.hi!).toFixed(1)}" class="av-svg-whisker"/>${cap(o.p.lo!)}${cap(o.p.hi!)}`; }).join("");
    // Each point's card on a hit area wider than the dot, so a point is easy to land on.
    const dots = pts.map(o => `<circle cx="${Xs(o.i).toFixed(1)}" cy="${Y(o.p.value).toFixed(1)}" r="4.5" class="av-svg-dot"/><circle cx="${Xs(o.i).toFixed(1)}" cy="${Y(o.p.value).toFixed(1)}" r="12" class="av-svg-hit"${tipAttr({ over: stages[o.i], title: s.label, mark: s.arm ? ctx.arms.mark(s.arm) : undefined, rows: [["Value", f(o.p.value)], ["Counts", isNum(o.p.k) ? `${o.p.k} of ${o.p.n}` : ""], ["95% interval", isNum(o.p.lo) && isNum(o.p.hi) ? `${f(o.p.lo)} to ${f(o.p.hi)}` : o.p.pooled !== 0 && isNum(o.p.k) ? noInterval(o.p.pooled) : ""]] })}/>`).join("");
    const last = pts[pts.length - 1];
    if (last) labels.push({ y: Y(last.p.value), html: `<text x="${W - R + 12}" class="av-svg-label" style="fill:${color}">${esc(s.label)}</text>` });
    return `<g style="--c:${color}" class="av-svg-series">${whiskers}<path d="${path}" class="av-svg-line"/>${dots}</g>`;
  }).join("");
  // Keep end labels from colliding.
  labels.sort((a, b) => a.y - b.y);
  for (let i = 1; i < labels.length; i++) if (labels[i].y - labels[i - 1].y < 15) labels[i].y = labels[i - 1].y + 15;
  const endLabels = labels.map(l => l.html.replace("<text ", `<text y="${(l.y + 4).toFixed(1)}" `)).join("");
  const svgText = `<svg viewBox="0 0 ${W} ${H}" class="av-svg" role="img" aria-label="${esc(input.title || "Trend across stages")}">${grid}<text class="av-svg-axis-title" transform="translate(14 ${(T + H - B) / 2}) rotate(-90)" text-anchor="middle">${esc(input.unit || (percent ? (series.some(s => s.points.some(p => p.k !== undefined)) ? "rate" : "share") : "value"))}</text>${xs}${lines}${endLabels}</svg>`;
  const tableRows = series.map(s => `<tr><th scope="row">${esc(s.label)}</th>${stages.map(st => { const p = s.points.find(q => q.stage === st); return `<td class="av-num">${p && isNum(p.value) ? esc(f(p.value)) + (isNum(p.k) ? ` <span class="av-muted">${p.k}/${p.n}${p.pooled !== 0 ? `, ${noInterval(p.pooled)}` : ""}</span>` : "") : missing()}</td>`; }).join("")}</tr>`).join("");
  return frame("trend", input, `<div class="av-scroll-x"><div class="av-svg-wrap">${svgText}</div></div><details class="av-data"><summary>Values</summary><div class="av-scroll-x"><table class="av-table"><thead><tr><th scope="col">Series</th>${stages.map(s => `<th scope="col" class="av-num">${esc(s)}</th>`).join("")}</tr></thead><tbody>${tableRows}</tbody></table></div></details>`);
}

// ------------------------------------------------------------------ excerpts

export interface ExcerptsInput extends FrameInput { items: Array<{ text: string; source?: string; arm?: string; outcome?: Outcome; note?: string }> }
export function excerpts(input: ExcerptsInput, ctx: RenderContext): string {
  const items = (input.items || []).map(i => ({ ...i, outcome: isOutcome(i.outcome) ? i.outcome : undefined })).map(i => `<figure class="av-quote${i.outcome ? ` av-quote--${i.outcome}` : ""}"${i.arm ? ` style="--c:${ctx.arms.color(i.arm)}"` : ""}><blockquote>${esc(i.text)}</blockquote><figcaption>${i.outcome ? outcomeBadge(i.outcome) : ""}${i.arm ? ctx.arms.tag(i.arm, { id: false }) : ""}${i.source ? `<span class="av-quote-src">${esc(i.source)}</span>` : ""}${i.note ? `<span class="av-cell-note">${esc(i.note)}</span>` : ""}</figcaption></figure>`).join("");
  return frame("excerpts", input, `<div class="av-quotes">${items}</div>`);
}

// ------------------------------------------------------------------ diff

export interface DiffSide { text: string; label?: string | number; arm?: string; source?: string | number }
export interface DiffInput extends FrameInput { a: DiffSide; b: DiffSide }
export function diff(input: DiffInput, ctx: RenderContext): string {
  const content = (s: DiffSide | undefined) => typeof s?.text === "string" ? s.text : "";
  const side = (s: DiffSide | undefined, letter: "A" | "B") => {
    const arm = typeof s?.arm === "string" && s.arm ? s.arm : "", given = textOf(s?.label), label = stripText(given) ? given : "", from = textOf(s?.source);
    const who = arm ? `${ctx.arms.tag(arm, { id: false })}${label && label !== ctx.arms.label(arm) ? `<span class="av-tdiff-note">${esc(label)}</span>` : ""}` : `<span class="av-tdiff-name">${esc(label || `Text ${letter}`)}</span>`;
    const lines = splitLines(content(s)).length, source = stripText(from) ? `<code class="av-tdiff-src">${esc(from)}</code>` : "";
    return `<div class="av-tdiff-side"><span class="av-tdiff-letter" aria-hidden="true">${letter}</span><div class="av-tdiff-who"><span class="av-sr">${letter}: </span>${who}${source}</div><span class="av-tdiff-lines">${esc(`${fmtInt(lines)} ${lines === 1 ? "line" : "lines"}`)}</span></div>`;
  };
  const lines = lineDiff(content(input.a), content(input.b)), stats = diffStats(lines);
  const same = !stats.added && !stats.removed;
  const sum = same
    ? `<p class="av-tdiff-sum">${content(input.a) === content(input.b) ? "The two texts are identical, line for line." : "The two texts differ only in line endings or a final line break."}</p>`
    : `<p class="av-tdiff-sum"><span class="av-tdiff-add">${esc(`+${fmtInt(stats.added)}`)}</span>${esc(` ${stats.added === 1 ? "line" : "lines"} only in B, `)}<span class="av-tdiff-del">${esc(`−${fmtInt(stats.removed)}`)}</span>${esc(` only in A${stats.same ? `, ${fmtInt(stats.same)} the same in both` : ""}`)}</p>`;
  const body = same ? "" : `<div class="av-diff" role="group" aria-label="Changes from A to B">${diffBody(lines).html}</div>`;
  return frame("diff", input, `<div class="av-tdiff-head">${side(input.a, "A")}${side(input.b, "B")}</div>${sum}${body}`);
}

// ------------------------------------------------------------------ diagram

export interface DiagramInput extends FrameInput { source: string; caption?: string; config?: Record<string, unknown> }
export function diagram(input: DiagramInput, ctx: RenderContext): string {
  return frame("diagram", { id: input.id, description: input.description, note: input.note, read: input.read },
    mermaidDiagram({ id: ctx.uid(input.title || "diagram"), title: input.title || "Diagram", source: input.source, caption: input.caption, config: input.config }));
}
