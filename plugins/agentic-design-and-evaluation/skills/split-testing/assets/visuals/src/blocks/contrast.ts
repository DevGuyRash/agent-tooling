/** Differences between pass rates: first minus second, in percentage points, with a 95% Newcombe interval where each
 * side repeats a single case. A difference pooled over several cases keeps its counts and carries no interval; its
 * cases follow it, each with its own. Identical copies show how far chance alone moves a difference. */
import type { RenderContext } from "../model";
import type { TrialRun } from "../trial-model";
import { casePairs, passDifference, selection, tally, trialAxes } from "../trial-model";
import { caseKey, countPooling, newcombe, placement } from "../stats";
import { axisTicks, esc, fmtInt, isNum } from "../core";
import { frame, empty } from "./frame";
import type { FrameInput } from "./frame";
import { axisRow, dataTable, gridStyle, icon, inline, intervalMark, listWords, plural, refLine, scale, tipAttr, traceRuns } from "../ui";
import type { RunFilter } from "../ui";
import { caseName, caseTag, isObject, ptsLabel, runsOf, strings, text, trialOf } from "./common";

export interface ContrastSide { label?: string | number; arms?: string[]; arm?: string; cases?: string[]; case?: string }
export interface ContrastRow { label?: string | number; arm?: string; vs?: string; note?: string | number; k1: number; n1: number; k2: number; n2: number; cases?: number; invalid1?: number; invalid2?: number; identical?: boolean }
export interface ContrastInput extends FrameInput {
  rows?: ContrastRow[]; independent?: boolean; baseline?: string | string[]; arms?: string[]; cases?: string[];
  a?: ContrastSide; b?: ContrastSide; pair?: { suffix: string | number } | string | number; by?: "arm" | "case" | "none";
  identical?: string[][]; threshold?: number | { value: number; label?: string | number }; sort?: "identity" | "difference"; method?: boolean;
}

/** A difference of two rates in percentage points ("+12 pts", "−0.4 pts"); a dash when there is none. */
export function fmtPoints(x: number | null | undefined): string { return isNum(x) ? ptsLabel(x) : "—"; }

/** A change in passes ("+2 passes", "−1 pass", "no change in passes"), for two sides with the same number of valid runs
 * (trial-model passDifference decides when there is one). */
export function fmtPasses(d: number): string {
  return d === 0 ? "no change in passes" : (d > 0 ? "+" : "−") + fmtInt(Math.abs(d)) + (Math.abs(d) === 1 ? " pass" : " passes");
}

/** The suffix that turns base case names into variant names: the ending shared by the most names that extend another
 * case's name at a separator ("-followup" for "intake" and "intake-followup"), or null. */
export function variantSuffix(cases: string[]): string | null {
  const names = [...new Set((Array.isArray(cases) ? cases : []).filter((c): c is string => typeof c === "string" && c !== ""))];
  const counts = new Map<string, number>();
  for (const v of names) for (const b of names) {
    if (v === b || !v.startsWith(b)) continue;
    const s = v.slice(b.length);
    if (/^[^\p{L}\p{N}]/u.test(s)) counts.set(s, (counts.get(s) || 0) + 1);
  }
  let best: string | null = null, most = 0;
  for (const [s, n] of [...counts].sort((x, y) => (x[0] < y[0] ? -1 : x[0] > y[0] ? 1 : 0))) if (n > most) { best = s; most = n; }
  return best;
}

interface Side { k: number; n: number; inv: number; pooled: number | null; over: string; mixed: boolean; /** Counts a row gave that cannot be read as runs, and those counts as given. */ bad?: "missing" | "impossible"; given?: string }
interface DRow {
  level: 0 | 1; head: string; plain: string; arm?: string; caseId?: string;
  a: Side; b: Side; d: number | null; iv: [number, number] | null; identical: boolean; note: string; band: number | null; trace: string;
  /** Runs both sides count: their samples are not independent, so no interval. */ shared: number;
  /** Why the sides weight the cases too differently for the pooled difference to stand alone, or "". */ uneven: string;
}

/** The largest gap between the sides' shares of one case's valid runs a pooled row can carry unmarked. */
const MIX_GAP = 0.1;
const BY = ["arm", "case", "none"];

