/** Trial views: the decision, headline numbers, pass rates, every run, checks, pairwise judgments, cost and time,
 * invalid runs, the run ledger and the plan. Counts come from trial-model.ts; these views only draw them. */
import type { RenderContext } from "../model";
import type { CasePair, TrialRun, Tally } from "../trial-model";
import { armCases, armTally, caseChecks, checkTable, costMeasures, invalidReason, judgeFor, outcomeOf, ruleMentions, scenarioOf, selection, tally, trialAxes, displayPath, judgeQuestion, judgePassWhen, pairedOrder, wellFormedPairs } from "../trial-model";
import { countPooling, validCount, casesWords, pooledCases, caseSplit } from "../stats";
import { esc, exactSum, fmtExact, fmtInt, fmtNum, fmtPct, fmtSeconds, fmtUsd, hash, isNum, outcomeLabel, wilson, logTicks, axisTicks, Outcome } from "../core";
import { failureCause, clip } from "../failure";
import { frame, empty, runCard } from "./frame";
import type { FrameInput } from "./frame";
import { axisRow, dataTable, gridStyle, icon, inline, intervalMark, kn, meter, outcomeMark, pctRange, plural, prose, refLine, scale, tipAttr, traceRuns, listWords } from "../ui";
import { caseName, caseTag, identicalIndex, isObject, pctLabel, percentTicks, rateCell, runsOf, strings, tallyWords, text, trialOf, uniq } from "./common";

// ------------------------------------------------------------------ view scope

type Selected = ReturnType<typeof selection>;
const namesHtml = (names: string[]) => listWords(names.map(n => '<code>' + esc(n) + '</code>'));
/** A view's arm and case filters, read by the shared rule (selection): a filter that names nothing that ran selects
 * nothing, never every arm or case. Names a filter gives that the trial does not know are noted beside the view
 * (`notes`); when a filter selects nothing, `refusal` is the view to draw instead. `cases` is the case filter's
 * selected ids, or null when no case filter was given (every case). */
function viewScope(kind: string, input: FrameInput, axes: { arms: string[]; cases: string[] }, asked: { arms?: unknown; cases?: unknown }): { arms: Selected; caseSel: Selected; cases: string[] | null; notes: string; refusal: string } {
  const arms = selection(asked.arms, axes.arms), caseSel = selection(asked.cases, axes.cases);
  const notes = (arms.unknown.length ? '<p class="av-chart-note">' + icon("alert") + 'Not arms of this trial, so left out: ' + namesHtml(arms.unknown) + '.</p>' : "") +
    (caseSel.unknown.length ? '<p class="av-chart-note">' + icon("alert") + 'Not cases of this trial, so left out: ' + namesHtml(caseSel.unknown) + '.</p>' : "");
  const none = !arms.ids.length ? "arms" : !caseSel.ids.length ? "cases" : "";
  const refusal = none ? frame(kind, input, empty("None of the " + none + " this view names ran in this trial, so it shows no runs.") + notes) : "";
  return { arms, caseSel, cases: caseSel.asked ? caseSel.ids : null, notes, refusal };
}

// ------------------------------------------------------------------ verdict

export interface VerdictInput extends FrameInput {
  verdict?: "adopt" | "reject" | "inconclusive" | "mixed" | "none";
  label?: string | number;
  headline: string | number;
  detail?: string | string[];
  rule?: string;
  checks?: Array<{ label: string | number; observed: string | number; threshold?: string | number; met?: boolean | null; group?: string | number }>;
  conditions?: Array<string | number>;
  limits?: Array<string | number>;
  changes?: Array<string | number>;
  mentions?: string[];
  pairs?: CasePair[];
  alert?: { text: string | number; href?: string; link?: string | number };
}

export const verdictWords = { adopt: "Adopt", reject: "Do not adopt", inconclusive: "Inconclusive", mixed: "Mixed", none: "No decision" };
const VI = (d: string) => '<svg class="av-vicon" viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="' + d + '"/></svg>';
export const verdictIcons = {
  adopt: VI("M20 6 9 17l-5-5"),
  reject: VI("M18 6 6 18M6 6l12 12"),
  inconclusive: VI("M9.1 9a3 3 0 0 1 5.8 1c0 2-3 3-3 3M12 17h.01"),
  mixed: VI("M12 4v9M7.5 8.5h9M7.5 19h9"),
  none: VI("M6 12h12"),
};
export type VerdictKind = keyof typeof verdictWords;
/** The decision a verdict records, read without regard to case or surrounding spaces; anything else records none. */
export function verdictKind(value: unknown): VerdictKind {
  const v = typeof value === "string" ? value.trim().toLowerCase() : "";
  return Object.prototype.hasOwnProperty.call(verdictWords, v) ? v as VerdictKind : "none";
}

/** A compact decision stamp: icon and words, never color alone. */
export function stampHtml(kind: VerdictKind, label?: unknown): string {
  const words = text(label) || verdictWords[kind];
  return '<span class="av-stamp av-v--' + kind + '">' + verdictIcons[kind] + '<span>' + esc(words) + '</span></span>';
}

/** The decision seal: words set around a ring, the decision's mark at its centre. Each letter is placed by rotation
 * rather than along a referenced path, so the seal carries no id and any number of verdicts can share a page. */
function sealHtml(kind: VerdictKind, label: string): string {
  const shown = label || verdictWords[kind];
  const words = (shown.length > 30 ? verdictWords[kind] : shown).toUpperCase();
  const plain = kind === "none" && shown === verdictWords.none;
  const ring = [...(plain ? "NO DECISION RECORDED · ".repeat(2) : words + (kind === "none" ? " · NO DECISION RECORDED · " : " · THE AUTHOR'S DECISION · "))];
  const step = 360 / ring.length, size = Math.min(9.6, 420 / ring.length);
  const letters = ring.map((ch, i) => ch === " " ? "" : '<text x="60" y="13" transform="rotate(' + (i * step).toFixed(2) + ' 60 60)">' + esc(ch) + '</text>').join("");
  const said = plain ? "No decision recorded" : "Decision: " + shown;
  return '<span class="av-seal av-v--' + kind + '" data-av-seal role="img" aria-label="' + esc(said) + '">' +
    '<svg class="av-seal-ring" viewBox="0 0 120 120" aria-hidden="true" focusable="false">' +
    '<circle class="av-seal-o" cx="60" cy="60" r="57"/><circle class="av-seal-i" cx="60" cy="60" r="38"/>' +
    '<g class="av-seal-text" text-anchor="middle" style="font-size:' + size.toFixed(2) + 'px">' + letters + '</g></svg>' +
    '<span class="av-seal-core">' + verdictIcons[kind] + '</span></span>';
}

export function alertHtml(alert: unknown): string {
  if (!isObject(alert) || !text(alert.text)) return "";
  const href = typeof alert.href === "string" && /^#[A-Za-z][\w.:-]*$/.test(alert.href) ? alert.href : "";
  return '<div class="av-alert" role="note">' + icon("alert") + '<div><p>' + inline(text(alert.text)) + '</p>' + (href ? '<a class="av-alert-link" href="' + esc(href) + '">' + esc(text(alert.link) || "Read more") + icon("arrow-right") + '</a>' : "") + '</div></div>';
}

/** Rule text with the arms and cases it names marked; text is escaped before marks are added, and marks are only
 * placed in text, never inside a tag. */
function markMentions(html: string, names: string[], ctx?: RenderContext): string {
  if (!names.length) return html;
  const sorted = uniq(names).sort((a, b) => b.length - a.length).map(n => ({ n, e: esc(n) }));
  return html.split(/(<[^>]+>)/).map(part => {
    if (part.startsWith("<")) return part;
    let out = "", i = 0;
    while (i < part.length) {
      const hit = sorted.find(s => part.startsWith(s.e, i) && !/[\w-]/.test(part[i - 1] || "") && !/[\w]/.test(part[i + s.e.length] || ""));
      if (hit) {
        const arm = ctx?.arms.ids().includes(hit.n);
        out += '<mark class="av-mention"' + (arm ? ' data-arm="' + esc(hit.n) + '" style="--c:' + ctx!.arms.color(hit.n) + '"' : "") + tipAttr(arm ? "Arm: " + ctx!.arms.label(hit.n) : "Case: " + (ctx ? caseName(ctx, hit.n) : hit.n)) + '>' + (arm ? ctx!.arms.glyph(hit.n) : "") + hit.e + '</mark>';
        i += hit.e.length;
      } else { out += part[i]; i++; }
    }
    return out;
  }).join("");
}

function dimList(items: unknown, title: string, iconName: string, cls: string): string {
  const parts = (Array.isArray(items) ? items : []).map(text).filter(Boolean);
  if (!parts.length) return "";
  return '<div class="av-dim ' + cls + '"><p class="av-dim-title">' + icon(iconName) + esc(title) + '</p><ul>' + parts.map(p => '<li>' + inline(p) + '</li>').join("") + '</ul></div>';
}

