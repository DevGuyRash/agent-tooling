/** Presentation primitives every view shares. Like every renderer they return strings and touch no DOM, so a report
 * renders the same under Node and in a browser. Interactive behavior is attached later by enhance.ts through data-av-*
 * attributes, and every primitive reads completely without it: printed, with scripts off, or to a screen reader. */
import { attrs, esc, fmtInt, fmtPct, isNum, Outcome, outcomeLabel } from "./core";
import { cellFit, hasMarkdown, markdown, markdownInline, proseHtml } from "./markdown";

// ------------------------------------------------------------------ icons

/** Stroke icons on a 24-unit grid, drawn in currentColor. */
const ICONS: Record<string, string> = {
  x: "M18 6 6 18M6 6l12 12",
  check: "M20 6 9 17l-5-5",
  "chevron-right": "m9 18 6-6-6-6",
  "chevron-left": "m15 18-6-6 6-6",
  "chevron-down": "m6 9 6 6 6-6",
  "chevron-up": "m18 15-6-6-6 6",
  "arrow-left": "M19 12H5M12 19l-7-7 7-7",
  "arrow-right": "M5 12h14M12 5l7 7-7 7",
  "arrow-up-right": "M7 17 17 7M7 7h10v10",
  search: "M11 19a8 8 0 1 0 0-16 8 8 0 0 0 0 16ZM21 21l-4.35-4.35",
  lock: "M7 11V7a5 5 0 0 1 10 0v4M5 11h14a2 2 0 0 1 2 2v7a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-7a2 2 0 0 1 2-2Z",
  link: "M10 13a5 5 0 0 0 7.54.54l3-3a5 5 0 0 0-7.07-7.07l-1.72 1.71M14 11a5 5 0 0 0-7.54-.54l-3 3a5 5 0 0 0 7.07 7.07l1.71-1.71",
  pin: "M12 17v5M9 10.76a2 2 0 0 1-1.11 1.79l-1.78.9A2 2 0 0 0 5 15.24V16a1 1 0 0 0 1 1h12a1 1 0 0 0 1-1v-.76a2 2 0 0 0-1.11-1.79l-1.78-.9A2 2 0 0 1 15 10.76V7a1 1 0 0 1 1-1 2 2 0 0 0 0-4H8a2 2 0 0 0 0 4 1 1 0 0 1 1 1Z",
  table: "M5 3h14a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2ZM3 9h18M3 15h18M9 3v18",
  sun: "M12 16a4 4 0 1 0 0-8 4 4 0 0 0 0 8ZM12 2v2M12 20v2M4.93 4.93l1.41 1.41M17.66 17.66l1.41 1.41M2 12h2M20 12h2M6.34 17.66l-1.41 1.41M19.07 4.93l-1.41 1.41",
  moon: "M12 3a6 6 0 0 0 9 9 9 9 0 1 1-9-9Z",
  monitor: "M4 4h16a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2ZM8 21h8M12 17v4",
  printer: "M6 9V2h12v7M6 18H4a2 2 0 0 1-2-2v-5a2 2 0 0 1 2-2h16a2 2 0 0 1 2 2v5a2 2 0 0 1-2 2h-2M6 14h12v8H6Z",
  download: "M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4M7 10l5 5 5-5M12 15V3",
  alert: "M10.29 3.86 1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0ZM12 9v4M12 17h.01",
  info: "M12 22a10 10 0 1 0 0-20 10 10 0 0 0 0 20ZM12 16v-4M12 8h.01",
  external: "M15 3h6v6M10 14 21 3M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6",
  copy: "M10 8h10a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2H10a2 2 0 0 1-2-2V10a2 2 0 0 1 2-2ZM4 16a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h10a2 2 0 0 1 2 2",
  filter: "M22 3H2l8 9.46V19l4 2v-8.54Z",
  sort: "m21 16-4 4-4-4M17 20V4M3 8l4-4 4 4M7 4v16",
  maximize: "M8 3H5a2 2 0 0 0-2 2v3M21 8V5a2 2 0 0 0-2-2h-3M3 16v3a2 2 0 0 0 2 2h3M16 21h3a2 2 0 0 0 2-2v-3",
  command: "M15 6v12a3 3 0 1 0 3-3H6a3 3 0 1 0 3 3V6a3 3 0 1 0-3 3h12a3 3 0 1 0-3-3",
  book: "M2 4h6a4 4 0 0 1 4 4v13a3 3 0 0 0-3-3H2ZM22 4h-6a4 4 0 0 0-4 4v13a3 3 0 0 1 3-3h7Z",
  columns: "M12 3v18M5 3h14a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2Z",
  eye: "M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7S2 12 2 12ZM12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6Z",
  code: "m16 18 6-6-6-6M8 6l-6 6 6 6",
  file: "M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8ZM14 2v6h6M16 13H8M16 17H8M10 9H8",
  list: "M8 6h13M8 12h13M8 18h13M3 6h.01M3 12h.01M3 18h.01",
  grid: "M3 3h7v7H3ZM14 3h7v7h-7ZM14 14h7v7h-7ZM3 14h7v7H3Z",
  layers: "m12 2 10 5-10 5L2 7ZM2 17l10 5 10-5M2 12l10 5 10-5",
  clock: "M12 22a10 10 0 1 0 0-20 10 10 0 0 0 0 20ZM12 6v6l4 2",
  coins: "M12 2v20M17 5H9.5a3.5 3.5 0 0 0 0 7h5a3.5 3.5 0 0 1 0 7H6",
  flag: "M4 15s1-1 4-1 5 2 8 2 4-1 4-1V3s-1 1-4 1-5-2-8-2-4 1-4 1ZM4 22v-7",
  scale: "m16 16 3-8 3 8c-.87.65-1.92 1-3 1s-2.13-.35-3-1ZM2 16l3-8 3 8c-.87.65-1.92 1-3 1s-2.13-.35-3-1ZM7 21h10M12 3v18M3 7h2c2 0 5-1 7-2 2 1 5 2 7 2h2",
  quote: "M3 21c3 0 7-1 7-8V5c0-1.25-.76-2-2-2H4c-1.25 0-2 .75-2 1.97V11c0 1.25.75 2 2 2 1 0 1 0 1 1v1c0 1-1 2-2 2s-1 0-1 1.03V20c0 1 0 1 1 1ZM15 21c3 0 7-1 7-8V5c0-1.25-.76-2-2-2h-4c-1.25 0-2 .75-2 1.97V11c0 1.25.75 2 2 2h.75c0 2.25.25 4-2.75 4v3c0 1 0 1 1 1Z",
  spark: "M12 3l1.9 5.8L20 11l-6.1 2.2L12 19l-1.9-5.8L4 11l6.1-2.2Z",
  target: "M12 22a10 10 0 1 0 0-20 10 10 0 0 0 0 20ZM12 18a6 6 0 1 0 0-12 6 6 0 0 0 0 12ZM12 14a2 2 0 1 0 0-4 2 2 0 0 0 0 4Z",
  judge: "M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2M9 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8ZM16 11l2 2 4-4",
  terminal: "m4 17 6-6-6-6M12 19h8",
  folder: "M4 20h16a2 2 0 0 0 2-2V8a2 2 0 0 0-2-2h-7.93a2 2 0 0 1-1.66-.9l-.82-1.2A2 2 0 0 0 7.93 3H4a2 2 0 0 0-2 2v13c0 1.1.9 2 2 2Z",
  help: "M12 22a10 10 0 1 0 0-20 10 10 0 0 0 0 20ZM9.09 9a3 3 0 0 1 5.83 1c0 2-3 3-3 3M12 17h.01",
  keyboard: "M4 5h16a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V7a2 2 0 0 1 2-2ZM6 9h.01M10 9h.01M14 9h.01M18 9h.01M8 13h.01M12 13h.01M16 13h.01M7 16h10",
  minus: "M5 12h14",
  plus: "M12 5v14M5 12h14",
  slash: "M12 22a10 10 0 1 0 0-20 10 10 0 0 0 0 20ZM4.93 4.93l14.14 14.14",
  compare: "M8 3 4 7l4 4M4 7h16M16 21l4-4-4-4M20 17H4",
  menu: "M4 6h16M4 12h16M4 18h16",
  dot: "M12 13a1 1 0 1 0 0-2 1 1 0 0 0 0 2Z",
  split: "M3 5a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2ZM13 5a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2h-4a2 2 0 0 1-2-2Z",
  hash: "M4 9h16M4 15h16M10 3 8 21M16 3l-2 18",
  ruler: "M21.3 15.3a2.4 2.4 0 0 1 0 3.4l-2.6 2.6a2.4 2.4 0 0 1-3.4 0L2.7 8.7a2.41 2.41 0 0 1 0-3.4l2.6-2.6a2.41 2.41 0 0 1 3.4 0ZM14.5 12.5l2-2M11.5 9.5l2-2M8.5 6.5l2-2M17.5 15.5l2-2",
};
export type IconName = keyof typeof ICONS;

