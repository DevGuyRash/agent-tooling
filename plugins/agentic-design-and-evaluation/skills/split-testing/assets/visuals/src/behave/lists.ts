/** Filters for the comparison's observations and the collection's report index, and the observations behind a number. */
import type { RenderContext } from "../model";
import type { Comparison, Observation } from "../comparison-model";
import { caseKey, metricOf, NO_CASE } from "../comparison-stats";
import { fmtInt } from "../core";
import { message, plural } from "../ui";
import { csvCell } from "./trial";
import { announce, copyText, decodeOnce, download, esc, motionOK, qs, qsa, readQuery, toast, writeQuery } from "./dom";

// ------------------------------------------------------------------ observations behind a number

export function obsView(ctx: RenderContext, raw: string, title: string): { kicker: string; title: string; body: string } | null {
  const data = ctx.comparison;
  if (!data) return null;
  const f: Record<string, string[]> = {};
  for (const kv of raw.split("&")) { if (!kv) continue; const eq = kv.indexOf("="); (f[kv.slice(0, eq)] = f[kv.slice(0, eq)] || []).push(decodeOnce(kv.slice(eq + 1))); }
  const metric = f.metric && f.metric[0] ? f.metric[0] : "";
  const m = metric ? metricOf(data, metric) : undefined;
  const okAlt = (a: unknown) => !f.alt || f.alt.includes(String(a));
  const okCase = (c: unknown) => !f.case || f.case.includes(caseKey(c));
  const label = (id: string) => ctx.arms.label(id);
  const cName = (c: unknown) => { const k = caseKey(c); if (k === NO_CASE) return ""; const d = (data.cases || []).find(x => x && x.id === k); return (d && d.label) || ctx.caseLabels[k] || k; };
  const obs = (data.observations || []).map((o, i) => ({ o, i })).filter(({ o }) => o && (!metric || o.metric === metric) && okAlt(o.alternative) && okCase(o.case));
  const aggs = (data.aggregates || []).filter(a => a && (!metric || a.metric === metric) && okAlt(a.alternative) && okCase(a.case));
  const judged = m && (m.kind === "preference" || m.kind === "rank") || !metric;
  const prefs = judged ? (data.preferences || []).filter(p => p && (metric ? p.metric === metric || (!p.metric && m && m.kind === "preference") : !p.metric) && (okAlt(p.a) || okAlt(p.b)) && okCase(p.case)) : [];
  const ranks = judged && m && m.kind === "rank" ? (data.rankings || []).filter(r => r && (r.metric === metric || !r.metric) && Array.isArray(r.order) && r.order.some(okAlt) && okCase(r.case)) : [];
  if (!obs.length && !aggs.length && !prefs.length && !ranks.length) return { kicker: "The evidence behind this", title, body: '<p class="av-empty">No recorded evidence matches.</p>' };
  const val = (o: Observation) => o.value === null || o.value === undefined ? "—" : typeof o.value === "boolean" ? (o.value ? "yes" : "no") : String(o.value) + (typeof o.n === "number" ? " of " + o.n : "");
  const item = ({ o, i }: { o: Observation; i: number }) => { const invalid = o.valid === false || !!o.invalid_reason; return '<li class="av-ov' + (invalid ? " is-invalid" : "") + '"><div class="av-ov-head">' + ctx.arms.tag(String(o.alternative), { id: false }) + (cName(o.case) ? '<span class="av-ov-case">' + esc(cName(o.case)) + '</span>' : "") + (o.unit !== undefined && o.unit !== null ? '<span class="av-muted">' + esc(String(o.unit)) + '</span>' : "") + '<b class="av-ov-val av-num">' + (invalid ? "invalid" : esc(val(o))) + '</b><a class="av-ov-link" href="#obs-' + i + '" aria-label="Show in the observations table">#' + (i + 1) + '</a></div>' + (invalid ? '<p class="av-ov-why">' + esc(o.invalid_reason || "marked invalid") + '</p>' : "") + (o.note ? '<p class="av-ov-note">' + esc(o.note) + '</p>' : "") + (o.excerpt ? message(o.excerpt, { label: "Excerpt", clamp: 6 }) : "") + (o.source ? '<p class="av-ov-src">' + esc(o.source) + '</p>' : "") + '</li>'; };
  const parts: string[] = [];
  if (obs.length) parts.push('<p class="av-trace-sum"><b class="av-num">' + fmtInt(obs.length) + '</b> ' + (obs.length === 1 ? "observation" : "observations") + (m ? " of " + esc(m.label || m.id) : "") + '</p><ul class="av-ovs">' + obs.slice(0, 500).map(item).join("") + '</ul>' + (obs.length > 500 ? '<p class="av-chart-note">The first 500; the observations table lists them all.</p>' : ""));
  if (prefs.length) parts.push('<p class="av-dim-title">Head-to-head judgments</p><ul class="av-ovs">' + prefs.slice(0, 500).map(p => '<li class="av-ov"><div class="av-ov-head">' + ctx.arms.tag(p.a, { id: false }) + '<span class="av-vs">vs</span>' + ctx.arms.tag(p.b, { id: false }) + (cName(p.case) ? '<span class="av-ov-case">' + esc(cName(p.case)) + '</span>' : "") + '<b class="av-ov-val">' + (p.winner === "tie" ? "tie" : p.winner === p.a || p.winner === p.b ? esc(label(p.winner)) + " preferred" : "no winner") + '</b></div>' + (p.judge ? '<p class="av-ov-src">' + esc(p.judge) + '</p>' : "") + (p.note ? '<p class="av-ov-note">' + esc(p.note) + '</p>' : "") + '</li>').join("") + '</ul>');
  if (ranks.length) parts.push('<p class="av-dim-title">Rankings</p><ol class="av-ovs">' + ranks.map(r => '<li class="av-ov"><div class="av-ov-head">' + (cName(r.case) ? '<span class="av-ov-case">' + esc(cName(r.case)) + '</span>' : "") + (r.judge ? '<span class="av-muted">' + esc(r.judge) + '</span>' : "") + '</div><ol class="av-ov-order">' + r.order.map(id => '<li>' + ctx.arms.tag(id, { id: false }) + '</li>').join("") + '</ol></li>').join("") + '</ol>');
  if (aggs.length) parts.push('<p class="av-dim-title">Supplied totals</p><ul class="av-ovs">' + aggs.map(a => '<li class="av-ov"><div class="av-ov-head">' + ctx.arms.tag(a.alternative, { id: false }) + (cName(a.case) ? '<span class="av-ov-case">' + esc(cName(a.case)) + '</span>' : "") + '<b class="av-ov-val av-num">' + esc([typeof a.k === "number" && typeof a.n === "number" ? a.k + " of " + a.n : "", typeof a.mean === "number" ? "mean " + a.mean : "", typeof a.sd === "number" ? "sd " + a.sd : "", a.counts ? Object.entries(a.counts).map(([k, v]) => k + " " + v).join(", ") : ""].filter(Boolean).join(" · ")) + '</b></div>' + (a.source ? '<p class="av-ov-src">' + esc(a.source) + '</p>' : "") + (a.note ? '<p class="av-ov-note">' + esc(a.note) + '</p>' : "") + '</li>').join("") + '</ul>');
  return { kicker: "The evidence behind this", title, body: '<div class="av-trace">' + parts.join("") + '</div>' };
}