export function verdict(input: VerdictInput, ctx?: RenderContext): string {
  const kind = verdictKind(input.verdict);
  const label = text(input.label) || verdictWords[kind];
  const headline = text(input.headline);
  const rule = typeof input.rule === "string" ? input.rule : "";
  const data = ctx ? trialOf(ctx) : null;
  const axes = data ? trialAxes(data) : null;
  const mentions = Array.isArray(input.mentions) ? strings(input.mentions) : axes && rule ? ruleMentions(rule, [...axes.cases, ...axes.arms]) : [];
  const checks = (Array.isArray(input.checks) ? input.checks : []).filter(c => isObject(c) && text(c.label));
  const groups = uniq(checks.map(c => text(c.group)));
  const checkRow = (c: NonNullable<VerdictInput["checks"]>[number]) => {
    const met = c.met === true ? "met" : c.met === false ? "unmet" : "open";
    const word = met === "met" ? "Met" : met === "unmet" ? "Not met" : "Not assessed";
    return '<tr class="av-check av-check--' + met + '"><th scope="row">' + inline(text(c.label)) + '</th><td class="av-check-obs av-num">' + inline(text(c.observed)) + '</td><td class="av-check-thr av-num">' + (text(c.threshold) ? inline(text(c.threshold)) : '<span class="av-muted">—</span>') + '</td><td class="av-check-met"><span class="av-met av-met--' + met + '">' + icon(met === "met" ? "check" : met === "unmet" ? "x" : "minus") + esc(word) + '</span></td></tr>';
  };
  const checksHtml = checks.length ? '<div class="av-rulechecks"><p class="av-dim-title">' + icon("ruler") + 'What the rule asked, and what was observed</p><div class="av-table-wrap" tabindex="0" role="region" aria-label="Rule checks"><table class="av-table av-table--checks"><thead><tr><th scope="col">Check</th><th scope="col" class="is-num">Observed</th><th scope="col" class="is-num">Threshold</th><th scope="col">Result</th></tr></thead>' +
    groups.map(g => '<tbody>' + (g ? '<tr class="av-group-row"><th colspan="4" scope="rowgroup">' + inline(g) + '</th></tr>' : "") + checks.filter(c => text(c.group) === g).map(checkRow).join("") + '</tbody>').join("") + '</table></div></div>' : "";

  // With no decision, the counts the rule names: each named case (then any variant of it the rule leaves unnamed),
  // the remaining cases pooled, by each named arm and the shown arms together. Counts only: the rule is not applied.
  let named = "";
  // Names the author lists that are neither an arm nor a case of this trial are said, not silently dropped.
  const unknownMentions = kind === "none" && axes && Array.isArray(input.mentions) ? selection(input.mentions, [...axes.cases, ...axes.arms]).unknown : [];
  if (kind === "none" && data && axes && ctx && mentions.length) {
    const arms = mentions.filter(m => axes.arms.includes(m)), namedCases = mentions.filter(m => axes.cases.includes(m));
    if (namedCases.length || arms.length) {
      const pairs = pairsOf(input.pairs).filter(p => axes.cases.includes(p.base) && axes.cases.includes(p.variant));
      const colCases: string[] = [];
      for (const c of namedCases) {
        if (!colCases.includes(c)) colCases.push(c);
        for (const p of pairs) if (p.base === c && !namedCases.includes(p.variant) && !colCases.includes(p.variant)) colCases.push(p.variant);
      }
      const rest = axes.cases.filter(c => !colCases.includes(c));
      const cols: Array<{ cases: string[]; head: string; title: string }> = colCases.map(c => ({ cases: [c], head: caseTag(ctx, c), title: caseName(ctx, c) }));
      if (rest.length && (cols.length || rest.length > 1)) cols.push(cols.length
        ? { cases: rest, head: '<span' + tipAttr(listWords(rest.map(c => caseName(ctx, c)))) + '>' + (rest.length === 1 ? caseTag(ctx, rest[0]) : "The other " + fmtInt(rest.length) + " cases") + '</span>', title: rest.length === 1 ? caseName(ctx, rest[0]) : "the other " + fmtInt(rest.length) + " cases" }
        : { cases: rest, head: "All " + fmtInt(rest.length) + " cases", title: "all cases" });
      else if (rest.length) cols.push({ cases: rest, head: caseTag(ctx, rest[0]), title: caseName(ctx, rest[0]) });
      const rowArms = arms.length ? arms : axes.arms;
      const rows: Array<{ arms: string[]; head: string; title: string; attr: string }> = rowArms.map(a => ({ arms: [a], head: ctx.arms.tag(a), title: ctx.arms.label(a), attr: ' data-arm="' + esc(a) + '"' }));
      if (rowArms.length > 1) rows.push({ arms: rowArms, head: rowArms.length === axes.arms.length ? "All arms" : "These " + fmtInt(rowArms.length) + " arms together", title: rowArms.length === axes.arms.length ? "all arms" : listWords(rowArms.map(a => ctx.arms.label(a))), attr: ' class="av-total-row"' });
      const cell = (r: typeof rows[number], c: typeof cols[number]) => {
        const t = tally(runsOf(ctx, r.arms, c.cases));
        const pooled = r.arms.length > 1 || c.cases.length > 1;
        const shown = !t.runs ? '<span class="av-muted">not run</span>' : t.valid ? kn(t.pass, t.valid) + ' <span class="av-muted">' + fmtPct(t.rate) + '</span>' : '<span class="av-muted">no valid runs</span>';
        return '<td class="is-num' + (pooled ? " is-pooled" : "") + '"><button type="button" class="av-cellbtn"' + traceRuns({ arm: r.arms, case: c.cases }, r.title + " on " + c.title) + ' aria-label="' + esc(r.title + " on " + c.title + ": " + tallyWords(t)) + '">' + shown + (t.invalid ? ' <span class="av-inv-count">+' + fmtInt(t.invalid) + ' invalid</span>' : "") + '</button></td>';
      };
      const variantNotes = cols.flatMap(c => pairs.filter(p => c.cases.length === 1 && p.variant === c.cases[0]).map(p => esc(caseName(ctx, p.variant)) + ": " + esc(caseName(ctx, p.base)) + " " + esc(p.label || "variant")));
      const pooledAny = cols.some(c => c.cases.length > 1) || rows.some(r => r.arms.length > 1);
      named = '<div class="av-named"><p class="av-dim-title">' + icon("hash") + 'The counts the rule names</p><div class="av-table-wrap" tabindex="0" role="region" aria-label="Counts the rule names"><table class="av-table av-table--named"><thead><tr><th scope="col">Arm</th>' + cols.map(c => '<th scope="col" class="is-num">' + c.head + '</th>').join("") + '</tr></thead><tbody>' +
        rows.map(r => '<tr' + r.attr + '><th scope="row">' + r.head + '</th>' + cols.map(c => cell(r, c)).join("") + '</tr>').join("") + '</tbody></table></div>' +
        '<p class="av-chart-note">Passed of valid runs; invalid runs are counted beside them, never as failures.' + (pooledAny ? " Cells over several cases or arms add their runs together and carry no interval." : "") + (variantNotes.length ? " Variants: " + variantNotes.join("; ") + "." : "") + '</p></div>';
    }
  }
  const ruleHtml = rule ? '<div class="av-rule"><div class="av-rule-head">' + icon("lock") + '<span>Rule fixed before the results</span></div><div class="av-rule-body">' + markMentions(prose(rule, "av-prose"), mentions, ctx) + '</div></div>' : "";
  const dims = [dimList(input.conditions, "Holds when", "check", "av-dim--when"), dimList(input.limits, "Limits", "alert", "av-dim--limits"), dimList(input.changes, "Would change if", "compare", "av-dim--changes")].filter(Boolean);
  const body = '<div class="av-decision av-v--' + kind + '">' + sealHtml(kind, label) + '<div class="av-decision-main"><p class="av-decision-label">' + verdictIcons[kind] + esc(label) + '</p>' +
    (headline ? '<p class="av-headline">' + inline(headline) + '</p>' : "") + prose(input.detail, "av-prose av-decision-detail") + '</div></div>' +
    alertHtml(input.alert) + (dims.length ? '<div class="av-dims av-dims--' + dims.length + '">' + dims.join("") + '</div>' : "") + checksHtml + named +
    (unknownMentions.length ? '<p class="av-chart-note">' + icon("alert") + 'Not arms or cases of this trial, so not counted: ' + namesHtml(unknownMentions) + '.</p>' : "") + ruleHtml;
  return frame("verdict", { ...input, title: input.title }, body, { "data-av-verdict": kind });
}

// ------------------------------------------------------------------ figures

export interface FiguresInput extends FrameInput {
  items: Array<{ value: string | number | null; label: string; note?: string; tone?: "neutral" | "pass" | "fail" | "warn" | "invalid" }>;
  layout?: "row" | "lead";
}

export function figures(input: FiguresInput): string {
  const items = (Array.isArray(input.items) ? input.items : []).filter(it => isObject(it) && text(it.label));
  if (!items.length) return frame("figures", input, empty("No figures were given."));
  // Units the row must hold: a figure with a sentence for a note counts twice (it spans two columns).
  const units = items.length + items.filter(it => text(it.note).length > 48).length;
  const body = '<dl class="av-figs' + (input.layout === "lead" ? " av-figs--lead" : "") + '"' + (units > items.length ? ' style="--units:' + units + '"' : "") + '>' + items.map(it => {
    const v = it.value;
    const tone = ["pass", "fail", "warn", "invalid"].includes(String(it.tone)) ? String(it.tone) : "neutral";
    const shown = typeof v === "number" ? fmtExact(v) : typeof v === "string" && v.trim() ? v : "—";
    const count = typeof v === "number" && Number.isFinite(v) && Number.isInteger(v) && Math.abs(v) < 1e9 ? ' data-av-count="' + v + '"' : "";
    const isText = typeof v === "string" && shown.length > 7;
    // A note that is a sentence rather than a few words earns its figure a second column (see .av-fig--told).
    const told = text(it.note).length > 48;
    return '<div class="av-fig av-fig--' + tone + (told ? " av-fig--told" : "") + '"><dt class="av-fig-label">' + esc(text(it.label)) + '</dt><dd class="av-fig-value av-num' + (isText ? " is-text" : "") + '"' + count + '>' + esc(shown) + '</dd>' + (text(it.note) ? '<dd class="av-fig-note">' + inline(text(it.note)) + '</dd>' : "") + '</div>';
  }).join("") + '</dl>';
  return frame("figures", input, body);
}

// ------------------------------------------------------------------ ladder

export interface LadderRow { arm?: string; case?: string; k: number; n: number; invalid?: number; note?: string; cases?: number; interval?: null; unstated?: boolean }
export interface LadderInput extends FrameInput {
  rows?: LadderRow[];
  independent?: boolean;
  by?: "arm" | "case";
  case?: string;
  cases?: string[];
  arms?: string[];
  identical?: string[][];
  baseline?: string;
  sort?: "identity" | "rate";
  references?: Array<{ value: number; label: string }>;
  pairs?: CasePair[];
}

interface LRow { key: string; head: string; arm?: string; caseId?: string; t: Tally; note: string; trace: string; unstated: boolean; ticks: Array<{ rate: number; tip: string }> }

