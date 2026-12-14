/** The block registry and the report shell. renderReport turns a specification into one HTML string with no DOM
 * access, so it runs under Node too; enhance.ts adds behavior in a browser. The shell answers first: the report's
 * question and decision open it, the story for a newcomer follows, then the numbered sections, each a list of views. */
import { createContext } from "./model";
import type { BlockSpec, RenderContext, ReportSpec, SectionSpec } from "./model";
import { esc, slug, stripText } from "./core";
import { renderProblems, validateSpec } from "./validate";
import type { Problem } from "./validate";
import { storyHtml } from "./reading";
import { icon, inline, prose } from "./ui";
import * as builtins from "./blocks/index";
import { verdictKind } from "./blocks/trial";

export type BlockRenderer = (input: any, ctx: RenderContext) => string;

const BUILT_IN: Array<[string, BlockRenderer]> = [
  ["verdict", builtins.verdict], ["figures", builtins.figures], ["ladder", builtins.ladder], ["tapestry", builtins.tapestry],
  ["checks", builtins.checks], ["pairwise", builtins.pairwise], ["cost", builtins.cost], ["invalid", builtins.invalid],
  ["ledger", builtins.ledger], ["plan", builtins.plan], ["setup", builtins.setup], ["cases", builtins.cases],
  ["failures", builtins.failures], ["contrast", builtins.contrast],
  ["text", builtins.text], ["callout", builtins.callout], ["list", builtins.list], ["facts", builtins.facts],
  ["table", builtins.table], ["matrix", builtins.matrix], ["intervals", builtins.intervals], ["bars", builtins.bars],
  ["units", builtins.units], ["diff", builtins.diff], ["trend", builtins.trend], ["excerpts", builtins.excerpts], ["diagram", builtins.diagram],
  ["scorecard", builtins.scorecard], ["metric", builtins.metric], ["difference", builtins.difference], ["hierarchy", builtins.hierarchy],
  ["alternatives", builtins.alternatives], ["preferences", builtins.preferences], ["decision-matrix", builtins.decisionMatrix], ["observations", builtins.observations],
  ["decisions", builtins.decisions], ["reports", builtins.reports], ["shifts", builtins.shifts], ["cost-gain", builtins.costGain],
  ["timeline", builtins.timeline], ["matchups", builtins.matchups], ["report-compare", builtins.reportCompare],
];
const builtIn = new Map<string, BlockRenderer>(BUILT_IN);
/** Registrations, newest last for each type: the newest renders the type, over any built-in of that name. */
const layers = new Map<string, Array<{ render: BlockRenderer }>>();
const rendererOf = (type: string): BlockRenderer | undefined => { const stack = layers.get(type); return stack && stack.length ? stack[stack.length - 1].render : builtIn.get(type); };

const TYPE = /^[a-z][a-z0-9-]*$/;
/** Add a block type, or render an existing one, built-in or registered, another way. The returned function withdraws
 * this registration alone, in whatever order registrations are withdrawn: the type then renders as the newest
 * registration still in place, else as built in, else not at all. Withdrawing twice does nothing more. */
export function registerBlock(type: string, render: BlockRenderer): () => void {
  if (typeof type !== "string" || !TYPE.test(type)) throw new TypeError("A block type is lowercase letters, digits and hyphens, starting with a letter.");
  if (typeof render !== "function") throw new TypeError("A block renderer must be a function (input, ctx) => HTML.");
  const entry = { render };
  layers.set(type, [...(layers.get(type) || []), entry]);
  return () => {
    const rest = (layers.get(type) || []).filter(e => e !== entry);
    if (rest.length) layers.set(type, rest); else layers.delete(type);
  };
}

/** Every block type a specification can use, built-in and registered, sorted: the list report.py checks against
 * (BLOCK_TYPES = sorted(BLOCKS)), with any registered type in its place. */
export function blockTypes(): string[] { return [...new Set([...builtIn.keys(), ...layers.keys()])].sort(); }

const SAFE_ID = /^[A-Za-z][A-Za-z0-9_.:-]*$/;
const FRAME_PARTS = ["-t", "-how"];
const isObject = (v: unknown): v is Record<string, unknown> => !!v && typeof v === "object" && !Array.isArray(v);
const text = (v: unknown): string => typeof v === "string" ? stripText(v) : typeof v === "number" && Number.isFinite(v) ? String(v) : "";

function notice(title: string, detail: string, id?: string): string {
  return '<div class="av-block av-block-error" role="alert"' + (id ? ' id="' + esc(id) + '"' : "") + '>' + icon("alert") + '<div><strong>' + esc(title) + '</strong> ' + esc(detail) + '</div></div>';
}

