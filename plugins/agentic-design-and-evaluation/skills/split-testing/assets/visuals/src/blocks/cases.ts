/** Case by case: what each case asked, what counted as a pass, and how each arm did. The cases sit in a fixed stage:
 * choosing one swaps the dossier in place, so nothing else on the page moves; printed or without scripts, every dossier
 * is shown in turn. */
import type { RenderContext } from "../model";
import type { CasePair, TrialReport, TrialRun } from "../trial-model";
import { addedTurns, addedTurnsLabel, caseChecks, casePairs, invalidReason, judgeFor, judgePassWhen, judgeQuestion, judgeRole, outcomeOf, pairedOrder, passDifference, scenarioOf, selection, tally, trialAxes } from "../trial-model";
import { newcombe } from "../stats";
import { esc, fmtInt, fmtPct, hash, outcomeLabel, slug } from "../core";
import { failedConditions, failureCause, failureDetail, clip, oneLine } from "../failure";
import { frame, empty } from "./frame";
import type { FrameInput } from "./frame";
import { icon, inline, kn, listWords, message, meter, outcomeMark, pctRange, plural, prose, tipAttr, traceRuns } from "../ui";
import { caseName, caseTag, isObject, rateCell, runsOf, strings, text, trialOf } from "./common";
import { fmtPasses } from "./contrast";
import { claimId } from "../report";

export interface CaseGroup { label: string | number; cases: string[]; note?: string | number }
export type PairSpec = [string, string] | { base: string; variant?: string; variants?: string[] | Record<string, string>; label?: string; baseLabel?: string } | { suffix: string; label?: string; baseLabel?: string };
export interface CasesInput extends FrameInput {
  cases?: string[]; arms?: string[]; groups?: CaseGroup[]; pairs?: "auto" | "off" | PairSpec[]; index?: boolean;
  descriptions?: Record<string, string | string[]>;
}
export interface VariantSet { base: string; members: Array<{ case: string; label?: string }>; source: "auto" | "explicit"; /** The pair's own name for the base case, where the caller gave one. */ baseLabel?: string }

/** The element id of a case's dossier. */
export function caseAnchor(name: string): string { return slug(String(name), "case"); }

/** Case variants for a list of cases: found by content ("auto"), none ("off"), or as written. */
export function caseVariants(data: TrialReport, cases: string[], pairs: CasesInput["pairs"] = "auto"): { sets: VariantSet[]; notes: string[] } {
  const notes: string[] = [];
  const sets: VariantSet[] = [];
  const add = (base: string, member: string, label: string | undefined, source: VariantSet["source"], baseLabel?: string) => {
    if (!cases.includes(base) || !cases.includes(member) || base === member) { notes.push("Left out " + base + " → " + member + ": both must be cases of this view."); return; }
    if (sets.some(s => s.members.some(m => m.case === member))) { notes.push("Left out " + base + " → " + member + ": " + member + " is already a variant of another case."); return; }
    let set = sets.find(s => s.base === base);
    if (!set) { set = { base, members: [], source }; sets.push(set); }
    if (baseLabel && !set.baseLabel) set.baseLabel = baseLabel;
    set.members.push({ case: member, ...(label ? { label } : {}) });
  };
  if (pairs === "off") return { sets, notes };
  if (pairs === "auto" || pairs === undefined || !Array.isArray(pairs)) {
    for (const p of casePairs(data)) if (cases.includes(p.base) && cases.includes(p.variant)) add(p.base, p.variant, p.label, "auto");
    return { sets, notes };
  }
  for (const p of pairs) {
    if (Array.isArray(p)) { if (typeof p[0] === "string" && typeof p[1] === "string") add(p[0], p[1], undefined, "explicit"); continue; }
    if (!isObject(p)) continue;
    if ("suffix" in p && typeof p.suffix === "string" && p.suffix) {
      const suffix = p.suffix, found = cases.filter(c => c.endsWith(suffix) && c.length > suffix.length && cases.includes(c.slice(0, -suffix.length)));
      if (!found.length) notes.push("No case of this view ends with “" + suffix + "” while its base case also ran, so that suffix pairs nothing.");
      for (const c of found) add(c.slice(0, -suffix.length), c, text(p.label) || undefined, "explicit", text(p.baseLabel) || undefined);
      continue;
    }
    const q = p as { base?: unknown; variant?: unknown; variants?: unknown; label?: unknown; baseLabel?: unknown };
    if (typeof q.base !== "string") continue;
    const baseLabel = text(q.baseLabel) || undefined;
    if (typeof q.variant === "string") add(q.base, q.variant, text(q.label) || undefined, "explicit", baseLabel);
    if (Array.isArray(q.variants)) { for (const v of q.variants) if (typeof v === "string") add(q.base, v, text(q.label) || undefined, "explicit", baseLabel); }
    else if (isObject(q.variants)) { for (const [v, l] of Object.entries(q.variants)) add(q.base, v, text(l) || text(q.label) || undefined, "explicit", baseLabel); }
  }
  return { sets, notes };
}