export function icon(name: string, cls = ""): string {
  const d = ICONS[name] || ICONS.dot;
  return '<svg class="av-icon' + (cls ? " " + cls : "") + '" viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="' + d + '"/></svg>';
}

// ------------------------------------------------------------------ identity shapes

/** The eight identity shapes on a 16-unit grid. Each is drawn filled, or hollow for the second set of 64 identities. */
const SHAPE_PATHS: Record<string, string> = {
  circle: "M8 2.4a5.6 5.6 0 1 1 0 11.2A5.6 5.6 0 0 1 8 2.4Z",
  square: "M4.2 2.9h7.6c.72 0 1.3.58 1.3 1.3v7.6c0 .72-.58 1.3-1.3 1.3H4.2c-.72 0-1.3-.58-1.3-1.3V4.2c0-.72.58-1.3 1.3-1.3Z",
  diamond: "M8 1.6 14.4 8 8 14.4 1.6 8Z",
  triangle: "M8 2.1 14.3 13.4H1.7Z",
  hexagon: "M8 1.7l5.5 3.15v6.3L8 14.3l-5.5-3.15v-6.3Z",
  "triangle-down": "M1.7 2.6h12.6L8 13.9Z",
  star: "M8 1.5l1.95 4.1 4.5.55-3.3 3.1.85 4.45L8 11.5l-4 2.2.85-4.45-3.3-3.1 4.5-.55Z",
  cross: "M6.1 2h3.8v4.1H14v3.8H9.9V14H6.1V9.9H2V6.1h4.1Z",
};
export const SHAPES = Object.keys(SHAPE_PATHS);

