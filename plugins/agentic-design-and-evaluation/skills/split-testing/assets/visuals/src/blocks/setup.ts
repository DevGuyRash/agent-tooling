/** What was compared: each arm's recorded settings, what they share, how they differ (texts line by line and word by
 * word), whether arms called identical really are, which case variants add turns, and who judged them. A setting left
 * out of the view (`hide`) still takes part in every comparison, so hiding it never makes arms look alike.
 *
 * The rules for setting items side by side (what they share, where they differ, a text against the reference's, and
 * whether items called identical are) live here once, exported for every view that compares recorded material: the
 * alternatives view reads its attributes and content through the same functions. */
import type { RenderContext } from "../model";
import type { CasePair, TrialArm, TrialReport } from "../trial-model";
import { addedTurns, addedTurnsLabel, casePairs, displayPath, displayText, judgeFor, scenarioOf, selection } from "../trial-model";
import { esc, entriesOf, fmtInt } from "../core";
import { lineDiff, diffStats } from "../diff";
import { frame, empty } from "./frame";
import type { FrameInput } from "./frame";
import { diffBody } from "./diff-view";
import { icon, inline, listWords, tipAttr, message } from "../ui";
import { caseTag, isObject, strings, trialOf, uniq } from "./common";
import { tableMeasure } from "../markdown";

export interface SetupInput extends FrameInput {
  arms?: string[]; baseline?: string; identical?: string[][]; hide?: string[];
  settings?: Record<string, TrialArm>; judge?: TrialArm | null;
  pairs?: "auto" | "off" | Array<[string, string] | { base: string; variant: string }>;
}

// ------------------------------------------------------------------ shared rules for comparing recorded material

const finite = (v: unknown) => typeof v !== "number" || Number.isFinite(v);
/** A value in one comparable form: object keys sorted, and a number JSON cannot hold kept apart from null. */
export const canon = (v: unknown): string => JSON.stringify(v === undefined ? "\u0000undefined" : v, (_k, x) => typeof x === "number" && !Number.isFinite(x) ? "\u0000" + String(x)
  : isObject(x) ? Object.fromEntries(Object.keys(x).sort().map(k => [k, x[k]])) : x);
/** A value as text: a list of plain values joined, an empty list or object as written, anything else as JSON. */
export const printed = (v: unknown): string => v === undefined ? "" : typeof v === "string" ? v : typeof v === "number" || typeof v === "boolean" ? String(v) : v === null ? "null"
  : Array.isArray(v) && v.length && v.every(x => typeof x === "string" || (typeof x === "number" && Number.isFinite(x))) ? v.join(", ") : JSON.stringify(v);
const shown = (k: string, v: unknown) => { const p = printed(v); return /sha256$/.test(k) && p.length > 16 ? p.slice(0, 12) + "…" : displayText(p); };
/** One recorded value as markup: a number that is not finite says so rather than print as one. */
const valueHtml = (k: string, v: unknown, show: (k: string, v: unknown) => string = shown) => !finite(v) ? '<span class="av-muted">not a finite number</span>' : '<code' + (/sha256$/.test(k) ? tipAttr(printed(v)) : "") + '>' + esc(show(k, v)) + '</code>';

/** Items set side by side: their ids in order, the reference others are marked against, each one's recorded values,
 * and the words for them. `hide` keeps keys out of view, never out of the comparison. */
export interface Compared {
  ids: string[]; ref: string; values: Record<string, Record<string, unknown>>;
  /** "arm", "alternative": the items, in the singular. */
  noun: string;
  /** "setting", "attribute": what a key is, in the singular. */
  what?: string;
  keyLabel?: (k: string) => string; shown?: (k: string, v: unknown) => string;
  hide?: Iterable<string>;
  /** The heading of what every item shares; the callout when nothing shown differs. */
  sharedTitle?: string; sameWords?: string;
}

/** What every compared item shares, a table of where they differ (cells equal to the reference marked as such), and
 * what is hidden from view. A key is shared only when every item records the same value for it. */
