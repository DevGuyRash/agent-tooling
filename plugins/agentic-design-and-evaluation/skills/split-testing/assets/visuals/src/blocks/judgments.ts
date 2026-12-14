/** The comparison's alternatives and judgments: what was compared, who preferred what head to head, the author's
 * decision matrix with its arithmetic in view, and every observation, filterable. */
import type { RenderContext } from "../model";
import type { Comparison, ComparisonFilter, Metric, Observation } from "../comparison-model";
import { alternativeIds, caseKey, caseSplit, casesWords, evidenceAs, invalidJudgments, judgmentIn, judgmentMetric, metricOf, NO_CASE, observationStatus, ordinalLevels, pooledWords, summarize, winMatrix } from "../comparison-stats";
import { pooledCases } from "../stats";
import { esc, fmtInt, fmtNum, isNum, wilson } from "../core";
import { frame, empty } from "./frame";
import type { FrameInput } from "./frame";
import { axisRow, copyButton, dataTable, gridStyle, icon, inline, intervalMark, listWords, message, plural, prose, refLine, scale, tipAttr, traceObs } from "../ui";
import { isObject, strings, text, uniq } from "./common";
import { altOrder, caseLabel, cmpOf, filterOf, fmtRate, fmtVal, headline, identicalGroups, isRate, metricName, selectionNotes } from "./cmp";
import { fmtShare } from "./compare";
import { canon, identicalCheck, identicalFlags, printed, settingsCompare, textCompare } from "./setup";

interface DataInput extends FrameInput { data?: Comparison }
export interface AlternativesInput extends DataInput { alternatives?: string[]; baseline?: string; hide?: string[]; identical?: string[][] }
export interface PreferencesInput extends DataInput { metric?: string; alternatives?: string[]; cases?: string[]; groups?: string[] }
export interface DecisionCriterion { id: string; label?: string; weight?: number; better?: "higher" | "lower" | "none"; description?: string; note?: string; metric?: string; scores?: Record<string, string | boolean | null> }
export interface DecisionCell { criterion: string; alternative: string; rating?: number | string | null; text?: string; evidence?: string | string[] }
export interface DecisionScale { min?: number; max?: number; levels?: string[]; labels?: Record<string, string>; note?: string }
export interface DecisionMatrixInput extends DataInput { criteria: DecisionCriterion[]; cells: DecisionCell[]; alternatives?: Array<string | { id: string; label?: string }>; scale?: DecisionScale }
export interface ObservationsInput extends DataInput { alternatives?: string[]; cases?: string[]; metrics?: string[]; metric?: string; groups?: string[] }

// ------------------------------------------------------------------ alternatives

export function alternatives(input: AlternativesInput, ctx: RenderContext): string {
  input = input || ({} as AlternativesInput);
  const data = cmpOf(input, ctx);
  if (!data) return frame("alternatives", input, empty("This view needs a comparison."));
  const all = (Array.isArray(data.alternatives) ? data.alternatives : []).filter(a => a && typeof a.id === "string");
  const named = strings(input.alternatives);
  const asked = named.filter(id => all.some(a => a.id === id));
  const unknown = named.filter(id => !all.some(a => a.id === id));
  const unknownNote = unknown.length ? '<p class="av-chart-note">' + icon("alert") + 'Not alternatives of this comparison, so left out: ' + listWords(unknown.map(a => '<code>' + esc(a) + '</code>')) + '.</p>' : "";
  if (named.length && !asked.length) return frame("alternatives", input, empty("None of the alternatives this view names are in the comparison.") + unknownNote);
  const list = asked.length ? uniq(asked).map(id => all.find(a => a.id === id)!) : all;
  if (!list.length) return frame("alternatives", input, empty("The comparison lists no alternatives."));
  const ids = list.map(a => a.id);
  const baseline = text(input.baseline) || (typeof data.baseline === "string" ? data.baseline : "");
  const ref = ids.includes(baseline) ? baseline : ids[0];
  const hide = new Set(strings(input.hide));
  const groupWords = (g: unknown) => (Array.isArray(g) ? g.map(String) : typeof g === "string" && g ? [g] : []).join(" › ");
  // Attributes and content are compared whether shown or hidden: hiding one never makes alternatives look alike.
  const values: Record<string, Record<string, unknown>> = {};
  for (const a of list) values[a.id] = isObject(a.attributes) ? Object.fromEntries(Object.entries(a.attributes).filter(([k]) => !k.startsWith("$"))) : {};
  const content = (id: string) => { const c = list.find(a => a.id === id)?.content; return typeof c === "string" && c ? c : undefined; };
  const keys = uniq(list.flatMap(a => Object.keys(values[a.id])));
  const ident = identicalCheck(ctx, {
    ids, listed: identicalGroups(data, input.identical), fields: [...keys, "content"],
    read: (id, k) => (k === "content" ? content(id) : values[id][k]),
    material: id => (Object.keys(values[id]).length || content(id) !== undefined ? canon([values[id], content(id) ?? null]) : ""),
    label: k => k, noun: "attributes and content",
  });
  const cards = '<div class="av-armcards">' + list.map(a =>
    '<div class="av-armcard" data-arm="' + esc(a.id) + '" style="--c:' + ctx.arms.color(a.id) + '"><div class="av-armcard-head">' + ctx.arms.tag(a.id) + '</div>' +
      (groupWords(a.group) && !hide.has("group") ? '<p class="av-armcard-group">' + icon("layers") + esc(groupWords(a.group)) + '</p>' : "") +
      (text(a.description) && !hide.has("description") ? prose(a.description, "av-prose av-armcard-note") : "") +
      (text(a.note) && !hide.has("note") ? '<p class="av-armcard-note av-muted">' + inline(a.note) + '</p>' : "") +
      '<div class="av-armcard-flags">' + (a.id === baseline ? '<span class="av-flag av-flag--base">baseline</span>' : "") + identicalFlags(ctx, a.id, ident.confirmed, ident.disputed, "attributes or content") + '</div></div>').join("") + '</div>';
  const valueWords = (_k: string, v: unknown) => (v === null ? "none" : typeof v === "boolean" ? (v ? "yes" : "no") : printed(v));
  const attrs = keys.length ? settingsCompare(ctx, { ids, ref, values, noun: "alternative", what: "attribute", keyLabel: k => k, shown: valueWords, hide }, keys).html : "";
  const texts = hide.has("content") ? (ids.some(id => content(id) !== undefined) ? '<p class="av-chart-note">Content is hidden here' + (ids.length > 1 ? ", though it is still compared." : ".") + '</p>' : "")
    : textCompare(ctx, { ids, ref, texts: Object.fromEntries(ids.map(id => [id, content(id)])), label: "Content", noun: "alternative" });
  return frame("alternatives", input, cards + attrs + texts + ident.html + unknownNote);
}

// ------------------------------------------------------------------ preferences

const ordinalWord = (n: number) => n + (n % 100 >= 11 && n % 100 <= 13 ? "th" : n % 10 === 1 ? "st" : n % 10 === 2 ? "nd" : n % 10 === 3 ? "rd" : "th");
const fmtRank = (x: number | null | undefined) => (isNum(x) ? (Math.round(x * 100) / 100).toString() : "—");