/** An identity mark: a shape in an identity color, filled or hollow. Decorative: the label beside it carries the name. */
export function shapeSvg(shape: string, hollow = false, cls = "av-glyph"): string {
  const d = SHAPE_PATHS[shape] || SHAPE_PATHS.circle;
  return '<svg class="' + cls + (hollow ? " is-hollow" : "") + '" viewBox="0 0 16 16" aria-hidden="true" focusable="false"><path d="' + d + '"/></svg>';
}

// ------------------------------------------------------------------ outcomes

/** Run outcomes, told apart without color: a solid disc with a check, a ring with a cross, a hatched slashed disc. */
export function outcomeMark(o: Outcome, cls = ""): string {
  const inner = o === "pass" ? '<path d="M4.6 8.3l2.2 2.2 4.6-4.9"/>' : o === "fail" ? '<path d="M5.6 5.6l4.8 4.8M10.4 5.6l-4.8 4.8"/>' : '<path d="M3.6 12.4l8.8-8.8"/>';
  return '<svg class="av-om av-om--' + o + (cls ? " " + cls : "") + '" viewBox="0 0 16 16" aria-hidden="true" focusable="false"><circle cx="8" cy="8" r="6.4"/>' + inner + '</svg>';
}
export function outcomeBadge(o: Outcome, text?: string): string {
  return '<span class="av-ob av-ob--' + o + '">' + outcomeMark(o) + '<span>' + esc(text ?? outcomeLabel[o]) + '</span></span>';
}

// ------------------------------------------------------------------ small parts

export type Tone = "neutral" | "pass" | "fail" | "invalid" | "warn" | "accent" | "note" | "limit";
const TONE_SET = new Set(["neutral", "pass", "fail", "invalid", "warn", "accent", "note", "limit"]);
export const toneOf = (v: unknown, fallback: Tone = "neutral"): Tone => typeof v === "string" && TONE_SET.has(v) ? v as Tone : fallback;

/** A short hover or focus explanation; enhance.ts shows it in a floating lens. It only repeats what the page says
 * elsewhere (a table, a label or the inspector), so nothing depends on hovering. */
export function tipAttr(text: string): string { return text ? ' data-av-tip="' + esc(text) + '"' : ""; }

export function pill(text: string, tone: Tone = "neutral", iconName?: string): string {
  return '<span class="av-pill av-pill--' + tone + '">' + (iconName ? icon(iconName) : "") + '<span>' + esc(text) + '</span></span>';
}

