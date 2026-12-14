/** Browser behaviour for rendered reports. The page reads completely without it; with it, details open in an
 * inspector over the page, filters and places live in the address, and every view can be pinned beside another. */
import type { RenderContext, ReportSpec } from "./model";
import { createContext } from "./model";
import { renderReport } from "./report";
import type { DiagramController } from "./mermaid";
import { attachMermaid } from "./mermaid";
import { attachReader, fitScrollReserve, readerRoute, splitAddress } from "./reader";
import { Inspector } from "./behave/inspector";
import { Ledger, fileStem, openRun, parseRunTrace, runAt, shownCell, traceView } from "./behave/trial";
import { ObsTable, ReportIndex, obsView } from "./behave/lists";
import { Palette } from "./behave/palette";
import type { PaletteItem } from "./behave/palette";
import { dockFor } from "./behave/dock";
import { watchScrollers } from "./behave/scrollers";
import { announce, copyText, decodeOnce, delegate, download, listen, motionOK, prefixIds, qs, qsa, raf, toast } from "./behave/dom";
export { csvCell, runsCsv } from "./behave/trial";

export interface Enhancement { cleanup(): void; diagrams?: DiagramController }

/** Give every id under root a prefix (references follow), and point its in-page links under base, so a contained
 * report's places are addressable and never collide with the page around it. */
export function scopeIds(root: HTMLElement, base: string, prefix: string): void {
  if (root.hasAttribute("data-av-scoped")) return;
  prefixIds(root, prefix);
  // A skip link keeps pointing at its element (assistive technology follows it as a skip link) and carries its
  // address beside it, which the click handler routes; every other link points under base.
  if (base) for (const a of qsa<HTMLAnchorElement>(root, "a[href^='#']")) {
    const h = a.getAttribute("href") || "";
    if (h.length <= 1 || readerRoute(h)) continue;
    if (a.classList.contains("av-skip")) { a.setAttribute("data-av-place", base + "/" + h.slice(1)); a.setAttribute("href", "#" + prefix + h.slice(1)); }
    else a.setAttribute("href", base + "/" + h.slice(1));
  }
  root.setAttribute("data-av-scoped", "");
  root.setAttribute("data-av-base", base);
  root.setAttribute("data-av-prefix", prefix);
}

type Mode = "auto" | "light" | "dark";
function themeMode(doc: Document): Mode { const t = doc.documentElement.getAttribute("data-theme"); return t === "light" || t === "dark" ? t : "auto"; }
/** Theme buttons under root say the mode in force: a report drawn after the reader chose one starts out saying so. */
function paintTheme(root: ParentNode, mode: Mode): void {
  for (const b of qsa<HTMLElement>(root, "[data-av-theme]")) { b.dataset.mode = mode; b.setAttribute("aria-label", "Theme: " + (mode === "auto" ? "follows the system" : mode) + ". Change it"); }
}
function setTheme(doc: Document, mode: Mode, from?: HTMLElement): void {
  const apply = () => {
    if (mode === "auto") doc.documentElement.removeAttribute("data-theme"); else doc.documentElement.setAttribute("data-theme", mode);
    try { const s = doc.defaultView!.localStorage; if (mode === "auto") s.removeItem("av-theme"); else s.setItem("av-theme", mode); } catch { /* storage unavailable */ }
    paintTheme(doc, mode);
    doc.dispatchEvent(new CustomEvent("av-theme", { detail: { mode } }));
  };
  const vt = (doc as Document & { startViewTransition?: (cb: () => void) => unknown }).startViewTransition;
  if (vt && from && motionOK(doc)) {
    const r = from.getBoundingClientRect();
    doc.documentElement.style.setProperty("--av-vt-x", Math.round(r.left + r.width / 2) + "px");
    doc.documentElement.style.setProperty("--av-vt-y", Math.round(r.top + r.height / 2) + "px");
    doc.documentElement.classList.add("av-vt-theme");
    const t = vt.call(doc, apply) as { finished?: Promise<void> };
    void t.finished?.finally(() => doc.documentElement.classList.remove("av-vt-theme"));
  } else apply();
}

