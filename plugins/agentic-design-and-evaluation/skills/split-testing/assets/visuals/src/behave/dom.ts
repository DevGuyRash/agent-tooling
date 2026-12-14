/** Small DOM helpers shared by the browser behaviours. */
export const qs = <T extends Element = HTMLElement>(root: ParentNode, sel: string): T | null => root.querySelector<T>(sel) as T | null;
export const qsa = <T extends Element = HTMLElement>(root: ParentNode, sel: string): T[] => Array.from(root.querySelectorAll<T>(sel)) as T[];

/** Listen on root for events from elements matching sel; returns the remover. */
export function delegate<K extends keyof HTMLElementEventMap>(root: HTMLElement | Document, type: K, sel: string, fn: (el: HTMLElement, ev: HTMLElementEventMap[K]) => void, opts?: AddEventListenerOptions): () => void {
  const h = (ev: Event) => { const t = ev.target as Element | null; const el = t && t.closest ? (t.closest(sel) as HTMLElement | null) : null; if (el && (root as Node).contains(el)) fn(el, ev as HTMLElementEventMap[K]); };
  root.addEventListener(type, h, opts);
  return () => root.removeEventListener(type, h, opts);
}
export function listen(target: EventTarget, type: string, fn: (ev: Event) => void, opts?: AddEventListenerOptions | boolean): () => void {
  target.addEventListener(type, fn, opts);
  return () => target.removeEventListener(type, fn, opts);
}

export function motionOK(doc: Document): boolean {
  const w = doc.defaultView;
  return !!w && !(w.matchMedia && w.matchMedia("(prefers-reduced-motion: reduce)").matches);
}

export function html(doc: Document, markup: string): DocumentFragment {
  const t = doc.createElement("template");
  t.innerHTML = markup;
  return t.content;
}

/** A polite announcement for screen readers, from one live region per report. */
export function announce(root: HTMLElement, text: string): void {
  let live = root.querySelector<HTMLElement>(":scope > .av-live");
  if (!live) { live = root.ownerDocument.createElement("div"); live.className = "av-live av-sr"; live.setAttribute("aria-live", "polite"); live.setAttribute("role", "status"); root.appendChild(live); }
  live.textContent = "";
  const l = live;
  root.ownerDocument.defaultView?.setTimeout(() => { l.textContent = text; }, 30);
}

/** A short visual confirmation that also reaches screen readers. */
export function toast(root: HTMLElement, text: string, tone: "ok" | "warn" = "ok"): void {
  const doc = root.ownerDocument;
  let t = root.querySelector<HTMLElement>(":scope > .av-toast");
  if (!t) { t = doc.createElement("div"); t.className = "av-toast"; t.setAttribute("aria-hidden", "true"); root.appendChild(t); }
  t.textContent = text;
  t.dataset.tone = tone;
  t.classList.remove("is-on");
  void t.offsetWidth;
  t.classList.add("is-on");
  const el = t;
  const w = doc.defaultView;
  if (w) { w.clearTimeout(Number(el.dataset.timer || 0)); el.dataset.timer = String(w.setTimeout(() => el.classList.remove("is-on"), tone === "warn" ? 6000 : 1800)); }
  announce(root, text);
}

/** Copy text: the clipboard API where the page may use it, else a selection copy. */
export async function copyText(doc: Document, text: string): Promise<boolean> {
  const nav = doc.defaultView?.navigator;
  try { if (nav && nav.clipboard && doc.defaultView!.isSecureContext !== false) { await nav.clipboard.writeText(text); return true; } } catch { /* fall back below */ }
  try {
    const ta = doc.createElement("textarea");
    ta.value = text; ta.setAttribute("readonly", ""); ta.style.position = "fixed"; ta.style.opacity = "0"; ta.style.left = "-9999px";
    doc.body.appendChild(ta); ta.select();
    const ok = doc.execCommand("copy");
    ta.remove();
    return ok;
  } catch { return false; }
}

/** Save text as a file. Returns false when the browser blocks it, so the caller can offer another way. */
export function download(doc: Document, name: string, text: string, type: string): boolean {
  try {
    const w = doc.defaultView!;
    const blob = new w.Blob([text], { type });
    const url = w.URL.createObjectURL(blob);
    const a = doc.createElement("a");
    a.href = url; a.download = name; a.rel = "noopener"; a.style.display = "none";
    doc.body.appendChild(a); a.click(); a.remove();
    w.setTimeout(() => w.URL.revokeObjectURL(url), 4000);
    return true;
  } catch { return false; }
}

export const esc = (s: unknown): string => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c] as string));
export const isTyping = (el: Element | null): boolean => !!el && (el instanceof HTMLInputElement || el instanceof HTMLTextAreaElement || el instanceof HTMLSelectElement || (el as HTMLElement).isContentEditable);

/** An address part decoded exactly once, or as written when it is not valid percent-encoding. */
export const decodeOnce = (s: string): string => { try { return decodeURIComponent(s); } catch { return s; } };

/** An address query (a=1&b=two+words) read as form-encoded, each value decoded once. */
export const readQuery = (q: string): URLSearchParams => new URLSearchParams(q.replace(/^\?/, ""));
/** An address query from ordered pairs; empty values are left out. */
export const writeQuery = (pairs: Array<[string, string | undefined]>): string => new URLSearchParams(pairs.filter((p): p is [string, string] => !!p[1])).toString();