export function preferences(input: PreferencesInput, ctx: RenderContext): string {
  input = input || {};
  const data = cmpOf(input, ctx);
  if (!data) return frame("preferences", input, empty("This view needs a comparison."));
  const f = filterOf(input), ev = evidenceAs(data, f);
  const asked = text(input.metric);
  const m: Metric | undefined = asked ? metricOf(data, asked) : undefined;
  if (asked && !m) return frame("preferences", input, empty("The comparison names no metric “" + asked + "”."));
  const mid = m ? m.id : undefined;
  // Only alternatives the comparison lists can win or lose: a judgment naming another is counted and left out, never a
  // win for the side the comparison knows.
  const known = alternativeIds(data), restrict = known.length > 0;
  const fR: ComparisonFilter = restrict ? { ...f, alternatives: (f.alternatives || known).filter(id => known.includes(id)) } : f;
  // Judgments naming no metric belong to the comparison's one preference (or rank) metric when it has one.
  const wm = winMatrix(ev, mid, fR);
  const allowed = new Set(wm.ids);
  const invalid = invalidJudgments(ev, mid, fR);
  const sideOk = (id: unknown) => typeof id === "string" && (!restrict || known.includes(id));
  const altFiltered = !!(f.alternatives || f.groups);
  // Every judgment and ranking in view: on this metric and these cases, as the engine reads them (judgmentIn), with every
  // listed side kept by the filter.
  const judgedHere = judgmentIn(data, mid, { cases: f.cases, caseGroups: f.caseGroups });
  const prefsHere = (Array.isArray(data.preferences) ? data.preferences : []).filter(p => isObject(p) && judgedHere(p)).filter(p => {
    const sides = [p.a, p.b].filter(sideOk) as string[];
    return sides.length ? sides.every(s => allowed.has(s)) : !altFiltered;
  });
  const ranksHere = (Array.isArray(data.rankings) ? data.rankings : []).filter(r => isObject(r) && Array.isArray(r.order) && judgedHere(r)).filter(r => r.order.some(id => allowed.has(id)) || (!altFiltered && !r.order.some(sideOk)));
  const selfPairs = prefsHere.filter(p => p.a === p.b).length;
  const strangers = prefsHere.filter(p => p.a !== p.b && (!sideOk(p.a) || !sideOk(p.b)));
  const strangerIds = uniq([...strangers.flatMap(p => [p.a, p.b]), ...ranksHere.flatMap(r => r.order)].filter(id => !sideOk(id)).map(String));
  const order = altOrder(data, fR, wm.ids);
  const at = new Map(wm.ids.map((id, i) => [id, i]));
  const ids = order.filter(id => at.has(id));
  const decisive = (i: number) => wm.wins[i].reduce((a, b) => a + b, 0) + wm.wins.reduce((a, row) => a + row[i], 0);
  const anyJudged = ids.some(id => decisive(at.get(id)!) > 0 || wm.ties[at.get(id)!].some(t => t > 0));
  const left = invalid + selfPairs + strangers.length;
  const leftWords = [
    invalid ? plural(invalid, "judgment") + " reached no valid winner" : "",
    selfPairs ? plural(selfPairs, "judgment") + " set an alternative against itself" : "",
    strangers.length ? plural(strangers.length, "judgment") + " named an alternative the comparison does not list" : "",
  ].filter(Boolean);
  const leftNote = !left ? "" : leftWords.length === 1 ? leftWords[0] + " and " + (left === 1 ? "is" : "are") + " left out." : plural(left, "judgment") + " are left out: " + leftWords.join("; ") + ".";
  const strangerNote = strangerIds.length ? "Not alternatives of this comparison, so never counted as a win or a loss: " + listWords(strangerIds) + "." : "";
  if (!anyJudged) return frame("preferences", input, empty((left ? leftNote + " " : "") + "No head-to-head judgments" + (m ? " on " + metricName(m) : "") + (left ? " were decisive." : ".")) + (strangerNote ? '<p class="av-chart-note">' + esc(strangerNote) + '</p>' : ""));

  // Places in the rankings in view: first places, mean rank and how often each place was taken.
  const RK = "\u0000ranked";
  const placed = ranksHere.length ? summarize({ ...ev, metrics: [{ id: RK, kind: "rank" }], observations: [], aggregates: [], preferences: [], rankings: ranksHere.map(r => ({ ...r, metric: RK })) } as Comparison, RK, fR).filter(s => allowed.has(s.alternative)) : [];
  const placeOf = (id: string) => placed.find(s => s.alternative === id);
  const s = scale(0, 1);
  const rows = ids.map(id => {
    const i = at.get(id)!;
    const w = wm.wins[i].reduce((a, b) => a + b, 0), l = wm.wins.reduce((a, row) => a + row[i], 0), t = wm.ties[i].reduce((a, b) => a + b, 0), n = w + l;
    const perCase = wm.perCase.get(id) || new Map<string, number>();
    const pooled = pooledCases(perCase.values()) > 1;
    const iv = !pooled && n ? wilson(w, n) : null;
    const share = n ? w / n : null;
    const ps = placeOf(id), first = ps && ps.n ? (ps.values || []).filter(x => x === 1).length : null;
    return { id, w, l, t, n, pooled, iv, share, first, ranked: ps ? ps.n : 0, over: casesWords(...caseSplit(perCase.keys())) };
  });
  const rowHtml = rows.map(r => {
    const track = r.share === null ? '<span class="av-track-empty">no decisive judgment</span>' : refLine(s, 0.5, "Even: half the decisive judgments", "av-ref--even") + intervalMark(s, { lo: r.iv?.[0], hi: r.iv?.[1], est: r.share, mark: ctx.arms.glyph(r.id), hollow: r.pooled, style: "--c:" + ctx.arms.color(r.id), tip: fmtShare(r.share) + " of " + r.n + " decisive" });
    const label = ctx.arms.label(r.id) + ": won " + r.w + " of " + r.n + " decisive judgments" + (r.t ? ", " + plural(r.t, "tie") : "") + (r.iv ? ", 95% " + fmtShare(r.iv[0]) + " to " + fmtShare(r.iv[1]) : r.pooled ? ", pooled over " + r.over + ", no interval" : "");
    return '<div class="av-lrow is-traceable" data-arm="' + esc(r.id) + '"' + traceObs({ alt: r.id, metric: mid || "" }, "Judgments: " + ctx.arms.label(r.id)) + ' role="button" tabindex="0" aria-label="' + esc(label + ". Open the judgments.") + '"><div class="av-lrow-label">' + ctx.arms.tag(r.id) + '</div><div class="av-lrow-track av-track" dir="ltr">' + track + '</div>' +
      '<div class="av-lrow-value"><span class="av-rate"><span class="av-rate-main">' + (r.share === null ? "—" : fmtShare(r.share)) + '</span><span class="av-rate-sub">' + r.w + ' won of ' + r.n + (r.t ? ' · ' + plural(r.t, "tie") : "") + '</span>' + (r.iv ? '<span class="av-rate-sub">95% ' + fmtShare(r.iv[0]) + '–' + fmtShare(r.iv[1]) + '</span>' : r.pooled ? '<span class="av-rate-sub">' + r.n + ' decisive across ' + esc(r.over) + ', no interval</span>' : "") + (r.first !== null ? '<span class="av-rate-sub">first in ' + r.first + ' of ' + r.ranked + ' rankings</span>' : "") + '</span></div></div>';
  }).join("");
  // The matrix: row beat column.
  const matrix = ids.length >= 2 && ids.length <= 16 ? '<div class="av-subhead">' + icon("grid") + 'Head to head: how often the row beat the column</div><div class="av-table-wrap" tabindex="0" role="region" aria-label="Head-to-head matrix"><table class="av-table av-h2h"><thead><tr><th scope="col"><span class="av-sr">Row against column</span></th>' + ids.map(id => '<th scope="col" data-arm="' + esc(id) + '">' + ctx.arms.glyph(id) + '<span class="av-h2h-name">' + esc(ctx.arms.label(id)) + '</span></th>').join("") + '</tr></thead><tbody>' +
    ids.map(a => { const i = at.get(a)!; return '<tr data-arm="' + esc(a) + '"><th scope="row">' + ctx.arms.tag(a, { id: false }) + '</th>' + ids.map(b => { const j = at.get(b)!; if (a === b) return '<td class="av-h2h-self" aria-label="itself"></td>'; const w = wm.wins[i][j], l = wm.wins[j][i], t = wm.ties[i][j], n = w + l; return '<td class="av-h2h-cell' + (n ? "" : " is-empty") + '" style="--share:' + (n ? (w / n * 100).toFixed(1) : 0) + '%"' + tipAttr(ctx.arms.label(a) + " vs " + ctx.arms.label(b) + ": " + w + " won, " + l + " lost" + (t ? ", " + plural(t, "tie") : "")) + '>' + (n || t ? '<b class="av-num">' + w + '–' + l + '</b>' + (t ? '<span class="av-h2h-tie av-num">' + t + 't</span>' : "") : '<span class="av-muted">—</span>') + '</td>'; }).join("") + '</tr>'; }).join("") + '</tbody></table></div>' : "";

  // A record per row of some other split (a case, a criterion): each alternative's share of the decisive judgments.
  const shareCell = (who: string, w: number, l: number, t: number, interval: boolean) => { const n = w + l, iv = interval && n ? wilson(w, n) : null; return n || t ? '<b class="av-num"' + tipAttr(who + ": won " + w + " of " + n + " decisive" + (t ? ", " + plural(t, "tie") : "") + (iv ? "; 95% " + fmtShare(iv[0]) + " to " + fmtShare(iv[1]) : interval ? "" : "; pooled over cases, no interval")) + '>' + (n ? fmtShare(w / n) : "—") + '</b>' : '<span class="av-muted">—</span>'; };
  const splitTable = (title: string, head: string, lines: Array<{ label: string; wm: ReturnType<typeof winMatrix>; interval: boolean; current?: boolean }>) => '<div class="av-subhead">' + icon("table") + esc(title) + '</div><div class="av-table-wrap" tabindex="0" role="region" aria-label="' + esc(title) + '"><table class="av-table av-prefsplit"><thead><tr><th scope="col">' + esc(head) + '</th>' + ids.map(id => '<th scope="col" data-arm="' + esc(id) + '">' + ctx.arms.tag(id, { id: false }) + '</th>').join("") + '</tr></thead><tbody>' +
    lines.map(x => { const pos = new Map(x.wm.ids.map((id, i) => [id, i])); const n = x.wm.wins.reduce((a, row) => a + row.reduce((p, q) => p + q, 0), 0), t = x.wm.ties.reduce((a, row) => a + row.reduce((p, q) => p + q, 0), 0) / 2;
      return '<tr' + (x.current ? ' class="is-current"' : "") + '><th scope="row">' + esc(x.label) + '<span class="av-rate-sub av-num">' + plural(n, "decisive judgment") + (t ? " · " + plural(t, "tie") : "") + '</span></th>' + ids.map(id => { const i = pos.get(id); if (i === undefined) return '<td><span class="av-muted">—</span></td>'; const w = x.wm.wins[i].reduce((a, b) => a + b, 0), l = x.wm.wins.reduce((a, row) => a + row[i], 0), tt = x.wm.ties[i].reduce((a, b) => a + b, 0); return '<td data-arm="' + esc(id) + '">' + shareCell(ctx.arms.label(id), w, l, tt, x.interval) + '</td>'; }).join("") + '</tr>'; }).join("") + '</tbody></table></div>';
  const casesHere = uniq([...prefsHere.map(p => caseKey(p.case)), ...ranksHere.map(r => caseKey(r.case))]);
  // Only cases where some judgment counted: a case whose judgments were all left out has no record to show.
  const caseLines = casesHere.map(c => ({ label: c === NO_CASE ? "No case named" : caseLabel(data, ctx, c), wm: winMatrix(ev, mid, { ...fR, cases: [c] }), interval: true })).filter(x => x.wm.wins.some(r => r.some(v => v > 0)) || x.wm.ties.some(r => r.some(v => v > 0)));
  const byCase = caseLines.length > 1 ? splitTable("By case", "Case", caseLines) +
    '<p class="av-chart-note">Each case carries its own 95% Wilson interval; the record above pools the cases.</p>' : "";
  const criteria = (Array.isArray(data.metrics) ? data.metrics : []).filter(x => x && typeof x.id === "string" && (x.kind === "preference" || x.kind === "rank"));
  const overallHas = (kind: "preference" | "rank") => !judgmentMetric(data, kind) && (kind === "preference" ? (data.preferences || []).some(p => isObject(p) && !text(p.metric)) : (data.rankings || []).some(r => isObject(r) && !text(r.metric)));
  const criterionLines = [
    ...(overallHas("preference") || overallHas("rank") ? [{ label: "Overall (no criterion named)", wm: winMatrix(ev, undefined, fR), current: !mid }] : []),
    ...criteria.map(c => ({ label: metricName(c), wm: winMatrix(ev, c.id, fR), current: c.id === mid })),
  ].filter(x => x.wm.wins.some(r => r.some(v => v > 0)) || x.wm.ties.some(r => r.some(v => v > 0)));
  const byCriterion = criterionLines.length > 1 ? splitTable("By criterion", "Criterion", criterionLines.map(x => ({ ...x, interval: pooledCases([...x.wm.perCase.values()].flatMap(pc => [...pc.values()])) <= 1 && casesHere.length <= 1 }))) : "";

  // The lede: who leads, and whether anything says the lead is more than chance.
  const decided = rows.filter(r => r.share !== null);
  const top = decided.length ? Math.max(...decided.map(r => r.share as number)) : null;
  const leaders = decided.filter(r => r.share === top);
  const lede = top === null ? "" : leaders.length > 1 ? "No alternative leads: " + listWords(leaders.map(r => ctx.arms.label(r.id))) + " each won " + fmtShare(top) + " of their decisive judgments."
    : (() => { const r = leaders[0]; const head = ctx.arms.label(r.id) + " won the largest share of its decisive judgments, " + fmtShare(r.share) + " (" + r.w + " of " + r.n + ")";
      if (r.pooled || rows.some(x => x.pooled)) return head + ", but the judgments repeat their cases, so no interval says whether the gap is chance; each case is read on its own below.";
      if (r.iv) return head + (r.iv[0] > 0.5 ? ", and its 95% interval, " + fmtShare(r.iv[0]) + "–" + fmtShare(r.iv[1]) + ", stays above an even split." : ", but its 95% interval, " + fmtShare(r.iv[0]) + "–" + fmtShare(r.iv[1]) + ", reaches an even split, so the lead may be chance.");
      return head + "."; })();
  const ledeHtml = lede ? '<p class="av-lede av-prefs-lede">' + esc(lede) + '</p>' : "";

  // Rankings: where each alternative was placed.
  const maxPlace = Math.max(0, ...placed.flatMap(p => p.values || []));
  const places = placed.some(p => p.n) ? '<div class="av-subhead">' + icon("list") + 'Places in ' + plural(ranksHere.length, "ranking") + '</div><div class="av-table-wrap" tabindex="0" role="region" aria-label="Places in the rankings"><table class="av-table av-places"><thead><tr><th scope="col">Alternative</th><th scope="col">First place</th><th scope="col">Mean rank</th>' + (maxPlace <= 10 ? Array.from({ length: maxPlace }, (_, i) => '<th scope="col" class="is-num">' + ordinalWord(i + 1) + '</th>').join("") : "") + '</tr></thead><tbody>' +
    ids.map(id => { const p = placeOf(id); if (!p || !p.n) return '<tr data-arm="' + esc(id) + '"><th scope="row">' + ctx.arms.tag(id, { id: false }) + '</th><td colspan="' + (2 + (maxPlace <= 10 ? maxPlace : 0)) + '"><span class="av-muted">not ranked</span></td></tr>'; const v = p.values || [], firsts = v.filter(x => x === 1).length;
      const spread = p.cases || 0, fiv = spread > 1 ? null : wilson(firsts, p.n);
      return '<tr data-arm="' + esc(id) + '"><th scope="row">' + ctx.arms.tag(id, { id: false }) + '</th><td class="av-num">' + firsts + ' of ' + p.n + ' <span class="av-muted">' + fmtShare(firsts / p.n) + (spread > 1 ? ' · across ' + esc(pooledWords(p)) + ', no interval' : fiv ? ' · 95% ' + fmtShare(fiv[0]) + '–' + fmtShare(fiv[1]) : "") + '</span></td><td class="av-num">' + fmtRank(p.meanRank) + (p.interval ? ' <span class="av-muted">95% ' + fmtRank(p.interval[0]) + '–' + fmtRank(p.interval[1]) + '</span>' : "") + '</td>' +
        (maxPlace <= 10 ? Array.from({ length: maxPlace }, (_, i) => { const c = v.filter(x => x === i + 1).length; return '<td class="is-num av-num' + (c ? "" : " av-muted") + '">' + c + '</td>'; }).join("") : "") + '</tr>'; }).join("") + '</tbody></table></div>' +
    '<p class="av-chart-note">A place is the position in the ranking as written, 1 first; the columns count how often each position was given.' + (placed.some(p => p.n && !p.interval && (p.cases || 0) > 1) ? " Mean ranks pooled over several cases carry no interval." : "") + '</p>' : "";

  // Who judged.
  const judgeCount = new Map<string, { p: number; r: number }>();
  let unnamed = 0;
  for (const p of prefsHere) { const j = text(p.judge); if (!j) { unnamed++; continue; } const e = judgeCount.get(j) || { p: 0, r: 0 }; e.p++; judgeCount.set(j, e); }
  for (const r of ranksHere) { const j = text(r.judge); if (!j) { unnamed++; continue; } const e = judgeCount.get(j) || { p: 0, r: 0 }; e.r++; judgeCount.set(j, e); }
  const judgesHtml = judgeCount.size ? '<p class="av-chart-note av-judges">' + icon("judge") + '<span>' + (judgeCount.size === 1 ? "Judge: " : "Judges: ") + [...judgeCount].map(([j, e]) => '<b>' + esc(j) + '</b> <span class="av-muted av-num">(' + [e.p ? plural(e.p, "judgment") : "", e.r ? plural(e.r, "ranking") : ""].filter(Boolean).join(", ") + ')</span>').join(", ") + (unnamed ? '; ' + fmtInt(unnamed) + ' without a judge named' : "") + '.</span></p>' : "";

  const notes = [
    "Win share counts only decisive judgments: ties are set aside and shown beside, and unreached judgments are not losses.",
    rows.some(r => r.pooled) ? "Judgments spread over several cases repeat each case rather than sample new ones, so their shares carry no interval." : "Intervals are 95% Wilson intervals on wins over decisive judgments.",
    ranksHere.length ? "A ranking counts as one judgment between every two alternatives it places: the higher placed wins." : "",
    leftNote, strangerNote,
  ].filter(Boolean);
  const table = dataTable("Head-to-head", ["Alternative", { label: "Won", numeric: true }, { label: "Lost", numeric: true }, { label: "Tied", numeric: true }, "Share of decisive", "95% interval"], rows.map(r => [ctx.arms.label(r.id), r.w, r.l, r.t, r.share === null ? "" : fmtShare(r.share), r.iv ? fmtShare(r.iv[0]) + " to " + fmtShare(r.iv[1]) : r.pooled ? "none: pooled" : ""]), { hidden: true });
  const body = selectionNotes(data, ctx, f, ids, "") + ledeHtml + '<div class="av-chart av-prefs" style="' + gridStyle(s, [0, 0.25, 0.5, 0.75, 1], [0.5]) + '" data-av-reveal><div class="av-chart-head" aria-hidden="true"><span>Alternative</span><span class="av-chart-head-track">Share of decisive judgments won</span><span class="av-chart-head-value">Won</span></div>' + rowHtml + '<div class="av-lrow av-lrow--axis" aria-hidden="true"><span></span>' + axisRow(s, [0, 0.25, 0.5, 0.75, 1], x => Math.round(x * 100) + "%") + '<span></span></div></div>' +
    '<div class="av-legend"><span class="av-lg"><i class="av-lg-iv"></i>95% interval</span>' + (rows.some(r => r.pooled) ? '<span class="av-lg"><i class="av-lg-ring"></i>pooled over cases: no interval</span>' : "") + '<span class="av-lg"><i class="av-lg-ref"></i>even (50%)</span></div>' + matrix + places + byCase + byCriterion + judgesHtml + notes.map(n => '<p class="av-chart-note">' + esc(n) + '</p>').join("") + table;
  return frame("preferences", Object.assign({}, input, { title: input.title ?? (m ? metricName(m) : undefined) }), body);
}