/** Element ids already given out in each render context, so a view drawn twice, or an id written twice, still gives
 * every view its own id, and the links and labels inside it reach its own parts. */
const issued = new WeakMap<RenderContext, Set<string>>();
/** Ids the report itself uses, so no view takes one of them. */
function reserve(ctx: RenderContext, ids: string[]): void {
  const taken = issued.get(ctx) || new Set<string>();
  issued.set(ctx, taken);
  for (const id of ids) taken.add(id);
}
/** An element id no other view drawn in this context has: wanted where it is free, else wanted-2, wanted-3, and so on.
 * Each suffix is claimed with it, so a view's derived ids (a tab beside its panel) are its own too. The first view to
 * ask keeps the plain id, so links written to it from elsewhere reach that view. */
export function claimId(ctx: RenderContext, wanted: string, suffixes: string[] = []): string {
  const taken = issued.get(ctx) || new Set<string>();
  issued.set(ctx, taken);
  const free = (id: string) => !taken.has(id) && suffixes.every(s => !taken.has(id + s));
  let id = wanted, n = 2;
  while (!free(id)) id = wanted + "-" + n++;
  taken.add(id);
  for (const s of suffixes) taken.add(id + s);
  return id;
}

/** One block as HTML. A block that cannot render shows a visible notice in its place, never a blank. */
export function renderBlock(block: BlockSpec, ctx: RenderContext): string {
  if (!isObject(block) || typeof block.type !== "string") return notice("A block could not render.", "Each block needs a type naming a view.");
  const render = rendererOf(block.type);
  if (!render) return notice("Unknown block type " + JSON.stringify(block.type) + ".", "Known types: " + blockTypes().join(", ") + ".");
  // The frame derives its heading (-t) and its reading guide (-how) from the view's id, so those are claimed with it.
  const id = claimId(ctx, typeof block.id === "string" && SAFE_ID.test(block.id) ? block.id : ctx.uid(text(block.title) || block.type), FRAME_PARTS);
  try { return render({ ...block, id }, ctx); }
  catch (error) { return notice("The " + block.type + " view could not render.", error instanceof Error ? error.message : String(error), id); }
}

type Kind = "trial" | "comparison" | "collection" | "spec";
const kindOf = (spec: ReportSpec): Kind => spec.collection && spec.sections?.some(s => s?.blocks?.some(b => ["decisions", "reports", "report-compare"].includes(String(b?.type)))) ? "collection" : spec.trial ? "trial" : spec.comparison ? "comparison" : "spec";

/** Lead sections render inside the opening, with the answer. */
const LEAD = new Set(["verdict", "glance"]);