export function settingsCompare(ctx: RenderContext, c: Compared, keys: string[]): { html: string; same: string[]; differ: string[] } {
  const label = c.keyLabel || keyLabel, show = c.shown || shown, { ids, ref, values } = c;
  const what = c.what || "setting", hide = new Set(c.hide || []), single = ids.length < 2;
  const lower = (k: string) => label(k) === k ? k : label(k).toLowerCase();
  const same = keys.filter(k => values[ids[0]][k] !== undefined && ids.every(a => canon(values[a][k]) === canon(values[ids[0]][k])));
  const differ = keys.filter(k => !same.includes(k));
  const sameShown = same.filter(k => !hide.has(k)), sameHidden = same.filter(k => hide.has(k));
  const differShown = differ.filter(k => !hide.has(k)), differHidden = differ.filter(k => hide.has(k));
  const sharedHtml = sameShown.length ? '<div class="av-setup-part"><p class="av-dim-title">' + icon("layers") + esc(c.sharedTitle || (single ? "Recorded " + what + "s" : "Shared by every " + c.noun)) + '</p><dl class="av-facts av-facts--compact">' + sameShown.map(k => '<div class="av-fact"><dt>' + esc(label(k)) + '</dt><dd>' + valueHtml(k, values[ids[0]][k], show) + '</dd></div>').join("") + '</dl></div>' : "";
  const hiddenNote = (differShown.length && differHidden.length ? '<p class="av-chart-note">Hidden here but different: ' + esc(listWords(differHidden.map(lower))) + '.</p>' : "") +
    (sameHidden.length ? '<p class="av-chart-note">Hidden here' + (single ? "" : ", and the same for every " + esc(c.noun)) + ': ' + esc(listWords(sameHidden.map(lower))) + '.</p>' : "");
  const differHtml = single ? "" : differShown.length ? '<div class="av-setup-part"><p class="av-dim-title">' + icon("compare") + 'Where the ' + esc(c.noun) + 's differ</p><div class="av-table-wrap" tabindex="0" role="region" aria-label="Differing ' + esc(what) + 's"><table class="av-table av-table--setup"' + tableMeasure([what, ...ids.map(a => ctx.arms.label(a))], differShown.map(k => [label(k)]), () => false, i => i ? 1.4 : 0) + '><thead><tr><th scope="col">' + esc(what.charAt(0).toUpperCase() + what.slice(1)) + '</th>' + ids.map(a => '<th scope="col" data-arm="' + esc(a) + '">' + ctx.arms.tag(a, { id: false }) + '</th>').join("") + '</tr></thead><tbody>' +
    differShown.map(k => '<tr><th scope="row">' + esc(label(k)) + '</th>' + ids.map(a => { const v = values[a][k]; const eq = a !== ref && canon(v) === canon(values[ref][k]); return '<td class="' + (eq ? "is-same" : "is-diff") + '">' + (v === undefined ? '<span class="av-muted">not recorded</span>' : valueHtml(k, v, show)) + (eq ? '<span class="av-sr"> (same as ' + esc(ctx.arms.label(ref)) + ')</span>' : "") + '</td>'; }).join("") + '</tr>').join("") + '</tbody></table></div></div>'
    : '<p class="av-callout-inline">' + icon(differHidden.length ? "alert" : "check") + '<span>' + (differHidden.length ? "Every shown " + esc(what) + " is the same, but hidden " + esc(what) + "s differ: " + esc(listWords(differHidden.map(lower))) + "."
      : esc(c.sameWords || "Every recorded " + what + " is the same for all " + c.noun + "s.")) + '</span></p>';
  return { html: sharedHtml + differHtml + hiddenNote, same, differ };
}

/** One text of each item, line by line and word by word against the reference's: the reference's own when it has
 * one, else the first item's that does. Texts cut short, texts left out of the report (known only by a digest) and
 * items with no text at all are each named, so none reads as an empty or a whole text. */