/** Case pairs as the views read them, as the checks accept them: a base and a different variant named by id, one pair
 * per variant (the first), with the label and note as text (a number as written, so it is drawn as that text would be). */
const pairsOf = (v: unknown): CasePair[] => (Array.isArray(v) ? v : []).filter((p): p is CasePair => isObject(p) && typeof p.base === "string" && typeof p.variant === "string" && p.base !== p.variant)
  .filter((p, i, all) => all.findIndex(q => q.variant === p.variant) === i)
  .map(p => ({ base: p.base, variant: p.variant, label: text(p.label), ...(text(p.note) ? { note: text(p.note) } : {}) }));
/** The note a pair gives its variant, drawn beside the variant's name. */
const pairNote = (pairs: CasePair[], c: string): string => pairs.find(p => p.variant === c)?.note || "";

export function ladder(input: LadderInput, ctx: RenderContext): string {
  const data = trialOf(ctx);
  const identical = (Array.isArray(input.identical) ? input.identical : []).map(strings).filter(g => g.length > 1);
  const baseline = text(input.baseline);
  const pairs = pairsOf(input.pairs);
  const rows: LRow[] = [];
  const skipped: string[] = [];
  let scopeNotes = "";
  if (Array.isArray(input.rows)) {
    input.rows.forEach((r, i) => {
      if (!isObject(r)) { skipped.push("row " + (i + 1)); return; }
      const k = r.k, n = r.n;
      if (!validCount(k, n)) { skipped.push("row " + (i + 1) + " (" + (isNum(k) ? k : "?") + " of " + (isNum(n) ? n : "?") + ")"); return; }
      const inv = isNum(r.invalid) && r.invalid > 0 ? Math.floor(r.invalid) : 0;
      const arm = typeof r.arm === "string" && r.arm ? r.arm : undefined;
      const caseId = typeof r.case === "string" && r.case ? r.case : undefined;
      const perCase = arm && data ? armCases(data, arm) : null;
      const pooling = r.interval === null || r.unstated === true ? null : countPooling(perCase ? perCase.values() : null, r.cases, input.independent);
      const t: Tally = { pass: k, fail: n - k, invalid: inv, runs: n + inv, valid: n, rate: n ? k / n : null, interval: pooling === 0 ? wilson(k, n) : null, cases: pooling && pooling > 1 ? pooling : 1, over: pooling && pooling > 1 ? casesWords(pooling, false) : "" };
      const head = arm ? ctx.arms.tag(arm) : caseId ? caseTag(ctx, caseId, pairs) : '<span class="av-case-name">Row ' + (i + 1) + '</span>';
      rows.push({ key: "r" + i, head, arm, caseId, t, note: text(r.note) || (arm ? text(ctx.arms.note(arm)) : caseId ? pairNote(pairs, caseId) : ""), trace: arm || caseId ? traceRuns({ arm, case: caseId }, (arm ? ctx.arms.label(arm) : "") + (caseId ? (arm ? " on " : "") + caseName(ctx, caseId) : "")) : "", unstated: pooling === null, ticks: [] });
    });
  } else if (data) {
    const sc = viewScope("ladder", input, trialAxes(data), { arms: input.arms, cases: typeof input.case === "string" && input.case ? [input.case] : input.cases });
    if (sc.refusal) return sc.refusal;
    scopeNotes = sc.notes;
    const armList = sc.arms.ids, caseFilter = sc.cases;
    const caseTicks = (runs: TrialRun[]) => {
      const by = new Map<string, TrialRun[]>();
      for (const r of runs) { const l = by.get(r.scenario) || []; l.push(r); by.set(r.scenario, l); }
      if (by.size < 2) return [];
      return [...by].map(([c, rs]) => ({ c, t: tally(rs) })).filter(x => x.t.valid > 0).map(x => ({ rate: x.t.rate as number, tip: caseName(ctx, x.c) + ": " + x.t.pass + " of " + x.t.valid + " passed" }));
    };
    if (input.by === "case") {
      for (const c of pairedOrder(sc.caseSel.ids, pairs)) {
        const runs = runsOf(ctx, armList, [c]);
        rows.push({ key: "c-" + c, head: caseTag(ctx, c, pairs), caseId: c, t: tally(runs), note: pairNote(pairs, c), trace: traceRuns({ arm: sc.arms.asked ? armList : undefined, case: c }, caseName(ctx, c)), unstated: false, ticks: [] });
      }
    } else {
      for (const a of armList) {
        const runs = runsOf(ctx, [a], caseFilter);
        const t = caseFilter ? tally(runs) : armTally(data, a);
        rows.push({ key: "a-" + a, head: ctx.arms.tag(a), arm: a, t, note: text(ctx.arms.note(a)), trace: traceRuns({ arm: a, case: caseFilter ?? undefined }, ctx.arms.label(a) + (caseFilter?.length === 1 ? " on " + caseName(ctx, caseFilter[0]) : caseFilter ? " on " + caseFilter.length + " cases" : "")), unstated: false, ticks: t.interval ? [] : caseTicks(runs) });
      }
    }
  } else return frame("ladder", input, empty("This view needs rows of counts, or the trial's data."));
  if (input.sort === "rate") rows.sort((a, b) => (b.t.rate ?? -1) - (a.t.rate ?? -1));
  if (!rows.length) return frame("ladder", input, empty("There is nothing to draw: no rows had usable counts." + (skipped.length ? " Left out: " + skipped.join(", ") + "." : "")));

  const s = scale(0, 1);
  const refs = (Array.isArray(input.references) ? input.references : []).filter(r => isObject(r) && isNum(r.value) && text(r.label));
  const baseRow = baseline ? rows.find(r => r.arm === baseline) : undefined;
  const bands = identical.map(g => rows.filter(r => r.arm && g.includes(r.arm) && r.t.rate !== null).map(r => r.t.rate as number)).filter(v => v.length > 1).map(v => [Math.min(...v), Math.max(...v)] as [number, number]);
  const anyPooled = rows.some(r => !r.t.interval && r.t.cases > 1), anyTicks = rows.some(r => r.ticks.length), anyUnstated = rows.some(r => r.unstated && r.t.valid);
  const trackExtras = bands.map(b => '<span class="av-band" style="left:' + (s.at(b[0]) * 100).toFixed(3) + '%;width:' + (Math.max(0.002, s.at(b[1]) - s.at(b[0])) * 100).toFixed(3) + '%"></span>').join("") +
    (baseRow && baseRow.t.rate !== null ? refLine(s, baseRow.t.rate, "Baseline " + ctx.arms.label(baseline) + ": " + fmtPct(baseRow.t.rate), "av-ref--base") : "") +
    refs.map(r => refLine(s, r.value, r.label + ": " + fmtPct(r.value), "av-ref--author")).join("");
  const rowHtml = rows.map(r => {
    const pooled = !r.t.interval && r.t.cases > 1;
    const idg = r.arm ? identicalIndex(identical, r.arm) : -1;
    const isBase = !!r.arm && r.arm === baseline;
    const mark = r.arm ? ctx.arms.glyph(r.arm) : '<i class="av-dot"></i>';
    const ticks = r.ticks.map(tk => '<span class="av-casetick" style="left:' + (s.at(tk.rate) * 100).toFixed(3) + '%"' + tipAttr(tk.tip) + '></span>').join("");
    const track = r.t.valid ? trackExtras + ticks + intervalMark(s, { lo: r.t.interval?.[0], hi: r.t.interval?.[1], est: r.t.rate, mark, hollow: pooled, style: r.arm ? "--c:" + ctx.arms.color(r.arm) : "" }) : trackExtras + '<span class="av-track-empty">no valid runs</span>';
    const label = (r.arm ? ctx.arms.label(r.arm) : r.caseId ? caseName(ctx, r.caseId) : "Row") + ": " + tallyWords(r.t);
    return '<div class="av-lrow' + (isBase ? " is-baseline" : "") + (r.trace ? " is-traceable" : "") + '"' + (r.arm ? ' data-arm="' + esc(r.arm) + '"' : "") + (r.trace ? r.trace + ' role="button" tabindex="0" aria-label="' + esc(label + ". Open the runs behind it.") + '"' : "") + '>' +
      '<div class="av-lrow-label">' + r.head + (isBase ? '<span class="av-flag av-flag--base"' + tipAttr("The reference the other arms are compared with") + '>baseline</span>' : "") + (idg >= 0 ? '<span class="av-flag av-flag--ident"' + tipAttr("Received identical material to " + listWords(identical[idg].filter(x => x !== r.arm).map(x => ctx.arms.label(x))) + ": the gap between them is chance") + '>identical copy</span>' : "") + (r.note ? '<span class="av-lrow-note">' + inline(r.note) + '</span>' : "") + '</div>' +
      '<div class="av-lrow-track av-track" dir="ltr">' + track + '</div>' +
      '<div class="av-lrow-value">' + rateCell(r.t) + '</div></div>';
  }).join("");
  const legend = [
    '<span class="av-lg"><i class="av-lg-iv"></i>95% interval</span>',
    anyPooled ? '<span class="av-lg"><i class="av-lg-ring"></i>pooled over cases: counts, no interval</span>' : "",
    anyTicks ? '<span class="av-lg"><i class="av-lg-tick"></i>each case’s own rate</span>' : "",
    baseRow ? '<span class="av-lg"><i class="av-lg-base"></i>baseline rate</span>' : "",
    bands.length ? '<span class="av-lg"><i class="av-lg-band"></i>spread between identical copies (chance alone)</span>' : "",
    refs.length ? '<span class="av-lg"><i class="av-lg-ref"></i>reference</span>' : "",
    input.sort === "rate" ? '<span class="av-lg av-lg--note">' + icon("sort") + 'sorted by rate</span>' : "",
  ].filter(Boolean).join("");
  const notes = [
    anyPooled ? "Runs repeat their case rather than sample new cases, so a rate pooled over several cases has no honest interval; its counts are shown instead" + (anyTicks ? ", with a tick at each case’s own rate" : "") + "." : "",
    anyUnstated ? "Rows without an interval do not say how their runs were sampled, so none is drawn." : "",
    skipped.length ? "Left out for unusable counts: " + skipped.join(", ") + "." : "",
  ].filter(Boolean);
  const table = dataTable("Pass rates", ["Row", { label: "Passed", numeric: true }, { label: "Valid", numeric: true }, { label: "Invalid", numeric: true }, { label: "Rate", numeric: true }, "95% interval", "Note"],
    rows.map(r => [r.arm ? ctx.arms.label(r.arm) : r.caseId ? caseName(ctx, r.caseId) : "Row", r.t.pass, r.t.valid, r.t.invalid, r.t.valid ? fmtPct(r.t.rate) : "", r.t.interval ? pctRange(r.t.interval) : r.t.cases > 1 ? "none: pooled over " + r.t.over : "", r.note || (r.arm === baseline ? "baseline" : "")]), { hidden: true });
  const body = '<div class="av-chart av-ladder" style="' + gridStyle(s, percentTicks, [0.5]) + '" data-av-reveal>' + '<div class="av-chart-head" aria-hidden="true"><span>' + (input.by === "case" ? "Case" : rows.some(r => r.arm) ? "Arm" : "") + '</span><span class="av-chart-head-track">Pass rate</span><span class="av-chart-head-value">Passed of valid</span></div>' +
    rowHtml + '<div class="av-lrow av-lrow--axis" aria-hidden="true"><span></span>' + axisRow(s, percentTicks, pctLabel) + '<span></span></div></div>' +
    '<div class="av-legend">' + legend + '</div>' + (notes.length ? '<p class="av-chart-note">' + notes.map(esc).join(" ") + '</p>' : "") + scopeNotes + table;
  return frame("ladder", input, body);
}