export function plural(n: number, word: string, many?: string): string {
  return fmtInt(n) + " " + (n === 1 ? word : many || word + "s");
}

/** Items joined as a sentence: "a", "a and b", "a, b and c". */
export function listWords(items: string[], last = "and"): string {
  if (items.length <= 1) return items.join("");
  return items.slice(0, -1).join(", ") + " " + last + " " + items[items.length - 1];
}

/** k of n, the count readers check first. */
export function kn(k: number, n: number): string {
  return '<span class="av-kn av-num"><b>' + fmtInt(k) + '</b><span class="av-kn-of">/</span>' + fmtInt(n) + '</span>';
}

export function pctRange(iv: [number, number] | null | undefined, digits = 0): string {
  return iv ? fmtPct(iv[0], digits) + "–" + fmtPct(iv[1], digits) : "";
}

/** A tiny proportion meter for k of n, with the counts as text beside it. */
export function meter(k: number, n: number, tone: Tone = "accent"): string {
  const share = n > 0 ? Math.max(0, Math.min(1, k / n)) : 0;
  return '<span class="av-meter av-meter--' + tone + '" aria-hidden="true"><span style="--v:' + (share * 100).toFixed(2) + '%"></span></span>';
}

export function srOnly(text: string): string { return '<span class="av-sr">' + esc(text) + '</span>'; }

export function copyButton(value: string, label: string, cls = ""): string {
  return '<button type="button" class="av-iconbtn av-copy' + (cls ? " " + cls : "") + '" data-av-copy="' + esc(value) + '" aria-label="' + esc(label) + '"' + tipAttr(label) + '>' + icon("copy") + '</button>';
}

// ------------------------------------------------------------------ text

/** Author prose: Markdown paragraphs and lists. */
export function prose(text: unknown, cls = "av-prose"): string {
  const html = proseHtml(text);
  return html ? '<div class="' + cls + '">' + html + '</div>' : "";
}

/** One line of author text with inline Markdown (emphasis, code, links). */
export function inline(text: unknown): string {
  if (typeof text === "number" && Number.isFinite(text)) return esc(text);
  return typeof text === "string" ? markdownInline(text) : "";
}

/** Prose given as text or a list, read as one line of inline Markdown per part. */
export function inlineParts(text: unknown): string[] {
  const parts = Array.isArray(text) ? text : [text];
  return parts.filter(p => (typeof p === "string" && p.trim()) || (typeof p === "number" && Number.isFinite(p))).map(inline);
}

export interface MessageOptions {
  /** Label above the message: who said it or where it came from. */
  label?: string;
  /** Who said it and where, as markup the caller built (an identity, a source, an outcome), in place of the label. */
  head?: string;
  outcome?: Outcome;
  /** Lines shown before the message is clamped; the inspector shows it whole. */
  clamp?: number;
  /** Words for the inspector's heading when the message is opened whole. */
  title?: string;
  cls?: string;
  /** Show the text as recorded only (instructions, settings), never rendered. */
  verbatim?: boolean;
}

/** A recorded message: rendered Markdown by default with the exact source a switch away. The source lies over the
 * rendered view and scrolls there when longer, so switching never changes the message's size. Plain text without
 * Markdown has one view only. A long message is clamped where a button opens it whole in the inspector, so revealing
 * it never moves the page. */