const sideOf = (runs: TrialRun[]): Side => {
  const t = tally(runs);
  const mixed = runs.some(r => Array.isArray(r.mixed_conditions) && r.mixed_conditions.length > 0);
  return { k: t.pass, n: t.valid, inv: t.invalid, pooled: t.valid ? (t.interval ? 0 : mixed ? null : t.cases) : 0, over: t.over, mixed };
};
const usable = (a: Side, b: Side) => !a.bad && !b.bad && a.n > 0 && b.n > 0;
const diffOf = (a: Side, b: Side) => (usable(a, b) ? a.k / a.n - b.k / b.n : null);
const ivOf = (a: Side, b: Side, shared = 0) => (usable(a, b) && !shared && a.pooled === 0 && b.pooled === 0 ? newcombe(a.k, a.n, b.k, b.n) : null);
const passesOf = (a: Side, b: Side) => (usable(a, b) ? passDifference(a.k, a.n, b.k, b.n) : null);
const sharedOf = (x: TrialRun[], y: TrialRun[]) => { const s = new Set(y); return x.filter(r => s.has(r)).length; };

export function contrast(input: ContrastInput, ctx: RenderContext): string {
  input = input || {};
  const data = trialOf(ctx);
  const explicit = Array.isArray(input.rows) && input.rows.length > 0;
  if (!explicit && !data) return frame("contrast", input, empty("This view needs the trial's runs, or rows of counts."));
  const axes = data ? trialAxes(data) : { arms: [] as string[], cases: [] as string[] };
  const notes: string[] = [];
  const thrRaw = isNum(input.threshold) ? input.threshold : isObject(input.threshold) && isNum((input.threshold as { value?: unknown }).value) ? (input.threshold as { value: number }).value : null;
  // A threshold is a difference of shares; one outside −1 to 1 is reported, never rescaled into range.
  if (thrRaw !== null && Math.abs(thrRaw) > 1) notes.push("A threshold is a difference between pass rates as shares, from −1 to 1 (0.15 for 15 points); " + thrRaw + " is outside that range, so none is drawn.");
  const thr = thrRaw === null || Math.abs(thrRaw) > 1 ? null : thrRaw;
  const thrLabel = thr === null ? "" : (isObject(input.threshold) && text((input.threshold as { label?: unknown }).label)) || "Threshold " + fmtPoints(thr);
  const by0 = typeof input.by === "string" && BY.includes(input.by) ? input.by : undefined;
  if (input.by !== undefined && !by0) notes.push("“by” is one of arm, case or none; " + JSON.stringify(input.by) + " was ignored.");
  const rows: DRow[] = [];
  const sideA = isObject(input.a) ? input.a : null, sideB = isObject(input.b) ? input.b : null;
  let firstWord = text(sideA?.label) || "first", secondWord = text(sideB?.label) || "second", modeNote = text(sideA?.label) || text(sideB?.label) ? firstWord + " minus " + secondWord + "." : "";
  let floored = false;
  const armLabel = (a: string) => ctx.arms.label(a);
  const trace = (fs: RunFilter[], title: string) => traceRuns(fs, title);
  const caseMix = (ra: TrialRun[], rb: TrialRun[], wa: string, wb: string): string => {
    const share = (rs: TrialRun[]) => { const m = new Map<string, number>(); let n = 0; for (const r of rs) if (r.passed === true || r.passed === false) { m.set(r.scenario, (m.get(r.scenario) || 0) + 1); n++; } return { m, n }; };
    const A = share(ra), B = share(rb);
    if (A.m.size < 2 || !A.n || !B.n || A.m.size !== B.m.size || [...A.m.keys()].some(c => !B.m.has(c))) return "";
    let worst = "", gap = 0;
    for (const [c, k] of A.m) { const g = Math.abs(k / A.n - B.m.get(c)! / B.n); if (g > gap) { gap = g; worst = c; } }
    const pct = (x: number) => Math.round(x * 100) + "%";
    return gap >= MIX_GAP ? "The sides weight the cases differently: " + caseName(ctx, worst) + " is " + pct(A.m.get(worst)! / A.n) + " of " + wa + "’s valid runs and " + pct(B.m.get(worst)! / B.n) + " of " + wb + "’s, so the pooled difference mixes how hard each case is with the difference between the sides; read the cases." : "";
  };
  const row = (r: Omit<DRow, "d" | "iv" | "shared" | "uneven"> & { shared?: number; uneven?: string }): DRow => ({ ...r, shared: r.shared || 0, uneven: r.uneven || "", d: diffOf(r.a, r.b), iv: ivOf(r.a, r.b, r.shared || 0) });

  if (explicit) {
    const perCase = (arm: string | undefined): number[] | null => {
      if (!data || !arm || !axes.arms.includes(arm)) return null;
      const m = new Map<string, number>();
      for (const r of data.runs || []) if (r.arm === arm && r.passed !== null && r.passed !== undefined) m.set(caseKey(r.scenario), (m.get(caseKey(r.scenario)) || 0) + 1);
      return [...m.values()];
    };
    // Counts are whole runs: a fraction is floored (and said so), a value that is no finite number is missing, and a
    // count that cannot happen (negative, or more passes than valid runs) stays visible as it was given, without a rate.
    const count = (v: unknown): number | null => { if (!isNum(v)) return null; if (!Number.isInteger(v)) floored = true; return Math.floor(v); };
    const side = (kv: unknown, nv: unknown, inv: unknown, pooled: number | null): Side => {
      const k = count(kv), n = count(nv);
      const bad = k === null || n === null ? "missing" : n < 0 || k < 0 || k > n ? "impossible" : undefined;
      return { k: k ?? 0, n: n ?? 0, inv: isNum(inv) && inv > 0 ? Math.floor(inv) : 0, pooled, over: pooled ? plural(pooled, "case") : "", mixed: false, ...(bad ? { bad, given: (k === null ? "?" : fmtInt(k)) + "/" + (n === null ? "?" : fmtInt(n)) } : {}) };
    };
    for (const r of input.rows || []) {
      if (!isObject(r)) { notes.push("Left out a row that is not an object."); continue; }
      const arm = typeof r.arm === "string" ? r.arm : undefined, vs = typeof r.vs === "string" ? r.vs : undefined;
      const p1 = countPooling(perCase(arm), r.cases, input.independent), p2 = countPooling(perCase(vs), r.cases, input.independent);
      const a = side(r.k1, r.n1, r.invalid1, p1), b = side(r.k2, r.n2, r.invalid2, p2);
      const known = (x?: string) => !!x && axes.arms.includes(x);
      const head = text(r.label) ? inline(text(r.label)) : arm || vs ? (arm ? (known(arm) ? ctx.arms.tag(arm) : esc(arm)) : "First") + '<span class="av-vs">vs</span>' + (vs ? (known(vs) ? ctx.arms.tag(vs) : esc(vs)) : "second") : "Row " + (rows.length + 1);
      const plain = text(r.label) || [arm ? (known(arm) ? armLabel(arm) : arm) : "first", vs ? (known(vs) ? armLabel(vs) : vs) : "second"].join(" vs ");
      rows.push(row({ level: 0, head, plain, arm: known(arm) ? arm : undefined, a, b, identical: r.identical === true, note: text(r.note), band: null, trace: known(arm) || known(vs) ? trace([...(known(arm) ? [{ arm, as: "First" }] : []), ...(known(vs) ? [{ arm: vs, as: "Second" }] : [])] as RunFilter[], plain) : "" }));
    }
    if (floored) notes.push("Fractional counts were rounded down to whole runs.");
    if (rows.some(r => r.d !== null && (r.a.pooled === null || r.b.pooled === null))) notes.push("Rows without an interval do not say how their counts were sampled; mark them with how many cases each pools, or say the block's counts are independent.");
  } else if (data) {
    const named = (sel: { unknown: string[] }, what: string) => { if (sel.unknown.length) notes.push("Not " + what + " of this trial, so left out: " + listWords(sel.unknown) + "."); };
    const armSel = selection(input.arms, axes.arms), caseSel = selection(input.cases, axes.cases);
    named(armSel, "arms"); named(caseSel, "cases");
    const baselineSel = selection(typeof input.baseline === "string" ? [input.baseline] : input.baseline, axes.arms);
    const baselines = baselineSel.asked ? baselineSel.ids : [];
    if (baselineSel.unknown.length) notes.push("Not arms of this trial, so not used as a baseline: " + listWords(baselineSel.unknown) + ".");
    const none = (what: string) => frame("contrast", input, empty("None of the " + what + " this view names ran in this trial, so it compares nothing. " + notes.join(" ")));
    if (!armSel.ids.length) return none("arms");
    if (!caseSel.ids.length) return none("cases");
    const arms = armSel.ids, cases = caseSel.ids;
    const identical = (Array.isArray(input.identical) ? input.identical : []).map(strings).map(g => g.filter(a => axes.arms.includes(a))).filter(g => g.length > 1);
    const sameGroup = (x: string, y: string) => identical.some(g => g.includes(x) && g.includes(y));
    const suffix = input.pair === undefined ? "" : isObject(input.pair) ? text((input.pair as { suffix?: unknown }).suffix) : text(input.pair);
    const sideCases = (s: ContrastSide | null) => !!s && (s.cases !== undefined || s.case !== undefined);
    if (baselineSel.asked && !baselines.length) return frame("contrast", input, empty("The baseline this view names is not an arm of this trial, so it compares nothing. " + notes.join(" ")));
    // Case pairs: by a suffix the caller names, or, for a single arm with nothing else to compare, found in the plan by
    // content (trial-model casePairs) and else by a shared name suffix, which is said so the reader can check it.
    let pairing: { a: string[]; b: string[]; aLabel: string; bLabel: string } | null = null;
    if (suffix && !sideCases(sideA) && !sideCases(sideB)) {
      const vs = cases.filter(c => c.endsWith(suffix) && c.length > suffix.length && cases.includes(c.slice(0, -suffix.length)));
      if (!vs.length) return frame("contrast", input, empty("No case name ends with “" + suffix + "” while its base case also ran." + (notes.length ? " " + notes.join(" ") : "")));
      pairing = { a: vs, b: vs.map(c => c.slice(0, -suffix.length)), aLabel: "Variant (" + suffix + ")", bLabel: "Base case" };
    } else if (!suffix && !sideA && !sideB && arms.length === 1 && !baselines.length) {
      const found = casePairs(data).filter(p => cases.includes(p.base) && cases.includes(p.variant));
      const auto = found.length ? null : variantSuffix(cases);
      const list = found.length ? found.map(p => [p.variant, p.base]) : auto ? cases.filter(c => c.endsWith(auto) && c.length > auto.length && cases.includes(c.slice(0, -auto.length))).map(c => [c, c.slice(0, -auto.length)]) : [];
      if (list.length) {
        pairing = { a: list.map(x => x[0]), b: list.map(x => x[1]), aLabel: list.length === 1 ? caseName(ctx, list[0][0]) : found.length ? "Variants" : "Variant (" + auto + ")", bLabel: list.length === 1 ? caseName(ctx, list[0][1]) : "Base cases" };
        notes.push(found.length ? "Each variant repeats its base case’s task and adds follow-up turns, as the plan records them." : "Paired by the name suffix “" + auto + "”: the plan does not record these cases as one task with turns added, so check that each pair differs only by what the suffix names.");
      }
    }
    if (sideA || sideB || pairing) {
      // Two sides: each a set of arms over a set of cases.
      const pick = (s: ContrastSide | null, key: "arms" | "cases", one: "arm" | "case", all: string[], known: string[]): string[] | null => {
        if (!s || (s[key] === undefined && s[one] === undefined)) return all;
        const sel = selection(strings(s[key]).concat(typeof s[one] === "string" ? [s[one] as string] : []), known);
        named(sel, key);
        return sel.ids.length ? sel.ids : null;
      };
      const aArms = pick(sideA, "arms", "arm", arms, axes.arms), bArms = pick(sideB, "arms", "arm", arms, axes.arms);
      const aCases0 = pairing ? pairing.a : pick(sideA, "cases", "case", cases, axes.cases), bCases0 = pairing ? pairing.b : pick(sideB, "cases", "case", cases, axes.cases);
      if (!aArms || !bArms || !aCases0 || !bCases0 || !aArms.length || !bArms.length) return frame("contrast", input, empty("A side names no arm or case of this trial, so there is nothing to compare. " + notes.join(" ")));
      const aCases = aCases0, bCases = bCases0;
      const auto = (s: ContrastSide | null, as: string[], cs: string[], first: boolean) => text(s?.label) || (pairing ? (first ? pairing.aLabel : pairing.bLabel) : as.length !== arms.length || as.length === 1 ? listWords(as.map(armLabel)) : cs.length === 1 ? caseName(ctx, cs[0]) : first ? "First side" : "Second side");
      const aLabel = auto(sideA, aArms, aCases, true), bLabel = auto(sideB, bArms, bCases, false);
      firstWord = aLabel; secondWord = bLabel;
      modeNote = aLabel + " minus " + bLabel + ".";
      const runsA = runsOf(ctx, aArms, aCases), runsB = runsOf(ctx, bArms, bCases);
      const by = by0 || (aCases.length > 1 && aCases.length === bCases.length ? "case" : "none");
      const A = sideOf(runsA), B = sideOf(runsB), shared = sharedOf(runsA, runsB);
      if (shared) notes.push("The two sides share " + plural(shared, "run") + " (" + plural(shared, "run") + " counted on both), so they are not independent samples and their difference carries no interval.");
      const headTitle = aLabel + " vs " + bLabel;
      rows.push(row({ level: 0, head: '<span class="av-dside">' + esc(aLabel) + '</span><span class="av-vs">vs</span><span class="av-dside">' + esc(bLabel) + '</span>', plain: headTitle, a: A, b: B, shared, uneven: caseMix(runsA, runsB, aLabel, bLabel), identical: false, note: by !== "none" ? "All together" : "", band: null, trace: trace([{ arm: aArms, case: aCases, as: aLabel }, { arm: bArms, case: bCases, as: bLabel }], headTitle) }));
      if (by === "arm") {
        for (const arm of aArms.filter(x => bArms.includes(x))) {
          const ra = runsOf(ctx, [arm], aCases), rb = runsOf(ctx, [arm], bCases);
          rows.push(row({ level: 1, head: ctx.arms.tag(arm), plain: armLabel(arm), arm, a: sideOf(ra), b: sideOf(rb), shared: sharedOf(ra, rb), uneven: caseMix(ra, rb, aLabel, bLabel), identical: false, note: "", band: null, trace: trace([{ arm, case: aCases, as: aLabel }, { arm, case: bCases, as: bLabel }], armLabel(arm) + ": " + headTitle) }));
        }
      } else if (by === "case") {
        const positional = aCases.length === bCases.length && aCases.some((c, i) => c !== bCases[i]);
        const list = positional ? aCases.map((c, i) => [c, bCases[i]]) : aCases.filter(c => bCases.includes(c)).map(c => [c, c]);
        for (const [ca, cb] of list) {
          const ra = runsOf(ctx, aArms, [ca]), rb = runsOf(ctx, bArms, [cb]);
          const head = ca === cb ? caseTag(ctx, ca) : caseTag(ctx, ca) + '<span class="av-vs">vs</span>' + caseTag(ctx, cb);
          const plain = ca === cb ? caseName(ctx, ca) : caseName(ctx, ca) + " vs " + caseName(ctx, cb);
          rows.push(row({ level: 1, head, plain, caseId: ca, a: sideOf(ra), b: sideOf(rb), shared: sharedOf(ra, rb), identical: false, note: "", band: null, trace: trace([{ arm: aArms, case: ca, as: aLabel }, { arm: bArms, case: cb, as: bLabel }], plain) }));
        }
      }
    } else {
      // Arms against a baseline, or identical copies against each other.
      let pairs: Array<[string, string]> = [];
      if (baselines.length) for (const [bi, b] of baselines.entries()) for (const a of arms) { if (a === b || baselines.indexOf(a) > -1 && baselines.indexOf(a) < bi) continue; pairs.push([a, b]); }
      else if (identical.length) for (const g of identical) for (const a of g.slice(1)) pairs.push([a, g[0]]);
      else if (arms.length === 2) pairs = [[arms[1], arms[0]]];
      else if (arms.length > 2 && arms.length <= 8) { for (let i = 0; i < arms.length; i++) for (let j = i + 1; j < arms.length; j++) pairs.push([arms[j], arms[i]]); notes.push("No baseline was named, so every pair is shown, later arm minus earlier; the order is the arms’ order, not a ranking."); }
      else return frame("contrast", input, empty((arms.length < 2 ? "A difference needs at least two arms." : "Name a baseline or identical arms to compare among " + fmtInt(arms.length) + " arms.") + (notes.length ? " " + notes.join(" ") : "")));
      // Chance: identical copies against each other, pooled and case by case, whether or not they are among the pairs.
      const chance = new Map<string, number>();
      const note = (key: string, d: number | null) => { if (d !== null) chance.set(key, Math.max(chance.get(key) || 0, Math.abs(d))); };
      for (const g of identical) for (const x of g.slice(1)) {
        note("*", diffOf(sideOf(runsOf(ctx, [x], cases)), sideOf(runsOf(ctx, [g[0]], cases))));
        for (const c of cases) note(c, diffOf(sideOf(runsOf(ctx, [x], [c])), sideOf(runsOf(ctx, [g[0]], [c]))));
      }
      const extra = identical.flatMap(g => g.slice(1).map(x => [x, g[0]] as [string, string])).filter(([x, y]) => !pairs.some(([p, q]) => (p === x && q === y) || (p === y && q === x)));
      pairs = [...pairs, ...extra];
      const by = by0 === "arm" ? "none" : by0 || (cases.length > 1 ? "case" : "none");
      const multiBase = baselines.length > 1;
      for (const [a, b] of pairs) {
        const ident = sameGroup(a, b);
        const ra = runsOf(ctx, [a], cases), rb = runsOf(ctx, [b], cases);
        const plain = armLabel(a) + " vs " + armLabel(b);
        rows.push(row({ level: 0, head: ctx.arms.tag(a) + '<span class="av-vs">vs</span>' + ctx.arms.tag(b, { id: false }), plain, arm: a, a: sideOf(ra), b: sideOf(rb), uneven: caseMix(ra, rb, armLabel(a), armLabel(b)), identical: ident, note: "", band: ident ? null : chance.get("*") ?? null, trace: trace([{ arm: a, case: cases, as: armLabel(a) }, { arm: b, case: cases, as: armLabel(b) }], plain) }));
        if (by === "case" && cases.length > 1) for (const c of cases) {
          const ca = sideOf(runsOf(ctx, [a], [c])), cb = sideOf(runsOf(ctx, [b], [c]));
          if (!ca.n && !cb.n && !ca.inv && !cb.inv) continue;
          rows.push(row({ level: 1, head: caseTag(ctx, c), plain: plain + " · " + caseName(ctx, c), arm: a, caseId: c, a: ca, b: cb, identical: ident, note: "", band: ident ? null : chance.get(c) ?? null, trace: trace([{ arm: a, case: c, as: armLabel(a) }, { arm: b, case: c, as: armLabel(b) }], plain + " · " + caseName(ctx, c)) }));
        }
      }
      modeNote = baselines.length ? "Each arm minus " + (multiBase ? "each baseline in turn" : armLabel(baselines[0])) + "." : identical.length ? "Each copy minus the first of its identical group." : "";
      if (extra.length && baselines.length) notes.push("Identical copies are compared with each other too: their difference is what chance alone produces.");
    }
  }
  if (!rows.length) return frame("contrast", input, empty("No difference to show." + (notes.length ? " " + notes.join(" ") : "")));
  if (!explicit && rows.every(r => r.d === null)) return frame("contrast", input, empty("Neither side of any difference has a valid run." + (notes.length ? " " + notes.join(" ") : "")));

  // Order: as given, or by difference within each level when asked.
  let ordered = rows;
  if (input.sort === "difference") {
    const byD = (x: DRow, y: DRow) => (y.d ?? -Infinity) - (x.d ?? -Infinity);
    const groups: DRow[][] = [];
    for (const r of rows) { if (r.level === 0 || !groups.length) groups.push([r]); else groups[groups.length - 1].push(r); }
    ordered = groups.sort((g, h) => byD(g[0], h[0])).flatMap(g => [g[0], ...g.slice(1).sort(byD)]);
  }

  // Scale: zero, every interval, estimate, chance band and threshold, rounded to whole ticks.
  const vals: number[] = [0];
  for (const r of ordered) { if (r.d !== null) vals.push(r.d); if (r.iv) vals.push(r.iv[0], r.iv[1]); if (r.band) vals.push(r.band, -r.band); }
  if (thr !== null) vals.push(thr);
  let lo = Math.min(...vals), hi = Math.max(...vals);
  const pad = Math.max(0.02, (hi - lo) * 0.06); lo = Math.max(-1, lo - pad); hi = Math.min(1, hi + pad);
  if (hi - lo < 0.2) { const mid = (hi + lo) / 2; lo = Math.max(-1, mid - 0.1); hi = Math.min(1, mid + 0.1); if (lo > 0) lo = 0; if (hi < 0) hi = 0; }
  const ticks = axisTicks(lo, hi, 4).filter(t => t >= -1 - 1e-9 && t <= 1 + 1e-9);
  lo = Math.min(lo, ticks[0] ?? lo); hi = Math.max(hi, ticks[ticks.length - 1] ?? hi);
  const s = scale(lo, hi);
  const pc = (x: number) => (s.at(x) * 100).toFixed(3) + "%";

  const anyPooled = ordered.some(r => r.d !== null && !r.iv && (r.a.pooled || r.b.pooled));
  if (!explicit && ordered.some(r => r.a.mixed || r.b.mixed)) notes.push("Some runs record mixed conditions, so their differences carry no interval.");
  const anyBand = ordered.some(r => r.band !== null && r.band > 0), anyIdent = ordered.some(r => r.identical);
  const withIv = ordered.filter(r => r.iv && !r.identical);
  const above = withIv.filter(r => placement(r.iv!, 0) === "above").length, below = withIv.filter(r => placement(r.iv!, 0) === "below").length;

  // The threshold is read against real differences, not against the chance-alone distance between identical copies.
  const thrLine = (r: DRow) => thr !== null && !r.identical ? refLine(s, thr, thrLabel, "av-ref--threshold") : "";
  const rowHtml = ordered.map(r => {
    const pooled = r.d !== null && !r.iv;
    const place = r.iv ? placement(r.iv, 0) : null;
    const word = r.identical ? '<span class="av-dword av-dword--chance"' + tipAttr("Identical copies: this difference is chance alone") + '>chance</span>'
      : place === "above" ? '<span class="av-dword av-dword--up">better</span>' : place === "below" ? '<span class="av-dword av-dword--down">worse</span>' : place === "spans" ? '<span class="av-dword av-dword--flat"' + tipAttr("The interval includes zero: this difference cannot be told apart from none") + '>includes 0</span>' : "";
    const tone = r.identical ? " is-chance" : place === "above" ? " is-up" : place === "below" ? " is-down" : "";
    const why = !pooled ? "" : r.shared ? "no interval: the sides share " + plural(r.shared, "run") : r.a.pooled === null || r.b.pooled === null ? (r.a.mixed || r.b.mixed ? "no interval: mixed run conditions" : "no interval: sampling not stated") : !r.a.pooled && !r.b.pooled ? "no interval" : "no interval: pooled over " + (r.a.pooled && r.b.pooled && r.a.over !== r.b.over ? r.a.over + " and " + r.b.over : r.a.pooled ? r.a.over : r.b.over);
    const thrPlace = thr !== null && r.iv && !r.identical ? placement(r.iv, thr) : null;
    const band = r.band ? '<span class="av-band av-band--chance" style="left:' + pc(-r.band) + ';width:' + (Math.max(0.002, s.at(r.band) - s.at(-r.band)) * 100).toFixed(3) + '%"' + tipAttr("Identical copies differed by up to " + fmtPoints(r.band) + (r.level ? " in this case" : "") + ": chance alone") + '></span>' : "";
    const bar = r.d !== null ? '<span class="av-dbar' + tone + '" style="left:' + pc(Math.min(0, r.d)) + ';width:' + (Math.abs(s.at(r.d) - s.at(0)) * 100).toFixed(3) + '%"></span>' : "";
    const mark = r.arm && r.level === 0 && !r.caseId ? ctx.arms.glyph(r.arm) : '<i class="av-dot"></i>';
    const badWords = (x: Side, word: string) => x.bad === "missing" ? word + " side: missing counts (" + x.given + ")" : x.bad === "impossible" ? word + " side: impossible counts, " + x.given + " (passes must lie between 0 and the valid runs)" : "";
    const kn2 = (x: Side) => x.given || fmtInt(x.k) + "/" + fmtInt(x.n);
    const track = r.d === null ? '<span class="av-track-empty">' + esc([badWords(r.a, "first"), badWords(r.b, "second")].filter(Boolean).join("; ") || (r.a.n ? "second side has no valid runs" : "first side has no valid runs")) + '</span>'
      : band + thrLine(r) + bar + intervalMark(s, { lo: r.iv?.[0], hi: r.iv?.[1], est: r.d, mark, hollow: pooled, cls: tone.trim() || undefined, style: r.arm ? "--c:" + ctx.arms.color(r.arm) : "", tip: r.plain + ": " + fmtPoints(r.d) + (r.iv ? " (95% " + fmtPoints(r.iv[0]) + " to " + fmtPoints(r.iv[1]) + ")" : why ? ", " + why : "") + ", passed " + kn2(r.a) + " vs " + kn2(r.b) });
    const said = (x: Side) => x.given ? x.given + " as given" : x.k + " of " + x.n + " valid passed";
    const counts = '<span class="av-dcounts av-num"' + tipAttr(firstWord + ": " + said(r.a) + (r.a.inv ? ", " + plural(r.a.inv, "invalid run") + " beside" : "") + " · " + secondWord + ": " + said(r.b).replace(" valid passed", "") + (r.b.inv ? ", " + plural(r.b.inv, "invalid run") + " beside" : "")) + '>' + esc(kn2(r.a)) + ' <span class="av-muted">vs</span> ' + esc(kn2(r.b)) + '</span>';
    const pd = passesOf(r.a, r.b);
    const passes = pd !== null ? '<span class="av-dpasses av-num"' + tipAttr("Both sides have " + plural(r.a.n, "valid run") + ", so their passes compare directly") + '>' + esc(fmtPasses(pd)) + '</span>' : "";
    const uneven = r.uneven ? '<span class="av-dword av-dword--warn"' + tipAttr(r.uneven) + '>uneven case mix</span>' : "";
    const sub = r.iv ? '<span class="av-dsub av-num">95% ' + fmtPoints(r.iv[0]) + ' to ' + fmtPoints(r.iv[1]) + '</span>' : why ? '<span class="av-dsub">' + esc(why) + '</span>' : "";
    const thrNote = thrPlace ? '<span class="av-dthr av-dthr--' + thrPlace + '">' + (thrPlace === "above" ? "clears " : thrPlace === "below" ? "short of " : "straddles ") + esc(fmtPoints(thr)) + '</span>' : "";
    const label = r.plain + ": " + (r.d === null ? "no difference" : fmtPoints(r.d) + (r.iv ? ", 95% interval " + fmtPoints(r.iv[0]) + " to " + fmtPoints(r.iv[1]) : why ? ", " + why : ""));
    return '<div class="av-drow' + (r.level ? " is-child" : " is-head") + (r.identical ? " is-identical" : "") + (r.trace ? " is-traceable" : "") + '"' + (r.arm ? ' data-arm="' + esc(r.arm) + '"' : "") + (r.trace ? r.trace + ' role="button" tabindex="0" aria-label="' + esc(label + ". Open the runs behind it.") + '"' : ' aria-label="' + esc(label) + '"') + '>' +
      '<div class="av-drow-label">' + r.head + (r.identical && r.level === 0 ? '<span class="av-flag av-flag--ident">identical copies</span>' : "") + (r.note ? '<span class="av-lrow-note">' + inline(r.note) + '</span>' : "") + '</div>' +
      '<div class="av-drow-track av-track" dir="ltr">' + track + '</div>' +
      '<div class="av-drow-value"><span class="av-dval av-num">' + esc(fmtPoints(r.d)) + '</span>' + word + uneven + thrNote + sub + counts + passes + '</div></div>';
  }).join("");

  const legend = [
    '<span class="av-lg"><i class="av-lg-iv"></i>95% interval</span>',
    anyPooled ? '<span class="av-lg"><i class="av-lg-ring"></i>pooled over cases: no interval</span>' : "",
    anyBand ? '<span class="av-lg"><i class="av-lg-band"></i>spread between identical copies (chance alone)</span>' : "",
    thr !== null ? '<span class="av-lg"><i class="av-lg-ref"></i>' + esc(thrLabel) + '</span>' : "",
    input.sort === "difference" ? '<span class="av-lg av-lg--note">' + icon("sort") + 'sorted by difference</span>' : "",
  ].filter(Boolean).join("");
  const tally0 = withIv.length ? '<p class="av-chart-note av-dtally">' + icon("ruler") + "Intervals that exclude zero: " + fmtInt(above + below) + " of " + fmtInt(withIv.length) + (above + below ? " (" + [above ? fmtInt(above) + " above" : "", below ? fmtInt(below) + " below" : ""].filter(Boolean).join(", ") + ")" : "") + ".</p>" : "";
  const mode = modeNote ? '<p class="av-chart-note av-dmode">' + esc(modeNote) + '</p>' : "";
  const method = input.method === false ? "" : '<p class="av-chart-note">' + esc("Differences are in percentage points with 95% Newcombe hybrid score intervals (Wilson limits, no continuity correction), drawn only where each side repeats a single case." + (anyPooled ? " Runs repeat their case rather than sample new cases, so a difference pooled over several cases is shown without one; read its cases." : "") + (anyIdent || anyBand ? " Identical copies received the same material: the distance between them is what chance alone produces." : "") + (ordered.some(r => r.uneven) ? " A row marked uneven case mix pools sides that weight the cases differently, so read its cases." : "")) + '</p>';
  const dt = dataTable("Differences", ["Comparison", { label: "First passed", numeric: true }, { label: "First valid", numeric: true }, { label: "Second passed", numeric: true }, { label: "Second valid", numeric: true }, { label: "Difference", numeric: true }, "95% interval", "Note"],
    ordered.map(r => [r.plain, r.a.bad === "missing" ? null : r.a.k, r.a.bad === "missing" ? null : r.a.n, r.b.bad === "missing" ? null : r.b.k, r.b.bad === "missing" ? null : r.b.n, fmtPoints(r.d), r.iv ? fmtPoints(r.iv[0]) + " to " + fmtPoints(r.iv[1]) : r.d !== null ? "none" : "",
      [r.identical ? "identical copies" : "", r.a.bad || r.b.bad ? (r.a.bad === "impossible" || r.b.bad === "impossible" ? "impossible counts" : "missing counts") : "", r.shared ? "the sides share " + plural(r.shared, "run") : "", r.uneven ? "uneven case mix" : "", r.note].filter(Boolean).join("; ")]), { hidden: true });
  const body = '<div class="av-chart av-contrast" style="' + gridStyle(s, ticks, [0]) + '" data-av-reveal>' +
    '<div class="av-chart-head" aria-hidden="true"><span>' + (anyIdent && !anyBand ? "Copies" : "Comparison") + '</span><span class="av-chart-head-track">Difference in pass rate</span><span class="av-chart-head-value">Points</span></div>' +
    rowHtml + '<div class="av-drow av-drow--axis" aria-hidden="true"><span></span>' + axisRow(s, ticks, x => (x === 0 ? "0" : fmtPoints(x).replace(" pts", ""))) + '<span class="av-axis-unit">points</span></div></div>' +
    '<div class="av-legend">' + legend + '</div>' + mode + tally0 + method + notes.map(n => '<p class="av-chart-note">' + esc(n) + '</p>').join("") + dt;
  return frame("contrast", input, body);
}