export function enhance(rootIn: HTMLElement, ctxIn?: RenderContext, options: { hashBase?: string; idPrefix?: string } = {}): Enhancement {
  const doc = rootIn.ownerDocument, win = doc.defaultView as (Window & typeof globalThis);
  const app = (rootIn.matches(".av-app") ? rootIn : rootIn.querySelector<HTMLElement>(".av-app")) || rootIn;
  const ctx: RenderContext = ctxIn || createContext({});
  const base = options.hashBase || "";
  const prefix = options.idPrefix || "";
  if (base && !app.hasAttribute("data-av-scoped")) scopeIds(app, base, prefix);
  const offs: Array<() => void> = [];
  const on = (off: () => void) => offs.push(off);
  app.setAttribute("data-av-js", "");
  watchScrollers(app);
  const motion = motionOK(doc);
  if (motion) app.setAttribute("data-av-motion", "");
  const ins = new Inspector(app);
  /** An element of this report by its own id: never one of another report on the page. */
  const byId = (id: string): HTMLElement | null => { try { return app.querySelector<HTMLElement>("#" + win.CSS.escape(prefix + id)); } catch { return null; } };
  const unprefixed = (id: string) => (prefix && id.startsWith(prefix) ? id.slice(prefix.length) : id);
  const local = (path: string) => base ? base + "/" + path : "#" + path;
  const pageAddress = () => base || win.location.pathname + win.location.search;
  const replaceAddress = (h: string) => { try { win.history.replaceState(win.history.state, "", h); } catch { /* sandboxed */ } };
  const setHash = (path: string, push: boolean) => { const h = path ? local(path) : pageAddress(); try { if (push) win.history.pushState(null, "", h); else win.history.replaceState(win.history.state, "", h); } catch { /* sandboxed */ } };
  /** This report's place in the address, still encoded; null when the address belongs to another report. */
  const mineHash = (): string | null => { const s = splitAddress(win.location.hash); return base ? (s.route && s.route.base === base ? s.rest : null) : (s.route ? null : s.rest); };

  // ---------------------------------------------------------------- views that keep their state in the address
  // Each lives at its section's id (#runs?outcome=fail, #observations?arm=…), or at its documented name without one.
  interface Kept { key: string; el: HTMLElement; view: { fromQuery(q: string): void; query(): string } }
  const kept: Kept[] = [];
  const keep = <T extends Kept["view"]>(el: HTMLElement, fallback: string, make: (save: (q: string) => void) => T): T => {
    const section = el.closest<HTMLElement>("[data-av-section]");
    const key = section && section.id ? unprefixed(section.id) : fallback;
    const view = make(q => setHash(key + (q ? "?" + q : ""), false));
    kept.push({ key, el, view });
    return view;
  };
  const ledgers = qsa<HTMLElement>(app, "[data-av-ledger]").map(el => keep(el, "runs", save => new Ledger(el, ctx, app, save)));
  const obsTables = qsa<HTMLElement>(app, "[data-av-obs-controls]").map(c => { const el = c.closest<HTMLElement>("[data-av-frame]") || c.parentElement!; return keep(el, "observations", save => new ObsTable(el, ctx, app, save)); });
  qsa<HTMLElement>(app, "[data-av-coll-controls]").forEach(c => { const el = c.closest<HTMLElement>("[data-av-frame]") || c.parentElement!; keep(el, "reports", save => new ReportIndex(el, app, save)); });

  // ---------------------------------------------------------------- case dossiers: one stage, chosen in place
  const stages = qsa<HTMLElement>(app, "[data-av-cases]").map(box => {
    const tabs = qsa<HTMLElement>(box, "[data-av-case-tab]"), panels = qsa<HTMLElement>(box, ".av-dossier");
    if (!tabs.length) return null;
    const stage = qs<HTMLElement>(box, "[data-av-cases-stage]")!;
    const fit = () => { stage.style.minHeight = ""; box.setAttribute("data-av-measure", ""); const h = Math.max(...panels.map(p => p.offsetHeight)); box.removeAttribute("data-av-measure"); stage.style.minHeight = h + "px"; };
    box.setAttribute("data-av-tabs", "");
    const select = (i: number, focus = false) => {
      tabs.forEach((t, k) => { t.setAttribute("aria-selected", String(k === i)); t.tabIndex = k === i ? 0 : -1; });
      panels.forEach((p, k) => { p.hidden = k !== i; });
      if (focus) tabs[i].focus();
    };
    panels.forEach(p => { p.hidden = false; });
    fit();
    select(0);
    const ro = "ResizeObserver" in win ? new win.ResizeObserver(() => fit()) : null;
    ro?.observe(box);
    on(() => ro?.disconnect());
    // A face that finishes loading reflows the hidden cases without resizing the box, so measure them again.
    if (doc.fonts) on(listen(doc.fonts, "loadingdone", () => fit()));
    return { box, tabs, panels, select, index: (id: string) => panels.findIndex(p => p.id === id || p.id === prefix + id) };
  }).filter(Boolean) as Array<{ box: HTMLElement; tabs: HTMLElement[]; panels: HTMLElement[]; select: (i: number, f?: boolean) => void; index: (id: string) => number }>;
  const showCase = (id: string, focusTab = false) => { for (const s of stages) { const i = s.index(id); if (i >= 0) { s.select(i, focusTab); return s; } } return null; };

  // ---------------------------------------------------------------- routing inside this report
  /** "reveal" moves to a place without acting on it again: the reader uses it when this report comes back into view at
   * an address the report has already applied (a run stays as it is, a pair is not opened twice). */
  type How = "click" | "pop" | "initial" | "reveal";
  const dock = dockFor(doc);
  // A place reached on opening is held while the page above it is still settling (fonts, measured stages, drawn
  // charts), until the layout stops moving or the reader takes over; otherwise the target drifts away from the top.
  let unhold = () => undefined as void;
  on(() => unhold());
  const hold = (target: HTMLElement, block: ScrollLogicalPosition) => {
    unhold();
    const want = target.getBoundingClientRect().top, start = performance.now();
    let moved = start, frameId = 0, lastY = win.scrollY;
    const stop = () => { win.cancelAnimationFrame(frameId); for (const off of quit.splice(0)) off(); unhold = () => undefined; };
    const quit = ["wheel", "touchstart", "keydown", "pointerdown"].map(t => listen(win, t, stop, { passive: true, capture: true }));
    const tick = () => {
      const now = performance.now();
      if (!target.isConnected || now - start > 5000 || (now - moved > 800 && now - start > 300)) { stop(); return; }
      const y = win.scrollY, drift = target.getBoundingClientRect().top - want;
      // The page scrolled and the target moved with it: someone else scrolled (a script, a scrollbar), so let go.
      if (Math.abs(y - lastY) > 1 && Math.abs(drift + (y - lastY)) < 2) { stop(); return; }
      if (target.getClientRects().length && Math.abs(drift) > 1) { moved = now; target.scrollIntoView({ behavior: "auto", block }); }
      lastY = win.scrollY;
      frameId = win.requestAnimationFrame(tick);
    };
    frameId = win.requestAnimationFrame(tick);
    unhold = stop;
  };
  const reveal = (el: HTMLElement | null, smooth: boolean) => {
    if (!el) return;
    const target = el.closest<HTMLElement>("[data-av-frame],[data-av-section],.av-dossier,tr") || el;
    const block: ScrollLogicalPosition = target.tagName === "TR" ? "center" : "start";
    target.scrollIntoView({ behavior: smooth && motion ? "smooth" : "auto", block });
    if (!smooth) hold(target, block);
    if (!target.hasAttribute("tabindex")) target.setAttribute("tabindex", "-1");
    target.focus({ preventScroll: true });
    if (target.tagName === "TR") { target.classList.add("is-target"); win.setTimeout(() => target.classList.remove("is-target"), 2400); }
  };

  // A run opens in the inspector with #run-N (its number as shown) in the address, adding no history; closing it puts
  // back the address it replaced.
  let runReturn = "", runHash = "";
  const runLink = (j: number) => win.location.href.split("#")[0] + local("run-" + (j + 1));
  const runOpen = () => ins.open && !!ins.top()?.key?.startsWith("run/");
  const showRun = (i: number, order: number[] | null, invoker: HTMLElement | null, push: boolean) => {
    if (!runOpen()) { const h = win.location.hash, here = mineHash(); runReturn = h && h !== "#" && here !== null && runAt(ctx, here.split("?")[0]) === null ? h : pageAddress(); }
    const place = (j: number) => { runHash = local("run-" + (j + 1)); replaceAddress(runHash); };
    const ok = openRun(ins, ctx, i, order, { push, invoker, onNav: place, onClose: () => { if (win.location.hash === runHash) replaceAddress(runReturn || pageAddress()); }, link: runLink });
    if (ok) place(i);
    return ok;
  };
  const openPair = (a: string, b: string) => {
    const here = win.location.hash;
    let ok = false;
    try { ok = dock.openAddress(a, b, { onClose: () => { if (win.location.hash === here) setHash("", false); } }); } catch { ok = false; }
    if (!ok) toast(app, "That pair of views is not in this file.", "warn");
  };

  /** Apply a place: on a click or a fresh load the page goes there; on Back or Forward only the state follows, since the
   * browser restores the scroll position itself. Each part of the address is decoded exactly once, and an address
   * that names nothing here leaves the page as it is. */
  const route = (raw: string | null, how: How) => {
    if (raw === null) return;
    const cut = raw.indexOf("?");
    const rawHead = cut < 0 ? raw : raw.slice(0, cut), query = cut < 0 ? "" : raw.slice(cut + 1);
    const run = runAt(ctx, rawHead);
    const again = how === "reveal";
    if (run !== null) { if (!again) showRun(run, null, null, false); return; }
    if (runOpen() && !again) ins.close();
    const pair = /^pair\/([^/]+)\/([^/]+)$/.exec(rawHead);
    if (pair) { if (!again) openPair(pair[1], pair[2]); return; }
    const head = decodeOnce(rawHead);
    const move = how !== "pop", smooth = how === "click";
    const views = kept.filter(k => k.key === head);
    if (views.length) {
      // A link to the section keeps what the reader chose there; an address with a query, Back and a fresh load restore it.
      if (query || how !== "click") for (const k of views) k.view.fromQuery(query);
      else { const q = views[0].view.query(); if (q) setHash(head + "?" + q, false); }
      if (move) reveal(byId(head) || views[0].el, smooth);
      return;
    }
    if (!head) { if (how === "click") win.scrollTo({ top: 0, behavior: motion ? "smooth" : "auto" }); return; }
    const s = showCase(head);
    const el = s ? s.box : byId(head);
    if (el && move) reveal(el, smooth);
    else if (!el && how !== "pop" && !again) toast(app, "Nothing in this report is at \u201c#" + head.slice(0, 60) + "\u201d.", "warn");
  };
  on(listen(app, "av-route", ev => { const d = (ev as CustomEvent).detail as string | { path?: string; how?: How } | null; if (typeof d === "string") route(d, "click"); else if (d) route(d.path || "", d.how || "click"); }));
  if (!base) {
    on(listen(win, "hashchange", () => { if (dock.openNow && !/^#pair\//.test(win.location.hash)) dock.close(false); route(mineHash(), "pop"); }));
    // A control pressed in a pair acts in its own report: a place in this page's report is reached as a click would.
    on(listen(doc, "av-follow", ev => {
      const href = String((ev as CustomEvent).detail || "");
      if (readerRoute(href) || app.closest("[hidden]")) return;
      ev.preventDefault();
      const p = href.replace(/^#/, "");
      setHash(p, true);
      route(p, "click");
    }));
  }

  // ---------------------------------------------------------------- clicks
  on(delegate(app, "click", "a[href^='#']", (a, ev) => {
    const me = ev as MouseEvent;
    if (me.defaultPrevented || me.button !== 0 || me.metaKey || me.ctrlKey || me.shiftKey || me.altKey || a.hasAttribute("download")) return;
    const href = a.getAttribute("data-av-place") || a.getAttribute("href") || "";
    if (readerRoute(href) && !(base && href.startsWith(base + "/"))) return; // the reader takes it
    const path = base ? (href.startsWith(base + "/") ? href.slice(base.length + 1) : href === base ? "" : null) : href.slice(1);
    if (path === null) return;
    ev.preventDefault();
    if (a.hasAttribute("data-av-permalink")) { void copyText(doc, win.location.href.split("#")[0] + href).then(ok => toast(app, ok ? "Link copied" : "This browser blocked copying", ok ? "ok" : "warn")); }
    if (a.closest(".av-sections-pop")) (a.closest(".av-sections-pop") as HTMLElement & { hidePopover?: () => void }).hidePopover?.();
    if (a.hasAttribute("data-av-case-tab") || a.hasAttribute("data-av-case-step") || a.hasAttribute("data-av-case-link")) { const s = showCase(decodeOnce(path), a.hasAttribute("data-av-case-tab")); setHash(path, false); if (s && !a.hasAttribute("data-av-case-tab")) { const r = s.box.getBoundingClientRect(); if (r.top < 0 || r.top > win.innerHeight * 0.6) s.box.scrollIntoView({ behavior: motion ? "smooth" : "auto", block: "start" }); } return; }
    const run = runAt(ctx, path.split("?")[0]);
    if (run !== null) { showRun(run, null, a, !!a.closest(".av-insp")); return; }
    setHash(path, true);
    route(path, "click");
  }));
  // Built-in views mark runs with data-av-run; author blocks use the public data-run (catalog.md, New block types).
  // The run record itself carries data-run as a description, so it is not an opener.
  on(delegate(app, "click", "[data-av-run],[data-run]:not(.av-rv)", (el, ev) => {
    if ((ev.target as Element).closest("a")) return;
    const raw = el.dataset.avRun ?? el.dataset.run;
    const i = raw !== undefined && raw.trim() !== "" ? Number(raw) : NaN;
    if (!Number.isInteger(i)) return;
    const inLedger = el.closest<HTMLElement>("[data-av-ledger]");
    const ledger = inLedger ? ledgers.find(l => l.el === inLedger) : undefined;
    const inTrace = el.closest(".av-insp") ? ins.top()?.order || null : null;
    showRun(i, ledger ? ledger.visible() : inTrace, el, !!el.closest(".av-insp"));
  }));
  const trace = (el: HTMLElement) => {
    if (el.dataset.avRuns !== undefined) { const groups = parseRunTrace(ctx, el.dataset.avRuns || ""); ins.show(traceView(ctx, groups, el.dataset.avTraceTitle || "Runs"), { invoker: el, push: !!el.closest(".av-insp") }); }
    else if (el.dataset.avObs !== undefined) { const v = obsView(ctx, el.dataset.avObs || "", el.dataset.avTraceTitle || "Evidence"); if (v) ins.show(v, { invoker: el, push: !!el.closest(".av-insp") }); }
  };
  on(delegate(app, "click", "[data-av-runs],[data-av-obs]", (el, ev) => { if ((ev.target as Element).closest("[data-av-run]:not([data-av-runs]),a,[data-av-copy]")) return; trace(el); }));
  on(delegate(app, "keydown", "[data-av-runs][role=button],[data-av-obs][role=button]", (el, ev) => { const k = (ev as KeyboardEvent).key; if ((k === "Enter" || k === " ") && ev.target === el) { ev.preventDefault(); trace(el); } }));
  on(delegate(app, "click", "[data-av-data]", el => {
    const f = el.closest<HTMLElement>("[data-av-frame]");
    if (!f) return;
    const tables = qsa<HTMLElement>(f, "[data-av-datatable]");
    const wrap = doc.createElement("div"); wrap.className = "av-insp-data";
    for (const t of tables) { const c = t.cloneNode(true) as HTMLElement; c.classList.remove("av-sr"); c.classList.add("av-table", "av-table--mini"); const w = doc.createElement("div"); w.className = "av-table-wrap"; w.dataset.avScroll = qs(c, "caption")?.textContent || "Data"; w.appendChild(c); wrap.appendChild(w); }
    const csv = tables.map(t => qsa<HTMLTableRowElement>(t, "tr").map(r => Array.from(r.cells).map(c => shownCell(c.textContent || "")).join(",")).join("\r\n")).join("\r\n\r\n") + "\r\n";
    const b = doc.createElement("button"); b.type = "button"; b.className = "av-btn av-btn--ghost av-btn--sm"; b.textContent = "Copy as CSV"; b.addEventListener("click", () => void copyText(doc, csv).then(ok => toast(app, ok ? "Copied the table as CSV" : "Copy was blocked", ok ? "ok" : "warn")));
    wrap.prepend(b);
    ins.show({ kicker: "The data behind this view", title: f.dataset.avLabel || "Data", body: wrap }, { invoker: el });
  }));
  on(delegate(app, "click", "[data-av-msg-view]", el => {
    const msg = el.closest<HTMLElement>("[data-av-msg]"); if (!msg) return;
    const view = el.dataset.avMsgView || "rendered";
    qs<HTMLElement>(msg, ".av-msg-stack")?.setAttribute("data-view", view);
    qsa<HTMLElement>(msg, "[data-av-msg-view]").forEach(b => { if (b.closest("[data-av-msg]") === msg) b.setAttribute("aria-pressed", String(b === el)); });
  }));
  on(delegate(app, "click", "[data-av-msg-open]", el => {
    const msg = el.closest<HTMLElement>("[data-av-msg]"); if (!msg) return;
    const c = msg.cloneNode(true) as HTMLElement; c.classList.remove("is-long"); c.classList.add("is-whole"); qs(c, ".av-msg-more")?.remove();
    ins.show({ kicker: "The whole message", title: msg.dataset.avMsgTitle || qs(msg, ".av-msg-label")?.textContent || "Message", body: c }, { invoker: el, push: !!el.closest(".av-insp") });
  }));
  on(delegate(app, "click", "[data-av-diff-open]", el => {
    const table = el.closest<HTMLElement>(".av-difftable"); if (!table) return;
    const c = table.cloneNode(true) as HTMLElement;
    qsa<HTMLElement>(c, "tbody[data-av-fold]").forEach(t => t.removeAttribute("hidden"));
    qsa<HTMLElement>(c, ".av-dl-foldrow").forEach(t => t.remove());
    const w = doc.createElement("div"); w.className = "av-diffwrap"; w.appendChild(c);
    ins.show({ kicker: "The whole difference", title: el.closest<HTMLElement>("[data-av-frame]")?.dataset.avLabel || "Difference", body: w }, { invoker: el });
  }));
  on(delegate(app, "click", "[data-av-copy]", el => { void copyText(doc, el.dataset.avCopy || "").then(ok => toast(app, ok ? "Copied" : "This browser blocked copying", ok ? "ok" : "warn")); }));
  if (themeMode(doc) !== "auto") paintTheme(app, themeMode(doc));
  on(delegate(app, "click", "[data-av-theme]", el => { const m = themeMode(doc); setTheme(doc, m === "auto" ? "light" : m === "light" ? "dark" : "auto", el); }));
  on(delegate(app, "click", "[data-av-print]", () => win.print()));
  on(delegate(app, "click", "[data-av-export]", el => {
    const kind = el.dataset.avExport as "trial" | "comparison" | "collection";
    const data = kind === "trial" ? ctx.trial : kind === "comparison" ? ctx.comparison : ctx.collection;
    if (!data) return;
    // Named from the data's own name where it has one (NAME-trial.json), else from the report's title.
    const name = fileStem(kind === "trial" && ctx.trial?.name ? ctx.trial.name : qs(app, ".av-title")?.textContent || kind) + "-" + kind + ".json";
    const text = JSON.stringify(data, null, 2) + "\n";
    if (download(doc, name, text, "application/json")) toast(app, "Saved " + name);
    else void copyText(doc, text).then(ok => toast(app, ok ? "This browser blocked the download, so the JSON was copied to the clipboard. It is also embedded in this file (the av-" + kind + " script)." : "This browser blocked the download and the clipboard. The data is embedded in this file as JSON (the av-" + kind + " script).", "warn"));
  }));
  // Pins: any view, any report, read in pairs. The dock lives beside the report, so it stays when a contained report opens.
  const member = base.startsWith("#report/") ? base.slice(8) : base.slice(1);
  on(dock.attach(app.parentElement || app, (m, f) => { if (m !== member) return null; const el = byId(f); return el && el.matches("[data-av-frame]") ? el : null; }));
  const syncPins = () => qsa<HTMLElement>(app, "[data-av-pin]").forEach(b => { const f = b.closest<HTMLElement>("[data-av-frame]"); if (f) b.setAttribute("aria-pressed", String(dock.isPinned(member, unprefixed(f.id)))); });
  on(listen(doc, "av-pins", syncPins));
  syncPins();
  on(delegate(app, "click", "[data-av-pin]", el => {
    const f = el.closest<HTMLElement>("[data-av-frame]"); if (!f) return;
    const id = unprefixed(f.id);
    const pinned = dock.toggle({ member, frame: id, label: f.dataset.avLabel || id, report: qs(app, ".av-title")?.textContent || "" });
    announce(app, (pinned ? "Pinned " : "Unpinned ") + (f.dataset.avLabel || "view") + (dock.pins.length === 2 ? ". Two views pinned: open them side by side from the dock." : ""));
  }));

  // ---------------------------------------------------------------- keyboard: roving focus, tabs, palette
  on(delegate(app, "keydown", "[data-av-roving]", (box, ev) => {
    const e = ev as KeyboardEvent;
    if (!["ArrowLeft", "ArrowRight", "ArrowUp", "ArrowDown", "Home", "End"].includes(e.key)) return;
    const items = qsa<HTMLElement>(box, "button,[data-av-run]").filter((x, i, all) => all.indexOf(x) === i);
    const cur = items.indexOf(e.target as HTMLElement);
    if (cur < 0) return;
    let next = cur;
    const rows = qsa<HTMLElement>(box, "[role=row]");
    if ((e.key === "ArrowUp" || e.key === "ArrowDown") && rows.length) {
      const row = (e.target as HTMLElement).closest<HTMLElement>("[role=row]"), ri = row ? rows.indexOf(row) : -1;
      const target = rows[ri + (e.key === "ArrowDown" ? 1 : -1)];
      if (target) { const x = (e.target as HTMLElement).getBoundingClientRect().left; const cand = qsa<HTMLElement>(target, "button,[data-av-run]"); let best = -1, bd = Infinity; for (const c of cand) { const d = Math.abs(c.getBoundingClientRect().left - x); if (d < bd) { bd = d; best = items.indexOf(c); } } if (best >= 0) next = best; }
    } else if (e.key === "Home") next = 0;
    else if (e.key === "End") next = items.length - 1;
    else next = Math.max(0, Math.min(items.length - 1, cur + (e.key === "ArrowRight" || e.key === "ArrowDown" ? 1 : -1)));
    if (next !== cur) { e.preventDefault(); items.forEach((x, k) => { x.tabIndex = k === next ? 0 : -1; }); items[next].focus(); }
  }));
  for (const box of qsa<HTMLElement>(app, "[data-av-roving]")) { const items = qsa<HTMLElement>(box, "button,[data-av-run]"); items.forEach((x, k) => { x.tabIndex = k === 0 ? 0 : -1; }); }
  on(delegate(app, "keydown", "[data-av-case-tab]", (tab, ev) => {
    const e = ev as KeyboardEvent;
    const s = stages.find(x => x.tabs.includes(tab)); if (!s) return;
    const i = s.tabs.indexOf(tab);
    const j = e.key === "ArrowDown" || e.key === "ArrowRight" ? i + 1 : e.key === "ArrowUp" || e.key === "ArrowLeft" ? i - 1 : e.key === "Home" ? 0 : e.key === "End" ? s.tabs.length - 1 : -2;
    if (j === -2) return;
    e.preventDefault();
    const k = Math.max(0, Math.min(s.tabs.length - 1, j));
    s.select(k, true);
    setHash(s.panels[k].id.slice(prefix.length), false);
  }));
  const palette = new Palette(app, () => paletteItems());
  on(() => palette.cleanup());
  on(delegate(app, "click", "[data-av-palette-open]", () => palette.open()));
  /** The text a place shows, lowercased once, without the parts that `skip` matches (places found on their own). Text
   * nodes are joined by a space so that table cells and list items never run together into one word. */
  const wordsIn = (el: Element | null, skip: string): string => {
    if (!el) return "";
    const NF = win.NodeFilter, out: string[] = [], not = "script,style,template" + (skip ? "," + skip : "");
    const walk = doc.createTreeWalker(el, NF.SHOW_ELEMENT | NF.SHOW_TEXT, { acceptNode: n => n.nodeType === 1 && (n as Element).matches(not) ? NF.FILTER_REJECT : NF.FILTER_ACCEPT });
    for (let n = walk.nextNode(); n; n = walk.nextNode()) if (n.nodeType === 3) out.push(n.nodeValue || "");
    return out.join(" ").replace(/\s+/g, " ").toLowerCase();
  };
  const paletteItems = (): PaletteItem[] => {
    const items: PaletteItem[] = [];
    const go = (id: string) => () => { setHash(id, true); route(id, "click"); };
    // Each place is also found by the words it shows, so a phrase remembered from the evidence leads to the view or
    // case that holds it: a section by its contents label and the prose around its views, a view by everything in it
    // but its case dossiers, and a case by its dossier.
    for (const s of qsa<HTMLElement>(app, "[data-av-section]")) { const id = s.id.slice(prefix.length), toc = qsa<HTMLElement>(app, "a[data-av-toc]").find(a => a.dataset.avToc === id); items.push({ group: "Sections", label: (qs(s, ".av-section-title")?.textContent || id).trim(), hint: s.dataset.avNum, keywords: (toc?.textContent || "") + " " + wordsIn(s, "[data-av-frame]"), run: go(id) }); }
    for (const f of qsa<HTMLElement>(app, "[data-av-frame]")) { const id = f.id.slice(prefix.length); const sec = f.closest<HTMLElement>("[data-av-section]"); items.push({ group: "Views", label: f.dataset.avLabel || id, hint: sec ? (qs(sec, ".av-section-title")?.textContent || "").trim() : "", keywords: wordsIn(f, ".av-dossier"), run: go(id) }); }
    for (const t of qsa<HTMLElement>(app, "[data-av-case-tab]")) { const id = (t.getAttribute("href") || "").split("/").pop()!.replace(/^#/, ""); items.push({ group: "Cases", label: (qs(t, ".av-case-tab-name")?.textContent || "").trim(), keywords: wordsIn(byId(id), ""), run: () => { const s = showCase(id); setHash(id, false); s?.box.scrollIntoView({ behavior: motion ? "smooth" : "auto", block: "start" }); } }); }
    // A report is listed once under its short name and found by everything any link to it shows (its entry's words).
    const reports = new Map<string, PaletteItem>();
    for (const a of qsa<HTMLElement>(app, "[data-av-member]")) {
      const id = a.dataset.avMember || "", words = wordsIn(a, ""), known = reports.get(id);
      if (known) { known.keywords += " " + words; continue; }
      const item: PaletteItem = { group: "Reports", label: (a.dataset.avName || a.textContent || id).trim(), hint: id, keywords: words, run: () => { win.location.hash = "#report/" + id; } };
      reports.set(id, item); items.push(item);
    }
    const armsSeen = new Set<string>();
    for (const t of qsa<HTMLElement>(app, ".av-arm[data-arm]")) { const id = t.dataset.arm || ""; if (armsSeen.has(id)) continue; armsSeen.add(id); items.push({ group: "Setups", label: (qs(t, ".av-arm-label")?.textContent || id).trim(), hint: id, run: () => { const g = qs<HTMLElement>(app, '[data-av-frame] [data-arm="' + id.replace(/"/g, "") + '"]'); if (g) reveal(g, true); } }); }
    if (ctx.runs.length) ctx.runs.forEach((r, i) => { if (r && i < 5000) items.push({ group: "Runs", label: "Run " + (i + 1) + ": " + ctx.arms.label(r.arm) + " · " + (ctx.caseLabels[r.scenario] || r.scenario), hint: r.passed === true ? "passed" : r.passed === false ? "failed" : "invalid", keywords: "#" + (i + 1), run: () => { showRun(i, null, null, false); } }); });
    items.push({ group: "Actions", label: "Change the theme", run: () => { const m = themeMode(doc); setTheme(doc, m === "auto" ? "light" : m === "light" ? "dark" : "auto"); } });
    items.push({ group: "Actions", label: "Print this report", run: () => win.print() });
    items.push({ group: "Actions", label: "Copy a link to this place", run: () => void copyText(doc, win.location.href).then(ok => toast(app, ok ? "Link copied" : "Copy was blocked", ok ? "ok" : "warn")) });
    return items;
  };

  // ---------------------------------------------------------------- the lens: tooltips by pointer, touch or focus
  // A mouse shows it on hover, the keyboard on focus, and a tap on a mark that has no action of its own (a tap on a
  // button or a link does what it says). It stays only while its mark is in view: scrolling the window or any box
  // around the mark, resizing, a tap elsewhere or Escape takes it away, so it never floats over something else.
  const lens = doc.createElement("div"); lens.className = "av-lens"; lens.setAttribute("aria-hidden", "true"); app.appendChild(lens);
  let lensFor: HTMLElement | null = null, lensTimer = 0, touchAt = -1e9;
  /** Whether any of the mark is inside the window and inside every box around it that clips. */
  const inView = (el: HTMLElement) => {
    const r = el.getBoundingClientRect();
    let l = Math.max(0, r.left), t = Math.max(0, r.top), rr = Math.min(win.innerWidth, r.right), b = Math.min(win.innerHeight, r.bottom);
    for (let p = el.parentElement; p && p !== doc.documentElement; p = p.parentElement) {
      const cs = win.getComputedStyle(p);
      if (cs.overflowX !== "visible" || cs.overflowY !== "visible") { const q = p.getBoundingClientRect(); l = Math.max(l, q.left); t = Math.max(t, q.top); rr = Math.min(rr, q.right); b = Math.min(b, q.bottom); }
      if (cs.position === "fixed") break;
    }
    return rr - l >= 1 && b - t >= 1;
  };
  const placeLens = () => {
    const el = lensFor; if (!el) return;
    if (!el.isConnected || !inView(el)) { hideLens(); return; }
    const W = win.innerWidth, H = win.innerHeight;
    lens.style.maxWidth = "";
    // A long explanation in a short window gets the window's width before it is given up.
    if (lens.offsetHeight > H - 16) lens.style.maxWidth = Math.max(0, W - 16) + "px";
    const r = el.getBoundingClientRect(), lw = lens.offsetWidth, lh = lens.offsetHeight;
    if (lh > H - 16) { hideLens(); return; }
    const above = r.top - 8 - 8, below = H - r.bottom - 8 - 8;
    let y = lh <= above ? r.top - lh - 8 : lh <= below ? r.bottom + 8 : above > below ? 8 : H - lh - 8;
    y = Math.max(8, Math.min(H - lh - 8, y));
    const x = Math.max(8, Math.min(W - lw - 8, r.left + r.width / 2 - lw / 2));
    lens.style.transform = "translate(" + Math.round(x) + "px," + Math.round(y) + "px)";
  };
  const showLens = (el: HTMLElement) => {
    win.clearTimeout(lensTimer);
    const text = el.dataset.avTip; if (!text) return;
    lensFor = el; lens.textContent = text; lens.classList.add("is-on");
    placeLens();
  };
  const hideLens = () => { win.clearTimeout(lensTimer); lensFor = null; lens.classList.remove("is-on"); };
  const touch = (ev: Event) => (ev as PointerEvent).pointerType === "touch";
  /** A mark whose tap already does something: opening runs, evidence or a link. */
  const acts = (el: HTMLElement) => !!el.closest("a[href],button,[role=button],[data-av-runs],[data-av-obs],[data-av-run]");
  on(delegate(app, "pointerover", "[data-av-tip]", (el, ev) => { if (touch(ev)) return; win.clearTimeout(lensTimer); lensTimer = win.setTimeout(() => showLens(el), 60); }));
  on(delegate(app, "pointerout", "[data-av-tip]", (_el, ev) => { if (!touch(ev)) hideLens(); }));
  on(delegate(app, "focusin", "[data-av-tip]", el => showLens(el)));
  on(delegate(app, "focusout", "[data-av-tip]", () => hideLens()));
  on(listen(doc, "pointerdown", ev => {
    if (!touch(ev)) return;
    touchAt = win.performance.now();
    if (lensFor && !lensFor.contains(ev.target as Node)) hideLens();
  }, { capture: true, passive: true }));
  on(delegate(app, "click", "[data-av-tip]", (el, ev) => {
    if ((touch(ev) || win.performance.now() - touchAt < 800) && !acts(el)) showLens(el);
    else hideLens();
  }));
  const follow = raf(doc, placeLens);
  on(listen(doc, "scroll", () => { if (lensFor) follow(); }, { capture: true, passive: true }));
  on(listen(win, "resize", () => { if (lensFor) placeLens(); }, { passive: true }));
  on(listen(doc, "keydown", ev => { if (lensFor && (ev as KeyboardEvent).key === "Escape") hideLens(); }));

  // ---------------------------------------------------------------- one identity, followed everywhere
  let hlStyle = doc.getElementById("av-hl-style") as HTMLStyleElement | null;
  if (!hlStyle) { hlStyle = doc.createElement("style"); hlStyle.id = "av-hl-style"; doc.head.appendChild(hlStyle); }
  const hl = (id: string | null, scope: HTMLElement | null) => {
    if (!id || !scope) { hlStyle!.textContent = ""; return; }
    const sel = '[data-av-hl-scope] [data-arm]:not([data-arm="' + win.CSS.escape(id) + '"])';
    qsa<HTMLElement>(doc, "[data-av-hl-scope]").forEach(x => x.removeAttribute("data-av-hl-scope"));
    scope.setAttribute("data-av-hl-scope", "");
    hlStyle!.textContent = ".av-app " + sel + "{opacity:.3}";
  };
  on(delegate(app, "pointerover", ".av-chart [data-arm], .av-legend [data-arm], .av-chart .av-mark, .av-dos-results [data-arm]", el => { const a = el.closest<HTMLElement>("[data-arm]"); hl(a ? a.dataset.arm || null : null, el.closest<HTMLElement>("[data-av-frame]")); }));
  on(delegate(app, "pointerout", ".av-chart, .av-legend, .av-dos-results", (el, ev) => { const to = (ev as PointerEvent).relatedTarget as Element | null; if (!to || !el.contains(to)) hl(null, null); }));

  // ---------------------------------------------------------------- reading position: progress, contents, top bar
  const bar = qs<HTMLElement>(app, "[data-av-progress]"), topbar = qs<HTMLElement>(app, "[data-av-topbar]"), hero = qs<HTMLElement>(app, ".av-hero");
  const tocLinks = qsa<HTMLAnchorElement>(app, "a[data-av-toc]");
  const sections = qsa<HTMLElement>(app, "[data-av-section]");
  const onScroll = raf(doc, () => {
    if (!app.getClientRects().length) return;
    const r = app.getBoundingClientRect(), max = Math.max(1, r.height - win.innerHeight);
    if (bar) bar.style.transform = "scaleX(" + Math.max(0, Math.min(1, -r.top / max)).toFixed(4) + ")";
    if (topbar) { topbar.classList.toggle("is-scrolled", r.top < -8); topbar.classList.toggle("is-condensed", hero ? hero.getBoundingClientRect().bottom < topbar.offsetHeight + 8 : r.top < -160); }
    let cur = sections[0];
    for (const s of sections) if (s.getBoundingClientRect().top < win.innerHeight * 0.3) cur = s;
    for (const a of tocLinks) { const on = cur && (a.dataset.avToc === cur.id || prefix + a.dataset.avToc === cur.id); if (on) a.setAttribute("aria-current", "true"); else a.removeAttribute("aria-current"); }
  });
  on(listen(win, "scroll", onScroll, { passive: true }));
  on(listen(win, "resize", onScroll, { passive: true }));
  onScroll();

  // ---------------------------------------------------------------- motion: views settle in as they arrive
  if (motion && "IntersectionObserver" in win) {
    const io = new win.IntersectionObserver(es => { for (const e of es) if (e.isIntersecting) { const el = e.target as HTMLElement; el.classList.add("is-in"); io.unobserve(el); countUp(el); } }, { rootMargin: "0px 0px -8% 0px" });
    for (const el of qsa<HTMLElement>(app, "[data-av-reveal],.av-figs,.av-decision")) { if (el.getBoundingClientRect().top < win.innerHeight) { el.classList.add("is-in", "is-instant"); } else io.observe(el); }
    on(() => io.disconnect());
  }
  function countUp(el: HTMLElement) {
    for (const n of qsa<HTMLElement>(el, "[data-av-count]")) {
      const to = Number(n.dataset.avCount); if (!Number.isFinite(to) || to <= 0) continue;
      const final = n.textContent || "", t0 = win.performance.now(), dur = 700;
      const step = (t: number) => { const p = Math.min(1, (t - t0) / dur), e = 1 - Math.pow(1 - p, 3); n.textContent = p < 1 ? Math.round(to * e).toLocaleString("en-US") : final; if (p < 1) win.requestAnimationFrame(step); };
      win.requestAnimationFrame(step);
    }
  }

  // ---------------------------------------------------------------- print: everything, whole
  let restore: Array<() => void> = [];
  on(listen(win, "beforeprint", () => {
    if (!app.getClientRects().length) return;
    restore = [...ledgers.map(l => l.printAll()), ...obsTables.map(t => t.printAll())];
    for (const t of qsa<HTMLElement>(app, "tbody[data-av-fold][hidden]")) { t.removeAttribute("hidden"); restore.push(() => t.setAttribute("hidden", "")); }
  }));
  on(listen(win, "afterprint", () => { for (const r of restore) r(); restore = []; }));

  // ---------------------------------------------------------------- diagrams
  let diagrams: DiagramController | undefined;
  if (app.querySelector("[data-av-mermaid]")) {
    try { diagrams = attachMermaid(app, () => undefined); } catch { /* the diagram keeps its readable source */ }
    // Draw now, and again whenever the colors change: a chosen theme, or the system's while the theme follows it.
    const redraw = () => { void diagrams?.refresh().catch(() => undefined); };
    redraw();
    on(listen(doc, "av-theme", redraw));
    const scheme = win.matchMedia?.("(prefers-color-scheme: dark)");
    if (scheme) on(listen(scheme, "change", () => { if (themeMode(doc) === "auto") redraw(); }));
  }

  // ---------------------------------------------------------------- ready
  app.setAttribute("data-av-ready", "");
  if (!base) {
    const h = mineHash();
    if (h) win.requestAnimationFrame(() => route(h, "initial"));
    doc.dispatchEvent(new CustomEvent("av-report-ready", { detail: { root: app } }));
  }
  return {
    diagrams,
    cleanup() { for (const off of offs.splice(0)) off(); for (const l of ledgers) l.cleanup(); ins.cleanup(); lens.remove(); diagrams?.cleanup(); app.removeAttribute("data-av-ready"); },
  };
}

/** Render a specification into an element with browser behaviour, and the collection reader when it has a collection. */
export function mount(target: HTMLElement, spec: ReportSpec): Enhancement {
  const doc = target.ownerDocument;
  fitScrollReserve(doc);
  target.innerHTML = renderReport(spec);
  target.removeAttribute("aria-busy");
  const app = target.querySelector<HTMLElement>(".av-app") || target;
  const main = enhance(app, createContext(spec, spec.cases));
  let reader: { start(): void; cleanup(): void } | null = null;
  if (spec.collection && Array.isArray(spec.collection.members)) {
    reader = attachReader(target, spec.collection, (host, inner, hashBase) => {
      host.innerHTML = renderReport(inner);
      const innerApp = host.querySelector<HTMLElement>(".av-app") || host;
      const prefix = hashBase.replace(/^#/, "").replace(/[^A-Za-z0-9_-]+/g, "-") + "--";
      scopeIds(innerApp, hashBase, prefix);
      const e = enhance(innerApp, createContext(inner, inner.cases), { hashBase, idPrefix: prefix });
      return { cleanup: () => e.cleanup() };
    });
    reader.start();
  }
  return { diagrams: main.diagrams, cleanup() { reader?.cleanup(); main.cleanup(); } };
}