// ------------------------------------------------------------------ observations table

export class ObsTable {
  private state = { q: "", alt: "", metric: "", case: "", valid: "" };
  private all = false;
  constructor(private el: HTMLElement, private ctx: RenderContext, private root: HTMLElement, private onState: (q: string) => void) {
    el.addEventListener("input", ev => { const t = ev.target as HTMLInputElement; if (t.matches("[data-av-obs-filter=q]")) this.set({ q: t.value }); });
    el.addEventListener("change", ev => { const t = ev.target as HTMLSelectElement; if (t.matches("select[data-av-obs-filter]")) this.set({ [t.dataset.avObsFilter as "alt"]: t.value }); });
    el.addEventListener("click", ev => {
      const t = ev.target as Element;
      const v = t.closest<HTMLElement>("[data-av-obs-valid]"); if (v) { this.set({ valid: v.dataset.avObsValid || "" }); return; }
      if (t.closest("[data-av-obs-more]")) { this.all = true; this.apply(); return; }
      if (t.closest("[data-av-obs-clear]")) { this.set({ q: "", alt: "", metric: "", case: "", valid: "" }); return; }
      if (t.closest("[data-av-obs-csv]")) this.csv();
    });
    this.apply();
  }
  /** The filters as the documented address query: outcome (valid, invalid or aggregate), arm, case, metric and q. */
  query(): string { const s = this.state; return writeQuery([["outcome", s.valid], ["arm", s.alt], ["case", s.case], ["metric", s.metric], ["q", s.q]]); }
  fromQuery(q: string): void { const p = readQuery(q), get = (k: string) => p.get(k) || ""; this.state = { q: get("q"), alt: get("arm") || get("alt"), metric: get("metric"), case: get("case"), valid: get("outcome") || get("valid") }; this.apply(); }
  private set(p: Partial<ObsTable["state"]>): void { this.state = { ...this.state, ...p }; this.apply(); this.onState(this.query()); announce(this.root, qs(this.el, "[data-av-obs-count]")?.textContent || ""); }
  private rows(): HTMLElement[] { return qsa<HTMLElement>(this.el, "[data-av-obs-body] > tr"); }
  private apply(): void {
    const { q, alt, metric, valid } = this.state, c = this.state.case;
    const words = q.toLowerCase().split(/\s+/).filter(Boolean);
    const filtering = !!(q || alt || metric || c || valid);
    let n = 0;
    const rows = this.rows();
    for (const r of rows) {
      const ok = (!alt || r.dataset.alt === alt) && (!metric || r.dataset.metric === metric) && (!c || r.dataset.case === c) && (!valid || r.dataset.valid === valid) && (!words.length || words.every(w => (r.dataset.q || "").includes(w)));
      const paged = !filtering && !this.all && r.hasAttribute("data-av-page");
      r.hidden = !ok || paged;
      if (ok) n++;
    }
    qsa<HTMLSelectElement>(this.el, "select[data-av-obs-filter]").forEach(s => { const v = (this.state as Record<string, string>)[s.dataset.avObsFilter || ""] || ""; if (s.value !== v) s.value = v; });
    const qi = qs<HTMLInputElement>(this.el, "[data-av-obs-filter=q]"); if (qi && qi.value !== q) qi.value = q;
    qsa<HTMLElement>(this.el, "[data-av-obs-valid]").forEach(b => b.setAttribute("aria-pressed", String((b.dataset.avObsValid || "") === valid)));
    const count = qs(this.el, "[data-av-obs-count]"); if (count) count.textContent = n === rows.length ? plural(rows.length, "observation") : fmtInt(n) + " of " + plural(rows.length, "observation");
    const empty = qs<HTMLElement>(this.el, "[data-av-obs-empty]"); if (empty) empty.hidden = n > 0;
    const more = qs<HTMLElement>(this.el, "[data-av-obs-more-note]"); if (more) more.hidden = filtering || this.all;
  }
  printAll(): () => void { const was = this.all; this.all = true; const saved = { ...this.state }; this.state = { q: "", alt: "", metric: "", case: "", valid: "" }; this.apply(); return () => { this.all = was; this.state = saved; this.apply(); }; }
  private csv(): void {
    const data: Comparison | undefined = this.ctx.comparison;
    const idx = this.rows().filter(r => !r.hidden || r.hasAttribute("data-av-page")).filter(r => { const s = this.state; const words = s.q.toLowerCase().split(/\s+/).filter(Boolean); return (!s.alt || r.dataset.alt === s.alt) && (!s.metric || r.dataset.metric === s.metric) && (!s.case || r.dataset.case === s.case) && (!s.valid || r.dataset.valid === s.valid) && (!words.length || words.every(w => (r.dataset.q || "").includes(w))); }).map(r => Number((r.id || "").replace(/^.*obs-/, ""))).filter(Number.isInteger);
    const obs = data && Array.isArray(data.observations) ? data.observations : [];
    const head = ["index", "alternative", "alternative_label", "metric", "case", "value", "n", "unit", "valid", "invalid_reason", "note", "excerpt", "source", "id"];
    const text = [head, ...idx.filter(i => obs[i]).map(i => { const o = obs[i]; return [i + 1, o.alternative, this.ctx.arms.label(String(o.alternative)), o.metric, o.case, o.value, o.n, o.unit, o.valid, o.invalid_reason, o.note, o.excerpt, o.source, o.id]; })].map(r => r.map(csvCell).join(",")).join("\r\n") + "\r\n";
    if (download(this.el.ownerDocument, "observations.csv", text, "text/csv")) toast(this.root, "Saved observations.csv: " + plural(idx.length, "row"));
    else void copyText(this.el.ownerDocument, text).then(ok => toast(this.root, ok ? "The download was blocked, so the CSV was copied to the clipboard. The full data is also embedded in this file as JSON." : "The download and the clipboard were blocked. The full data is embedded in this file as JSON (the av-comparison script).", "warn"));
  }
}

