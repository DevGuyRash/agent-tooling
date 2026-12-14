/** The collection reader: any report of a collection opens in place, exactly as its own file would show it, with
 * an address for every place in it, the previous and next report a step away, and the way back landing where the reader
 * left the collection. Two reports open side by side the same way. */
import type { Collection } from "./collection";
import { collectionModel, compareReport, memberReport } from "./collection";
import type { ReportSpec } from "./model";
import { announce, esc, isTyping, listen, motionOK, qs, qsa } from "./behave/dom";
import { dockFor, memberBase } from "./behave/dock";

type MountInner = (host: HTMLElement, spec: ReportSpec, hashBase: string) => { cleanup(): void };
type Route = { kind: "report"; id: string; base: string } | { kind: "compare"; a: string; b: string; base: string };

const ID = "[A-Za-z][\\w.-]*";
const REPORT = new RegExp("^#report/(" + ID + ")(?:/|$)");
const COMPARE = new RegExp("^#compare/(" + ID + ")/(" + ID + ")(?:/|$)");

/** The report or pair an address opens, with the base its own places sit under; null for the collection's own places. */
export function readerRoute(raw: string): Route | null {
  let h = String(raw || "");
  if (!h.startsWith("#")) h = "#" + h;
  try { h = decodeURI(h); } catch { /* keep it as written */ }
  const r = REPORT.exec(h);
  if (r) return { kind: "report", id: r[1], base: "#report/" + r[1] };
  const c = COMPARE.exec(h);
  if (c) return { kind: "compare", a: c[1], b: c[2], base: "#compare/" + c[1] + "/" + c[2] };
  return null;
}

/** An address split into the reader's route and the place under it, still encoded as written (each place decodes its own
 * parts exactly once); with no route, the rest is the page's own place. */