// ------------------------------------------------------------------ tapestry

export interface CaseGroup { label: string | number; cases: string[]; note?: string | number }
export interface TapestryInput extends FrameInput { arms?: string[]; cases?: string[]; transpose?: boolean; groups?: CaseGroup[]; pairs?: CasePair[] }

/** Cases in reading order: each variant right after its base. */

function runDot(ctx: RenderContext, r: TrialRun): string {
  const i = ctx.runIndex.get(r), o = outcomeOf(r);
  const rep = typeof r.repeat === "number" ? " repeat " + r.repeat : "";
  // A failed or invalid mark says why, as the ledger does; a pass needs no reason.
  const why = o === "pass" ? "" : failureCause(r, scenarioOf(ctx.trial, r.scenario)).text;
  const words = outcomeLabel[o] + (why ? ": " + clip(why, 160) : "");
  return '<button type="button" class="av-rd av-rd--' + o + '" data-av-run="' + i + '" data-arm="' + esc(r.arm) + '" tabindex="-1" aria-label="' + esc(ctx.arms.label(r.arm) + " on " + caseName(ctx, r.scenario) + rep + ": " + words) + '"' + tipAttr(ctx.arms.label(r.arm) + " · " + caseName(ctx, r.scenario) + (rep ? " ·" + rep : "") + " · " + words) + '>' + outcomeMark(o) + '</button>';
}

/** A grid cell's count: passed of valid with invalid runs beside, or words saying there was no valid run. */
function tapCount(t: Tally, interval: boolean): string {
  const counted = t.valid ? fmtInt(t.pass) + "/" + fmtInt(t.valid) : '<span aria-hidden="true">—</span><span class="av-sr">no valid runs</span>';
  const tip = interval && t.interval ? tipAttr(fmtInt(t.pass) + " of " + fmtInt(t.valid) + " valid runs passed · 95% interval " + pctRange(t.interval) + " (repeats of this one case)") : "";
  return '<span class="av-tcount av-num"' + tip + '>' + counted + (t.invalid ? '<span class="av-inv-count">+' + fmtInt(t.invalid) + '<span class="av-sr"> invalid</span></span>' : "") + '</span>';
}

export function tapestry(input: TapestryInput, ctx: RenderContext): string {
  const data = trialOf(ctx);
  if (!data) return frame("tapestry", input, empty("This view needs the trial's runs."));
  const sc = viewScope("tapestry", input, trialAxes(data), { arms: input.arms, cases: input.cases });
  if (sc.refusal) return sc.refusal;
  const pairs = pairsOf(input.pairs);
  const armList = sc.arms.ids;
  const caseList = pairedOrder(sc.caseSel.ids, pairs);
  const cell = new Map<string, TrialRun[]>();
  for (const r of ctx.runs) { if (!r) continue; const k = r.scenario + "\u0000" + r.arm; const l = cell.get(k) || []; l.push(r); cell.set(k, l); }
  for (const l of cell.values()) l.sort((a, b) => (a.repeat ?? 0) - (b.repeat ?? 0));
  const groups = (Array.isArray(input.groups) ? input.groups : []).filter(g => isObject(g) && text(g.label)).map(g => ({ label: text(g.label), note: text(g.note), cases: pairedOrder(strings(g.cases).filter(c => caseList.includes(c)), pairs) })).filter(g => g.cases.length);
  const grouped = new Set(groups.flatMap(g => g.cases));
  const rest = caseList.filter(c => !grouped.has(c));
  const sets = groups.length ? [...groups, ...(rest.length ? [{ label: "In no group", note: "", cases: rest }] : [])] : [{ label: "", note: "", cases: caseList }];
  // Named case groups need rows of cases, so they win over any direction. Otherwise the author's choice holds, and
  // without one many arms over few cases read better with arms down the side.
  const transpose = !groups.length && (typeof input.transpose === "boolean" ? input.transpose : armList.length > 8 && caseList.length < armList.length);
  const cols = transpose ? caseList : armList;
  // A pair's note (often the added turn itself) rides on the case's header as a hover card, keeping the header its name.
  const noteOf = (c: string) => pairNote(pairs, c) ? tipAttr(caseName(ctx, c) + ": " + pairNote(pairs, c)) : "";
  const cellHtml = (c: string, a: string) => {
    const runs = cell.get(c + "\u0000" + a) || [];
    if (!runs.length) return '<div class="av-tcell is-empty" role="gridcell"><span class="av-muted" aria-hidden="true">—</span><span class="av-sr">not run</span></div>';
    return '<div class="av-tcell" role="gridcell" data-arm="' + esc(a) + '"><span class="av-tdots">' + runs.map(r => runDot(ctx, r)).join("") + '</span>' + tapCount(tally(runs), true) + '</div>';
  };
  const head = '<div class="av-trow av-trow--head" role="row"><div class="av-thead-corner" role="columnheader">' + (transpose ? "Arm" : "Case") + '</div>' + cols.map(x => '<div class="av-thead" role="columnheader"' + (transpose ? noteOf(x) : "") + '>' + (transpose ? caseTag(ctx, x, pairs) : ctx.arms.tag(x)) + '</div>').join("") + '</div>';
  let body = "";
  if (transpose) {
    body = armList.map(a => '<div class="av-trow" role="row" data-arm="' + esc(a) + '"><div class="av-tlabel" role="rowheader">' + ctx.arms.tag(a) + '</div>' + caseList.map(c => cellHtml(c, a)).join("") + '</div>').join("");
  } else {
    body = sets.map(set => (set.label ? '<div class="av-trow av-trow--group" role="row"><div class="av-tgroup" role="rowheader">' + inline(set.label) + (set.note ? '<span class="av-tgroup-note">' + inline(set.note) + '</span>' : "") + '</div></div>' : "") +
      set.cases.map(c => '<div class="av-trow' + (pairs.some(p => p.variant === c) ? " is-variant" : "") + '" role="row"><div class="av-tlabel" role="rowheader"' + noteOf(c) + '>' + caseTag(ctx, c, pairs) + '</div>' + armList.map(a => cellHtml(c, a)).join("") + '</div>').join("")).join("");
  }
  const totals = '<div class="av-trow av-trow--total" role="row"><div class="av-tlabel" role="rowheader">All ' + (transpose ? "arms" : "cases") + '</div>' + (transpose ? caseList.map(c => '<div class="av-tcell av-tcell--total" role="gridcell">' + tapCount(tally(runsOf(ctx, armList, [c])), false) + '</div>') : armList.map(a => '<div class="av-tcell av-tcell--total" role="gridcell" data-arm="' + esc(a) + '">' + tapCount(tally(runsOf(ctx, [a], caseList)), false) + '</div>')).join("") + '</div>';
  const legend = '<div class="av-legend"><span class="av-lg">' + outcomeMark("pass") + 'passed</span><span class="av-lg">' + outcomeMark("fail") + 'failed</span><span class="av-lg">' + outcomeMark("invalid") + 'invalid: no result</span><span class="av-lg av-lg--note">passed / valid in each cell, invalid runs beside (+n); a cell’s 95% interval is on its count, and totals pool cases or arms, so they carry none</span></div>';
  return frame("tapestry", input, '<div class="av-tap-scroll" tabindex="0" role="region" aria-label="Every run"><div class="av-tap" role="grid" data-av-roving style="--cols:' + cols.length + '" aria-label="Runs by ' + (transpose ? "arm and case" : "case and arm") + '">' + head + body + totals + '</div></div>' + legend + sc.notes);
}

// ------------------------------------------------------------------ checks

export interface ChecksInput extends FrameInput { arms?: string[]; checks?: string[]; cases?: string[]; by?: "case" | "check"; pairs?: CasePair[]; required?: boolean }

function shareCell(k: number, n: number, tone: "pass" | "accent", trace: string): string {
  if (!n) return '<td class="av-sc is-empty"><span class="av-muted">—</span></td>';
  return '<td class="av-sc"><button type="button" class="av-cellbtn av-sc-btn"' + trace + '><span class="av-sc-pct av-num">' + fmtPct(k / n) + '</span>' + meter(k, n, tone) + '<span class="av-sc-kn">' + kn(k, n) + '</span></button></td>';
}

/** A required check's chip. Required in every case in view it says so; required in only some, it says in how many of
 * them, since the pooled row counts every case's runs and the check decides only some. The words may wrap, so a
 * narrow table keeps the check's name column narrow. */