// ------------------------------------------------------------------ decision matrix

export function decisionMatrix(input: DecisionMatrixInput, ctx: RenderContext): string {
  input = input || ({} as DecisionMatrixInput);
  const data = cmpOf(input, ctx);
  const criteria = (Array.isArray(input.criteria) ? input.criteria : []).filter(c => isObject(c) && typeof c.id === "string");
  if (!criteria.length) return frame("decision-matrix", input, empty("The matrix names no criteria."));
  const allCells = (Array.isArray(input.cells) ? input.cells : []).filter(c => isObject(c) && typeof c.criterion === "string" && typeof c.alternative === "string");
  const given = Array.isArray(input.alternatives) && input.alternatives.length ? input.alternatives.map(a => (typeof a === "string" ? { id: a, label: "" } : isObject(a) && typeof a.id === "string" ? { id: a.id, label: text(a.label) } : null)).filter((a): a is { id: string; label: string } => !!a) : [];
  // Columns: the matrix's own list, else the comparison's alternatives, else whoever its ratings name.
  const fromData = data ? alternativeIds(data) : [];
  const scoreIds = criteria.flatMap(c => (isObject(c.scores) ? Object.keys(c.scores).filter(k => !k.startsWith("$")) : []));
  const altList = given.length ? given : fromData.length ? fromData.map(id => ({ id, label: "" })) : uniq([...allCells.map(c => c.alternative), ...scoreIds]).map(id => ({ id, label: "" }));
  for (const a of altList) if (a.label) ctx.arms.add(a.id, { label: a.label });
  const alts = uniq(altList.map(a => a.id));
  if (!alts.length) return frame("decision-matrix", input, empty("The matrix names no alternatives."));
  const critIds = criteria.map(c => c.id);
  const critName = (c: DecisionCriterion) => text(c.label) || c.id;

  // The scale: numeric bounds as given, or named levels counted from one. Bounds missing stay missing.
  const sc = isObject(input.scale) ? input.scale : {};
  const levels = Array.isArray(sc.levels) ? sc.levels.map(String) : [];
  const lo: number | null = levels.length ? 1 : isNum(sc.min) ? sc.min : null;
  const hi: number | null = levels.length ? levels.length : isNum(sc.max) ? sc.max : null;
  const bounded = lo !== null && hi !== null && lo < hi;
  const labels = isObject(sc.labels) ? sc.labels as Record<string, string> : {};

  // Ratings: the first cell for each criterion and alternative, else the criterion's score; strays and repeats counted.
  const cellAt = new Map<string, DecisionCell>();
  let strays = 0, repeats = 0;
  const strayNames: string[] = [];
  for (const c of allCells) {
    if (!critIds.includes(c.criterion) || !alts.includes(c.alternative)) { strays++; strayNames.push(!critIds.includes(c.criterion) ? c.criterion : c.alternative); continue; }
    const k = c.criterion + "\u0000" + c.alternative;
    if (cellAt.has(k)) repeats++; else cellAt.set(k, c);
  }
  for (const c of criteria) if (isObject(c.scores)) for (const id of Object.keys(c.scores)) if (!id.startsWith("$") && !alts.includes(id)) { strays++; strayNames.push(id); }
  const cellOf = (c: string, a: string) => cellAt.get(c + "\u0000" + a);
  const scoreOf = (c: DecisionCriterion, a: string): unknown => (isObject(c.scores) && Object.prototype.hasOwnProperty.call(c.scores, a) ? (c.scores as Record<string, unknown>)[a] : undefined);
  const ratingOf = (c: DecisionCriterion, a: string): unknown => { const cell = cellOf(c.id, a); return cell && cell.rating !== undefined ? cell.rating : scoreOf(c, a); };
  /** A rating as a number on the scale: a number inside known bounds, or a named level's place from one. */
  const valueOf = (r: unknown): { v: number | null; why: string } => {
    if (r === null || r === undefined) return { v: null, why: "missing" };
    if (typeof r === "number") return !isNum(r) ? { v: null, why: "not a finite number" } : bounded && (r < lo! || r > hi!) ? { v: null, why: "outside the scale " + lo + "–" + hi } : { v: r, why: "" };
    if (typeof r === "string") return levels.includes(r) ? { v: levels.indexOf(r) + 1, why: "" } : { v: null, why: levels.length ? "not a level of the scale" : "a word, not a number on the scale" };
    return { v: null, why: "not a rating on the scale" };
  };
  const measuredOnly = (c: DecisionCriterion) => !!c.metric && alts.every(a => { const r = ratingOf(c, a); return r === null || r === undefined; });

  // Which criteria enter the total, and why each other one does not.
  const weightedAny = criteria.some(c => isNum(c.weight) && c.weight > 0);
  const omit = new Map<string, string>();
  for (const c of criteria) {
    if (!isNum(c.weight)) omit.set(c.id, c.weight === undefined || c.weight === null ? "no weight" : "a weight that is not a number");
    else if (c.weight < 0) omit.set(c.id, "a negative weight");
    else if (c.weight === 0) omit.set(c.id, "weight 0");
    else if (measuredOnly(c)) omit.set(c.id, "measured, not scaled to the ratings");
    else if (c.better === "none") omit.set(c.id, "no better direction");
  }
  const used = criteria.filter(c => !omit.has(c.id));
  const reversed = used.filter(c => c.better === "lower");
  const cannotReverse = reversed.length > 0 && !bounded;
  const totals = weightedAny && used.length && !cannotReverse ? alts.map(a => {
    const parts = used.map(c => { const r = ratingOf(c, a), { v, why } = valueOf(r); return { c, r, v, why, w: c.weight as number, x: v === null ? null : c.better === "lower" ? lo! + hi! - v : v }; });
    const ok = parts.filter(p => p.x !== null), gaps = parts.filter(p => p.x === null);
    const sum = ok.reduce((t, p) => t + p.w * (p.x as number), 0);
    return { a, ok, gaps, sum, best: bounded ? ok.reduce((t, p) => t + p.w * hi!, 0) : null };
  }) : null;

  const pips = (v: number) => { if (!bounded || !Number.isInteger(lo) || !Number.isInteger(hi) || hi! - lo! + 1 > 10) return ""; return '<span class="av-pips-row" aria-hidden="true">' + Array.from({ length: hi! - lo! + 1 }, (_, i) => '<i class="' + (lo! + i <= v ? "is-on" : "") + '"></i>').join("") + '</span>'; };
  const metricCell = (c: DecisionCriterion, a: string) => {
    if (!data || !c.metric) return "";
    const m = metricOf(data, c.metric);
    if (!m) return '<span class="av-dm-metric av-muted">' + icon("ruler") + '<span>The comparison names no metric <code>' + esc(c.metric) + '</code></span></span>';
    const s = summarize(evidenceAs(data, {}), m.id, {}).find(x => x.alternative === a);
    if (!s || (!s.n && !s.invalid)) return '<span class="av-dm-metric av-muted">' + icon("ruler") + '<span>' + esc(metricName(m)) + ': no values</span></span>';
    const h = headline(s, m);
    return '<button type="button" class="av-dm-metric"' + traceObs({ alt: a, metric: m.id }, metricName(m) + ": " + ctx.arms.label(a)) + '>' + icon("ruler") + '<span>' + esc(metricName(m)) + ': <b>' + esc(h.main) + '</b> <span class="av-muted">' + esc(h.sub) + (s.n && s.invalid ? " · " + fmtInt(s.invalid) + " invalid" : "") + '</span></span></button>';
  };
  const ratingHtml = (c: DecisionCriterion, a: string) => {
    const cell = cellOf(c.id, a), r = ratingOf(c, a), { v, why } = valueOf(r);
    const ev = Array.isArray(cell?.evidence) ? cell!.evidence : typeof cell?.evidence === "string" ? [cell.evidence] : [];
    const missing = r === null || r === undefined;
    const shown = missing ? (measuredOnly(c) ? "" : '<span class="av-muted"' + tipAttr("No rating given: missing, never zero") + '>not rated</span>')
      : '<span class="av-dm-rating"' + (v === null ? tipAttr("Not used in a total: " + why) : typeof r === "string" ? tipAttr(r + ": level " + v + " of " + levels.length) : "") + '><b class="av-num">' + esc(typeof r === "boolean" ? (r ? "yes" : "no") : String(r)) + '</b>' + (v !== null ? pips(v) : "") + (typeof r === "number" && labels[String(r)] ? '<span class="av-dm-word">' + esc(labels[String(r)]) + '</span>' : "") + (v === null && !(typeof r === "boolean") && (typeof r !== "string" || levels.length) ? '<span class="av-flag av-flag--warn">' + esc(why) + '</span>' : "") + '</span>';
    return '<td class="av-dm-cell' + (missing ? " is-missing" : "") + '" data-arm="' + esc(a) + '">' + shown + (text(cell?.text) ? '<span class="av-dm-text">' + inline(cell!.text) + '</span>' : "") + (ev.length ? '<ul class="av-dm-ev">' + ev.map(e => '<li>' + inline(e) + '</li>').join("") + '</ul>' : "") + metricCell(c, a) + '</td>';
  };
  const maxW = Math.max(0, ...criteria.map(c => (isNum(c.weight) && c.weight > 0 ? c.weight : 0)));
  const head = '<thead><tr><th scope="col">Criterion</th><th scope="col" class="av-dm-w">Weight</th>' + alts.map(a => '<th scope="col" data-arm="' + esc(a) + '">' + ctx.arms.tag(a, { id: false }) + '</th>').join("") + '</tr></thead>';
  const bodyRows = criteria.map(c => '<tr' + (omit.has(c.id) && weightedAny ? ' class="is-untotalled"' : "") + '><th scope="row"><span class="av-dm-crit">' + esc(critName(c)) + '</span>' + (c.better === "lower" ? '<span class="av-flag"' + tipAttr("Lower ratings are better on this criterion; a total counts it reversed") + '>lower is better</span>' : c.better === "none" ? '<span class="av-flag">no direction</span>' : "") + (text(c.description) ? '<span class="av-dm-desc">' + inline(c.description) + '</span>' : "") + (text(c.note) ? '<span class="av-dm-desc av-muted">' + inline(c.note) + '</span>' : "") + '</th>' +
    '<td class="av-dm-w av-num">' + (isNum(c.weight) ? '<b>' + esc(String(c.weight)) + '</b>' + (maxW && c.weight > 0 ? '<span class="av-dm-wbar" style="--v:' + (c.weight / maxW * 100).toFixed(1) + '%"></span>' : "") : '<span class="av-muted">—</span>') + '</td>' +
    alts.map(a => ratingHtml(c, a)).join("") + '</tr>').join("");
  const fmtN = (x: number) => (Number.isInteger(x) ? String(x) : String(Math.round(x * 100) / 100));
  const term = (p: { c: DecisionCriterion; v: number | null; w: number; x: number | null }) => fmtN(p.w) + "×" + (p.c.better === "lower" ? "(" + fmtN(lo! + hi!) + "−" + fmtN(p.v as number) + ")" : fmtN(p.x as number));
  const totalRow = totals ? '<tr class="av-dm-total"><th scope="row">Weighted total<span class="av-dm-desc">Σ weight × rating' + (reversed.length ? "; lower-is-better ratings counted as " + fmtN(lo! + hi!) + " − rating" : "") + '</span></th><td class="av-dm-w av-num"></td>' +
    totals.map(t => '<td class="av-dm-cell' + (t.gaps.length ? " is-incomplete" : "") + '" data-arm="' + esc(t.a) + '"><span class="av-dm-totalv av-num">' + (t.ok.length ? fmtN(t.sum) : "—") + (t.ok.length && t.best !== null ? '<span class="av-muted"> of ' + fmtN(t.best) + ' possible</span>' : "") + '</span>' +
      (t.gaps.length ? '<span class="av-flag av-flag--warn"' + tipAttr("Left out of this total: " + listWords(t.gaps.map(p => critName(p.c) + " (" + p.why + ")"))) + '>incomplete</span><span class="av-dm-gap av-muted">without ' + esc(listWords(t.gaps.map(p => critName(p.c)))) + '</span>' : "") +
      (t.ok.length ? '<span class="av-dm-math av-num">' + esc(t.ok.map(term).join(" + ") + " = " + fmtN(t.sum)) + '</span>' : "") + '</td>').join("") + '</tr>' : "";

  const notes: string[] = [];
  notes.push(levels.length ? "Levels, counted from one: " + levels.map((l, i) => l + " " + (i + 1)).join(", ") + "." + (weightedAny ? " A total counts them as those numbers, which treats the levels as evenly spaced." : "") : bounded ? "Ratings run from " + lo + " to " + hi + (Object.keys(labels).length ? " (" + Object.entries(labels).map(([k, v]) => k + " " + v).join(", ") + ")" : "") + "." : "The scale gives no min and max" + (lo !== null || hi !== null ? " together" : "") + ".");
  if (text(sc.note)) notes.push(text(sc.note));
  if (!weightedAny) notes.push((criteria.some(c => c.weight !== undefined) ? "No criterion carries a usable weight" : "No weights were given") + ", so no total is computed: the library never supplies weights.");
  else if (cannotReverse) notes.push(listWords(reversed.map(critName)) + (reversed.length === 1 ? " is" : " are") + " lower-is-better, but the scale gives no min and max to reverse " + (reversed.length === 1 ? "it" : "them") + " by, so no total is computed.");
  else if (!used.length) notes.push("No weighted criterion can enter a total, so none is computed.");
  else {
    notes.push("A weighted total is Σ weight × rating over the criteria with a usable weight, using the author’s weights and ratings exactly as given; it summarizes a judgment, it is not a measurement, and the order of the columns is not a ranking.");
    if (omit.size) notes.push("Not in the total: " + [...omit].map(([id, why]) => critName(criteria.find(c => c.id === id)!) + " (" + why + ")").join("; ") + ".");
    if (totals && totals.some(t => t.gaps.length)) notes.push("A total marked incomplete leaves out a weighted criterion without a usable rating for that alternative, so it cannot be compared with complete totals.");
  }
  if (strays) notes.push(plural(strays, "stray rating") + " name" + (strays === 1 ? "s" : "") + " a criterion or alternative this matrix does not list, so " + (strays === 1 ? "it is" : "they are") + " left out: " + listWords(uniq(strayNames)) + ".");
  if (repeats) notes.push(plural(repeats, "duplicate cell") + " repeat" + (repeats === 1 ? "s" : "") + " a criterion and alternative already rated; the first is used.");
  const noteHtml = notes.map((n, i) => '<p class="av-chart-note">' + (i === 0 ? icon("scale") : "") + esc(n) + '</p>').join("");
  return frame("decision-matrix", input, '<div class="av-table-wrap av-dm-wrap" tabindex="0" role="region" aria-label="Decision matrix"><table class="av-table av-dm">' + head + '<tbody>' + bodyRows + totalRow + '</tbody></table></div>' + noteHtml);
}