/** A whole report as HTML. A specification needs a title and a sections array; anything else is refused. */
export function renderReport(spec: ReportSpec): string {
  if (!isObject(spec) || !text(spec.title) || !Array.isArray(spec.sections)) throw new TypeError("renderReport needs a specification with a title and a sections array.");
  const sections: SectionSpec[] = spec.sections;
  const ctx = createContext(spec, isObject(spec.cases) ? spec.cases as Record<string, string> : {});
  // The problems the specification carries (a composition's, or an author's), then those its own check finds; the
  // panel lists each problem once.
  let found: Problem[] = [];
  try { found = validateSpec(spec); } catch (error) { found = [{ level: "warning", where: "spec", message: "The specification could not be checked: " + (error instanceof Error ? error.message : String(error)) }]; }
  const seen = new Set<string>();
  const problems: Problem[] = [...(Array.isArray(spec.problems) ? spec.problems : []), ...found].filter(p => {
    if (!isObject(p)) return true;
    const key = JSON.stringify([p.level, p.where, p.message, p.hint]);
    return seen.has(key) ? false : (seen.add(key), true);
  });
  const kind = kindOf(spec);
  // The page carries a decision only when its decisions agree: one verdict, or several of one kind. Different
  // decisions each stay in their own view, and none of them stands for the whole report.
  const kinds = new Set(sections.flatMap(s => isObject(s) && Array.isArray(s.blocks) ? s.blocks : []).filter(b => isObject(b) && b.type === "verdict").map(b => verdictKind(b.verdict)));
  const verdict = kinds.size === 1 ? [...kinds][0] : "";
  const title = text(spec.title);

  // Section ids: the author's where usable, else one from the title; each unique. Authored ids come first, so the
  // page's own anchors (top, story, the main region, the sections menu, the problems heading) give way to a section that
  // already uses the name.
  // Each section also owns its heading (-title) and its number (-num): the region is named by both, so a section
  // never shares its name with a view inside it that carries the same title.
  const used = new Set<string>();
  const SECTION_PARTS = ["", "-title", "-num"];
  const free = (wanted: string): string => {
    let id = wanted, n = 2;
    while (SECTION_PARTS.some(s => used.has(id + s))) id = wanted + "-" + n++;
    for (const s of SECTION_PARTS) used.add(id + s);
    return id;
  };
  const ids = sections.map((s, i) => free(isObject(s) && typeof s.id === "string" && SAFE_ID.test(s.id) ? s.id : slug(isObject(s) ? text(s.title) || "section-" + (i + 1) : "section-" + (i + 1), "s")));
  const [topId, storyId, mainId, menuId, problemsId] = ["top", "story", "av-main", "av-sections-pop", "av-problems-title"].map(free);
  reserve(ctx, [...used]);
  const leadIndex = sections.length && isObject(sections[0]) && LEAD.has(ids[0]) ? 0 : -1;
  const story = isObject(spec.story) ? storyHtml(spec.story, ctx) : "";

  // Reading order and numbering: the lead section, the story, then the rest.
  type Entry = { id: string; label: string; title: string; html: string };
  const entries: Entry[] = [];
  const renderSection = (s: SectionSpec, i: number, n: number): Entry => {
    const id = ids[i];
    if (!isObject(s)) return { id, label: "Section " + (i + 1), title: "Section " + (i + 1), html: '<section class="av-section" id="' + esc(id) + '">' + notice("A section could not render.", "Each section needs a title and a list of blocks.") + '</section>' };
    const stitle = text(s.title) || "Section " + (i + 1);
    const label = text(s.label) || stitle;
    const blocks = Array.isArray(s.blocks) ? s.blocks.map(b => renderBlock(b, ctx)).join("") : notice("This section has no blocks.", "A section lists its views under blocks.");
    const leadText = prose(s.lead, "av-prose av-section-lead");
    const reading = prose(s.reading, "av-prose");
    const num = String(n).padStart(2, "0");
    return {
      id, label, title: stitle,
      html: '<section class="av-section' + (LEAD.has(id) && i === leadIndex ? " av-section--lead" : "") + '" id="' + esc(id) + '" aria-labelledby="' + esc(id) + '-num ' + esc(id) + '-title" data-av-section data-av-num="' + num + '">' +
        '<header class="av-section-head"><span class="av-section-num av-num" id="' + esc(id) + '-num" aria-hidden="true">' + num + '</span><h2 class="av-section-title" id="' + esc(id) + '-title">' + inline(stitle) + '</h2><a class="av-section-link" href="#' + esc(id) + '" data-av-permalink aria-label="Link to ' + esc(stitle) + '">' + icon("link") + '</a></header>' +
        leadText + (reading ? '<div class="av-says av-says--section"><span class="av-says-tag">' + icon("spark") + 'What this says</span>' + reading + '</div>' : "") +
        '<div class="av-section-body">' + blocks + '</div></section>',
    };
  };
  let n = 1;
  if (leadIndex === 0) entries.push(renderSection(sections[0], 0, n++));
  if (story) {
    const num = String(n++).padStart(2, "0");
    entries.push({ id: storyId, label: "Story", title: "The story", html: '<section class="av-section av-section--story" id="' + storyId + '" aria-labelledby="' + storyId + '-num ' + storyId + '-title" data-av-section data-av-num="' + num + '"><header class="av-section-head"><span class="av-section-num av-num" id="' + storyId + '-num" aria-hidden="true">' + num + '</span><h2 class="av-section-title" id="' + storyId + '-title">The story</h2><a class="av-section-link" href="#' + storyId + '" data-av-permalink aria-label="Link to the story">' + icon("link") + '</a></header><p class="av-section-lead">What a reader new to this work needs before the results.</p>' + story + '</section>' });
  }
  sections.forEach((s, i) => { if (i !== leadIndex) entries.push(renderSection(s, i, n++)); });

  const kicker = text(spec.kicker);
  const summary = prose(spec.summary, "av-prose av-hero-summary");
  const meta = (Array.isArray(spec.meta) ? spec.meta : []).filter(m => isObject(m) && text(m.label) && text(m.value));
  const hero = '<header class="av-hero" id="' + topId + '">' + (kicker ? '<p class="av-kicker">' + inline(kicker) + '</p>' : "") + '<h1 class="av-title">' + inline(title) + '</h1>' + summary +
    (meta.length ? '<dl class="av-meta">' + meta.map(m => '<div class="av-meta-item"><dt>' + esc(text(m.label)) + '</dt><dd>' + esc(text(m.value)) + '</dd></div>').join("") + '</dl>' : "") + '</header>';
  const toc = '<nav class="av-rail" aria-label="Sections" data-av-rail><p class="av-rail-title">Contents</p><ol class="av-toc">' + entries.map(e => '<li><a href="#' + esc(e.id) + '" data-av-toc="' + esc(e.id) + '"><span class="av-toc-num av-num">' + esc(e.html.match(/data-av-num="(\d+)"/)?.[1] || "") + '</span><span class="av-toc-label">' + esc(e.label) + '</span></a></li>').join("") + '</ol></nav>';
  const exportable = kind === "trial" ? "trial" : kind === "comparison" ? "comparison" : kind === "collection" ? "collection" : spec.trial ? "trial" : spec.comparison ? "comparison" : "";
  const topbar = '<header class="av-topbar" data-av-topbar><div class="av-topbar-inner">' +
    '<a class="av-topbar-home" href="#' + topId + '" aria-label="Back to the top">' + (verdict ? '<span class="av-topbar-seal av-v--' + verdict + '" aria-hidden="true"></span>' : '<span class="av-topbar-seal" aria-hidden="true"></span>') + '<span class="av-topbar-title">' + esc(title) + '</span></a>' +
    '<span class="av-topbar-gap"></span>' +
    '<button type="button" class="av-topbar-btn av-topbar-sections" popovertarget="' + menuId + '" aria-label="Sections">' + icon("menu") + '<span class="av-topbar-btn-text">Sections</span></button>' +
    '<button type="button" class="av-search" data-av-palette-open aria-label="Search this report" aria-keyshortcuts="/ Control+K Meta+K">' + icon("search") + '<span class="av-search-text">Search</span><kbd class="av-kbd">/</kbd></button>' +
    '<button type="button" class="av-topbar-btn" data-av-theme aria-label="Theme: follows the system" data-mode="auto">' + icon("monitor", "av-theme-auto") + icon("sun", "av-theme-light") + icon("moon", "av-theme-dark") + '</button>' +
    '<button type="button" class="av-topbar-btn" data-av-print aria-label="Print this report">' + icon("printer") + '</button>' +
    (exportable ? '<button type="button" class="av-topbar-btn" data-av-export="' + exportable + '" aria-label="Save the data behind this report as JSON">' + icon("download") + '</button>' : "") +
    '</div><div class="av-progress" aria-hidden="true"><span data-av-progress></span></div></header>' +
    '<div class="av-sections-pop" id="' + menuId + '" popover aria-label="Sections"><ol class="av-toc">' + entries.map(e => '<li><a href="#' + esc(e.id) + '"><span class="av-toc-num av-num">' + esc(e.html.match(/data-av-num="(\d+)"/)?.[1] || "") + '</span><span class="av-toc-label">' + esc(e.label) + '</span></a></li>').join("") + '</ol></div>';
  const footer = text(spec.footer);
  const colophon = '<footer class="av-colophon">' + (footer ? '<p class="av-colophon-text">' + inline(footer) + '</p>' : "") +
    '<p class="av-colophon-fine">One self-contained file: it loads nothing from any network, and every number traces to the data embedded in it. Set in AV Sans, a subset of Adwaita Sans (derived from Inter), under the SIL Open Font License 1.1, whose full text travels in this file’s stylesheet.</p></footer>';
  const leadEntry = leadIndex === 0 ? entries[0] : null;
  const ledgerEntry = entries.find(e => /\sdata-av-ledger[\s>]/.test(e.html));
  const rest = entries.filter(e => e !== leadEntry);
  return '<div class="av-app" data-av-report data-av-kind="' + kind + '"' + (verdict ? ' data-av-verdict="' + verdict + '"' : "") + '>' +
    '<a class="av-skip" href="#' + mainId + '">Skip to the report</a>' + (ledgerEntry ? '<a class="av-skip" href="#' + esc(ledgerEntry.id) + '">Skip to the runs</a>' : "") + topbar +
    '<div class="av-shell">' + toc + '<main class="av-main" id="' + mainId + '" tabindex="-1">' +
    '<div class="av-opening">' + hero + renderProblems(problems, problemsId) + (leadEntry ? leadEntry.html : "") + '</div>' +
    rest.map(e => e.html).join("") + colophon + '</main></div></div>';
}