const REFS = ["aria-labelledby", "aria-describedby", "aria-controls", "aria-owns", "aria-activedescendant", "aria-details", "aria-errormessage", "aria-flowto", "for", "popovertarget", "headers", "list", "form"];
const SVG = "http://www.w3.org/2000/svg";
/** Give every id under root a prefix and make every reference follow it: ARIA and form references, SVG href and
 * url(#id) paint references, and the id selectors of embedded style sheets. A diagram or label never points outside its
 * own copy. Ids are returned as they were before the prefix. */
export function prefixIds(root: Element, prefix: string): Set<string> {
  const all = [root, ...Array.from(root.querySelectorAll("*"))];
  const ids = new Set<string>();
  if (!prefix) return ids;
  for (const el of all) if (el.id) { ids.add(el.id); el.id = prefix + el.id; }
  if (!ids.size) return ids;
  const urls = (s: string) => s.replace(/url\(\s*(['"]?)#([^'")\s]+)\1\s*\)/g, (m, q: string, id: string) => (ids.has(id) ? "url(" + q + "#" + prefix + id + q + ")" : m));
  for (const el of all) {
    for (const a of REFS) { const v = el.getAttribute(a); if (v) el.setAttribute(a, v.split(/\s+/).map(x => (ids.has(x) ? prefix + x : x)).join(" ")); }
    if (el.namespaceURI === SVG) {
      for (const a of ["href", "xlink:href"]) { const v = el.getAttribute(a); if (v && v[0] === "#" && ids.has(v.slice(1))) el.setAttribute(a, "#" + prefix + v.slice(1)); }
      for (const at of Array.from(el.attributes)) if (at.value.includes("url(")) el.setAttribute(at.name, urls(at.value));
    } else { const st = el.getAttribute("style"); if (st && st.includes("url(")) el.setAttribute("style", urls(st)); }
    if (el.localName === "style" && el.textContent) el.textContent = el.textContent.replace(/#([A-Za-z_][\w-]*)/g, (m, id: string) => (ids.has(id) ? "#" + prefix + id : m));
  }
  return ids;
}

const FOCUSABLE = "a[href],button:not([disabled]),input:not([disabled]),select:not([disabled]),textarea:not([disabled]),[tabindex]:not([tabindex='-1']),summary";
/** Keep Tab inside a modal box: from its last stop to its first and back. */
export function trapTab(box: HTMLElement, ev: KeyboardEvent): void {
  if (ev.key !== "Tab") return;
  const stops = qsa<HTMLElement>(box, FOCUSABLE).filter(el => el.getClientRects().length > 0 && !el.closest("[inert],[hidden]"));
  if (!stops.length) { ev.preventDefault(); box.focus(); return; }
  const first = stops[0], last = stops[stops.length - 1], at = box.ownerDocument.activeElement;
  if (ev.shiftKey && (at === first || at === box || !box.contains(at))) { ev.preventDefault(); last.focus(); }
  else if (!ev.shiftKey && (at === last || !box.contains(at))) { ev.preventDefault(); first.focus(); }
}

/** Live regions stay reachable outside a held layer, so what is announced while it is open still reaches a screen reader. */
const LIVE = "[aria-live]:not([aria-live='off']),[role=status],[role=alert],[role=log]";
const holding = new WeakMap<Element, number>();
/** Hold the page for a modal layer (the inspector, the palette, the pair) until the returned release. Everything outside
 * the layer goes inert, so pointer, touch, keyboard and assistive technology reach only the layer; a popover open
 * outside it is put away. Every report around the layer stops isolating its stacking meanwhile (.av-holding), so the
 * layer stacks on the page's one z-index scale, over the collection reader's bar and the dock, wherever it is drawn. */
export function holdPage(layer: HTMLElement): () => void {
  const doc = layer.ownerDocument;
  let open: HTMLElement[] = [];
  try { open = qsa<HTMLElement>(doc, ":popover-open"); } catch { /* no popovers in this browser */ }
  for (const p of open) if (!layer.contains(p)) { try { p.hidePopover(); } catch { /* already put away with its parent */ } }
  const inerted: HTMLElement[] = [], raised: Element[] = [];
  for (let n: Element = layer; n.parentElement && n !== doc.body; n = n.parentElement) {
    for (const c of Array.from(n.parentElement.children) as HTMLElement[]) if (c !== n && !c.inert && !c.matches(LIVE)) { c.inert = true; inerted.push(c); }
    if (n.parentElement.matches(".av-app")) raised.push(n.parentElement);
  }
  for (const a of raised) { holding.set(a, (holding.get(a) || 0) + 1); a.classList.add("av-holding"); }
  let held = true;
  return () => {
    if (!held) return;
    held = false;
    for (const c of inerted) c.inert = false;
    for (const a of raised) { const k = (holding.get(a) || 1) - 1; holding.set(a, k); if (!k) a.classList.remove("av-holding"); }
  };
}

export function raf(doc: Document, fn: () => void): () => void {
  let pending = 0; const w = doc.defaultView!;
  const run = () => { pending = 0; fn(); };
  return () => { if (!pending) pending = w.requestAnimationFrame(run); };
}