export function splitAddress(raw: string): { route: Route | null; rest: string } {
  const h = "#" + String(raw || "").replace(/^#/, "");
  const route = readerRoute(h);
  return { route, rest: route ? h.slice(1).split("/").slice(route.kind === "report" ? 2 : 3).join("/") : h.slice(1) };
}

const reserved = new WeakSet<Document>();
/** Measure the page's scrollbar once and keep --av-scrollbar current, so locking the page never shifts it. */
export function fitScrollReserve(doc: Document): void {
  const win = doc.defaultView;
  if (!win) return;
  const fit = () => { if (doc.documentElement.classList.contains("av-locked")) return; doc.documentElement.style.setProperty("--av-scrollbar", Math.max(0, win.innerWidth - doc.documentElement.clientWidth) + "px"); };
  fit();
  if (!reserved.has(doc)) { reserved.add(doc); win.addEventListener("resize", fit, { passive: true }); }
}

interface Mounted { key: string; host: HTMLElement; cleanup: () => void; title: string }

export function attachReader(target: HTMLElement, data: Collection, mountInner: MountInner): { start(): void; cleanup(): void } {
  const doc = target.ownerDocument, win = doc.defaultView as Window & typeof globalThis;
  const model = collectionModel(data);
  const members = model.members;
  const home = target.querySelector<HTMLElement>(".av-app") || target;
  const collTitle = data.title || "All reports";
  const pageTitle = doc.title;
  const layer = doc.createElement("div");
  layer.className = "av-reader";
  layer.hidden = true;
  layer.setAttribute("data-av-reader", "");
  layer.innerHTML = '<div data-av-reader-skips></div><nav class="av-reader-bar" aria-label="' + esc(collTitle) + '"><div class="av-reader-inner">' +
    '<a class="av-reader-back" data-av-reader-back href="#"><svg class="av-icon" viewBox="0 0 24 24" aria-hidden="true"><path d="M19 12H5M12 19l-7-7 7-7"/></svg><span class="av-reader-back-text">' + esc(collTitle) + '</span></a>' +
    '<span class="av-reader-here" aria-live="off"></span>' +
    '<span class="av-reader-gap"></span>' +
    '<label class="av-reader-cmp"><span class="av-reader-cmp-text">Compare with</span><select data-av-reader-compare></select></label>' +
    '<span class="av-reader-step"><a class="av-iconbtn" data-av-reader-prev href="#"><svg class="av-icon" viewBox="0 0 24 24" aria-hidden="true"><path d="m15 18-6-6 6-6"/></svg></a><span class="av-reader-pos av-num"></span><a class="av-iconbtn" data-av-reader-next href="#"><svg class="av-icon" viewBox="0 0 24 24" aria-hidden="true"><path d="m9 18 6-6-6-6"/></svg></a></span>' +
    '</div></nav><div class="av-reader-hosts"></div>';
  target.appendChild(layer);
  const hosts = qs<HTMLElement>(layer, ".av-reader-hosts")!;
  const skips = qs<HTMLElement>(layer, "[data-av-reader-skips]")!;
  const cache = new Map<string, Mounted>();
  const positions = new Map<string, number>();
  // The address the collection showed when a report was opened from it, so Back to exactly there restores the spot read.
  let seen = win.location.hash, homeHash = "";
  let current = "", opener: HTMLElement | null = null, clicked = "", clickedAt = 0, entered = false, unwinding = 0, unwindTimer = 0;
  const offs: Array<() => void> = [];
  const dock = dockFor(doc);

  const keyOf = (r: Route | null) => (r ? r.base.slice(1) : "");
  const restOf = (h: string) => splitAddress(h).rest;
  const label = (id: string) => model.byId.get(id)?.short || id;

  function mounted(r: Route): Mounted {
    const key = keyOf(r);
    let m = cache.get(key);
    if (!m) {
      const host = doc.createElement("div");
      host.className = "av-reader-host";
      host.hidden = true;
      host.setAttribute("data-av-reader-host", key);
      hosts.appendChild(host);
      const problem = missing(r);
      const spec = problem ? null : r.kind === "report" ? memberReport(data, r.id) : compareReport(data, r.a, r.b);
      let cleanup = () => undefined as void, title = "";
      if (spec) { const done = mountInner(host, spec, r.base); cleanup = () => done.cleanup(); title = typeof spec.title === "string" ? spec.title : ""; }
      else host.innerHTML = '<div class="av-app av-reader-missing"><main class="av-main"><h1 class="av-title">' + (problem || "This report could not be opened") + '</h1><p>' +
        (r.kind === "compare" && r.a === r.b && model.byId.has(r.a) ? '<a href="#report/' + esc(r.a) + '">Read ' + esc(label(r.a)) + ' on its own</a> · ' : "") + '<a href="#">Back to ' + esc(collTitle) + "</a></p></main></div>";
      m = { key, host, cleanup, title: title || (r.kind === "report" ? label(r.id) : label(r.a) + " and " + label(r.b)) };
      cache.set(key, m);
    }
    return m;
  }
  /** Why an address names nothing this collection can show, as HTML; empty when it can be shown. */
  function missing(r: Route): string {
    const none = (id: string) => "No report called <code>" + esc(id) + "</code> in this collection";
    if (r.kind === "report") return model.byId.has(r.id) ? "" : none(r.id);
    const gone = [r.a, r.b].filter(id => !model.byId.has(id));
    if (gone.length) return none(gone[0]);
    return r.a === r.b ? "A comparison needs two different reports: both sides name <code>" + esc(r.a) + "</code>" : "";
  }
  /** Take down every drawn view but the one kept and those an open pair reads: a hidden report keeps no listeners and
   * never reacts. */
  function release(keep: string | null): void {
    for (const m of Array.from(cache.values())) if (m.key !== keep && !dock.holds(m.host)) { m.cleanup(); m.host.remove(); cache.delete(m.key); }
  }

  function paintBar(r: Route): void {
    const here = qs<HTMLElement>(layer, ".av-reader-here")!;
    const prev = qs<HTMLAnchorElement>(layer, "[data-av-reader-prev]")!, next = qs<HTMLAnchorElement>(layer, "[data-av-reader-next]")!;
    const pos = qs<HTMLElement>(layer, ".av-reader-pos")!, step = qs<HTMLElement>(layer, ".av-reader-step")!;
    const cmp = qs<HTMLSelectElement>(layer, "[data-av-reader-compare]")!;
    if (r.kind === "report") {
      const i = members.findIndex(s => s.id === r.id);
      here.textContent = label(r.id);
      step.hidden = i < 0 || members.length < 2;
      if (i >= 0) {
        const p = members[(i - 1 + members.length) % members.length], n = members[(i + 1) % members.length];
        prev.href = "#report/" + p.id; prev.setAttribute("aria-label", "Previous report: " + p.short);
        next.href = "#report/" + n.id; next.setAttribute("aria-label", "Next report: " + n.short);
        prev.title = p.short; next.title = n.short;
        pos.textContent = (i + 1) + " of " + members.length;
      }
      const others = members.filter(s => s.id !== r.id);
      cmp.parentElement!.hidden = !others.length;
      cmp.innerHTML = '<option value="">Choose a report</option>' + others.map(s => '<option value="' + esc(s.id) + '">' + esc(s.short) + "</option>").join("");
      cmp.value = "";
      cmp.dataset.from = r.id;
    } else {
      here.textContent = label(r.a) + " and " + label(r.b);
      step.hidden = true;
      cmp.parentElement!.hidden = true;
    }
  }

  /** The shown report's skip links lead the page, ahead of the bar, as they lead the report on its own page; each one
   * follows its original, which knows the report's addresses (the originals are hidden while the report is read here). */
  function paintSkips(host: HTMLElement): void {
    skips.replaceChildren(...qsa<HTMLAnchorElement>(host, ".av-skip").map(own => {
      const a = doc.createElement("a");
      a.className = "av-skip";
      a.href = own.getAttribute("href") || "#";
      a.textContent = own.textContent;
      a.addEventListener("click", ev => { ev.preventDefault(); own.click(); });
      return a;
    }));
  }

  function show(r: Route | null, how: "click" | "pop" | "initial"): void {
    const key = keyOf(r);
    const from = current;
    if (from === key && r) { route(r, how); return; }
    // Leaving: remember where this view was read.
    positions.set(from, win.scrollY);
    if (!from && r) homeHash = seen;
    // The address shown is the one now: with motion the swap runs frames later, when Back or a link may have moved on.
    const at = win.location.hash, rest = restOf(at);
    const swap = () => {
      if (!r) {
        release(null);
        skips.replaceChildren();
        layer.hidden = true;
        home.hidden = false;
        doc.documentElement.classList.remove("av-reading");
        doc.title = pageTitle;
        current = "";
        // A place of the collection's own that is not where it was left (a link, a typed address) is shown; Back to
        // where it was left restores the spot.
        const homeApp = home.matches(".av-app") ? home : home.querySelector<HTMLElement>(".av-app");
        if (rest && homeApp && !(how === "pop" && at === homeHash)) homeApp.dispatchEvent(new CustomEvent("av-route", { detail: { path: rest, how: "reveal" } }));
        else {
          const y = positions.get("") || 0;
          win.scrollTo(0, y);
          win.requestAnimationFrame(() => { if (Math.abs(win.scrollY - y) > 2) win.scrollTo(0, y); });
        }
        if (opener && opener.isConnected && home.contains(opener)) opener.focus({ preventScroll: true });
        announce(home, "Back to " + collTitle);
        return;
      }
      const m = mounted(r);
      release(m.key);
      home.hidden = true;
      layer.hidden = false;
      m.host.hidden = false;
      paintBar(r);
      paintSkips(m.host);
      doc.documentElement.classList.add("av-reading");
      doc.title = m.title + " · " + collTitle;
      current = key;
      if (how === "pop" && positions.has(key)) win.scrollTo(0, positions.get(key)!);
      else if (!rest) win.scrollTo(0, 0);
      const app = m.host.querySelector<HTMLElement>(".av-app");
      if (rest && app) app.dispatchEvent(new CustomEvent("av-route", { detail: { path: rest, how: how === "pop" ? "pop" : "initial" } }));
      else if (how !== "pop") { const t = m.host.querySelector<HTMLElement>(".av-title"); if (t) { t.setAttribute("tabindex", "-1"); t.focus({ preventScroll: true }); } }
      const i = r.kind === "report" ? members.findIndex(s => s.id === r.id) : -1;
      announce(layer, (i >= 0 ? "Report " + (i + 1) + " of " + members.length + ": " : "") + m.title);
    };
    const vt = (doc as Document & { startViewTransition?: (cb: () => void) => { finished: Promise<void> } }).startViewTransition;
    const morphFrom = how === "click" && r && !from ? opener?.closest<HTMLElement>("[data-av-member]") || null : null;
    if (vt && motionOK(doc) && how !== "initial") {
      if (morphFrom) morphFrom.style.setProperty("view-transition-name", "av-morph");
      doc.documentElement.classList.add(r ? "av-vt-open" : "av-vt-close");
      let named: HTMLElement | null = null;
      const t = vt.call(doc, () => { if (morphFrom) morphFrom.style.removeProperty("view-transition-name"); swap(); if (morphFrom && r) { named = cache.get(key)?.host.querySelector<HTMLElement>(".av-hero") || null; named?.style.setProperty("view-transition-name", "av-morph"); } });
      void t.finished.finally(() => { named?.style.removeProperty("view-transition-name"); doc.documentElement.classList.remove("av-vt-open", "av-vt-close"); });
    } else swap();
  }

  function route(r: Route, how: "click" | "pop" | "initial"): void {
    const m = cache.get(keyOf(r));
    const app = m?.host.querySelector<HTMLElement>(".av-app");
    if (app) app.dispatchEvent(new CustomEvent("av-route", { detail: { path: restOf(win.location.hash), how } }));
  }

  function sync(how: "click" | "pop" | "initial"): void {
    const r = readerRoute(win.location.hash);
    if (unwinding) {
      if (r && unwinding < 60) { unwinding++; win.clearTimeout(unwindTimer); unwindTimer = win.setTimeout(giveUp, 400); win.history.back(); return; }
      unwinding = 0; win.clearTimeout(unwindTimer); how = "pop";
    }
    if (r && !current) entered = entered || how === "click";
    show(r, how);
    seen = win.location.hash;
  }
  function giveUp(): void {
    if (!unwinding) return;
    unwinding = 0;
    try { win.history.pushState(null, "", win.location.pathname + win.location.search); } catch { /* sandboxed */ }
    show(null, "pop");
  }

  // Remember the link that opened a report, so the way back can land on it.
  offs.push(listen(doc, "click", ev => {
    const a = (ev.target as Element).closest?.("a[href^='#']") as HTMLAnchorElement | null;
    if (!a || !target.contains(a)) return;
    const h = a.getAttribute("href") || "";
    if (a.hasAttribute("data-av-reader-back")) {
      ev.preventDefault();
      if (entered) { unwinding = 1; unwindTimer = win.setTimeout(giveUp, 400); win.history.back(); }
      else { try { win.history.pushState(null, "", win.location.pathname + win.location.search); } catch { /* sandboxed */ } show(null, "click"); }
      return;
    }
    if (readerRoute(h)) { clicked = h; clickedAt = Date.now(); if (!current) opener = a; }
  }, true));
  // A pair link opened cold names views in reports nobody has opened: draw that report, unseen, so the pair can read it.
  const exists = (r: Route) => (r.kind === "report" ? model.byId.has(r.id) : r.a !== r.b && model.byId.has(r.a) && model.byId.has(r.b));
  offs.push(dock.addLoader(member => { const r = readerRoute(memberBase(member)); if (!r || !exists(r)) return false; mounted(r); return true; }));
  // A closed pair lets go of the reports kept for it, once the address it left (a view followed out of it) is set.
  offs.push(listen(doc, "av-pair-closed", () => { void Promise.resolve().then(() => release(keyOf(readerRoute(win.location.hash)) || current)); }));
  // A view followed out of a pair is a reader's own step, like a click.
  offs.push(listen(doc, "av-follow", ev => { const h = String((ev as CustomEvent).detail || ""); if (readerRoute(h) || current) { clicked = h; clickedAt = Date.now(); } }));
  // Escape, outside a field or an open dialog, returns to the collection.
  offs.push(listen(doc, "keydown", ev => {
    const e = ev as KeyboardEvent;
    if (e.key !== "Escape" || e.defaultPrevented || !current || isTyping(doc.activeElement)) return;
    let popped = false;
    try { popped = !!doc.querySelector(":popover-open"); } catch { /* no popovers in this browser */ }
    if (popped || target.querySelector(".av-insp:not([hidden]),.av-jux,.av-palette")) return;
    e.preventDefault();
    qs<HTMLElement>(layer, "[data-av-reader-back]")?.click();
  }));
  offs.push(listen(win, "hashchange", () => {
    let now = win.location.hash;
    try { now = decodeURI(now); } catch { /* as written */ }
    const fresh = clicked && Date.now() - clickedAt < 1500 && (win.location.hash === clicked || now === clicked);
    clicked = "";
    sync(fresh ? "click" : "pop");
  }));
  offs.push(listen(layer, "change", ev => {
    const s = ev.target as HTMLSelectElement;
    if (!s.matches("[data-av-reader-compare]") || !s.value) return;
    clicked = "#compare/" + s.dataset.from + "/" + s.value; clickedAt = Date.now();
    win.location.hash = clicked;
  }));
  const keepPos = () => { if (current || !home.hidden) positions.set(current, win.scrollY); };
  offs.push(listen(win, "scroll", keepPos, { passive: true }));

  return {
    start() { const r = readerRoute(win.location.hash); if (r) show(r, "initial"); },
    cleanup() { for (const off of offs.splice(0)) off(); win.clearTimeout(unwindTimer); for (const m of cache.values()) m.cleanup(); cache.clear(); layer.remove(); home.hidden = false; doc.documentElement.classList.remove("av-reading"); doc.title = pageTitle; },
  };
}