function requiredFlag(some: number, all: number): string {
  const every = some >= all;
  return '<span class="av-flag av-flag--req' + (every ? "" : " av-flag--some") + '"' + tipAttr(every ? "Required in every case: decides the pass there" : "Required in " + fmtInt(some) + " of " + plural(all, "case") + ": decides the pass there, and is only recorded in the others") + '>' + (every ? "required" : "required in " + fmtInt(some) + " of " + plural(all, "case")) + '</span>';
}

export function checks(input: ChecksInput, ctx: RenderContext): string {
  const data = trialOf(ctx);
  if (!data) return frame("checks", input, empty("This view needs the trial's runs."));
  const sc = viewScope("checks", input, trialAxes(data), { arms: input.arms, cases: input.cases });
  if (sc.refusal) return sc.refusal;
  const armList = sc.arms.ids, caseFilter = sc.cases;
  const names = strings(input.checks);
  const pairs = pairsOf(input.pairs);
  const head = '<thead><tr><th scope="col">' + "Check" + '</th>' + armList.map(a => '<th scope="col" class="av-sc-head" data-arm="' + esc(a) + '">' + ctx.arms.tag(a, { id: false }) + '</th>').join("") + '</tr></thead>';
  // Cases that require different checks are read case by case unless the author asks for one table by check.
  const reqSets = uniq((data.plan?.scenarios || []).filter(s => isObject(s) && (!caseFilter || caseFilter.includes(String(s.name))) && Array.isArray(s.required) && s.required.length).map(s => JSON.stringify(strings(s.required).slice().sort())));
  if (input.by === "case" || input.required === false || (input.by !== "check" && reqSets.length > 1)) {
    const cs = pairedOrder(sc.caseSel.ids, pairs);
    const parts = cs.map(c => {
      const cc = caseChecks(data, c, armList);
      const req = input.required === false ? [] : cc.required.filter(r => !names.length || names.includes(r.name));
      const meas = cc.measures.filter(m => !names.length || names.includes(m.name));
      if (!req.length && !meas.length && !(cc.judge && input.required !== false)) return "";
      const rows = [
        ...req.map(r => '<tr><th scope="row"><span class="av-checkname"><code>' + esc(r.name) + '</code><span class="av-flag av-flag--req">required</span></span></th>' + armList.map(a => shareCell(r.cells[a]?.k || 0, r.cells[a]?.n || 0, "pass", traceRuns({ arm: a, case: c }, ctx.arms.label(a) + " on " + caseName(ctx, c)))).join("") + '</tr>'),
        ...(cc.judge && input.required !== false ? ['<tr><th scope="row"><span class="av-checkname">' + icon("judge") + 'Judge said pass</span></th>' + armList.map(a => shareCell(cc.judge![a]?.k || 0, cc.judge![a]?.n || 0, "pass", traceRuns({ arm: a, case: c }, ctx.arms.label(a) + " on " + caseName(ctx, c)))).join("") + '</tr>'] : []),
        ...meas.map(m => '<tr class="is-measure"><th scope="row"><span class="av-checkname"><code>' + esc(m.name) + '</code><span class="av-flag">recorded</span></span></th>' + armList.map(a => {
          const x = m.cells[a];
          if (!x || !x.n) return '<td class="av-sc is-empty"><span class="av-muted">—</span></td>';
          if (m.kind === "boolean") return shareCell(x.k, x.n, "accent", traceRuns({ arm: a, case: c }, ctx.arms.label(a) + " on " + caseName(ctx, c)));
          return '<td class="av-sc"><span class="av-sc-pct av-num">' + fmtNum(x.median) + '</span><span class="av-sc-kn av-muted">median of ' + fmtInt(x.n) + (x.min !== null && x.max !== null && x.min !== x.max ? " · " + fmtNum(x.min) + "–" + fmtNum(x.max) : "") + '</span></td>';
        }).join("") + '</tr>'),
      ];
      return '<tbody><tr class="av-group-row"><th scope="rowgroup" colspan="' + (armList.length + 1) + '">' + caseTag(ctx, c, pairs) + '</th></tr>' + rows.join("") + '</tbody>';
    }).filter(Boolean);
    if (!parts.length) return frame("checks", input, empty(input.required === false ? "No case recorded measures besides its required checks." : "No checks were recorded.") + sc.notes);
    return frame("checks", input, sc.notes + '<div class="av-table-wrap" tabindex="0" role="region" aria-label="Checks by case"><table class="av-table av-table--checks2">' + head + parts.join("") + '</table></div>' + '<p class="av-chart-note">Each cell is the share of valid runs in which the check held, or for a number its median over valid runs. Required checks decide a pass; recorded measures never do.</p>');
  }
  const scoped = caseFilter ? { ...data, runs: data.runs.filter(r => caseFilter.includes(r.scenario)) } : data;
  const rows = checkTable(scoped, armList).filter(r => !names.length || names.includes(r.name));
  const judgeRuns = (a: string) => runsOf(ctx, [a], caseFilter).filter(r => r.passed !== null && (r.judge?.verdict === "pass" || r.judge?.verdict === "fail"));
  const hasJudge = armList.some(a => judgeRuns(a).length > 0);
  if (!rows.length && !hasJudge) return frame("checks", input, empty("No pass-or-fail checks were recorded.") + sc.notes);
  // A required check's runs are those of the cases that require it, within the cases this view names.
  const caseOf = (r: typeof rows[number]) => { const req = caseFilter ? r.requiredIn.filter(c => caseFilter.includes(c)) : r.requiredIn; return req.length ? req : caseFilter ?? undefined; };
  const req = rows.filter(r => r.required), meas = rows.filter(r => !r.required);
  const rowHtml = (r: typeof rows[number]) => '<tr' + (r.required ? "" : ' class="is-measure"') + '><th scope="row"><span class="av-checkname"><code>' + esc(r.name) + '</code>' + (r.required ? requiredFlag(r.requiredIn.filter(c => !caseFilter || caseFilter.includes(c)).length, sc.caseSel.ids.length) : '<span class="av-flag"' + tipAttr("Recorded, never decides a pass") + '>recorded</span>') + '</span></th>' +
    armList.map(a => shareCell(r.cells[a]?.k || 0, r.cells[a]?.n || 0, r.required ? "pass" : "accent", traceRuns({ arm: a, case: caseOf(r) }, ctx.arms.label(a) + ": " + r.name))).join("") + '</tr>';
  const judgeRow = hasJudge ? '<tr><th scope="row"><span class="av-checkname">' + icon("judge") + 'Judge said pass</span></th>' + armList.map(a => { const js = judgeRuns(a); return shareCell(js.filter(r => r.judge?.verdict === "pass").length, js.length, "pass", traceRuns({ arm: a, case: caseFilter ?? undefined }, ctx.arms.label(a) + ": judge")); }).join("") + '</tr>' : "";
  const body = sc.notes + '<div class="av-table-wrap" tabindex="0" role="region" aria-label="Checks"><table class="av-table av-table--checks2">' + head +
    (req.length || judgeRow ? '<tbody><tr class="av-group-row"><th scope="rowgroup" colspan="' + (armList.length + 1) + '">Decide a pass</th></tr>' + req.map(rowHtml).join("") + judgeRow + '</tbody>' : "") +
    (meas.length ? '<tbody><tr class="av-group-row"><th scope="rowgroup" colspan="' + (armList.length + 1) + '">Recorded only: never decide a pass</th></tr>' + meas.map(rowHtml).join("") + '</tbody>' : "") + '</table></div>';
  return frame("checks", input, body);
}

// ------------------------------------------------------------------ pairwise

export interface PairwiseInput extends FrameInput { pair?: string }

/** One pairwise row's counts as recorded: each a whole count, or missing (drawn as missing, counted as none). Decisive
 * pairs are the pairs either arm won, the definition the comparison model counts; the total is the recorded number of
 * pairs when it covers its parts, else the parts' sum. */
interface PairCounts { a: number; b: number; tie: number; inconsistent: number; invalid: number; decisive: number; total: number; unaccounted: number; missing: string[] }
const PAIR_FIELDS = [["a", "a_wins"], ["b", "b_wins"], ["tie", "tie"], ["inconsistent", "inconsistent"], ["invalid", "invalid"]] as const;
function pairCounts(st: unknown): PairCounts {
  const rec = isObject(st) ? st : {};
  const whole = (v: unknown) => typeof v === "number" && Number.isInteger(v) && v >= 0 ? v : null;
  const got = Object.fromEntries(PAIR_FIELDS.map(([k, f]) => [k, whole(rec[f])])) as Record<typeof PAIR_FIELDS[number][0], number | null>;
  const c = { a: got.a ?? 0, b: got.b ?? 0, tie: got.tie ?? 0, inconsistent: got.inconsistent ?? 0, invalid: got.invalid ?? 0 };
  const sum = c.a + c.b + c.tie + c.inconsistent + c.invalid, recorded = whole(rec.pairs);
  const total = recorded !== null && recorded >= sum ? recorded : sum;
  return { ...c, decisive: c.a + c.b, total, unaccounted: total - sum, missing: PAIR_FIELDS.filter(([k]) => got[k] === null).map(([, f]) => f) };
}
const countText = (c: PairCounts, field: string, n: number) => c.missing.includes(field) ? '<span class="av-muted" aria-hidden="true">—</span><span class="av-sr">not recorded</span>' : fmtInt(n);

/** A bar of every pair on one scale: the first arm's wins from the left, the second's from the right, ties,
 * inconsistent and invalid pairs between them. Its length is its pairs over the most pairs of any row. */