// ------------------------------------------------------------------ observations

const OBS_PAGE = 400;

export function observations(input: ObservationsInput, ctx: RenderContext): string {
  input = input || {};
  const data = cmpOf(input, ctx);
  if (!data) return frame("observations", input, empty("This view needs a comparison."));
  const f = filterOf(input);
  const wantMetrics = strings(input.metrics).concat(text(input.metric) ? [text(input.metric)] : []);
  const okAlt = (id: string) => (!f.alternatives || f.alternatives.includes(id)) && (!f.groups || (() => { const a = (data.alternatives || []).find(x => x.id === id); const p = Array.isArray(a?.group) ? a!.group.map(String) : typeof a?.group === "string" ? [a.group] : []; return f.groups!.every((g, i) => p[i] === g); })());
  const wantCases = f.cases ? f.cases.map(caseKey) : null;
  const okCase = (c: unknown) => !wantCases || wantCases.includes(caseKey(c));
  const status = observationStatus(data);
  const obs = (Array.isArray(data.observations) ? data.observations : []).map((o, i) => ({ o, i, why: status[i] })).filter(x => isObject(x.o) && okAlt(String(x.o.alternative)) && okCase(x.o.case) && (!wantMetrics.length || wantMetrics.includes(String(x.o.metric))));
  const aggs = (Array.isArray(data.aggregates) ? data.aggregates : []).filter(a => isObject(a) && okAlt(String(a.alternative)) && okCase(a.case) && (!wantMetrics.length || wantMetrics.includes(String(a.metric))));
  if (!obs.length && !aggs.length) return frame("observations", input, empty("No observations or supplied totals match."));
  const mName = (id: string) => metricName(metricOf(data, id), id);
  const cName = (c: unknown) => (caseKey(c) === NO_CASE ? "" : caseLabel(data, ctx, caseKey(c)));
  const levelsOf = new Map<string, string[]>();
  /** An observation's value in its metric's words, and the number a sort orders it by (null when it has none). */
  const valueOf = (o: Observation): { words: string; sort: number | null } => {
    const m = metricOf(data, String(o.metric)), v = o.value;
    if (v === null || v === undefined || v === "") return { words: "—", sort: null };
    if (m && m.kind === "binary" && (typeof v === "boolean" || v === 0 || v === 1)) return { words: v === true || v === 1 ? "yes" : "no", sort: v === true || v === 1 ? 1 : 0 };
    if (m && m.kind === "count" && isNum(v) && isNum(o.n) && o.n > 0) return { words: fmtInt(v) + " of " + fmtInt(o.n), sort: v / o.n };
    if (m && m.kind === "numeric" && isNum(v)) return { words: fmtVal(m, v), sort: v };
    if (m && m.kind === "rank" && isNum(v)) return { words: "place " + fmtInt(v), sort: v };
    if (m && m.kind === "ordinal") {
      if (!levelsOf.has(m.id)) levelsOf.set(m.id, ordinalLevels(data, m));
      const levels = levelsOf.get(m.id)!;
      // The level the engine reads it as: one observation summarized against the metric's own levels.
      const s = levels.length ? summarize({ alternatives: [], metrics: [{ ...m, levels }], observations: [{ ...o, alternative: "\u0000o", case: undefined }] } as unknown as Comparison, m.id).find(x => x.alternative === "\u0000o") : undefined;
      const i = s && s.counts ? s.counts.findIndex(c => c > 0) : -1;
      return i >= 0 ? { words: levels[i] + " · " + (i + 1) + " of " + levels.length, sort: i } : { words: String(v), sort: null };
    }
    if (typeof v === "boolean") return { words: v ? "yes" : "no", sort: v ? 1 : 0 };
    return { words: typeof v === "number" ? (isNum(v) ? fmtNum(v) : "not a finite number") : String(v), sort: isNum(v) ? v : null };
  };
  const valueText = (o: Observation) => valueOf(o).words;
  const altsIn = uniq(obs.map(x => String(x.o.alternative)).concat(aggs.map(a => String(a.alternative))));
  const metricsIn = uniq(obs.map(x => String(x.o.metric)).concat(aggs.map(a => String(a.metric))));
  const casesIn = uniq(obs.map(x => caseKey(x.o.case)).concat(aggs.map(a => caseKey(a.case))));
  const invalidN = obs.filter(x => x.why || x.o.valid === false).length;
  const select = (key: string, label: string, opts: Array<[string, string]>) => opts.length > 1 ? '<label class="av-select"><span class="av-select-label">' + esc(label) + '</span><select data-av-obs-filter="' + key + '"><option value="">All</option>' + opts.map(([v, t]) => '<option value="' + esc(v) + '">' + esc(t) + '</option>').join("") + '</select></label>' : "";
  // Row ids are this view's own, so the view can appear more than once in a report. A row's case is written as its
  // URI-encoded case key (as the trace links write it), so evidence naming no case never puts a control character in
  // markup and the case filter's values match the rows'.
  const rowId = ctx.uid("obs");
  const controls = obs.length || aggs.length ? '<div class="av-ledger-controls av-obs-controls" data-av-obs-controls>' +
    '<label class="av-searchbox">' + icon("search") + '<input type="search" data-av-obs-filter="q" placeholder="Search values, notes, excerpts, sources" aria-label="Search observations"></label>' +
    select("alt", "Alternative", altsIn.map(a => [a, ctx.arms.label(a)])) + select("metric", "Metric", metricsIn.map(mm => [mm, mName(mm)])) + select("case", "Case", casesIn.map(c => [encodeURIComponent(c), c === NO_CASE ? "No case named" : caseLabel(data, ctx, c)])) +
    (invalidN ? '<div class="av-seg" role="group" aria-label="Validity"><button type="button" class="av-seg-btn" aria-pressed="true" data-av-obs-valid="">All</button><button type="button" class="av-seg-btn" aria-pressed="false" data-av-obs-valid="valid">Valid</button><button type="button" class="av-seg-btn" aria-pressed="false" data-av-obs-valid="invalid">Invalid <span class="av-num">' + invalidN + '</span></button></div>' : "") +
    (obs.length && aggs.length ? '<div class="av-seg" role="group" aria-label="Evidence"><button type="button" class="av-seg-btn" aria-pressed="true" data-av-obs-kind="">All</button><button type="button" class="av-seg-btn" aria-pressed="false" data-av-obs-kind="observation">Observations</button><button type="button" class="av-seg-btn" aria-pressed="false" data-av-obs-kind="aggregate">Supplied totals <span class="av-num">' + fmtInt(aggs.length) + '</span></button></div>' : "") +
    '<span class="av-ledger-count av-num" data-av-obs-count aria-live="polite">' + plural(obs.length, "observation") + (aggs.length ? " · " + plural(aggs.length, "supplied total") : "") + '</span>' +
    '<button type="button" class="av-btn av-btn--ghost av-btn--sm" data-av-obs-csv>' + icon("download") + 'CSV of rows in view</button></div>' : "";
  const sortHead = (key: string, label: string) => '<th scope="col" aria-sort="none"><button type="button" class="av-sortbtn" data-av-obs-sort="' + key + '" aria-label="Sort by ' + esc(label.toLowerCase()) + '">' + esc(label) + icon("sort") + '</button></th>';
  const rows = obs.map(({ o, i, why }) => {
    const invalid = !!why || o.valid === false;
    const reason = why || text(o.invalid_reason) || (o.valid === false ? "marked invalid" : "");
    const q = [ctx.arms.label(String(o.alternative)), mName(String(o.metric)), cName(o.case), valueText(o), o.note, o.excerpt, o.source, o.unit, reason].filter(x => x !== undefined && x !== null && x !== "").join(" ").toLowerCase();
    const sortBy = invalid ? null : valueOf(o).sort;
    return '<tr id="' + esc(rowId + "-" + i) + '" data-obs="' + i + '" data-kind="observation"' + (sortBy !== null ? ' data-sort-value="' + sortBy + '"' : "") + ' data-alt="' + esc(o.alternative) + '" data-metric="' + esc(o.metric) + '" data-case="' + esc(encodeURIComponent(caseKey(o.case))) + '" data-valid="' + (invalid ? "invalid" : "valid") + '" data-q="' + esc(q) + '"' + (i >= OBS_PAGE ? ' data-av-page' : "") + '>' +
      '<td>' + ctx.arms.tag(String(o.alternative), { id: false }) + '</td><td class="av-obs-metric">' + esc(mName(String(o.metric))) + '</td><td class="av-obs-case">' + (cName(o.case) ? esc(cName(o.case)) : '<span class="av-muted">—</span>') + '</td>' +
      '<td class="av-obs-val">' + (invalid ? '<span class="av-inv-count">' + icon("slash") + 'invalid</span><span class="av-obs-reason">' + esc(reason) + '</span>' : '<b class="av-num">' + esc(valueText(o)) + '</b>') + '</td>' +
      '<td class="av-muted">' + esc(o.unit === undefined || o.unit === null ? "" : String(o.unit)) + '</td>' +
      // The note, the excerpt and where the observation came from read as one account, as in the supplied totals below:
      // a run path then shares the widest column instead of wrapping to a word per line in a column of its own.
      '<td class="av-obs-detail">' + (text(o.note) ? '<span class="av-obs-note">' + inline(o.note) + '</span>' : "") + (text(o.excerpt) ? message(o.excerpt, { label: "Excerpt", clamp: 3, cls: "av-msg--compact", title: "Excerpt: " + ctx.arms.label(String(o.alternative)) }) : "") +
      (text(o.source) || text(o.id) ? '<span class="av-obs-src">' + (text(o.source) ? sourceHtml(text(o.source)) : "") + (text(o.id) ? '<code class="av-obs-id">' + esc(o.id) + '</code>' : "") + '</span>' : "") +
      (text(o.note) || text(o.excerpt) || text(o.source) || text(o.id) ? "" : '<span class="av-muted">—</span>') + '</td></tr>';
  }).join("");
  const table = obs.length ? '<div class="av-table-wrap av-obs-wrap" tabindex="0" role="region" aria-label="Observations"><table class="av-table av-obs" data-av-obs-table><thead><tr>' + sortHead("alt", "Alternative") + sortHead("metric", "Metric") + sortHead("case", "Case") + sortHead("value", "Value") + '<th scope="col">Unit</th><th scope="col">Note, excerpt and source</th></tr></thead><tbody data-av-obs-body>' + rows + '</tbody></table>' +
    '<p class="av-empty" data-av-obs-empty hidden>No observation matches. <button type="button" class="av-linkbtn" data-av-obs-clear>Clear the filters</button></p>' +
    (obs.length > OBS_PAGE ? '<p class="av-chart-note" data-av-obs-more-note>Showing the first ' + fmtInt(OBS_PAGE) + ' of ' + fmtInt(obs.length) + '. <button type="button" class="av-linkbtn" data-av-obs-more>Show all</button></p>' : "") + '</div>' : "";
  const aggTable = aggs.length ? '<div class="av-subhead">' + icon("table") + 'Supplied totals</div><div class="av-table-wrap" tabindex="0" role="region" aria-label="Supplied totals"><table class="av-table av-obs"><thead><tr><th scope="col">Alternative</th><th scope="col">Metric</th><th scope="col">Case</th><th scope="col">Total</th><th scope="col">Source and note</th></tr></thead><tbody>' +
    aggs.map(a => { const am = metricOf(data, String(a.metric)), rated = isRate(am); const parts = [isNum(a.k) && isNum(a.n) ? fmtInt(a.k) + " of " + fmtInt(a.n) + (a.n > 0 && a.k >= 0 && a.k <= a.n ? " · " + fmtRate(a.k / a.n) : "") : "", isNum(a.mean) ? "mean " + fmtVal(metricOf(data, String(a.metric)), a.mean) : "", isNum(a.sd) ? "sd " + a.sd : "", isNum(a.median) ? "median " + fmtVal(am, a.median) : "", isNum(a.lo) && isNum(a.hi) ? "interval as reported " + (rated ? fmtRate(a.lo) + " to " + fmtRate(a.hi) : fmtVal(am, a.lo) + " to " + fmtVal(am, a.hi)) : "", isObject(a.counts) ? Object.entries(a.counts).map(([k, v]) => k + " " + v).join(", ") : "", !isNum(a.k) && isNum(a.n) ? "n " + a.n : ""].filter(Boolean); return '<tr data-kind="aggregate" data-alt="' + esc(a.alternative) + '" data-metric="' + esc(a.metric) + '" data-case="' + esc(encodeURIComponent(caseKey(a.case))) + '"><td>' + ctx.arms.tag(String(a.alternative), { id: false }) + '</td><td>' + esc(mName(String(a.metric))) + '</td><td>' + (cName(a.case) ? esc(cName(a.case)) : '<span class="av-muted">—</span>') + '</td><td class="av-num">' + esc(parts.join(" · ") || "—") + '</td><td>' + (text(a.source) ? sourceHtml(text(a.source)) : "") + (text(a.note) ? ' <span class="av-muted">' + inline(a.note) + '</span>' : "") + '</td></tr>'; }).join("") + '</tbody></table></div>' : "";
  const intro = '<p class="av-fail-intro"><b class="av-num">' + fmtInt(obs.length) + '</b> ' + (obs.length === 1 ? "observation" : "observations") + (invalidN ? ', <span class="av-inv-count">' + fmtInt(invalidN) + ' invalid</span> (kept, with why, never counted as a low value)' : "") + (aggs.length ? ' · ' + plural(aggs.length, "supplied total") : "") + '.</p>';
  return frame("observations", input, selectionNotes(data, ctx, f, altsIn, "") + intro + controls + table + aggTable + '<noscript><p class="av-chart-note">Every row is shown; filters need scripts.</p></noscript>');
}

/** A source as written. A source given as one complete web address is the author's link and opens when the reader
 * follows it; a web address inside other words stays text with a copy button, since the report opens offline. */
function sourceHtml(s: string): string {
  const whole = webAddress(s.trim());
  if (whole) return '<a class="av-obs-source" href="' + esc(whole) + '" rel="noopener noreferrer" target="_blank">' + esc(whole) + '</a>' + copyButton(whole, "Copy the address");
  const url = /\bhttps?:\/\/[^\s<>"']+/.exec(s);
  return '<span class="av-obs-source">' + inline(s) + '</span>' + (url ? copyButton(url[0], "Copy the address") : "");
}
/** The text itself when it is a single, complete http or https address, else null. */
function webAddress(s: string): string | null {
  // A host, then an optional path, query or fragment; no credentials, spaces, quotes or angle brackets. Matched as
  // text, so it reads the same wherever the report renders, with or without a URL parser.
  return /^https?:\/\/[A-Za-z0-9](?:[A-Za-z0-9.-]*[A-Za-z0-9])?(?::\d{1,5})?(?:[/?#][^\s<>"'`\\]*)?$/i.test(s) ? s : null;
}