export interface TextCompared {
  ids: string[]; ref: string; texts: Record<string, string | undefined>; label: string;
  /** Items whose recorded text stops at the report's text bound. */
  truncated?: Record<string, boolean>;
  /** Items whose text is not in the report, with the digest that names it. */
  digests?: Record<string, string | undefined>;
  /** Markup naming where the whole texts are kept. */
  where?: string;
  /** Name the items that record no text at all. */
  noun?: string;
}
export function textCompare(ctx: RenderContext, t: TextCompared): string {
  const { ids, ref, texts } = t, word = t.label.toLowerCase(), where = t.where || "the original files";
  const cut = (a: string) => !!t.truncated && t.truncated[a] === true;
  const has = ids.filter(a => typeof texts[a] === "string");
  const absent = ids.filter(a => typeof texts[a] !== "string" && !!t.digests && typeof t.digests[a] === "string" && !!t.digests[a]);
  if (!has.length && !absent.length) return "";
  const textRef = has.includes(ref) ? ref : has[0];
  const none = t.noun && has.length ? ids.filter(a => typeof texts[a] !== "string" && !absent.includes(a) && a !== ref) : [];
  const refNote = textRef && textRef !== ref ? '<p class="av-chart-note">' + esc(ctx.arms.label(ref)) + ' records no ' + esc(word) + ' text, so the texts are set against ' + esc(ctx.arms.label(textRef)) + '’s.</p>' : "";
  const parts = has.filter(a => a !== textRef).map(a => {
    const tx = texts[a] as string, base = texts[textRef] as string;
    if (tx === base && cut(a) === cut(textRef)) return '<div class="av-textcmp is-same"><p class="av-textcmp-head">' + ctx.arms.tag(a, { id: false }) + '<span class="av-muted">' + esc(word) + ' identical to ' + esc(ctx.arms.label(textRef)) + '’s</span>' + icon("check") + '</p></div>';
    const lines = lineDiff(base, tx), st = diffStats(lines);
    const partial = [textRef, a].filter(cut);
    return '<div class="av-textcmp"><p class="av-textcmp-head">' + ctx.arms.tag(a, { id: false }) + '<span class="av-muted">against ' + esc(ctx.arms.label(textRef)) + '</span><span class="av-diff-stats av-num"><span class="av-add">+' + st.added + '</span> <span class="av-del">−' + st.removed + '</span></span>' +
      (partial.length ? '<span class="av-flag av-flag--warn">' + esc(listWords(partial.map(x => ctx.arms.label(x)))) + '’s recorded text truncated</span>' : "") + '</p>' + diffBody(lines).html + '</div>';
  }).join("");
  const refText = textRef ? '<div class="av-reftext">' + message(texts[textRef] as string, { label: ctx.arms.label(textRef) + "’s " + word + (cut(textRef) ? " as recorded (truncated)" : " in full"), verbatim: true, clamp: 8, title: t.label + ": " + ctx.arms.label(textRef) }) + '</div>' : "";
  const cutNote = has.filter(cut).length ? '<p class="av-chart-note">' + icon("alert") + esc(listWords(has.filter(cut).map(a => ctx.arms.label(a)))) + '’s ' + esc(word) + ' text was cut at the report’s text bound, so ' + (cut(textRef) ? "every comparison with it covers only its start" : "only its start is compared") + '; the whole text is in ' + where + '.</p>' : "";
  const absentNote = absent.length ? '<p class="av-chart-note">' + icon("alert") + absent.map(a => esc(ctx.arms.label(a)) + '’s ' + esc(word) + ' text is not included in this report (digest <code' + tipAttr(printed(t.digests![a])) + '>' + esc(printed(t.digests![a])) + '</code>)').join("; ") + '; the original is in ' + where + '.</p>' : "";
  const noneNote = none.length ? '<p class="av-chart-note">' + esc(listWords(none.map(a => ctx.arms.label(a)))) + (none.length === 1 ? " records" : " record") + ' no ' + esc(word) + ', so ' + (none.length === 1 ? "it is" : "they are") + ' not compared here: missing, not empty.</p>' : "";
  return '<div class="av-setup-part"><p class="av-dim-title">' + icon("file") + esc(t.label) + (has.length > 1 ? ", compared line by line" : "") + '</p>' + refNote + parts + refText + cutNote + absentNote + noneNote + '</div>';
}

/** Items called identical, checked against everything recorded for them (hidden keys included), and items found with
 * exactly the same non-empty material though nobody listed them. A listed group whose material differs is disputed,
 * never confirmed. */