function tug(ctx: RenderContext, a: string, b: string, c: PairCounts, most: number, trace = "", where = ""): string {
  const w = (x: number) => c.total ? (x / c.total * 100).toFixed(3) + "%" : "0%";
  // Each part says which pair and which case it counts, and its share of the pairs: a tip read alone still makes sense.
  const of = " of " + plural(c.total, "pair") + (where ? " on " + where : "") + " (" + ctx.arms.label(a) + " vs " + ctx.arms.label(b) + ")";
  const seg = (cls: string, n: number, tip: string, style = "") => '<span class="' + cls + '" style="width:' + w(n) + style + '"' + tipAttr(tip + of) + '>' + (n ? '<b class="av-num">' + fmtInt(n) + '</b>' : "") + '</span>';
  return '<div class="av-tug" style="width:' + (most ? c.total / most * 100 : 0).toFixed(3) + '%" dir="ltr"' + (trace || ' aria-hidden="true"') + '>' +
    seg("av-tug-a", c.a, ctx.arms.label(a) + " won " + c.a, ";--c:" + ctx.arms.color(a)) + seg("av-tug-tie", c.tie, "Ties: " + c.tie) +
    seg("av-tug-inc", c.inconsistent, "Inconsistent: judged differently in the two orders: " + c.inconsistent) + seg("av-tug-inv", c.invalid, "Invalid: no valid judgment: " + c.invalid) +
    seg("av-tug-b", c.b, ctx.arms.label(b) + " won " + c.b, ";--c:" + ctx.arms.color(b)) + '</div>';
}

export function pairwise(input: PairwiseInput, ctx: RenderContext): string {
  const data = trialOf(ctx);
  // Only the judgments the checks accept are drawn (wellFormedPairs); the rest are counted, never drawn.
  const valid = data ? wellFormedPairs(data) : [];
  const recorded = data && isObject(data.pairwise) ? Object.keys(data.pairwise).filter(k => !k.startsWith("$")).length : 0;
  const refused = recorded - valid.length;
  const keys = typeof input.pair === "string" && input.pair ? valid.filter(([k]) => k === input.pair) : valid;
  const refusedNote = refused > 0 ? '<p class="av-chart-note">' + plural(refused, "pairwise record") + ' the checks refuse ' + (refused === 1 ? "is" : "are") + ' not drawn.</p>' : "";
  if (!keys.length) return frame("pairwise", input, empty(typeof input.pair === "string" && input.pair ? "No pairwise judgments are recorded under " + input.pair + "." : "No pairwise judgments were recorded.") + refusedNote);
  const one = trialAxes(data!).cases.length === 1;
  const s = scale(0, 1);
  const parts = keys.map(([, raw]) => {
    const p = raw as { arms: [string, string]; judge?: unknown; overall: unknown; scenarios: Record<string, unknown> };
    const [a, b] = p.arms;
    const la = ctx.arms.label(a), lb = ctx.arms.label(b);
    const o = pairCounts(p.overall);
    const judge = isObject(p.judge) ? [p.judge.executor, p.judge.model, p.judge.effort ? text(p.judge.effort) + " effort" : ""].map(text).filter(Boolean).join(" · ") : "";
    const scen = Object.keys(p.scenarios).filter(k => !k.startsWith("$")).map(c => ({ c, st: pairCounts(p.scenarios[c]) }));
    const most = Math.max(o.total, ...scen.map(x => x.st.total));
    // The overall rate pools its cases' pairs: repeats of a case are not new cases, so pooled over several it carries no
    // interval; with no cases recorded, nothing says how its pairs were sampled, unless the trial ran one case.
    const pooled = scen.length ? pooledCases(scen.map(x => x.st.decisive), true) : one ? 0 : null;
    const rate = o.decisive ? o.a / o.decisive : null;
    const iv = rate !== null && pooled === 0 ? wilson(o.a, o.decisive) : null;
    const over = scen.length ? casesWords(...caseSplit(scen.filter(x => x.st.decisive).map(x => x.c))) : "";
    const verdictLine = rate === null ? "Neither arm won a pair in both orders, so there is no win rate."
      : iv ? (iv[0] > 0.5 ? la + " won more decisive pairs than chance would give: its 95% interval lies above 50%." : iv[1] < 0.5 ? lb + " won more decisive pairs than chance would give: " + la + "’s 95% interval lies below 50%." : "The 95% interval includes 50%: these judgments cannot tell the two apart.")
      : pooled ? "These pairs repeat their " + fmtInt(pooled) + " cases rather than sample new ones, so no interval says whether the gap is chance; each case’s own interval is below."
      : "The record does not say which cases its pairs came from, so no interval is drawn.";
    const rateSub = rate === null ? "" : fmtInt(o.a) + " of " + fmtInt(o.decisive) + " decisive" + (iv ? " · 95% " + pctRange(iv) : pooled ? " · pooled over " + over + ", no interval" : " · no interval");
    const caseRows = scen.map(({ c, st }) => {
      const civ = st.decisive ? wilson(st.a, st.decisive) : null;
      return '<div class="av-pw-case"><div class="av-pw-case-label">' + caseTag(ctx, c) + '</div>' + tug(ctx, a, b, st, most, traceRuns({ arm: [a, b], case: c }, la + " and " + lb + " on " + caseName(ctx, c)), caseName(ctx, c)) +
        '<div class="av-pw-case-extra av-num"><span>' + (st.decisive ? fmtInt(st.a) + " of " + fmtInt(st.decisive) + " decisive" + (civ ? ' · <span class="av-ci">' + pctRange(civ) + '</span>' : "") : "no decisive pair") + '</span>' + (st.inconsistent ? '<span' + tipAttr("Judged differently in the two orders") + '>' + fmtInt(st.inconsistent) + ' inconsistent</span>' : "") + (st.invalid ? '<span class="av-inv-count">' + fmtInt(st.invalid) + ' invalid</span>' : "") + (st.missing.length ? '<span>' + esc(listWords(st.missing)) + ' not recorded</span>' : "") + '</div></div>';
    }).join("");
    const row = (label: string, c: PairCounts, civ: [number, number] | null, ivText: string) => [label, c.missing.includes("a_wins") ? null : c.a, c.missing.includes("tie") ? null : c.tie, c.missing.includes("b_wins") ? null : c.b, c.missing.includes("inconsistent") ? null : c.inconsistent, c.missing.includes("invalid") ? null : c.invalid, c.total, c.decisive, c.decisive ? fmtPct(c.a / c.decisive) : "", civ ? pctRange(civ) : ivText];
    const table = dataTable("Pairwise judgments: " + la + " against " + lb, ["Cases", { label: la + " won", numeric: true }, { label: "Tied", numeric: true }, { label: lb + " won", numeric: true }, { label: "Inconsistent", numeric: true }, { label: "Invalid", numeric: true }, { label: "Pairs", numeric: true }, { label: "Decisive", numeric: true }, { label: la + "’s win rate", numeric: true }, "95% interval"],
      [row(over ? "All cases (" + over + ")" : "All pairs", o, iv, pooled ? "none: pooled over " + over : "none"), ...scen.map(({ c, st }) => row(caseName(ctx, c), st, st.decisive ? wilson(st.a, st.decisive) : null, ""))], { hidden: true });
    return '<div class="av-pw">' +
      '<div class="av-pw-head"><span class="av-pw-side">' + ctx.arms.tag(a) + '</span><span class="av-pw-vs">vs</span><span class="av-pw-side av-pw-side--b">' + ctx.arms.tag(b) + '</span>' + (judge ? '<span class="av-pw-judge">' + icon("judge") + esc(judge) + '</span>' : "") + '</div>' +
      '<div class="av-pw-overall">' + tug(ctx, a, b, o, most, "", over ? "all cases" : "") + '<div class="av-pw-counts av-num"><span><b>' + countText(o, "a_wins", o.a) + '</b> ' + esc(la) + ' won</span><span><b>' + countText(o, "tie", o.tie) + '</b> tied</span><span><b>' + countText(o, "b_wins", o.b) + '</b> ' + esc(lb) + ' won</span><span class="av-muted"><b>' + countText(o, "inconsistent", o.inconsistent) + '</b> inconsistent · <b>' + countText(o, "invalid", o.invalid) + '</b> invalid · ' + plural(o.total, "pair") + (o.unaccounted ? " (" + fmtInt(o.unaccounted) + " not in any count)" : "") + '</span></div></div>' +
      '<div class="av-pw-rate"><p class="av-pw-rate-label">' + esc(la) + '’s win rate over decisive pairs</p><div class="av-pw-rate-track av-track" dir="ltr" aria-hidden="true" style="' + gridStyle(s, percentTicks, [0.5]) + '">' + refLine(s, 0.5, "50%: no preference", "av-ref--even") + (rate !== null ? intervalMark(s, { lo: iv?.[0], hi: iv?.[1], est: rate, mark: ctx.arms.glyph(a), hollow: !iv, style: "--c:" + ctx.arms.color(a) }) : "") + '</div>' + axisRow(s, percentTicks, pctLabel) +
      '<p class="av-pw-rate-value"><b class="av-num">' + (rate !== null ? fmtPct(rate) : "—") + '</b> ' + (rateSub ? '<span class="av-muted">' + esc(rateSub) + '</span>' : "") + '</p><p class="av-pw-verdict">' + esc(verdictLine) + '</p></div>' +
      (caseRows ? '<div class="av-pw-cases"><p class="av-dim-title">By case</p>' + caseRows + '</div>' : "") + table + '</div>';
  }).join("");
  return frame("pairwise", input, parts + '<div class="av-legend"><span class="av-lg"><i class="av-lg-tug av-lg-tug--tie"></i>tied</span><span class="av-lg"><i class="av-lg-tug av-lg-tug--inc"></i>inconsistent: judged differently in the two orders</span><span class="av-lg"><i class="av-lg-tug av-lg-tug--inv"></i>invalid: no valid judgment</span><span class="av-lg av-lg--note">bar length: pairs, on one scale</span></div>' + refusedNote);
}

// ------------------------------------------------------------------ cost

export interface CostInput extends FrameInput { measures?: string[]; arms?: string[] }

/** Axis labels: compact. */
const unitFmt = (unit: string) => unit === "seconds" ? fmtSeconds : unit === "usd" ? fmtUsd : fmtNum;
/** A recorded value or a statistic of recorded values: durations in minutes and seconds, everything else with every digit. */
const unitExact = (unit: string) => unit === "seconds" ? fmtSeconds : unit === "usd" ? (x: number) => (x < 0 ? "−$" : "$") + fmtExact(Math.abs(x)) : fmtExact;
/** The median of sorted recorded values; the mean of the middle two is taken at their precision, so it adds no float noise. */
function exactMedian(sorted: number[]): number {
  const m = sorted.length >> 1;
  return sorted.length % 2 ? sorted[m] : exactSum([sorted[m - 1] / 2, sorted[m] / 2]);
}

