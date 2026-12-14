/** The frame every view sits in: its title, what it shows, what it says for this data, how to read it, its tools
 * (the data behind it, pin to compare, link) and a note. A frame never changes size when a reader asks for more:
 * how to read it opens over the page, and the data opens in the inspector. */
import type { RenderContext } from "../model";
import type { TrialRun } from "../trial-model";
import { READING } from "../reading";
import type { Reading } from "../reading";
import { esc, fmtInt, hash, outcomeLabel, stripText } from "../core";
import { outcomeOf, recordPath } from "../trial-model";
import { icon, inline, inlineParts, outcomeMark, prose, tipAttr } from "../ui";

export interface FrameInput {
  title?: string;
  description?: string | string[];
  note?: string;
  id?: string;
  read?: Reading;
}

export { pos } from "../core";

const text = (v: unknown): string => typeof v === "string" ? stripText(v) : typeof v === "number" && Number.isFinite(v) ? String(v) : "";
const said = (v: unknown): boolean => (typeof v === "string" && !!stripText(v)) || (Array.isArray(v) && v.some(x => typeof x === "string" && !!stripText(x)));
const SAFE_ID = /^[A-Za-z][A-Za-z0-9_.:-]*$/;

/** A view's frame. kind names the view for its reading (readAs overrides it) and styling. */
export function frame(kind: string, input: FrameInput, body: string, extra: Record<string, string | boolean | undefined> = {}, readAs?: string): string {
  const k = readAs || kind;
  const base = READING[k] || { shows: "", how: "", label: k };
  const inp = input && typeof input === "object" ? input : {};
  const id = typeof inp.id === "string" && SAFE_ID.test(inp.id) ? inp.id : "av-" + kind + "-" + hash(kind + text(inp.title) + body.length);
  const title = text(inp.title);
  const label = title || base.label || kind;
  const read = inp.read && typeof inp.read === "object" ? inp.read : undefined;
  const shows = said(read?.shows) ? inlineParts(read!.shows).join(" ") : base.shows ? esc(base.shows) : "";
  const how = said(read?.how) ? prose(read!.how, "av-prose av-prose--sm") : base.how ? '<p>' + esc(base.how) + '</p>' : "";
  const says = said(read?.says) ? prose(read!.says) : "";
  const desc = prose(inp.description, "av-prose av-frame-desc");
  const note = text(inp.note);
  const hasTable = body.indexOf("data-av-datatable") >= 0;
  const howId = id + "-how";
  const attrs = Object.entries(extra).filter(([, v]) => v !== undefined && v !== false).map(([name, v]) => v === true ? " " + name : " " + name + '="' + esc(v) + '"').join("");
  const tools = [
    how ? '<button type="button" class="av-tool" popovertarget="' + esc(howId) + '" data-av-how aria-label="How to read: ' + esc(label) + '"' + tipAttr("How to read it") + '>' + icon("book") + '<span class="av-tool-text">How to read</span></button>' : "",
    hasTable ? '<button type="button" class="av-tool" data-av-data aria-label="The data behind ' + esc(label) + '"' + tipAttr("The data behind this view") + '>' + icon("table") + '</button>' : "",
    '<button type="button" class="av-tool" data-av-pin aria-pressed="false" aria-label="Pin ' + esc(label) + ' to compare"' + tipAttr("Pin to compare with any other view") + '>' + icon("pin") + '</button>',
    '<a class="av-tool" href="#' + esc(id) + '" data-av-permalink aria-label="Link to ' + esc(label) + '"' + tipAttr("Link to this view") + '>' + icon("link") + '</a>',
  ].join("");
  return '<article class="av-frame av-frame--' + esc(kind) + '" id="' + esc(id) + '" data-av-block="' + esc(kind) + '" data-av-frame data-av-label="' + esc(label) + '" aria-labelledby="' + esc(id) + '-t"' + attrs + '>' +
    '<header class="av-frame-head"><div class="av-frame-titles"><h3 class="av-frame-title' + (title ? "" : " is-quiet") + '" id="' + esc(id) + '-t">' + (title ? inline(title) : esc(label)) + '</h3>' + (shows ? '<p class="av-frame-shows">' + shows + '</p>' : "") + '</div>' +
    '<div class="av-frame-tools" role="toolbar" aria-label="' + esc(label) + ' tools">' + tools + '</div></header>' +
    desc + (says ? '<div class="av-says"><span class="av-says-tag">' + icon("spark") + 'What it says</span>' + says + '</div>' : "") +
    '<div class="av-frame-body">' + body + '</div>' +
    (note ? '<p class="av-frame-note">' + icon("info") + '<span>' + inline(note) + '</span></p>' : "") +
    (how ? '<div class="av-how" id="' + esc(howId) + '" popover role="note" aria-label="How to read: ' + esc(label) + '"><p class="av-how-title">' + icon("book") + 'How to read ' + (title ? "“" + esc(title) + "”" : "this view") + '</p>' + how + '<button type="button" class="av-how-close" popovertarget="' + esc(howId) + '" popovertargetaction="hide" aria-label="Close">' + icon("x") + '</button></div>' : "") +
    '</article>';
}

/** A heading and description for a part inside a frame. */
export function innerHeading(input: FrameInput, depth = 4): string {
  const d = Math.max(3, Math.min(6, Math.round(depth)));
  const title = text(input?.title);
  return (title ? '<h' + d + ' class="av-inner-title">' + inline(title) + '</h' + d + '>' : "") + prose(input?.description, "av-prose av-prose--sm av-inner-desc");
}

/** What a view says when it has nothing to show. */
export function empty(message: string): string {
  return '<div class="av-empty" role="note">' + icon("info") + '<p>' + inline(message) + '</p></div>';
}

/** A run as one selectable line: its outcome, arm, case and repeat, and any facts given; it opens the run. */
export function runCard(ctx: RenderContext, run: TrialRun, rows: Array<[string, string]> = []): string {
  const i = ctx.runIndex.get(run);
  const o = outcomeOf(run);
  const caseName = ctx.caseLabels[run.scenario] || run.scenario;
  const rep = typeof run.repeat === "number" ? " · #" + fmtInt(run.repeat) : "";
  const path = ctx.trial ? recordPath(ctx.trial, run) : null;
  return '<button type="button" class="av-runcard av-runcard--' + o + '"' + (i !== undefined ? ' data-av-run="' + i + '"' : "") + ' data-arm="' + esc(run.arm) + '"' + (path ? ' title="' + esc(path) + '"' : "") + '>' +
    outcomeMark(o) + '<span class="av-runcard-main"><span class="av-runcard-head">' + ctx.arms.glyph(run.arm) + '<span class="av-runcard-arm">' + esc(ctx.arms.label(run.arm)) + '</span><span class="av-runcard-case">' + esc(caseName) + rep + '</span><span class="av-sr">' + esc(outcomeLabel[o]) + '</span></span>' +
    rows.map(([k, v]) => '<span class="av-runcard-row"><span class="av-runcard-k">' + esc(k) + '</span> ' + esc(v) + '</span>').join("") + '</span>' + icon("chevron-right", "av-runcard-go") + '</button>';
}