export interface IdenticalCompared {
  ids: string[]; listed: string[][]; fields: string[];
  read: (id: string, k: string) => unknown;
  /** An item's whole material in one comparable form, or "" when it has none to compare. */
  material: (id: string) => string;
  label: (k: string) => string; noun: string;
}
export function identicalCheck(ctx: RenderContext, c: IdenticalCompared): { html: string; confirmed: string[][]; disputed: string[][] } {
  const listed = c.listed.map(g => uniq(g.filter(a => c.ids.includes(a)))).filter(g => g.length > 1);
  const mismatch = (g: string[]) => c.fields.filter(k => g.some(a => canon(c.read(a, k)) !== canon(c.read(g[0], k))));
  const byMaterial = new Map<string, string[]>();
  for (const a of c.ids) { const m = c.material(a); if (m) byMaterial.set(m, [...(byMaterial.get(m) || []), a]); }
  const found = [...byMaterial.values()].filter(g => g.length > 1);
  const confirmed = [...listed.filter(g => !mismatch(g).length), ...found.filter(g => !listed.some(l => !mismatch(l).length && g.every(a => l.includes(a))))];
  const disputed = listed.filter(g => mismatch(g).length);
  const html = confirmed.length || disputed.length ? '<div class="av-setup-part"><p class="av-dim-title">' + icon("target") + 'Identical copies</p>' + [...disputed, ...confirmed].map(g => {
    const diffs = mismatch(g);
    return '<p class="av-identcheck ' + (diffs.length ? "is-bad" : "is-ok") + '">' + icon(diffs.length ? "alert" : "check") + '<span>' + g.map(a => ctx.arms.tag(a, { id: false })).join(' <span class="av-muted">and</span> ') + (diffs.length ? ' are called identical, but their recorded ' + esc(listWords(uniq(diffs.map(c.label)))) + ' differ.' : ' received the same recorded ' + esc(c.noun) + ', so the gap between them is what chance alone produces.') + '</span></p>';
  }).join("") + '</div>' : "";
  return { html, confirmed, disputed };
}

/** The flags on an item's card that say which copies it matches, or which listed copies it does not. */
export function identicalFlags(ctx: RenderContext, id: string, confirmed: string[][], disputed: string[][], what = "settings"): string {
  const ok = confirmed.find(g => g.includes(id)), bad = disputed.find(g => g.includes(id));
  return (ok ? '<span class="av-flag av-flag--ident">identical to ' + esc(listWords(ok.filter(x => x !== id).map(x => ctx.arms.label(x)))) + '</span>' : "") +
    (bad ? '<span class="av-flag av-flag--warn">listed with ' + esc(listWords(bad.filter(x => x !== id).map(x => ctx.arms.label(x)))) + ', but its ' + esc(what) + ' differ</span>' : "");
}

// ------------------------------------------------------------------ the setup view

/** Each recorded text with its digest, its truncation flag, its name, and where the run directory keeps the original. */
const TEXTS: Array<{ text: string; digest: string; cut: string; label: string; dir: string }> = [
  { text: "instructions_text", digest: "instructions_sha256", cut: "instructions_truncated", label: "Instructions", dir: "instructions/" },
  { text: "artifact_text", digest: "artifact_sha256", cut: "artifact_truncated", label: "Artifact", dir: "" },
];
const SKIP = new Set(["instructions_text", "artifact_text", "instructions_truncated", "artifact_truncated", "judge"]);
const WORDS: Record<string, string> = { executor: "Executor", model: "Model", effort: "Effort", model_spec: "Model as specified", instructions_sha256: "Instructions digest", artifact_sha256: "Artifact digest", resources_sha256: "Resources digest", resources: "Resources", stub_skills: "Stub skills", base_url: "Endpoint" };
const keyLabel = (k: string) => WORDS[k] || (k.charAt(0).toUpperCase() + k.slice(1)).replace(/_/g, " ").replace(/\bsha256\b/, "digest");
/** A recorded key in the words of a mismatch: a text and its truncation flag are one thing, the text. */
const fieldWords = (k: string) => { const t = TEXTS.find(x => x.text === k || x.cut === k); return t ? t.label.toLowerCase() : keyLabel(k).toLowerCase(); };
/** An arm's material: every recorded field it was given, its texts and judge included. */
const material = (entry: TrialArm) => { const own = Object.entries(entry).filter(([k]) => !k.startsWith("$")); return own.length ? canon(Object.fromEntries(own)) : ""; };