export function cost(input: CostInput, ctx: RenderContext): string {
  const data = trialOf(ctx);
  if (!data) return frame("cost", input, empty("This view needs the trial's runs."));
  const sc = viewScope("cost", input, trialAxes(data), { arms: input.arms });
  if (sc.refusal) return sc.refusal;
  const armList = sc.arms.ids;
  const names = strings(input.measures);
  const invalidRuns = runsOf(ctx, armList).filter(r => outcomeOf(r) === "invalid").length;
  const ms = costMeasures(data).filter(m => !names.length || names.includes(m.id));
  const none = "No usage or time was recorded for valid runs." + (invalidRuns ? " " + plural(invalidRuns, "invalid run") + (invalidRuns === 1 ? " is" : " are") + " left out of every measure, whatever " + (invalidRuns === 1 ? "it" : "they") + " recorded." : "");
  if (!ms.length) return frame("cost", input, empty(none) + sc.notes);
  const execOf = (a: string) => { const e = data.plan?.arms?.[a]; return isObject(e) && typeof e.executor === "string" ? e.executor : ""; };
  const execs = uniq(armList.map(execOf).filter(Boolean));
  const parts = ms.map(m => {
    const f = unitFmt(m.unit), x = unitExact(m.unit);
    const per = armList.map(a => {
      const all = runsOf(ctx, [a]), valid = all.filter(r => outcomeOf(r) !== "invalid");
      const runs = valid.map(r => ({ r, v: m.get(r) })).filter((y): y is { r: TrialRun; v: number } => isNum(y.v));
      return { a, runs, unreported: valid.length - runs.length, invalid: all.length - valid.length };
    });
    const vals = per.flatMap(p => p.runs.map(y => y.v));
    if (!vals.length) return "";
    const lo = Math.min(...vals), hi = Math.max(...vals);
    const useLog = lo > 0 && hi / lo > 40;
    const ticks = useLog ? logTicks(lo, hi, 6) : axisTicks(0, hi || 1, 4);
    const dLo = useLog ? Math.min(lo, ticks[0]) : 0, dHi = Math.max(hi, ticks[ticks.length - 1]);
    const at = useLog ? (v: number) => (Math.log(Math.max(v, dLo)) - Math.log(dLo)) / ((Math.log(dHi) - Math.log(dLo)) || 1) : (v: number) => (v - dLo) / ((dHi - dLo) || 1);
    const s = { lo: dLo, hi: dHi, at: (v: number) => Math.max(0, Math.min(1, at(v))) };
    // Valid runs that did not record this measure and invalid runs are each counted beside the arm, never plotted.
    const aside = (p: typeof per[number]) => [p.unreported ? fmtInt(p.unreported) + " not reported" : "", p.invalid ? fmtInt(p.invalid) + " invalid excluded" : ""].filter(Boolean).join(" · ");
    const rows = per.map(p => {
      const extra = aside(p);
      if (!p.runs.length) return '<div class="av-crow" data-arm="' + esc(p.a) + '"><div class="av-crow-label">' + ctx.arms.tag(p.a) + '</div><div class="av-crow-track av-track" dir="ltr"><span class="av-track-empty">not reported</span></div><div class="av-crow-value av-muted">—' + (extra ? '<span class="av-rate-sub av-num">' + esc(extra) + '</span>' : "") + '</div></div>';
      const sorted = p.runs.map(y => y.v).sort((u, v) => u - v);
      const med = exactMedian(sorted);
      const dots = p.runs.map(y => {
        const i = ctx.runIndex.get(y.r) ?? 0;
        const jitter = 18 + (parseInt(hash(String(i)), 36) % 64);
        const said = caseName(ctx, y.r.scenario) + (typeof y.r.repeat === "number" ? " repeat " + y.r.repeat : "") + ", " + outcomeLabel[outcomeOf(y.r)] + ": " + x(y.v);
        return '<button type="button" class="av-cdot av-cdot--' + outcomeOf(y.r) + '" style="left:' + (s.at(y.v) * 100).toFixed(3) + '%;top:' + jitter + '%;--c:' + ctx.arms.color(p.a) + '" data-av-run="' + i + '" tabindex="-1" aria-label="' + esc(ctx.arms.label(p.a) + " on " + said) + '"' + tipAttr(ctx.arms.label(p.a) + " on " + said) + '></button>';
      }).join("");
      return '<div class="av-crow" data-arm="' + esc(p.a) + '"><div class="av-crow-label">' + ctx.arms.tag(p.a) + '</div><div class="av-crow-track av-track" dir="ltr" data-av-roving>' + dots + '<span class="av-cmed" style="left:' + (s.at(med) * 100).toFixed(3) + '%;--c:' + ctx.arms.color(p.a) + '"' + tipAttr(ctx.arms.label(p.a) + ": median " + x(med) + " over " + plural(sorted.length, "run")) + '></span></div>' +
        '<div class="av-crow-value"><span class="av-rate"><span class="av-rate-main av-num"' + tipAttr("Median " + x(med)) + '>' + esc(f(med)) + '</span><span class="av-rate-sub av-num">' + ["median", esc(x(sorted[0])) + "–" + esc(x(sorted[sorted.length - 1])), ...(m.unit === "usd" ? ["total " + esc(x(exactSum(sorted)))] : []), plural(sorted.length, "run"), ...(extra ? [esc(extra)] : [])].map(s => '<span class="av-rate-fact">' + s + "</span>").join(" · ") + '</span></span></div></div>';
    }).join("");
    const table = dataTable(m.label, ["Arm", { label: "Runs", numeric: true }, { label: "Median", numeric: true }, { label: "Lowest", numeric: true }, { label: "Highest", numeric: true }, { label: "Total", numeric: true }, { label: "Not reported", numeric: true }, { label: "Invalid, excluded", numeric: true }],
      per.map(p => { const v = p.runs.map(y => y.v).sort((u, w) => u - w); return [ctx.arms.label(p.a), v.length, v.length ? x(exactMedian(v)) : "", v.length ? x(v[0]) : "", v.length ? x(v[v.length - 1]) : "", v.length ? x(exactSum(v)) : "", p.unreported, p.invalid]; }), { hidden: true });
    return '<div class="av-cost-measure"><p class="av-inner-title">' + esc(m.label) + (useLog ? ' <span class="av-flag"' + tipAttr("Values span more than a factor of 40, so the axis is logarithmic: equal steps are equal ratios") + '>log scale</span>' : "") + '</p>' + (m.note ? '<p class="av-chart-note">' + esc(m.note) + '</p>' : "") +
      '<div class="av-chart av-costchart" style="' + gridStyle(s as never, ticks) + '">' + rows + '<div class="av-crow av-crow--axis" aria-hidden="true"><span></span>' + axisRow(s as never, ticks, f) + '<span></span></div></div>' + table + '</div>';
  }).filter(Boolean).join("");
  if (!parts) return frame("cost", input, empty(none) + sc.notes);
  const note = execs.length > 1 ? '<p class="av-callout-inline">' + icon("alert") + '<span>These arms ran on different executors (' + esc(execs.join(", ")) + '), which report usage in their own ways: compare figures within one executor, not across them.</span></p>' : "";
  return frame("cost", input, sc.notes + note + parts + '<div class="av-legend"><span class="av-lg"><i class="av-lg-dot"></i>one valid run: filled passed, ring failed; its color is its arm</span><span class="av-lg"><i class="av-lg-med"></i>median</span><span class="av-lg av-lg--note">invalid runs are counted beside each arm, never plotted</span></div>');
}

// ------------------------------------------------------------------ invalid runs

export function invalid(input: FrameInput, ctx: RenderContext): string {
  const inv = ctx.runs.filter(r => r && outcomeOf(r) === "invalid");
  if (!inv.length) return frame("invalid", input, empty("Every run produced a valid result."));
  const codeOf = (r: TrialRun) => String(r.invalid_reason || (r.status && r.status !== "ok" ? r.status : "unknown"));
  const by = new Map<string, TrialRun[]>();
  for (const r of inv) { const k = codeOf(r); const l = by.get(k) || []; l.push(r); by.set(k, l); }
  const total = ctx.runs.length;
  const cards = [...by].sort((a, b) => b[1].length - a[1].length).map(([code, runs]) => {
    const why = invalidReason(code);
    const arms = uniq(runs.map(r => r.arm)), cases = uniq(runs.map(r => r.scenario));
    const shown = runs.slice(0, 6);
    return '<div class="av-inv">' +
      '<div class="av-inv-head"><span class="av-inv-icon">' + outcomeMark("invalid") + '</span><code class="av-inv-code">' + esc(code) + '</code><span class="av-inv-n av-num">' + plural(runs.length, "run") + ' · ' + fmtPct(runs.length / total) + ' of all</span></div>' +
      '<p class="av-inv-what">' + inline(why.text) + '</p>' +
      '<div class="av-inv-fix"><p class="av-dim-title">' + icon("check") + 'What would fix it</p><p>' + inline(why.remedy) + '</p></div>' +
      '<p class="av-inv-where"><span class="av-muted">Arms</span> ' + arms.map(a => ctx.arms.tag(a, { id: false }) + '<span class="av-muted av-num"> ×' + runs.filter(r => r.arm === a).length + '</span>').join(" ") + ' <span class="av-muted">· ' + plural(cases.length, "case") + '</span></p>' +
      '<div class="av-runlist">' + shown.map(r => runCard(ctx, r)).join("") + '</div>' +
      (runs.length > shown.length ? '<a class="av-more" href="#ledger?o=invalid&amp;q=' + esc(encodeURIComponent(code)) + '">All ' + fmtInt(runs.length) + ' in the ledger' + icon("arrow-right") + '</a>' : "") + '</div>';
  }).join("");
  return frame("invalid", input, '<p class="av-callout-inline av-callout-inline--invalid">' + outcomeMark("invalid") + '<span><b>' + plural(inv.length, "run") + '</b> of ' + fmtInt(total) + ' produced no valid result. They are left out of every rate: an invalid run is not a failure.</span></p><div class="av-invs">' + cards + '</div>');
}