export function message(text: unknown, opts: MessageOptions = {}): string {
  const raw = typeof text === "string" ? text : typeof text === "number" && Number.isFinite(text) ? String(text) : "";
  const who = opts.head ? '<div class="av-msg-head">' + opts.head + '</div>' : opts.label ? '<span class="av-msg-label">' + (opts.outcome ? outcomeMark(opts.outcome) : "") + esc(opts.label) + '</span>' : "";
  const cls = (opts.outcome ? " av-msg--" + opts.outcome : "") + (opts.cls ? " " + opts.cls : "");
  if (!raw) return '<div class="av-msg av-msg--empty' + cls + '">' + (who ? '<div class="av-msg-bar">' + who + '</div>' : "") + '<div class="av-msg-clip"><p class="av-muted">Nothing was recorded.</p></div></div>';
  const md = !opts.verbatim && hasMarkdown(raw);
  const clamp = opts.clamp ?? 14;
  const long = raw.split(/\r\n?|\n/).length > clamp || raw.length > clamp * 90;
  const bar = who || md || long
    ? '<div class="av-msg-bar">' + (who || "<span></span>") + '<span class="av-msg-tools">' + (md ? '<span class="av-seg" role="group" aria-label="Show the message as"><button type="button" class="av-seg-btn" data-av-msg-view="rendered" aria-pressed="true">Rendered</button><button type="button" class="av-seg-btn" data-av-msg-view="source" aria-pressed="false">Source</button></span>' : "") +
      copyButton(raw, "Copy the exact text") + '</span></div>'
    : "";
  const source = '<pre class="av-msg-source" data-av-scroll="' + esc("Source of " + (opts.title || opts.label || "the message")) + '"><code>' + esc(raw) + '</code></pre>';
  const body = md
    ? '<div class="av-msg-stack" data-view="rendered"><div class="av-msg-rendered av-md">' + markdown(raw) + '</div>' + source + '</div>'
    : '<div class="av-msg-stack av-msg-stack--plain"><div class="av-msg-plain">' + esc(raw) + '</div></div>';
  const more = long ? '<div class="av-msg-more"><button type="button" class="av-msg-more-btn" data-av-msg-open>' + icon("maximize") + 'Read the whole message</button></div>' : "";
  return '<div class="av-msg' + (long ? " is-long" : "") + cls + '" data-av-msg' + (opts.title ? ' data-av-msg-title="' + esc(opts.title) + '"' : "") + ' style="--clamp:' + clamp + '">' + bar + '<div class="av-msg-clip">' + body + more + '</div></div>';
}

// ------------------------------------------------------------------ data tables

export interface DataColumn { label: string; numeric?: boolean }
/** A plain table of the values a chart draws: screen readers read it in place of the chart, the inspector shows it on
 * request, and print keeps the chart. */
export function dataTable(caption: string, columns: Array<string | DataColumn>, rows: Array<Array<string | number | null | undefined>>, opts: { hidden?: boolean; html?: boolean } = {}): string {
  const cols = columns.map(c => typeof c === "string" ? { label: c } : c);
  // Each cell holds its text the way every other table's does (cellFit), here and in the inspector's copy.
  const fit = (v: string | number | null | undefined, i: number) => {
    if (cols[i]?.numeric) return ' class="is-num"';
    if (v === null || v === undefined) return "";
    const f = cellFit(opts.html && typeof v === "string" ? v.replace(/<[^>]*>/g, "") : String(v));
    return ' class="' + f.cls + '"' + (f.vars ? ' style="' + f.vars + '"' : "");
  };
  const cell = (v: string | number | null | undefined, i: number, tag: "td" | "th") => '<' + tag + fit(v, i) + (tag === "th" ? ' scope="row"' : "") + '>' + (v === null || v === undefined || v === "" ? "—" : opts.html && typeof v === "string" ? v : esc(v)) + '</' + tag + '>';
  const table = '<table class="av-datatable' + (opts.hidden ? " av-sr" : "") + '" data-av-datatable><caption>' + esc(caption) + '</caption><thead><tr>' + cols.map(c => '<th scope="col"' + (c.numeric ? ' class="is-num"' : "") + '>' + esc(c.label) + '</th>').join("") + '</tr></thead><tbody>' +
    rows.map(r => '<tr>' + r.map((v, i) => cell(v, i, i === 0 ? "th" : "td")).join("") + '</tr>').join("") + '</tbody></table>';
  // A table on show scrolls in its own box, so a narrow screen never moves the page sideways to reach its last column.
  return opts.hidden ? table : '<div class="av-table-wrap" data-av-scroll="' + esc(caption) + '">' + table + '</div>';
}

// ------------------------------------------------------------------ chart tracks

export interface Scale { lo: number; hi: number; at(x: number): number }
export function scale(lo: number, hi: number): Scale {
  const span = hi - lo || 1;
  return { lo, hi, at: (x: number) => Math.max(0, Math.min(1, (x - lo) / span)) };
}
const pc = (x: number) => (x * 100).toFixed(3) + "%";

/** Gridlines for every track of a chart as one background: a stop pair per tick, so rows add no elements. */
export function gridStyle(s: Scale, ticks: number[], strong: number[] = []): string {
  const layers = ticks.map(t => {
    const p = pc(s.at(t)), c = strong.includes(t) ? "var(--av-axis-strong)" : "var(--av-grid)";
    return "linear-gradient(to right,transparent calc(" + p + " - .5px)," + c + " calc(" + p + " - .5px)," + c + " calc(" + p + " + .5px),transparent calc(" + p + " + .5px))";
  });
  return layers.length ? "--grid:" + layers.join(",") + ";" : "";
}