/** Valid runs aside: how many runs each case got from an arm, as "2 runs per case" or a range. */
function repeatsWords(data: TrialReport | null, arm: string): string {
  if (!data) return "";
  const per = new Map<string, number>();
  for (const r of data.runs) if (r && r.arm === arm) per.set(String(r.scenario), (per.get(String(r.scenario)) || 0) + 1);
  if (!per.size) return "";
  const lo = Math.min(...per.values()), hi = Math.max(...per.values());
  return (lo === hi ? fmtInt(lo) : fmtInt(lo) + "–" + fmtInt(hi)) + (hi === 1 ? " run" : " runs") + " per case";
}

export function setup(input: SetupInput, ctx: RenderContext): string {
  input = input || {};
  const data = trialOf(ctx);
  const explicit = isObject(input.settings);
  const recorded: Record<string, TrialArm> = explicit ? input.settings as Record<string, TrialArm> : isObject(data?.plan?.arms) ? data!.plan!.arms as Record<string, TrialArm> : {};
  const planned = entriesOf(recorded).map(([k]) => k);
  const ran = data ? uniq(data.runs.filter(r => r && typeof r.arm === "string").map(r => r.arm)) : [];
  const known = explicit ? planned : uniq([...planned, ...ran]);
  const sel = selection(input.arms, known);
  const unknownNote = sel.unknown.length ? '<p class="av-chart-note">' + icon("alert") + 'Not arms of this trial, so left out: ' + listWords(sel.unknown.map(a => '<code>' + esc(a) + '</code>')) + '.</p>' : "";
  if (sel.asked && !sel.ids.length) return frame("setup", input, empty("None of the arms this view names are in this trial, so it compares none.") + unknownNote);
  // Without a subset, arms follow the identity order every view uses; a subset keeps the order it was given in.
  const identity = ctx.arms.ids(), rank = (a: string) => identity.includes(a) ? identity.indexOf(a) : identity.length + known.indexOf(a);
  const arms = sel.asked ? sel.ids : sel.ids.slice().sort((a, b) => rank(a) - rank(b));
  const withSettings = arms.filter(a => isObject(recorded[a]));
  const noSettings = arms.filter(a => !isObject(recorded[a]));
  if (!withSettings.length) return frame("setup", input, empty("No arm settings were recorded" + (arms.length ? " for " + listWords(arms) : "") + ".") + unknownNote);
  const single = withSettings.length === 1;
  const baseline = typeof input.baseline === "string" && withSettings.includes(input.baseline) ? input.baseline : typeof data?.baseline === "string" && withSettings.includes(data.baseline) ? data.baseline : "";
  const ref = baseline || withSettings[0];
  const keys = uniq(withSettings.flatMap(a => Object.keys(recorded[a]).filter(k => !k.startsWith("$") && !SKIP.has(k))));
  const textKeys = TEXTS.flatMap(t => [t.text, t.cut]);
  const runDir = data && typeof data.run_directory === "string" && data.run_directory ? displayPath(data.run_directory.replace(/\/+$/, "")) + "/" : "";

  // Identical copies: groups the caller lists, checked against everything recorded (hidden settings and texts included),
  // and groups found with exactly the same material.
  const ident = identicalCheck(ctx, {
    ids: withSettings, listed: (Array.isArray(input.identical) ? input.identical : []).map(strings), fields: [...keys, ...textKeys, "judge"],
    read: (a, k) => recorded[a][k], material: a => material(recorded[a]), label: fieldWords, noun: "settings and texts",
  });

  // Which arms ran which cases.
  const casesRun = new Map<string, Set<string>>();
  for (const r of data?.runs || []) if (r && arms.includes(r.arm)) { if (!casesRun.has(r.arm)) casesRun.set(r.arm, new Set()); casesRun.get(r.arm)!.add(String(r.scenario)); }
  const allCases = uniq((data?.runs || []).filter(r => r && arms.includes(r.arm)).map(r => String(r.scenario)));
  const idle = data ? arms.filter(a => !casesRun.has(a)) : [];
  const partial = arms.filter(a => casesRun.has(a) && casesRun.get(a)!.size < allCases.length);

  // Who the arms are.
  const cards = '<div class="av-armcards">' + arms.map(a => {
    const reps = repeatsWords(data, a);
    return '<div class="av-armcard" data-arm="' + esc(a) + '" style="--c:' + ctx.arms.color(a) + '"><div class="av-armcard-head">' + ctx.arms.tag(a) + (reps ? '<span class="av-armcard-runs av-num">' + reps + '</span>' : "") + '</div>' + (ctx.arms.note(a) ? '<p class="av-armcard-note">' + inline(ctx.arms.note(a)) + '</p>' : "") +
      '<div class="av-armcard-flags">' + (a === baseline ? '<span class="av-flag av-flag--base">baseline</span>' : "") + identicalFlags(ctx, a, ident.confirmed, ident.disputed) +
      (!isObject(recorded[a]) ? '<span class="av-flag av-flag--warn">no recorded settings</span>' : "") + (idle.includes(a) ? '<span class="av-flag av-flag--warn">never ran</span>' : "") + '</div></div>';
  }).join("") + '</div>';
  const coverage = idle.length || partial.length ? '<p class="av-callout-inline">' + icon("alert") + '<span>Not every arm ran the same cases: ' + [
    ...idle.map(a => esc(ctx.arms.label(a)) + " never ran"),
    ...partial.map(a => esc(ctx.arms.label(a)) + " ran " + fmtInt(casesRun.get(a)!.size) + " of " + fmtInt(allCases.length) + " cases (" + esc(listWords([...casesRun.get(a)!])) + ")"),
  ].join("; ") + '.</span></p>' : "";
  const missingNote = noSettings.length ? '<p class="av-callout-inline">' + icon("alert") + '<span>' + esc(listWords(noSettings.map(a => ctx.arms.label(a)))) + ' ran with no recorded settings, so ' + (noSettings.length === 1 ? "it is" : "they are") + ' left out of the comparison below.</span></p>' : "";

  // Case variants: the turns each adds, once for every variant that adds the same.
  const pairList: CasePair[] = !data || input.pairs === "off" ? [] : Array.isArray(input.pairs)
    ? input.pairs.map(p => Array.isArray(p) ? { base: p[0], variant: p[1] } : isObject(p) ? { base: (p as { base?: unknown }).base, variant: (p as { variant?: unknown }).variant } : null)
      .filter((p): p is { base: string; variant: string } => !!p && typeof p.base === "string" && typeof p.variant === "string" && p.base !== p.variant).map(p => ({ ...p, label: "" }))
    : casePairs(data);
  const pairsHere = pairList.filter(p => scenarioOf(data || undefined, p.base) && scenarioOf(data || undefined, p.variant));
  const pairsLeft = pairList.filter(p => !pairsHere.includes(p));
  const byTurns = new Map<string, { extra: string[] | null; pairs: CasePair[] }>();
  for (const p of pairsHere) {
    const extra = addedTurns(scenarioOf(data!, p.base), scenarioOf(data!, p.variant));
    const turns = extra || (scenarioOf(data!, p.variant)?.followups || []).map(String);
    const k = canon([extra === null, turns]);
    byTurns.set(k, { extra, pairs: [...(byTurns.get(k)?.pairs || []), p] });
  }
  const pairsHtml = byTurns.size || pairsLeft.length ? '<div class="av-setup-part"><p class="av-dim-title">' + icon("split") + 'Case variants</p>' + [...byTurns.values()].map(({ extra, pairs }) => {
    const turns = extra || (scenarioOf(data!, pairs[0].variant)?.followups || []).map(String);
    return '<div class="av-variant-set"><ul class="av-variants">' + pairs.map(p => '<li>' + caseTag(ctx, p.base) + icon("arrow-right") + caseTag(ctx, p.variant) + '</li>').join("") + '</ul>' +
      '<p class="av-chart-note">' + (extra === null ? (pairs.length === 1 ? "This variant changes" : "These variants change") + " the follow-up turns rather than adding to them; " + (pairs.length === 1 ? "its" : "their") + " turns:" : extra.length ? (pairs.length === 1 ? "The variant adds " : "Each variant adds ") + esc(addedTurnsLabel(extra).replace(/^\+ /, "")) + ":" : "No follow-up turn is added.") + '</p>' +
      turns.map((t, i) => message(t, { label: (extra === null ? "Turn " : "Added turn ") + (i + 1), clamp: 6 })).join("") + '</div>';
  }).join("") + (pairsLeft.length ? '<p class="av-chart-note">' + icon("alert") + 'Left out pairs whose cases the plan does not list: ' + listWords(pairsLeft.map(p => '<code>' + esc(p.base) + '</code> → <code>' + esc(p.variant) + '</code>')) + '.</p>' : "") +
    '<p class="av-chart-note">A variant is the same case with something added; it is set against its base case, not counted as another case.</p></div>' : "";

  // Settings: shared, differing and hidden, every one compared whether shown or not.
  const textsDiffer = TEXTS.some(t => withSettings.some(a => canon(recorded[a][t.text]) !== canon(recorded[ref][t.text])));
  const settingsHtml = settingsCompare(ctx, {
    ids: withSettings, ref, values: recorded as Record<string, Record<string, unknown>>, noun: "arm", hide: strings(input.hide),
    sharedTitle: single ? "Recorded settings" : noSettings.length ? "Shared by every arm with recorded settings" : "Shared by every arm",
    sameWords: (noSettings.length ? "Every recorded setting is the same among the arms that record settings" : "Every recorded setting is the same for all arms") + (textsDiffer ? "; only their texts differ, below." : "."),
  }, keys).html;

  // Texts, line by line and word by word against the reference: the baseline's, or the first arm's that has one.
  const texts = TEXTS.map(t => {
    const where = t.dir && runDir ? '<code>' + esc(runDir + t.dir) + '</code>' : runDir ? 'the run directory <code>' + esc(runDir.replace(/\/$/, "")) + '</code>' : "the run directory";
    const pick = (k: string, ok: (v: unknown) => boolean) => Object.fromEntries(withSettings.map(a => [a, ok(recorded[a][k]) ? recorded[a][k] : undefined]));
    return textCompare(ctx, {
      ids: withSettings, ref, label: t.label, where, noun: "arm",
      texts: pick(t.text, v => typeof v === "string") as Record<string, string | undefined>,
      truncated: Object.fromEntries(withSettings.map(a => [a, recorded[a][t.cut] === true])),
      digests: pick(t.digest, v => typeof v === "string" && !!v) as Record<string, string | undefined>,
    });
  }).join("");

  // Who judged, and whether a judge shares a model with an arm it scores.
  const judges = new Map<string, { j: TrialArm; arms: string[] }>();
  for (const a of arms) { const j = input.judge === null ? null : isObject(input.judge) ? input.judge as TrialArm : judgeFor(data || undefined, a); if (!j) continue; const k = canon(j); judges.set(k, { j, arms: [...(judges.get(k)?.arms || []), a] }); }
  const judgeHtml = judges.size ? '<div class="av-setup-part"><p class="av-dim-title">' + icon("judge") + (judges.size === 1 ? "The judge" : "The judges") + '</p>' + [...judges.values()].map(({ j, arms: scored }) => {
    const shares = scored.filter(a => typeof j.model === "string" && j.model && recorded[a]?.model === j.model);
    return '<div class="av-judgecard"><dl class="av-facts av-facts--compact">' + Object.keys(j).filter(k => !k.startsWith("$") && !SKIP.has(k)).map(k => '<div class="av-fact"><dt>' + esc(keyLabel(k)) + '</dt><dd>' + valueHtml(k, j[k]) + '</dd></div>').join("") + '</dl>' +
      (judges.size > 1 ? '<p class="av-muted">Scored ' + esc(listWords(scored.map(a => ctx.arms.label(a)))) + '</p>' : "") +
      (shares.length ? '<p class="av-identcheck is-bad">' + icon("alert") + '<span>The judge runs on the same model as ' + esc(listWords(shares.map(a => ctx.arms.label(a)))) + ', which it scores: it may favour replies written the way it writes.</span></p>' : "") + '</div>';
  }).join("") + '</div>' : "";

  return frame("setup", input, cards + coverage + missingNote + pairsHtml + settingsHtml + texts + ident.html + judgeHtml + unknownNote);
}