// ------------------------------------------------------------------ ledger

export type LedgerInput = FrameInput;
export interface LedgerColumn { id: string; label: string; numeric?: boolean; get(r: TrialRun): string | number | null }

/** The ledger's columns for this trial: a column appears when any run records its value. */
export function ledgerColumns(ctx: RenderContext): LedgerColumn[] {
  const runs = ctx.runs;
  const usage = (r: TrialRun, k: string) => r.usage && isNum(r.usage[k]) ? r.usage[k] : null;
  const cols: LedgerColumn[] = [
    { id: "n", label: "#", numeric: true, get: r => (ctx.runIndex.get(r) ?? 0) + 1 },
    { id: "outcome", label: "Outcome", get: r => outcomeLabel[outcomeOf(r)] },
    { id: "arm", label: "Arm", get: r => ctx.arms.label(r.arm) },
    { id: "case", label: "Case", get: r => caseName(ctx, r.scenario) },
    { id: "repeat", label: "Repeat", numeric: true, get: r => isNum(r.repeat) ? r.repeat : null },
    { id: "why", label: "Why", get: r => failureCause(r, scenarioOf(ctx.trial, r.scenario)).text },
    { id: "judge", label: "Judge", get: r => isObject(r.judge) && text(r.judge.verdict) ? text(r.judge.verdict) : null },
    { id: "seconds", label: "Time", numeric: true, get: r => isNum(r.seconds) ? r.seconds : null },
    { id: "tokens", label: "Output tokens", numeric: true, get: r => usage(r, "output_tokens") },
    { id: "cost", label: "Cost", numeric: true, get: r => usage(r, "total_cost_usd") },
  ];
  return cols.filter(c => !["repeat", "judge", "seconds", "tokens", "cost"].includes(c.id) || runs.some(r => r && c.get(r) !== null));
}

/** One ledger row; shared by the page and the browser's filtered, virtual list. */
export function ledgerRow(ctx: RenderContext, r: TrialRun, cols: LedgerColumn[]): string {
  const i = ctx.runIndex.get(r) ?? 0, o = outcomeOf(r);
  const cell = (c: LedgerColumn) => {
    const v = c.get(r);
    if (c.id === "outcome") return '<td class="av-lr-out">' + outcomeMark(o) + '<span>' + esc(outcomeLabel[o]) + '</span></td>';
    if (c.id === "arm") return '<td class="av-lr-arm">' + ctx.arms.glyph(r.arm) + '<span>' + esc(ctx.arms.label(r.arm)) + '</span></td>';
    if (c.id === "case") return '<td class="av-lr-case">' + esc(caseName(ctx, r.scenario)) + '</td>';
    if (c.id === "why") return '<td class="av-lr-why">' + (v ? esc(clip(v, 140)) : o === "pass" ? '<span class="av-muted">—</span>' : "") + '</td>';
    if (c.id === "judge") return '<td class="av-lr-judge">' + (v === null ? '<span class="av-muted">—</span>' : esc(v)) + '</td>';
    if (c.id === "seconds") return '<td class="is-num">' + (isNum(v) ? esc(fmtSeconds(v)) : "—") + '</td>';
    if (c.id === "tokens") return '<td class="is-num">' + (isNum(v) ? esc(fmtExact(v)) : "—") + '</td>';
    if (c.id === "cost") return '<td class="is-num">' + (isNum(v) ? esc(unitExact("usd")(v)) : "—") + '</td>';
    return '<td' + (c.numeric ? ' class="is-num"' : "") + '>' + (v === null ? "—" : esc(v)) + '</td>';
  };
  return '<tr class="av-lr av-lr--' + o + '" data-av-run="' + i + '" data-arm="' + esc(r.arm) + '" tabindex="-1">' + cols.map(cell).join("") + '</tr>';
}

export const LEDGER_PAGE = 400;

export function ledger(input: LedgerInput, ctx: RenderContext): string {
  const data = trialOf(ctx);
  if (!data || !ctx.runs.length) return frame("ledger", input, empty("No runs were recorded."));
  const axes = trialAxes(data);
  const runs = ctx.runs.filter(Boolean);
  const cols = ledgerColumns(ctx);
  const n = (o: Outcome) => runs.filter(r => outcomeOf(r) === o).length;
  const controls = '<div class="av-lctl" data-av-ledger-controls>' +
    '<div class="av-seg av-seg--outcome" role="group" aria-label="Outcome">' + [["", "All", runs.length], ["pass", "Passed", n("pass")], ["fail", "Failed", n("fail")], ["invalid", "Invalid", n("invalid")]].map(([v, l, c]) => '<button type="button" class="av-seg-btn" data-av-filter-o="' + v + '" aria-pressed="' + (v === "" ? "true" : "false") + '"' + (v && !Number(c) ? " disabled" : "") + '>' + (v ? outcomeMark(v as Outcome) : "") + esc(String(l)) + ' <span class="av-seg-n av-num">' + fmtInt(Number(c)) + '</span></button>').join("") + '</div>' +
    (axes.arms.length > 1 ? '<label class="av-select"><span class="av-sr">Arm</span><select data-av-filter="arm"><option value="">All arms</option>' + axes.arms.map(a => '<option value="' + esc(a) + '">' + esc(ctx.arms.label(a)) + '</option>').join("") + '</select>' + icon("chevron-down") + '</label>' : "") +
    (axes.cases.length > 1 ? '<label class="av-select"><span class="av-sr">Case</span><select data-av-filter="case"><option value="">All cases</option>' + axes.cases.map(c => '<option value="' + esc(c) + '">' + esc(caseName(ctx, c)) + '</option>').join("") + '</select>' + icon("chevron-down") + '</label>' : "") +
    '<label class="av-searchbox">' + icon("search") + '<input type="search" data-av-filter="q" placeholder="Search runs" aria-label="Search runs: arm, case, reason, output"></label>' +
    '<button type="button" class="av-btn av-btn--ghost av-lclear" data-av-ledger-clear hidden>' + icon("x") + 'Clear filters</button>' +
    '<span class="av-lctl-gap"></span><span class="av-lcount av-num" data-av-ledger-count aria-live="polite">' + plural(runs.length, "run") + '</span>' +
    '<button type="button" class="av-btn av-btn--ghost" data-av-csv>' + icon("download") + 'CSV of rows in view</button>' +
    '<button type="button" class="av-btn av-btn--ghost" data-av-csv-copy>' + icon("copy") + 'Copy CSV</button>' +
    '<button type="button" class="av-btn av-btn--ghost" data-av-export="trial">' + icon("download") + 'All trial data (JSON)</button></div>';
  const head = '<thead><tr>' + cols.map(c => '<th scope="col"' + (c.numeric ? ' class="is-num"' : "") + ' data-col="' + c.id + '" aria-sort="none"><button type="button" class="av-sortbtn" data-av-sort="' + c.id + '">' + esc(c.label) + icon("sort") + '</button></th>').join("") + '</tr></thead>';
  const shown = runs.slice(0, LEDGER_PAGE);
  const body = '<div class="av-ledger-wrap" data-av-ledger data-av-total="' + runs.length + '">' + controls +
    '<div class="av-table-wrap av-ledger-scroll" tabindex="0" role="region" aria-label="Runs" data-av-ledger-scroll><table class="av-table av-ledger" data-av-ledger-table>' + head + '<tbody data-av-ledger-body>' + shown.map(r => ledgerRow(ctx, r, cols)).join("") + '</tbody></table></div>' +
    (runs.length > shown.length ? '<p class="av-chart-note av-nojs-note">The first ' + fmtInt(shown.length) + ' of ' + fmtInt(runs.length) + ' runs are listed here; with scripts on, every run is listed, filterable, and printed whole. The data embedded in this file holds every run.</p>' : "") +
    '<p class="av-empty av-ledger-empty" data-av-ledger-empty hidden>' + icon("filter") + '<span>No run matches these filters.</span></p></div>';
  return frame("ledger", input, body);
}

// ------------------------------------------------------------------ plan

export function plan(input: FrameInput, ctx: RenderContext): string {
  const data = trialOf(ctx);
  const p = data?.plan;
  if (!data || !isObject(p)) return frame("plan", input, empty("The trial records no plan."));
  const axes = trialAxes(data);
  const armRows = axes.arms.map(a => {
    const e = isObject(p.arms) && isObject(p.arms[a]) ? p.arms[a] : {};
    const judge = judgeFor(data, a);
    return [ctx.arms.label(a), text(e.executor), text(e.model), text(e.effort), typeof e.instructions_sha256 === "string" ? e.instructions_sha256.slice(0, 12) : "", judge ? [text(judge.executor), text(judge.model), text(judge.effort)].filter(Boolean).join(" · ") : ""];
  });
  const scen = (Array.isArray(p.scenarios) ? p.scenarios : []).filter(isObject);
  const caseRows = scen.map(s => [caseName(ctx, String(s.name)), strings(s.required).join(", "), judgeQuestion(s as never) || "", judgePassWhen(s as never) || "", Array.isArray(s.followups) ? s.followups.length : 0]);
  const body = '<p class="av-inner-title">Arms</p>' + dataTable("Arms as planned", ["Arm", "Executor", "Model", "Effort", "Instructions", "Judge"], armRows) +
    (caseRows.length ? '<p class="av-inner-title">Cases</p>' + dataTable("Cases as planned", ["Case", "Required checks", "Judge question", "Passes when", { label: "Follow-ups", numeric: true }], caseRows) : "") +
    (typeof p.decision_rule === "string" && p.decision_rule ? '<div class="av-rule"><div class="av-rule-head">' + icon("lock") + '<span>Decision rule</span></div><div class="av-rule-body">' + prose(p.decision_rule) + '</div></div>' : "") +
    (data.run_directory ? '<p class="av-chart-note">Run directory: <code>' + esc(displayPath(data.run_directory)) + '</code></p>' : "");
  return frame("plan", input, body);
}