// ------------------------------------------------------------------ collection index

/** Whether an item's value list (one value, or several joined by U+0001) holds x. */
const holds = (list: string | undefined, x: string) => (list || "").split("\u0001").includes(x);
type IndexKey = string | number | [number, number] | null | undefined;
interface IndexState { q: string; verdict: string; theme: string; model: string; sort: string; dir: "asc" | "desc"; layout: string }
const NO_FILTER = { q: "", verdict: "", theme: "", model: "" };

/** The report index: its filters, one order and the reports picked to compare, shared by every layout. Each report is
 * filtered and counted as itself wherever a layout shows it (a matrix entry also answers to the model it is filed under).
 * Every key a report sorts by is written by the view (data-keys); this only compares them. Ties keep the order listed in
 * either direction, and a report with no value for a key sorts last either way. */
export class ReportIndex {
  private state: IndexState;
  private picks: string[] = [];
  private keys = new WeakMap<HTMLElement, Record<string, IndexKey>>();
  /** The layout the view was written with: what an address that names none shows. */
  private readonly layout0: string;
  constructor(private el: HTMLElement, private root: HTMLElement, private onState: (q: string) => void) {
    this.layout0 = qs<HTMLElement>(el, "[data-av-coll-views]")?.dataset.layout || "cards";
    this.state = { ...NO_FILTER, sort: "order", dir: "asc", layout: this.layout0 };
    el.addEventListener("input", ev => { const t = ev.target as HTMLInputElement; if (t.matches("[data-av-coll-filter=q]")) this.set({ q: t.value }); });
    el.addEventListener("change", ev => {
      const t = ev.target as HTMLInputElement;
      if (t.matches("select[data-av-coll-filter]")) this.set({ [t.dataset.avCollFilter as "theme"]: t.value });
      else if (t.matches("select[data-av-coll-sort]")) this.set({ sort: t.value });
      else if (t.matches("[data-av-pick]")) this.pick(t.dataset.avPick || "", t.checked);
    });
    el.addEventListener("click", ev => {
      const t = ev.target as Element;
      const v = t.closest<HTMLElement>("[data-av-coll-verdict]"); if (v) { this.set({ verdict: v.dataset.avCollVerdict || "" }); return; }
      const l = t.closest<HTMLElement>("[data-av-layout]"); if (l) { this.set({ layout: l.dataset.avLayout || "cards" }); return; }
      const c = t.closest<HTMLElement>("[data-av-coll-col]");
      if (c) { const key = c.dataset.avCollCol || "order"; this.set(this.state.sort === key ? { dir: this.state.dir === "asc" ? "desc" : "asc" } : { sort: key, dir: "asc" }); return; }
      if (t.closest("[data-av-coll-dir]")) { this.set({ dir: this.state.dir === "asc" ? "desc" : "asc" }); return; }
      if (t.closest("[data-av-coll-clear]")) { this.set({ ...NO_FILTER }); return; }
      if (t.closest("[data-av-compare-clear]")) { this.picks = []; this.syncPicks(); }
    });
    this.apply(false);
  }
  /** The state as an address query, leaving out what is as the view was written: no filter, the listed order
   * ascending (a reversed listed order keeps its dir) and the original layout. */
  query(): string {
    const s = this.state;
    return writeQuery([["q", s.q], ["verdict", s.verdict], ["theme", s.theme], ["model", s.model], ["layout", s.layout !== this.layout0 ? s.layout : ""],
      ["sort", s.sort !== "order" ? s.sort : ""], ["dir", s.dir === "desc" ? "desc" : ""]]);
  }
  /** A state from an address; what it does not name is as the view was written, so Back to a bare address resets it. */
  fromQuery(q: string): void {
    const p = readQuery(q), get = (k: string) => p.get(k) || "";
    const layout = get("layout"), known = !!layout && qsa<HTMLElement>(this.el, "[data-av-coll-views] > [data-view]").some(v => v.dataset.view === layout);
    this.state = { q: get("q"), verdict: get("verdict"), theme: get("theme"), model: get("model"), sort: get("sort") || "order", dir: get("dir") === "desc" ? "desc" : "asc", layout: known ? layout : this.layout0 };
    this.apply(false);
  }
  private set(p: Partial<IndexState>): void {
    const layout = this.state.layout;
    this.state = { ...this.state, ...p };
    this.apply(this.state.layout === layout);
    this.onState(this.query());
    announce(this.root, qs(this.el, "[data-av-coll-count]")?.textContent || "");
  }
  private keysOf(it: HTMLElement): Record<string, IndexKey> {
    let k = this.keys.get(it);
    if (!k) { try { k = JSON.parse(it.dataset.keys || "{}") as Record<string, IndexKey>; } catch { k = {}; } this.keys.set(it, k); }
    return k;
  }
  /** One order for every layout: by the chosen key in the chosen direction, ties as listed, missing values last. Changes
   * keep their measure's group in place, so the direction orders each measure's changes and never one measure against another. */
  private compare(a: HTMLElement, b: HTMLElement): number {
    const { sort, dir } = this.state, sign = dir === "desc" ? -1 : 1;
    const tie = (Number(a.dataset.order) || 0) - (Number(b.dataset.order) || 0);
    if (sort === "order") return sign * tie;
    const x = this.keysOf(a)[sort], y = this.keysOf(b)[sort];
    const none = (k: IndexKey) => k === null || k === undefined;
    if (none(x) || none(y)) return none(x) && none(y) ? tie : none(x) ? 1 : -1;
    if (Array.isArray(x) && Array.isArray(y)) return (x[0] - y[0]) || sign * (x[1] - y[1]) || tie;
    if (typeof x === "number" && typeof y === "number") return sign * (x - y) || tie;
    return sign * String(x).localeCompare(String(y), undefined, { sensitivity: "base", numeric: true }) || tie;
  }
  private apply(animate: boolean): void {
    const { q, verdict, theme, model, sort, dir, layout } = this.state;
    const words = q.toLowerCase().split(/\s+/).filter(Boolean);
    const views = qs<HTMLElement>(this.el, "[data-av-coll-views]");
    const view = views ? qsa<HTMLElement>(views, "[data-view]").find(v => v.dataset.view === layout && v.parentElement === views) || null : null;
    const before = animate && view && motionOK(this.el.ownerDocument) ? new Map(qsa<HTMLElement>(view, "[data-member]").filter(it => !it.hidden).map(it => [it, it.getBoundingClientRect()] as [HTMLElement, DOMRect])) : null;
    if (views) views.dataset.layout = layout;
    qsa<HTMLElement>(this.el, "[data-av-layout]").forEach(b => b.setAttribute("aria-pressed", String(b.dataset.avLayout === layout)));
    qsa<HTMLElement>(this.el, "[data-av-coll-verdict]").forEach(b => b.setAttribute("aria-pressed", String((b.dataset.avCollVerdict || "") === verdict)));
    qsa<HTMLSelectElement>(this.el, "select[data-av-coll-filter]").forEach(s => { const v = (this.state as unknown as Record<string, string>)[s.dataset.avCollFilter || ""] || ""; if (s.value !== v) s.value = v; });
    const so = qs<HTMLSelectElement>(this.el, "select[data-av-coll-sort]"); if (so && so.value !== sort) so.value = sort;
    qsa<HTMLElement>(this.el, "[data-av-coll-dir]").forEach(b => b.setAttribute("aria-pressed", String(dir === "desc")));
    qsa<HTMLElement>(this.el, "[data-av-coll-th]").forEach(th => { if (th.dataset.avCollTh === sort) th.setAttribute("aria-sort", dir === "desc" ? "descending" : "ascending"); else th.removeAttribute("aria-sort"); });
    const qi = qs<HTMLInputElement>(this.el, "[data-av-coll-filter=q]"); if (qi && qi.value !== q) qi.value = q;
    const passes = (it: HTMLElement) => (!verdict || holds(it.dataset.verdict, verdict)) && (!theme || holds(it.dataset.theme, theme)) &&
      (!model || (holds(it.dataset.models, model) && (it.dataset.col === undefined || it.dataset.col === model))) && (!words.length || words.every(w => (it.dataset.q || "").includes(w)));
    const shown = new Set<string>(), total = new Set<string>();
    for (const it of views ? qsa<HTMLElement>(views, "[data-member]") : []) {
      const ok = passes(it);
      it.hidden = !ok;
      if (view && view.contains(it)) { total.add(it.dataset.member || ""); if (ok) shown.add(it.dataset.member || ""); }
    }
    const groupOf = (it: HTMLElement) => { const k = this.keysOf(it).change; return Array.isArray(k) ? String(k[0]) : "none"; };
    for (const list of qsa<HTMLElement>(this.el, "[data-av-coll-items]")) {
      const children = Array.from(list.children) as HTMLElement[];
      const items = children.filter(x => x.hasAttribute("data-member")).sort((a, b) => this.compare(a, b));
      const heads = children.filter(x => x.hasAttribute("data-av-coll-cgroup"));
      let seq: HTMLElement[] = items;
      if (heads.length) {
        const byChange = sort === "change";
        seq = byChange ? [] : [...heads];
        let last = "";
        for (const it of items) {
          const g = groupOf(it);
          if (byChange && g !== last) { const h = heads.find(x => x.dataset.avCollCgroup === g); if (h) seq.push(h); last = g; }
          seq.push(it);
        }
        if (byChange) seq.push(...heads.filter(h => !seq.includes(h)));
        for (const h of heads) h.hidden = !byChange || !items.some(it => !it.hidden && groupOf(it) === h.dataset.avCollCgroup);
      }
      if (seq.some((x, i) => x !== children[i])) list.append(...seq);
    }
    // A group, or a matrix row, whose every report is filtered out folds away with its heading; the others count what they show.
    for (const g of qsa<HTMLElement>(this.el, "[data-av-coll-group], [data-av-coll-row]")) {
      const ids = new Set(qsa<HTMLElement>(g, "[data-member]").filter(it => !it.hidden).map(it => it.dataset.member || ""));
      g.hidden = !ids.size;
      const n = qs<HTMLElement>(g, "[data-av-coll-gcount]");
      if (n) { const all = Number(n.dataset.avCollGcount) || 0; n.textContent = ids.size === all ? plural(all, "report") : fmtInt(ids.size) + " of " + plural(all, "report"); }
    }
    const count = qs(this.el, "[data-av-coll-count]"); if (count && total.size) count.textContent = shown.size === total.size ? plural(total.size, "report") : fmtInt(shown.size) + " of " + plural(total.size, "report");
    const empty = qs<HTMLElement>(this.el, "[data-av-coll-empty]"); if (empty) empty.hidden = shown.size > 0 || !total.size;
    const filtering = !!(q || verdict || theme || model);
    qsa<HTMLElement>(this.el, "[data-av-coll-controls] [data-av-coll-clear]").forEach(b => { b.hidden = !filtering; });
    // Reports glide to their new places, and ones that come back fade in; never with reduced motion.
    if (before && view) {
      const now = qsa<HTMLElement>(view, "[data-member]").filter(it => !it.hidden);
      if (now.length <= 120) for (const it of now) {
        const was = before.get(it), r = it.getBoundingClientRect();
        if (!was) { it.animate([{ opacity: 0, transform: "translateY(6px)" }, { opacity: 1, transform: "none" }], { duration: 200, easing: "ease-out" }); continue; }
        const dx = was.left - r.left, dy = was.top - r.top;
        if (Math.abs(dx) >= 1 || Math.abs(dy) >= 1) it.animate([{ transform: "translate(" + dx + "px," + dy + "px)" }, { transform: "none" }], { duration: 260, easing: "cubic-bezier(.2,.7,.2,1)" });
      }
    }
  }
  private pick(id: string, on: boolean): void {
    this.picks = this.picks.filter(x => x !== id);
    if (on) { this.picks.push(id); if (this.picks.length > 2) this.picks.shift(); }
    this.syncPicks();
    // The tray says the same thing in view; this tells a reader who cannot see it that the pair is ready.
    if (on && this.picks.length === 2) announce(this.root, (qs(this.el, "[data-av-compare-picked]")?.textContent || "Two reports") + " picked. Read side by side is at the foot of the index.");
  }
  private syncPicks(): void {
    qsa<HTMLInputElement>(this.el, "[data-av-pick]").forEach(c => { c.checked = this.picks.includes(c.dataset.avPick || ""); });
    const tray = qs<HTMLElement>(this.el, "[data-av-compare-tray]");
    if (!tray) return;
    tray.hidden = !this.picks.length;
    const name = (id: string) => qsa<HTMLElement>(this.el, "[data-member][data-name]").find(x => x.dataset.member === id)?.dataset.name || id;
    qs(tray, "[data-av-compare-picked]")!.textContent = this.picks.length === 2 ? name(this.picks[0]) + " and " + name(this.picks[1]) : name(this.picks[0] || "") + " — pick one more";
    const go = qs<HTMLAnchorElement>(tray, "[data-av-compare-go]")!;
    go.hidden = this.picks.length < 2;
    if (this.picks.length === 2) go.href = "#compare/" + this.picks[0] + "/" + this.picks[1];
  }
}