/** A label's width in ems of its own font, from the classes of its characters: an estimate that errs wide, so a tick is
 * dropped a little early rather than drawn over its neighbour. */
function labelEm(text: string): number {
  let w = 0;
  for (const ch of text) w += /[0-9$#−+–-]/.test(ch) ? 0.6 : /[.,:;'·]/.test(ch) ? 0.3 : ch === " " ? 0.3 : ch === "%" ? 0.9 : /[A-Z]/.test(ch) ? 0.7 : /[mwMW]/.test(ch) ? 0.85 : 0.56;
  return w;
}
const AXIS_GAP = 0.9, AXIS_OVERHANG = 0.5;

/** The axis labels under a chart's tracks. However wide the chart is drawn, its labels never touch: each tick has a
 * rank, and the axis states the widths below which ranks give way, finest first (every second tick, then every fourth,
 * counted from zero so zero stays, and at last all but the outermost two). The axis is its own size container, so
 * this holds in a phone, a side-by-side pane or a print column alike, with or without scripts. Gridlines stay for
 * every tick. A unit every label shares ("min", "points of 10") is printed once, after the scale, not on every tick. */
export function axisRow(s: Scale, ticks: number[], fmt: (x: number) => string, caption = ""): string {
  const texts = ticks.map(t => fmt(t).replace(/^-(?=\d)/, "−"));
  const unit = sharedUnit(texts);
  const items = ticks.map((t, i) => {
    const p = s.at(t), text = unit && texts[i].endsWith(unit) ? texts[i].slice(0, -unit.length) : texts[i];
    return { t, p, text, w: labelEm(text), a: p <= 0.001 ? 0 : p >= 0.999 ? 1 : 0.5 };
  });
  // Ranks: 0 always stays; higher ranks stay longer. Evenly spaced ticks go by their multiple of the step, so the
  // ticks that remain are still evenly spaced.
  const step = ticks.length > 1 ? ticks[1] - ticks[0] : 0;
  const even = step > 0 && ticks.every((t, i) => !i || Math.abs(t - ticks[i - 1] - step) <= step * 1e-6);
  const twos = (n: number) => { let v = 0; n = Math.abs(n); while (n && !(n & 1) && v < 8) { n /= 2; v++; } return n ? v : 99; };
  const order = items.map((x, i) => twos(even ? Math.round(x.t / step) : i));
  const drop: number[] = items.map(() => 0);
  let level = 0;
  for (let v = 0; v < 8; v++) {
    const left = items.filter((_, i) => !drop[i] && order[i] > v).length;
    if (left < 2 || !items.some((_, i) => !drop[i] && order[i] === v)) { if (left < 2) break; continue; }
    level++;
    items.forEach((_, i) => { if (!drop[i] && order[i] === v) drop[i] = level; });
  }
  // Last, all but the outermost two that remain.
  const kept = items.map((_, i) => i).filter(i => !drop[i]);
  if (kept.length > 2) { level++; kept.slice(1, -1).forEach(i => { drop[i] = level; }); }
  /** The narrowest axis on which the labels still shown at a level fit side by side and inside the axis. */
  const need = (at: number) => {
    const shown = items.filter((_, i) => !drop[i] || drop[i] > at);
    let w = 0;
    shown.forEach((x, i) => {
      // A label near an end may reach a little into the gap beside the axis, never further.
      if (x.p > 0) w = Math.max(w, (x.a * x.w - AXIS_OVERHANG) / x.p);
      if (x.p < 1) w = Math.max(w, ((1 - x.a) * x.w - AXIS_OVERHANG) / (1 - x.p));
      const y = shown[i + 1];
      if (y && y.p > x.p) w = Math.max(w, ((1 - x.a) * x.w + y.a * y.w + AXIS_GAP) / (y.p - x.p));
    });
    return w;
  };
  // A tick of rank d gives way on an axis narrower than the labels need while rank d still shows (--h, in ems, rounded
  // up to a tenth so it errs early). Coarser ranks need less, so whatever the width the labels shown are always the
  // coarsest ranks that fit.
  const hide = items.map((_, i) => drop[i] ? Math.ceil(need(drop[i] - 1) * 10) / 10 : 0);
  return '<div class="av-axis' + (unit ? " has-unit" : "") + '" dir="ltr" aria-hidden="true">' + items.map((x, i) =>
    '<span class="av-tick' + (x.a === 0 ? " is-start" : x.a === 1 ? " is-end" : "") + '"' + ' style="left:' + pc(x.p) + (hide[i] ? ';--h:' + hide[i] : "") + '">' + esc(x.text) + '</span>'
  ).join("") + (unit || caption ? '<span class="av-axis-caption">' + esc([unit.trim(), caption].filter(Boolean).join(" · ")) + '</span>' : "") + '</div>';
}

/** The words every label ends with after its number ("12 min", "3 points of 10"), when there are such words. */
function sharedUnit(texts: string[]): string {
  if (texts.length < 2) return "";
  // A bare number among them (a zero written "0") takes the same unit.
  const parts = texts.map(t => t.match(/^[−+\-$]?[\d.,]+[kKMB]?(\s+\D.*)?$/));
  const tails = parts.filter(p => p && p[1]).map(p => p![1]);
  return parts.every(Boolean) && tails.length >= 2 && tails.every(x => x === tails[0]) && /\p{L}/u.test(tails[0]) ? tails[0] : "";
}

export interface IntervalMarkOptions { lo?: number | null; hi?: number | null; est?: number | null; mark?: string; cls?: string; style?: string; tip?: string; hollow?: boolean }
/** An estimate with its interval on a track: the bar grows from the estimate when it is revealed. */
export function intervalMark(s: Scale, o: IntervalMarkOptions): string {
  const hasIv = isNum(o.lo) && isNum(o.hi);
  const est = isNum(o.est) ? s.at(o.est) : null;
  const a = hasIv ? s.at(o.lo as number) : null, b = hasIv ? s.at(o.hi as number) : null;
  const origin = est !== null && a !== null && b !== null && b > a ? ((est - a) / (b - a)) * 100 : 50;
  return (hasIv ? '<span class="av-iv' + (o.cls ? " " + o.cls : "") + '" style="left:' + pc(a!) + ';width:' + pc(Math.max(0, b! - a!)) + ';--o:' + origin.toFixed(2) + '%' + (o.style ? ";" + o.style : "") + '"></span>' : "") +
    (est !== null ? '<span class="av-est' + (o.hollow ? " is-hollow" : "") + (o.cls ? " " + o.cls : "") + '" style="left:' + pc(est) + (o.style ? ";" + o.style : "") + '"' + (o.tip ? tipAttr(o.tip) : "") + '>' + (o.mark || '<i class="av-dot"></i>') + '</span>' : "");
}

/** A vertical reference line across a track, labelled in the axis area. */
export function refLine(s: Scale, value: number, label: string, cls = ""): string {
  return '<span class="av-ref' + (cls ? " " + cls : "") + '" style="left:' + pc(s.at(value)) + '"' + tipAttr(label) + '></span>';
}

/** Data attributes that let enhance.ts trace a number to its records: the runs behind it (a filter over the
 * trial's runs) or the observations behind it (a filter over the comparison's). */
export interface RunFilter { arm?: string | string[]; case?: string | string[]; outcome?: string; run?: number[]; as?: string }
/** One filter, or several alternatives (a run matches any of them; each may name its group with `as`). */
export function traceRuns(filter: RunFilter | RunFilter[], title: string): string {
  const one = (f: RunFilter) => {
    const parts: string[] = [];
    const add = (k: string, v: string | number | Array<string | number> | undefined) => { if (v === undefined) return; for (const x of Array.isArray(v) ? v : [v]) parts.push(k + "=" + encodeURIComponent(String(x))); };
    add("arm", f.arm); add("case", f.case); add("outcome", f.outcome); add("run", f.run); add("as", f.as);
    return parts.join("&");
  };
  return attrs({ "data-av-runs": (Array.isArray(filter) ? filter : [filter]).map(one).join("|"), "data-av-trace-title": title });
}
export function traceObs(filter: { alt?: string | string[]; metric?: string; case?: string | string[] }, title: string): string {
  const parts: string[] = [];
  const add = (k: string, v: string | string[] | undefined) => { if (v === undefined) return; for (const x of Array.isArray(v) ? v : [v]) parts.push(k + "=" + encodeURIComponent(x)); };
  add("alt", filter.alt); add("metric", filter.metric); add("case", filter.case);
  return attrs({ "data-av-obs": parts.join("&"), "data-av-trace-title": title });
}