/** Run marks: each names its case, arm, repeat and outcome, in its label and in the tip a pointer or focus shows. */
function dots(ctx: RenderContext, runs: TrialRun[]): string {
  return runs.slice().sort((a, b) => (a.repeat ?? 0) - (b.repeat ?? 0)).map(r => {
    const o = outcomeOf(r), i = ctx.runIndex.get(r);
    const said = caseName(ctx, r.scenario) + " · " + ctx.arms.label(r.arm) + (typeof r.repeat === "number" ? " · repeat " + r.repeat : "") + " · " + outcomeLabel[o];
    return '<button type="button" class="av-rd av-rd--' + o + '" data-av-run="' + i + '" tabindex="-1" aria-label="' + esc(said) + '"' + tipAttr(said) + '>' + outcomeMark(o) + '</button>';
  }).join("");
}

/** Lines enough to show a text whole: a pass criterion or judge question decided the runs, so it is never clamped. */
const whole = (t: string) => Math.max(6, t.split(/\r\n?|\n/).length + 1, Math.ceil(t.length / 90) + 1);

export function cases(input: CasesInput, ctx: RenderContext): string {
  const data = trialOf(ctx);
  if (!data) return frame("cases", input, empty("This view needs the trial's runs."));
  const axes = trialAxes(data);
  const caseSel = selection(input.cases, axes.cases), armSel = selection(input.arms, axes.arms);
  const list = caseSel.ids, arms = armSel.ids;
  const notes: string[] = [
    ...(caseSel.unknown.length ? ["Not cases of this trial, so left out: " + listWords(caseSel.unknown) + "."] : []),
    ...(armSel.unknown.length ? ["Not arms of this trial, so left out: " + listWords(armSel.unknown) + "."] : []),
  ];
  const notesHtml = (ns: string[]) => ns.map(n => '<p class="av-chart-note">' + icon("alert") + esc(n) + '</p>').join("");
  if (!list.length || !arms.length) return frame("cases", input, empty("None of the " + (!list.length ? "cases" : "arms") + " this view names ran in this trial, so it shows no runs.") + notesHtml(notes));
  const variants = caseVariants(data, list, input.pairs === undefined ? "auto" : input.pairs);
  notes.push(...variants.notes);
  const { sets } = variants;
  // A pair without a label of its own is named by the turns it adds, where it adds turns.
  const pairs: CasePair[] = sets.flatMap(s => s.members.map(m => { const extra = addedTurns(scenarioOf(data, s.base), scenarioOf(data, m.case)); return { base: s.base, variant: m.case, label: m.label || (extra && extra.length ? addedTurnsLabel(extra) : "variant") }; }));
  const baseLabels = new Map(sets.filter(s => s.baseLabel).map(s => [s.base, s.baseLabel!]));
  const caseList = pairedOrder(list, pairs);
  if (!caseList.length) return frame("cases", input, empty("No case ran."));
  // Each case's dossier id, with its tab's beside it, unique in the render: the first view to show a case keeps
  // caseAnchor(case), so links to it from other views reach that dossier; a second copy of this view gets ids of its
  // own, and its tabs, steps and variant links stay within it.
  const anchors = new Map(caseList.map(c => [c, claimId(ctx, caseAnchor(c), ["-tab"])]));
  const anchorOf = (c: string) => anchors.get(c) || caseAnchor(c);
  const groups = (Array.isArray(input.groups) ? input.groups : []).filter(g => isObject(g) && text(g.label)).map(g => ({ label: text(g.label), cases: strings(g.cases), note: text(g.note) }));
  const groupOf = (c: string) => groups.find(g => g.cases.includes(c));
  const desc = isObject(input.descriptions) ? input.descriptions : {};
  const multi = arms.length > 1;
  const uid = hash(caseList.join("|") + (input.id || ""));
  const passWords = (d: number | null) => d === null ? "" : '<span class="av-dos-passes av-num">' + esc(fmtPasses(d)) + '</span>';

  const dossier = (c: string, i: number) => {
    const sc = scenarioOf(data, c);
    const pair = pairs.find(p => p.variant === c);
    const variantsOf = pairs.filter(p => p.base === c);
    const runsAll = runsOf(ctx, arms, [c]);
    const t = tally(runsAll);
    const description = prose(desc[c], "av-prose") || (sc && typeof sc.description === "string" && sc.description ? prose(sc.description, "av-prose") : "");
    const followups = Array.isArray(sc?.followups) ? sc!.followups!.filter(f => typeof f === "string") : [];
    const required = Array.isArray(sc?.required) ? sc!.required!.filter(x => typeof x === "string") : [];
    const jq = judgeQuestion(sc), jp = judgePassWhen(sc);
    // The judge decides the pass only where the plan asks a question without judge_required: false.
    const judging = judgeRole(sc), decides = judging === "decides", advisory = judging === "advisory";
    const unjudged = decides ? arms.filter(a => !judgeFor(data, a)) : [];
    const asks = '<div class="av-dos-part"><p class="av-dim-title">' + icon("quote") + 'What it asked</p>' + (sc && typeof sc.prompt === "string" ? message(sc.prompt, { label: "Prompt", clamp: 10, title: "Prompt: " + caseName(ctx, c) }) : '<p class="av-muted">The plan records no prompt for this case.</p>') +
      followups.map((f, k) => message(f, { label: "Follow-up " + (k + 1), clamp: 6, title: "Follow-up " + (k + 1) + ": " + caseName(ctx, c) })).join("") +
      (description ? "" : '<p class="av-muted">The plan records no description for this case.</p>') + '</div>';
    const role = sc && typeof sc.judge_role === "string" && sc.judge_role ? sc.judge_role : "";
    const passWhen = '<div class="av-dos-part"><p class="av-dim-title">' + icon("target") + 'What counted as a pass</p>' +
      (required.length ? '<p class="av-dos-req">' + (required.length === 1 ? "The required check " : "Every required check ") + required.map(r => '<code>' + esc(r) + '</code>').join(" ") + " had to hold" + (decides ? ", and the judge had to pass it." : ".") + '</p>'
        : decides ? '<p class="av-dos-req">The judge decided the pass.</p>' : '<p class="av-dos-req av-muted">The plan names no required check' + (advisory ? "" : " and no judge question") + ' for this case.</p>') +
      (advisory ? '<p class="av-dos-req av-muted">' + icon("judge") + 'The judge was asked, but its verdict was advisory (<code>judge_required: false</code>): it did not decide the pass.</p>' : "") +
      (unjudged.length ? '<p class="av-identcheck is-bad">' + icon("alert") + '<span>No judge is named for ' + esc(listWords(unjudged.map(a => ctx.arms.label(a)))) + ': neither the plan nor the arm names one, so ' + (unjudged.length === 1 ? "its" : "their") + ' runs of this case cannot be judged and are invalid.</span></p>' : "") +
      (jq ? message(jq, { label: "Judge question", clamp: whole(jq) }) : "") + (jp ? message(jp, { label: "The judge passes it when", clamp: whole(jp) }) : "") + (role ? message(role, { label: "Judge role", clamp: 6 }) : "") +
      (sc && typeof sc.artifact === "string" && sc.artifact ? '<p class="av-chart-note">Artifact: <code>' + esc(sc.artifact) + '</code></p>' : "") + '</div>';
    const results = '<div class="av-dos-part"><p class="av-dim-title">' + icon("grid") + (multi ? "How each arm did" : "How it went") + '</p><div class="av-dos-results">' + arms.map(a => {
      const rs = runsOf(ctx, [a], [c]);
      if (!rs.length) return '<div class="av-dos-arm is-unrun" data-arm="' + esc(a) + '"><div class="av-dos-arm-label">' + ctx.arms.tag(a) + '</div><p class="av-muted">Did not run this case.</p></div>';
      const ta = tally(rs);
      let vs = "";
      if (pair) {
        const tb = tally(runsOf(ctx, [a], [pair.base]));
        const d = ta.valid && tb.valid ? ta.pass / ta.valid - tb.pass / tb.valid : null;
        const iv = d !== null && ta.interval && tb.interval ? newcombe(ta.pass, ta.valid, tb.pass, tb.valid) : null;
        vs = d === null ? "" : '<span class="av-dos-vs"' + tipAttr("Against its base case, " + caseName(ctx, pair.base) + ": " + (tb.pass + " of " + tb.valid)) + '>' + (d > 0 ? "+" : d < 0 ? "−" : "±") + Math.abs(Math.round(d * 100)) + ' pts vs base' + (iv ? ' <span class="av-muted">(' + (iv[0] > 0 ? "+" : iv[0] < 0 ? "−" : "") + Math.abs(Math.round(iv[0] * 100)) + " to " + (iv[1] > 0 ? "+" : iv[1] < 0 ? "−" : "") + Math.abs(Math.round(iv[1] * 100)) + ')</span>' : "") + '</span>' + passWords(passDifference(ta.pass, ta.valid, tb.pass, tb.valid));
      }
      return '<div class="av-dos-arm" data-arm="' + esc(a) + '"><div class="av-dos-arm-label">' + ctx.arms.tag(a) + '</div><div class="av-dos-dots" data-av-roving>' + dots(ctx, rs) + '</div><div class="av-dos-rate">' + '<button type="button" class="av-cellbtn"' + traceRuns({ arm: a, case: c }, ctx.arms.label(a) + " on " + caseName(ctx, c)) + '>' + rateCell(ta, { units: false }) + '</button>' + vs + '</div></div>';
    }).join("") + '</div></div>';
    // Why runs failed here: runs that missed the same conditions together, with what their records say, most common first.
    const failed = runsAll.filter(r => r.passed === false);
    const causes = new Map<string, { title: string; runs: TrialRun[] }>();
    for (const r of failed) {
      const cond = failedConditions(r, sc), names = cond.checks.map(u => u.name);
      const key = names.join("\u0001") + (cond.judge ? "\u0002judge" : "");
      const judgeWords = r.judge?.verdict === "fail" ? "the judge said fail" : "the judge did not pass it";
      const title = names.length ? (names.length === 1 ? "Required check " : "Required checks ") + listWords(names.map(n => '<code>' + esc(n) + '</code>')) + " did not hold" + (cond.judge ? "; " + judgeWords : "")
        : cond.judge ? judgeWords.charAt(0).toUpperCase() + judgeWords.slice(1) : "Failed with no recorded cause";
      const g = causes.get(key) || { title, runs: [] };
      if (g.title !== title && cond.judge && !names.length) g.title = "The judge did not pass it";
      g.runs.push(r); causes.set(key, g);
    }
    const said = (r: TrialRun): string => {
      const cond = failedConditions(r, sc), reason = oneLine(r.judge?.reason), verdict = oneLine(r.judge?.verdict);
      const judgeSaid = cond.judge ? (verdict && verdict !== "fail" ? "Verdict “" + verdict + "”" + (reason ? ": " + reason : "") : reason) : "";
      if (!cond.checks.length) return cond.judge ? judgeSaid : failureCause(r, sc).text;
      const d = failureDetail(r, sc);
      return d ? d.name + ": " + d.value : judgeSaid ? "Judge: " + judgeSaid : "";
    };
    const why = failed.length ? '<div class="av-dos-part"><p class="av-dim-title">' + icon("x") + 'Why runs failed here</p><ul class="av-causes">' + [...causes.values()].sort((a, b) => b.runs.length - a.runs.length).slice(0, 8).map(g => {
      const by = new Map<string, TrialRun[]>();
      for (const r of g.runs) { const s = clip(said(r), 260); by.set(s, [...(by.get(s) || []), r]); }
      const varied = [...by].sort((a, b) => Number(!a[0]) - Number(!b[0]) || b[1].length - a[1].length);
      const perArm = multi ? '<span class="av-cause-arms">' + arms.filter(a => g.runs.some(r => r.arm === a)).map(a => '<span class="av-cause-arm">' + ctx.arms.glyph(a) + esc(ctx.arms.label(a)) + ' <b class="av-num">×' + g.runs.filter(r => r.arm === a).length + '</b></span>').join(" ") + '</span>' : "";
      return '<li><span class="av-cause-n av-num">' + g.runs.length + '×</span><span class="av-cause-text">' + g.title + '</span>' + perArm +
        '<ul class="av-cause-varied">' + varied.map(([s, rs]) => '<li class="av-cause-said">' + (s ? '<q>' + esc(s) + '</q>' : '<span class="av-muted">Nothing more was recorded.</span>') + (varied.length > 1 || rs.length > 1 ? ' <span class="av-num av-muted">' + rs.length + '×</span>' : "") + '<span class="av-cause-runs">' + dots(ctx, rs) + '</span></li>').join("") + '</ul></li>';
    }).join("") + '</ul>' + (causes.size > 8 ? '<p class="av-chart-note">' + plural(causes.size - 8, "more cause") + ' in the ledger.</p>' : "") + '</div>' : "";
    // Why runs were invalid here, by the reason trial.py recorded.
    const invalidRuns = runsAll.filter(r => r.passed !== true && r.passed !== false);
    const codes = new Map<string, TrialRun[]>();
    for (const r of invalidRuns) { const k = oneLine(r.invalid_reason) || (r.status && r.status !== "ok" ? oneLine(r.status) : ""); codes.set(k, [...(codes.get(k) || []), r]); }
    const invalidHtml = invalidRuns.length ? '<div class="av-dos-part"><p class="av-dim-title">' + icon("alert") + 'Why runs were invalid here</p><ul class="av-causes av-causes--invalid">' + [...codes].sort((a, b) => b[1].length - a[1].length).map(([k, rs]) =>
      '<li class="av-inv-reason"><span class="av-cause-n av-num">' + rs.length + '×</span><span class="av-cause-text">' + (k ? '<code>' + esc(k) + '</code> ' + inline(invalidReason(k).text) : "No reason was recorded.") + '</span><span class="av-cause-runs">' + dots(ctx, rs) + '</span></li>').join("") + '</ul><p class="av-chart-note">Invalid runs have no result: they count neither as passes nor as failures.</p></div>' : "";
    // Checks recorded in this case.
    const cc = caseChecks(data, c, arms);
    const checkRows = [...cc.required.map(r => ({ name: r.name, req: true, cells: r.cells })), ...(cc.judge ? [{ name: "judge", req: true, cells: cc.judge }] : []), ...cc.measures.filter(m => m.kind === "boolean").map(m => ({ name: m.name, req: false, cells: m.cells }))];
    const checksHtml = checkRows.length ? '<div class="av-dos-part"><p class="av-dim-title">' + icon("check") + 'Checks over valid runs</p><div class="av-table-wrap" tabindex="0" role="region" aria-label="Checks in this case"><table class="av-table av-table--mini"><thead><tr><th scope="col">Check</th>' + arms.map(a => '<th scope="col">' + ctx.arms.tag(a, { id: false }) + '</th>').join("") + '</tr></thead><tbody>' +
      checkRows.map(r => '<tr' + (r.req ? "" : ' class="is-measure"') + '><th scope="row">' + (r.name === "judge" ? icon("judge") + "Judge said pass" : '<code>' + esc(r.name) + '</code>') + (r.req ? "" : ' <span class="av-flag">recorded</span>') + '</th>' + arms.map(a => { const x = (r.cells as Record<string, { k: number; n: number }>)[a]; return '<td>' + (x && x.n ? '<span class="av-knc">' + meter(x.k, x.n, r.req ? "pass" : "accent") + kn(x.k, x.n) + '</span>' : '<span class="av-muted">—</span>') + '</td>'; }).join("") + '</tr>').join("") + '</tbody></table></div></div>' : "";
    const nav = '<div class="av-dos-nav">' + (i > 0 ? '<a class="av-btn av-btn--ghost" href="#' + anchorOf(caseList[i - 1]) + '" data-av-case-step="-1">' + icon("arrow-left") + esc(caseName(ctx, caseList[i - 1])) + '</a>' : "<span></span>") + (i < caseList.length - 1 ? '<a class="av-btn av-btn--ghost" href="#' + anchorOf(caseList[i + 1]) + '" data-av-case-step="1">' + esc(caseName(ctx, caseList[i + 1])) + icon("arrow-right") + '</a>' : "") + '</div>';
    const group = groupOf(c);
    const baseTally = pair ? tally(runsOf(ctx, arms, [pair.base])) : null;
    return '<section class="av-dossier" id="' + anchorOf(c) + '" data-case="' + esc(c) + '" role="tabpanel" aria-labelledby="' + anchorOf(c) + '-tab" tabindex="-1">' +
      '<header class="av-dos-head"><p class="av-dos-kicker av-num">Case ' + (i + 1) + ' of ' + caseList.length + (group ? ' · ' + esc(group.label) : "") + '</p>' + (group?.note && input.index === false ? '<p class="av-dos-group-note av-muted">' + esc(group.note) + '</p>' : "") + '<h4 class="av-dos-title">' + caseTag(ctx, c, pairs) + (baseLabels.has(c) ? '<span class="av-variant-tag">' + esc(baseLabels.get(c)!) + '</span>' : "") + '</h4>' +
      (pair ? '<p class="av-dos-variant">' + icon("split") + 'A variant of <a href="#' + anchorOf(pair.base) + '" data-av-case-link>' + esc(caseName(ctx, pair.base)) + '</a>' + (baseLabels.has(pair.base) ? ' (' + esc(baseLabels.get(pair.base)!) + ')' : "") + ': ' + esc(pair.label || "variant") + '</p>' : variantsOf.length ? '<p class="av-dos-variant">' + icon("split") + 'Also run as ' + variantsOf.map(p => '<a href="#' + anchorOf(p.variant) + '" data-av-case-link>' + esc(caseName(ctx, p.variant)) + '</a> (' + esc(p.label) + ')').join(", ") + '</p>' : "") +
      '<p class="av-dos-sum av-num">' + (t.valid ? '<b>' + fmtInt(t.pass) + '</b> of ' + fmtInt(t.valid) + ' valid runs passed' + (multi ? " across all arms" : "") + (t.interval && !multi ? " · " + fmtPct(t.rate) + " (95% " + pctRange(t.interval) + ")" : "") : "No valid run") + (t.invalid ? ' · <span class="av-inv-count">' + plural(t.invalid, "invalid run") + '</span>' : "") +
      (baseTally && passDifference(t.pass, t.valid, baseTally.pass, baseTally.valid) !== null ? ' · ' + passWords(passDifference(t.pass, t.valid, baseTally.pass, baseTally.valid)) + ' against ' + esc(caseName(ctx, pair!.base)) + ' (' + fmtInt(baseTally.pass) + ' of ' + fmtInt(baseTally.valid) + ')' : "") + '</p></header>' +
      (description ? '<div class="av-dos-desc">' + description + '</div>' : "") + results + asks + passWhen + why + invalidHtml + checksHtml + nav + '</section>';
  };

  const index = input.index === false ? "" : '<div class="av-cases-index" role="tablist" aria-orientation="vertical" aria-label="Cases">' + caseList.map((c, i) => {
    const t = tally(runsOf(ctx, arms, [c]));
    const pips = arms.map(a => { const ta = tally(runsOf(ctx, [a], [c])); return '<span class="av-pip" style="--c:' + ctx.arms.color(a) + ';--v:' + (ta.valid ? (ta.pass / ta.valid * 100).toFixed(1) : 0) + '%"' + (ta.valid ? "" : ' data-empty') + '></span>'; }).join("");
    const isVariant = pairs.some(p => p.variant === c);
    const g = groupOf(c), prev = i > 0 ? groupOf(caseList[i - 1]) : undefined;
    return (g && g !== prev ? '<p class="av-cases-group">' + esc(g.label) + (g.note ? '<span class="av-cases-group-note">' + esc(g.note) + '</span>' : "") + '</p>' : "") + '<a class="av-case-tab' + (isVariant ? " is-variant" : "") + '" role="tab" id="' + anchorOf(c) + '-tab" href="#' + anchorOf(c) + '" aria-controls="' + anchorOf(c) + '" aria-selected="' + (i === 0 ? "true" : "false") + '" data-av-case-tab="' + esc(c) + '"><span class="av-case-tab-name">' + esc(caseName(ctx, c)) + (isVariant ? '<span class="av-variant-tag">' + esc(pairs.find(p => p.variant === c)?.label || "variant") + '</span>' : baseLabels.has(c) ? '<span class="av-variant-tag">' + esc(baseLabels.get(c)!) + '</span>' : "") + '</span><span class="av-case-tab-meta"><span class="av-pips" aria-hidden="true">' + pips + '</span><span class="av-num">' + (t.valid ? fmtInt(t.pass) + "/" + fmtInt(t.valid) : "—") + '</span></span></a>';
  }).join("") + '</div>';
  const legend = multi ? '<div class="av-legend av-cases-legend">' + arms.map(a => '<span class="av-lg">' + ctx.arms.glyph(a) + esc(ctx.arms.label(a)) + '</span>').join("") + '<span class="av-lg av-lg--note">bars: each arm’s pass rate in the case</span></div>' : "";
  return frame("cases", input, '<div class="av-cases' + (index ? "" : " no-index") + '" data-av-cases="' + uid + '">' + index + '<div class="av-cases-stage" data-av-cases-stage>' + caseList.map(dossier).join("") + '</div></div>' + legend + notesHtml(notes));
}
