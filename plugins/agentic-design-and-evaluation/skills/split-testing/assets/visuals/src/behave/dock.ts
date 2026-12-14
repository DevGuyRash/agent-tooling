/** Pin any two views, from any report in the file, and read them side by side. One dock per page: pins made inside a
 * contained report and on the collection page join the same pair. The pair has an address (#pair/A/B), each side
 * "member~frame", the member empty for the page's own report, "ID" for a collection's report and "compare/A/B" for two
 * of its reports side by side. A view that is not drawn yet (a link opened cold) is drawn by a loader first.
 *
 * Each side of a pair is a live mirror of its source, which stays authoritative: a field typed into, a select, a tab,
 * a fold or a sort pressed in the mirror is replayed on the source, and the mirror is morphed to match whatever the
 * source's own behaviour did. Nothing here knows what any view does. A control that opens something (a run, the
 * evidence behind a number, the data, a link elsewhere) closes the pair and acts in its own report, in view. */
import { copyText, decodeOnce, esc, holdPage, motionOK, prefixIds, qs, qsa, toast, trapTab } from "./dom";

export interface Pin { member: string; frame: string; label: string; report: string }
type Resolver = (member: string, frame: string) => HTMLElement | null;
type Loader = (member: string) => boolean;

const docks = new WeakMap<Document, Dock>();
const part = (p: { member: string; frame: string }) => encodeURIComponent(p.member) + "~" + encodeURIComponent(p.frame);
/** The address of a member's report: "" for the page's own, #report/ID, or #compare/A/B. */
export const memberBase = (member: string): string => (!member ? "" : member.includes("/") ? "#" + member : "#report/" + member);
export function dockFor(doc: Document): Dock { let d = docks.get(doc); if (!d) { d = new Dock(doc); docks.set(doc, d); } return d; }

/** Every control in a mirror stands for the same control in its source, matched by position in this list. */
const ACTIVE = "a[href],button,summary,input,select,textarea,[role=button],[role=tab],[role=checkbox],[role=switch],[role=option],[data-av-run],[data-run],[data-av-runs],[data-av-obs]";
/** Controls that open something outside the view, or go elsewhere: they act in their own report, with the pair closed.
 * A case tab, step or link only changes which case the view shows, so it acts in place. */
const OPENS = "[data-av-run],[data-run],[data-av-runs],[data-av-obs],[data-av-data],[data-av-msg-open],[data-av-diff-open],a[href]:not([data-av-case-tab],[data-av-case-step],[data-av-case-link])";
/** What the mirror leaves out: the frame's own tools and their how-to-read note (the pair has its own tools) and
 * screen-reader tables. A view's own popovers stay: the mirror opens its copy, in the pair, never the source's, which
 * sits in the inert report behind it. */
const STRIP = ".av-frame-tools,.av-how,[data-av-datatable].av-sr";
/** The popover open in root, if any. */
const openPopover = (root: ParentNode): HTMLElement | null => { try { return root.querySelector<HTMLElement>(":popover-open"); } catch { return null; } };
/** The report's own attributes the views' styles read (verdict colours, kind, scripted and motion states). */
const APP_ATTRS = ["data-av-kind", "data-av-verdict", "data-av-js", "data-av-motion"];
const NAV_KEYS = ["ArrowLeft", "ArrowRight", "ArrowUp", "ArrowDown", "Home", "End", "PageUp", "PageDown"];
const FIELD = "input,select,textarea";
/** The divider's widest reach: neither side is ever given less than this share of the stage. */
const SPLIT_EDGE = 0.18;
/** The least a side keeps, in rem of the page's text: side by side, the width every view is drawn to read at (a
 * phone's); stacked, the height below a side's caption that still shows a useful slice of its view. A stage too
 * narrow for two sides at their least width stacks them; the divider's reach shrinks so no side goes below its least. */
const SIDE_WIDE_REM = 20, SIDE_TALL_REM = 9;
/** Where the pair stacks however wide the stage: the window's own breakpoint, shared with the stylesheet's padding. */
const STACK_MEDIA = "(max-width: 860px)";
interface Room { stacked: boolean; lo: number; hi: number }

const ICON = {
  pin: '<path d="M12 17v5M9 10.76a2 2 0 0 1-1.11 1.79l-1.78.9A2 2 0 0 0 5 15.24V16a1 1 0 0 0 1 1h12a1 1 0 0 0 1-1v-.76a2 2 0 0 0-1.11-1.79l-1.78-.9A2 2 0 0 1 15 10.76V7a1 1 0 0 1 1-1 2 2 0 0 0 0-4H8a2 2 0 0 0 0 4 1 1 0 0 1 1 1z"/>',
  x: '<path d="M18 6 6 18M6 6l12 12"/>',
  split: '<rect x="3" y="4" width="18" height="16" rx="2.5"/><path d="M12 4v16"/>',
  swap: '<path d="M7 4 3 8l4 4M3 8h14M17 20l4-4-4-4M21 16H7"/>',
  link: '<path d="M10 13a5 5 0 0 0 7.54.54l3-3a5 5 0 0 0-7.07-7.07l-1.72 1.71M14 11a5 5 0 0 0-7.54-.54l-3 3a5 5 0 0 0 7.07 7.07l1.71-1.71"/>',
  out: '<path d="M7 17 17 7M8 7h9v9"/>',
};
const svg = (k: keyof typeof ICON) => '<svg class="av-icon" viewBox="0 0 24 24" aria-hidden="true">' + ICON[k] + "</svg>";
const LETTER = ["A", "B"];

interface Side { pin: Pin; src: HTMLElement | null; el: HTMLElement; pane: HTMLElement; app: HTMLElement; twins: HTMLElement[]; mo: MutationObserver | null; queued: boolean }

export class Dock {
  pins: Pin[] = [];
  private bar: HTMLElement | null = null;
  private jux: HTMLElement | null = null;
  private sides: Side[] = [];
  private resolvers: Resolver[] = [];
  private loaders: Loader[] = [];
  private host: HTMLElement | null = null;
  private invoker: HTMLElement | null = null;
  private onClose: (() => void) | null = null;
  private release: (() => void) | null = null;
  private offs: Array<() => void> = [];
  /** The pin button last pressed, so a new pin can fly from it to its place in the dock. */
  private origin: HTMLElement | null = null;
  private split = 0.5;
  /** The stage's orientation and the divider's reach, measured by layout. */
  private room: Room = { stacked: false, lo: SPLIT_EDGE, hi: 1 - SPLIT_EDGE };
  constructor(private doc: Document) {}
  /** The outermost report hosts the dock and the pair. */
  attach(host: HTMLElement, resolve: Resolver): () => void {
    if (!this.host || !this.host.isConnected || host.contains(this.host)) this.host = host;
    this.resolvers.push(resolve);
    const seen = (ev: Event) => { const p = (ev.target as Element | null)?.closest?.<HTMLElement>("[data-av-pin]"); if (p) this.origin = p; };
    host.addEventListener("click", seen, true);
    // A report drawn after the pins were made shows which of them it holds once its own setup has run.
    void Promise.resolve().then(() => this.mark());
    return () => {
      host.removeEventListener("click", seen, true);
      this.resolvers = this.resolvers.filter(r => r !== resolve);
      if (this.host === host) { this.close(false); this.bar?.remove(); this.bar = null; this.publishRoom(); this.host = null; }
    };
  }
  /** A way to draw a member's report when a pinned view in it is not drawn yet; true when it drew it. */
  addLoader(load: Loader): () => void { this.loaders.push(load); return () => { this.loaders = this.loaders.filter(l => l !== load); }; }
  isPinned(member: string, frame: string): boolean { return this.pins.some(p => p.member === member && p.frame === frame); }
  toggle(p: Pin): boolean {
    const adding = !this.isPinned(p.member, p.frame);
    if (!adding) this.pins = this.pins.filter(x => !(x.member === p.member && x.frame === p.frame));
    else { this.pins.push(p); if (this.pins.length > 2) this.pins.shift(); }
    this.changed();
    if (adding) this.fly(p);
    this.origin = null;
    return this.isPinned(p.member, p.frame);
  }
  address(): string { return this.pins.length === 2 ? "#pair/" + this.pins.map(part).join("/") : ""; }
  private changed(): void { this.paint(); this.mark(); this.doc.dispatchEvent(new CustomEvent("av-pins")); }
  /** How much of the window's lower edge the dock takes, as --av-dock-room on the page, so whatever else rides that
   * edge (an index's compare tray) sits above it rather than under it. */
  private room0: (() => void) | null = null;
  private publishRoom(): void {
    const root = this.doc.documentElement, win = this.doc.defaultView;
    if (!this.bar || !win) { this.room0?.(); this.room0 = null; root.style.removeProperty("--av-dock-room"); return; }
    if (this.room0) return;
    const bar = this.bar;
    // offsetTop of a fixed box is from the viewport and ignores the dock's entrance transform.
    const set = () => { if (bar.isConnected) root.style.setProperty("--av-dock-room", Math.max(0, root.clientHeight - bar.offsetTop) + "px"); };
    const RO = (win as { ResizeObserver?: typeof ResizeObserver }).ResizeObserver;
    const ro = RO ? new RO(set) : null;
    ro?.observe(bar);
    win.addEventListener("resize", set, { passive: true });
    this.room0 = () => { ro?.disconnect(); win.removeEventListener("resize", set); };
    set();
  }

  // ---------------------------------------------------------------- the dock
  private paint(): void {
    if (!this.host) return;
    if (!this.pins.length) { this.bar?.remove(); this.bar = null; this.publishRoom(); return; }
    if (!this.bar) {
      this.bar = this.doc.createElement("div");
      this.bar.className = "av-dock av-layer";
      this.bar.setAttribute("role", "region");
      this.bar.setAttribute("aria-label", "Pinned views");
      this.host.appendChild(this.bar);
      this.bar.addEventListener("click", ev => {
        const t = ev.target as Element;
        const x = t.closest<HTMLElement>("[data-av-unpin]");
        if (x) {
          const [m, f] = JSON.parse(x.dataset.avUnpin || "[]") as [string, string];
          const at = qsa<HTMLElement>(this.bar!, "[data-av-unpin]").indexOf(x);
          this.toggle({ member: m, frame: f, label: "", report: "" });
          // Keep the keyboard in the dock: the next pin's button, else the dock is gone and focus returns to the page.
          const rest = this.bar ? qsa<HTMLElement>(this.bar, "[data-av-unpin]") : [];
          (rest[Math.min(at, rest.length - 1)] || null)?.focus();
          return;
        }
        if (t.closest("[data-av-jux]")) this.open(this.pins[0], this.pins[1], { invoker: t.closest("button") });
      });
    }
    const two = this.pins.length === 2;
    this.bar.classList.toggle("is-full", two);
    const chip = (p: Pin, k: number) => '<span class="av-dock-pin" data-slot="' + LETTER[k] + '"><span class="av-dock-letter" aria-hidden="true">' + LETTER[k] + '</span><span class="av-dock-label">' + esc(p.label) + (p.report ? '<span class="av-dock-report">' + esc(p.report) + "</span>" : "") +
      '</span><button type="button" class="av-iconbtn av-iconbtn--sm" data-av-unpin="' + esc(JSON.stringify([p.member, p.frame])) + '" aria-label="Unpin ' + esc(p.label + (p.report ? " from " + p.report : "")) + '">' + svg("x") + "</button></span>";
    this.bar.innerHTML = '<span class="av-dock-title">' + svg("pin") + '<span class="av-dock-title-text">Pinned</span></span>' + this.pins.map(chip).join("") +
      (two ? '<button type="button" class="av-btn av-btn--primary av-btn--sm av-dock-go" data-av-jux>' + svg("split") + "Side by side</button>"
        : '<span class="av-dock-pin av-dock-hint" data-slot="B"><span class="av-dock-letter" aria-hidden="true">B</span>Pin one more view to read the two side by side</span>');
    this.publishRoom();
  }
  /** Each pinned view's pin button says which side it is on (A or B); every other pin button says nothing. */
  private mark(): void {
    const want = new Map<HTMLElement, string>();
    this.pins.forEach((p, k) => { const f = this.find(p.member, p.frame); const b = f && qs<HTMLElement>(f, "[data-av-pin]"); if (b) want.set(b, LETTER[k]); });
    for (const b of qsa<HTMLElement>(this.doc, "[data-av-pin][data-av-slot]")) if (!want.has(b)) b.removeAttribute("data-av-slot");
    want.forEach((l, b) => { if (b.getAttribute("data-av-slot") !== l) b.setAttribute("data-av-slot", l); });
  }
  /** The new pin flies from the button pressed to its place in the dock. */
  private fly(p: Pin): void {
    const from = this.origin, win = this.doc.defaultView;
    if (!from || !from.isConnected || !this.bar || !win || !motionOK(this.doc)) return;
    const k = this.pins.findIndex(x => x.member === p.member && x.frame === p.frame);
    const slot = qs<HTMLElement>(this.bar, '.av-dock-pin[data-slot="' + LETTER[k] + '"]');
    const a = from.getBoundingClientRect(), b = slot?.getBoundingClientRect();
    if (!b || !a.width || typeof (slot as HTMLElement).animate !== "function") return;
    const ghost = this.doc.createElement("span");
    ghost.className = "av-dock-ghost av-layer";
    ghost.setAttribute("aria-hidden", "true");
    ghost.textContent = LETTER[k];
    this.host!.appendChild(ghost);
    const s = 28, x0 = a.left + a.width / 2 - s / 2, y0 = a.top + a.height / 2 - s / 2, x1 = b.left + 6, y1 = b.top + b.height / 2 - s / 2;
    const lift = Math.min(120, Math.abs(y1 - y0) * 0.35 + 40);
    const run = ghost.animate([
      { transform: "translate(" + x0 + "px," + y0 + "px) scale(.4)", opacity: 0 },
      { transform: "translate(" + (x0 + (x1 - x0) * 0.45) + "px," + (Math.min(y0, y1) - lift) + "px) scale(1.15)", opacity: 1, offset: 0.45 },
      { transform: "translate(" + x1 + "px," + y1 + "px) scale(.8)", opacity: 0.2 },
    ], { duration: 620, easing: "cubic-bezier(.3,.7,.2,1)" });
    run.onfinish = run.oncancel = () => ghost.remove();
    slot!.animate([{ transform: "scale(1)" }, { transform: "scale(1.08)" }, { transform: "scale(1)" }], { duration: 360, delay: 520, easing: "ease-out" });
  }

  // ---------------------------------------------------------------- finding a view
  private find(member: string, frame: string): HTMLElement | null { for (const r of this.resolvers) { const el = r(member, frame); if (el) return el; } return null; }
  private resolve(member: string, frame: string): HTMLElement | null {
    const el = this.find(member, frame);
    if (el || !member) return el;
    for (const load of this.loaders) if (load(member)) { const again = this.find(member, frame); if (again) return again; }
    return null;
  }

  // ---------------------------------------------------------------- the pair
  /** Open a pair from its address parts, each decoded once. False when neither side is in this file. */
  openAddress(a: string, b: string, opts: { onClose?: () => void } = {}): boolean {
    const split = (s: string): Pin => { const i = s.lastIndexOf("~"); return { member: i < 0 ? "" : decodeOnce(s.slice(0, i)), frame: decodeOnce(i < 0 ? s : s.slice(i + 1)), label: "", report: "" }; };
    return this.open(split(a), split(b), { onClose: opts.onClose, invoker: this.doc.activeElement as HTMLElement | null });
  }
  open(a: Pin, b: Pin, opts: { invoker?: HTMLElement | null; onClose?: () => void } = {}): boolean {
    if (!this.host) return false;
    const ea = this.resolve(a.member, a.frame), eb = this.resolve(b.member, b.frame);
    if (!ea && !eb) return false;
    this.close(false);
    this.invoker = opts.invoker || null;
    this.onClose = opts.onClose || null;
    const doc = this.doc, win = doc.defaultView!;
    const named = ([pin, src]: [Pin, HTMLElement | null]): Pin => ({ ...pin, label: pin.label || src?.dataset.avLabel || pin.frame, report: pin.report || reportOf(src) });
    const pins = ([[a, ea], [b, eb]] as Array<[Pin, HTMLElement | null]>).map(named);
    // The pair is also what is pinned, so closing it leaves both in the dock, a press away.
    const same = this.pins.length === 2 && pins.every(p => this.isPinned(p.member, p.frame));
    if (!same && part(pins[0]) !== part(pins[1])) { this.pins = pins.map(p => ({ ...p })); this.changed(); }
    const jux = doc.createElement("div");
    jux.className = "av-jux av-layer";
    const titleId = "av-jux-title-" + Math.random().toString(36).slice(2, 8);
    jux.innerHTML = '<div class="av-jux-box" role="dialog" aria-modal="true" aria-labelledby="' + titleId + '" tabindex="-1">' +
      '<header class="av-jux-head"><p class="av-jux-title" id="' + titleId + '"><span class="av-jux-badge" aria-hidden="true"><span>A</span><span>B</span></span>Side by side</p>' +
      '<button type="button" class="av-btn av-btn--ghost av-btn--sm" data-av-jux-swap aria-label="Swap the two sides">' + svg("swap") + '<span class="av-jux-btn-text">Swap</span></button>' +
      '<a class="av-btn av-btn--ghost av-btn--sm" data-av-jux-link href="">' + svg("link") + '<span class="av-jux-btn-text">Copy link</span><span class="av-sr"> to this pair</span></a>' +
      '<button type="button" class="av-iconbtn" data-av-jux-close aria-label="Close the pair">' + svg("x") + "</button></header>" +
      '<div class="av-jux-stage"><div class="av-jux-split" role="separator" tabindex="0" aria-label="Resize the two sides"><span class="av-jux-grip"></span></div></div></div>';
    const box = qs<HTMLElement>(jux, ".av-jux-box")!, stage = qs<HTMLElement>(jux, ".av-jux-stage")!, divider = qs<HTMLElement>(jux, ".av-jux-split")!;
    this.sides = pins.map((pin, k) => {
      const src = k ? eb : ea;
      const el = doc.createElement("section");
      el.className = "av-jux-side";
      el.dataset.side = LETTER[k];
      el.setAttribute("aria-label", LETTER[k] + ": " + pin.label + (pin.report ? ", from " + pin.report : ""));
      el.innerHTML = '<header class="av-jux-cap"><span class="av-jux-letter" aria-hidden="true">' + LETTER[k] + '</span><span class="av-jux-names"><span class="av-jux-name">' + esc(pin.label) + "</span>" + (pin.report ? '<span class="av-jux-from">' + esc(pin.report) + "</span>" : "") + "</span>" +
        (src ? '<button type="button" class="av-btn av-btn--ghost av-btn--sm av-jux-open" data-av-jux-open aria-label="Open ' + esc(pin.label) + " in " + esc(pin.report || "its report") + '"><span class="av-jux-btn-text">Open in report</span>' + svg("out") + "</button>" : "") +
        '</header><div class="av-jux-pane" tabindex="0" aria-label="' + esc(LETTER[k] + ": " + pin.label) + '"></div>';
      const pane = qs<HTMLElement>(el, ".av-jux-pane")!;
      const app = doc.createElement("div");
      app.className = "av-app av-jux-app";
      const home = src?.closest<HTMLElement>(".av-app");
      if (home) for (const n of APP_ATTRS) { const v = home.getAttribute(n); if (v !== null) app.setAttribute(n, v); }
      pane.appendChild(app);
      const side: Side = { pin, src, el, pane, app, twins: [], mo: null, queued: false };
      if (src && "MutationObserver" in win) {
        // The source's own behaviour changed it (a filter applied, a diagram drawn, a tab chosen): follow it.
        side.mo = new win.MutationObserver(() => { if (side.queued) return; side.queued = true; void Promise.resolve().then(() => { side.queued = false; if (this.jux === jux) this.mirror(side); }); });
        side.mo.observe(src, { subtree: true, childList: true, attributes: true, characterData: true });
        this.offs.push(() => side.mo?.disconnect());
      }
      this.mirror(side);
      return side;
    });
    stage.prepend(this.sides[0].el);
    stage.append(this.sides[1].el);
    this.split = 0.5;
    this.layout(stage, divider);
    this.addressed(jux);
    this.host.appendChild(jux);
    this.jux = jux;
    this.fit(stage, divider);
    this.release = holdPage(jux);
    doc.documentElement.classList.add("av-locked");
    this.wire(jux, box, stage, divider);
    box.focus({ preventScroll: true });
    return true;
  }

  /** Bring a side's mirror up to date with its source, keeping the nodes, focus, caret and scroll that did not change. */
  private mirror(side: Side): void {
    const { src, app } = side;
    if (!src || !src.isConnected) {
      side.twins = [];
      if (!qs(app, ":scope > .av-empty")) app.innerHTML = '<p class="av-empty">This view is not in this file any more.</p>';
      return;
    }
    side.mo?.takeRecords();
    const k = LETTER.indexOf(side.el.dataset.side || "A");
    const copy = src.cloneNode(true) as HTMLElement;
    const from = qsa<HTMLElement>(src, ACTIVE);
    qsa<HTMLElement>(copy, ACTIVE).forEach((el, i) => {
      el.setAttribute("data-av-twin", String(i));
      if (!el.matches("a[href],button,summary," + FIELD) && !el.hasAttribute("tabindex")) el.tabIndex = 0;
    });
    qsa(copy, STRIP).forEach(n => n.remove());
    prefixIds(copy, "jx" + k + "-");
    copy.classList.add("is-juxtaposed", "is-in");
    side.twins = from;
    const live = app.firstElementChild;
    if (live && live.matches("[data-av-frame]")) morph(live, copy);
    else { app.textContent = ""; app.appendChild(copy); }
    // What a reader typed or chose lives in properties, not attributes: take it from the source.
    for (const f of qsa<HTMLInputElement>(app, FIELD)) {
      const real = from[Number(f.dataset.avTwin)] as HTMLInputElement | undefined;
      if (!real) continue;
      if (f.value !== real.value) f.value = real.value;
      if ("checked" in real && f.checked !== real.checked) f.checked = real.checked;
    }
  }

  /** The pair's link, in the order shown. */
  private addressed(jux: HTMLElement): void {
    const link = qs<HTMLAnchorElement>(jux, "[data-av-jux-link]");
    if (link) link.setAttribute("href", "#pair/" + this.sides.map(s => part(s.pin)).join("/"));
  }
  /** How the stage is laid out now, stacked or side by side, and how far the divider may go so that each side keeps
   * its least room. Measured from the stage itself, so a narrow window, a larger text size or a zoomed page all count. */
  private measure(stage: HTMLElement, divider: HTMLElement): Room {
    const win = this.doc.defaultView!;
    const bar = Math.min(divider.offsetWidth, divider.offsetHeight), wide = stage.clientWidth - bar;
    if (wide <= 0 || !this.sides.length) return this.room;
    const rem = parseFloat(win.getComputedStyle(this.doc.documentElement).fontSize) || 16;
    const { el, pane } = this.sides[0], pad = win.getComputedStyle(pane);
    const least = SIDE_WIDE_REM * rem + parseFloat(pad.paddingLeft) + parseFloat(pad.paddingRight);
    const stacked = !!win.matchMedia?.(STACK_MEDIA).matches || wide < 2 * least;
    const span = stacked ? stage.clientHeight - bar : wide;
    const need = stacked ? el.offsetHeight - pane.offsetHeight + SIDE_TALL_REM * rem : least;
    const lo = span > 0 ? Math.min(0.5, Math.max(SPLIT_EDGE, need / span)) : SPLIT_EDGE;
    return { stacked, lo, hi: 1 - lo };
  }
  /** The split between the sides, kept within the divider's reach; the first side shown takes the given share. True
   * when the share asked for was beyond the reach. */
  private layout(stage: HTMLElement, divider: HTMLElement): boolean {
    this.room = this.measure(stage, divider);
    const { stacked, lo, hi } = this.room, asked = this.split;
    this.split = Math.min(hi, Math.max(lo, asked));
    stage.toggleAttribute("data-stacked", stacked);
    stage.style.setProperty("--av-jux-a", this.split.toFixed(4) + "fr");
    stage.style.setProperty("--av-jux-b", (1 - this.split).toFixed(4) + "fr");
    const pct = Math.round(this.split * 100), least = this.split <= lo + 1e-4 ? "first" : this.split >= hi - 1e-4 ? "second" : "";
    divider.setAttribute("aria-valuemin", String(Math.round(lo * 100)));
    divider.setAttribute("aria-valuemax", String(Math.round(hi * 100)));
    divider.setAttribute("aria-valuenow", String(pct));
    divider.setAttribute("aria-valuetext", "First side " + pct + "%, second side " + (100 - pct) + "%" + (least ? ", the " + least + " side at its narrowest" : ""));
    divider.setAttribute("aria-orientation", stacked ? "horizontal" : "vertical");
    return Math.abs(asked - this.split) > 1e-4;
  }
  /** A divider pushed past its reach gives a little: the grip nods towards the side that cannot shrink further. */
  private bump(divider: HTMLElement, toward: number): void {
    const grip = qs<HTMLElement>(divider, ".av-jux-grip");
    if (!grip || !grip.animate || !motionOK(this.doc) || grip.getAnimations?.().length) return;
    const d = (toward < 0 ? -1 : 1) * 5 + "px", at = this.room.stacked ? "0 " + d : d + " 0";
    grip.animate([{ translate: "0 0" }, { translate: at }, { translate: "0 0" }], { duration: 280, easing: "cubic-bezier(.3,.7,.2,1)" });
  }
  /** The first room each side gets follows what it holds: a short message beside a long chart gives the chart room. */
  private fit(stage: HTMLElement, divider: HTMLElement): void {
    this.layout(stage, divider);
    const win = this.doc.defaultView!;
    const need = this.sides.map(s => { const cs = win.getComputedStyle(s.pane); return s.el.offsetHeight - s.pane.clientHeight + s.app.offsetHeight + parseFloat(cs.paddingTop) + parseFloat(cs.paddingBottom); });
    if (need.some(n => !n)) return;
    if (this.room.stacked) {
      // Stacked, a side that needs less than half gets just what it needs; the other side keeps the rest.
      const room = stage.clientHeight - divider.offsetHeight, k = need[0] <= need[1] ? 0 : 1;
      if (!room || need[k] >= room / 2) { this.split = 0.5; this.layout(stage, divider); return; }
      const share = need[k] / room;
      this.split = k === 0 ? share : 1 - share;
    } else {
      // Side by side, the busier view gets up to five eighths of the width.
      const ratio = need[0] / (need[0] + need[1]);
      this.split = Math.min(0.625, Math.max(0.375, 0.5 + (ratio - 0.5) * 0.45));
    }
    this.layout(stage, divider);
  }

  private wire(jux: HTMLElement, box: HTMLElement, stage: HTMLElement, divider: HTMLElement): void {
    const doc = this.doc, win = doc.defaultView!;
    const sideOf = (el: Element) => this.sides.find(s => s.el.contains(el));
    /** Replay on the source, keep the pair's address, and show the result now. */
    const replay = (side: Side, act: () => void) => {
      const was = win.location.href;
      act();
      if (win.location.href !== was) { try { win.history.replaceState(win.history.state, "", was); } catch { /* sandboxed */ } }
      if (this.jux === jux) this.mirror(side);
    };
    // A press outside an open popover only puts the popover away; it does not also close the pair behind it.
    let popped = false;
    jux.addEventListener("pointerdown", () => { popped = !!openPopover(jux); }, true);
    jux.addEventListener("click", ev => {
      const t = ev.target as Element;
      if (t.closest("[data-av-jux-close]") || (t === jux && !popped)) { this.close(); return; }
      const link = t.closest<HTMLAnchorElement>("[data-av-jux-link]");
      if (link) { ev.preventDefault(); void copyText(doc, win.location.href.split("#")[0] + link.getAttribute("href")).then(ok => toast(box, ok ? "Link to this pair copied" : "This browser blocked copying; the link is this button's address", ok ? "ok" : "warn")); return; }
      if (t.closest("[data-av-jux-swap]")) { this.swap(jux, stage, divider); return; }
      const side = sideOf(t);
      if (!side) return;
      if (t.closest("[data-av-jux-open]")) { const { pin, src } = side; this.close(false); if (src) this.follow(pin, src, null); return; }
      const copy = t.closest<HTMLElement>("[data-av-copy]");
      if (copy && side.pane.contains(copy)) { void copyText(doc, copy.dataset.avCopy || "").then(ok => toast(box, ok ? "Copied" : "This browser blocked copying", ok ? "ok" : "warn")); return; }
      const twin = t.closest<HTMLElement>("[data-av-twin]");
      if (!twin || !side.pane.contains(twin)) return;
      // A field takes its own clicks; what it changes is replayed from its input and change events.
      if (twin.matches(FIELD)) return;
      // A popover the view holds opens (or closes) natively, here in the pair, where it can be read and scrolled.
      const pop = twin.getAttribute("popovertarget"), held = pop ? doc.getElementById(pop) : null;
      if (held && side.pane.contains(held)) return;
      ev.preventDefault();
      const real = side.twins[Number(twin.dataset.avTwin)], src = side.src;
      if (!real || !src) return;
      if (real.matches(OPENS) || real.hasAttribute("popovertarget")) { this.close(false); this.follow(side.pin, src, real); return; }
      replay(side, () => real.click());
    });
    const field = (ev: Event) => {
      const t = ev.target as HTMLInputElement;
      const side = sideOf(t);
      if (!side || !t.matches?.(FIELD) || !t.dataset.avTwin) return;
      const real = side.twins[Number(t.dataset.avTwin)] as HTMLInputElement | undefined;
      if (!real) return;
      replay(side, () => {
        if ("checked" in t && (t.type === "checkbox" || t.type === "radio")) real.checked = t.checked; else real.value = t.value;
        real.dispatchEvent(new win.Event(ev.type, { bubbles: true }));
      });
    };
    jux.addEventListener("input", field);
    jux.addEventListener("change", field);
    jux.addEventListener("keydown", ev => {
      const e = ev as KeyboardEvent, t = e.target as HTMLElement;
      // Escape steps back one layer: an open popover first (the browser puts it away and returns focus), then the pair.
      if (e.key === "Escape") { e.stopPropagation(); if (openPopover(jux)) return; e.preventDefault(); this.close(); return; }
      trapTab(box, e);
      if (t === divider && this.nudge(e, stage, divider)) return;
      const side = sideOf(t);
      if (!side || !t.dataset?.avTwin || t.matches(FIELD)) return;
      if ((e.key === "Enter" || e.key === " ") && !t.matches("a,button,summary")) { e.preventDefault(); t.click(); return; }
      if (!NAV_KEYS.includes(e.key)) return;
      // Arrow keys move through a tab list or the rows of a list in the source; the mirror follows where it went.
      const real = side.twins[Number(t.dataset.avTwin)];
      if (!real) return;
      const stops = () => side.twins.map(x => x.getAttribute("tabindex"));
      const before = stops();
      const fwd = new win.KeyboardEvent("keydown", { key: e.key, code: e.code, shiftKey: e.shiftKey, ctrlKey: e.ctrlKey, altKey: e.altKey, metaKey: e.metaKey, bubbles: true, cancelable: true });
      replay(side, () => { if (!real.dispatchEvent(fwd)) e.preventDefault(); });
      const after = stops(), to = after.findIndex((v, i) => v === "0" && before[i] !== "0");
      if (to >= 0) qs<HTMLElement>(side.pane, '[data-av-twin="' + to + '"]')?.focus();
    });
    // Drag the divider to give either side more room; a double press shares it evenly again.
    divider.addEventListener("pointerdown", ev => {
      const e = ev as PointerEvent;
      if (e.button !== 0) return;
      e.preventDefault();
      divider.setPointerCapture?.(e.pointerId);
      let pressed = false;
      jux.classList.add("is-resizing");
      const move = (m: Event) => {
        const p = m as PointerEvent, r = stage.getBoundingClientRect();
        this.split = this.room.stacked ? (p.clientY - r.top) / r.height : (p.clientX - r.left) / r.width;
        const asked = this.split;
        if (this.layout(stage, divider)) { if (!pressed) this.bump(divider, asked - this.split); pressed = true; } else pressed = false;
      };
      const up = () => { divider.removeEventListener("pointermove", move); divider.removeEventListener("pointerup", up); divider.removeEventListener("pointercancel", up); jux.classList.remove("is-resizing"); };
      divider.addEventListener("pointermove", move);
      divider.addEventListener("pointerup", up);
      divider.addEventListener("pointercancel", up);
    });
    divider.addEventListener("dblclick", () => { this.split = 0.5; this.layout(stage, divider); });
    // The pair's own lens: what a mark explains, on hover, focus or tap, as in the report.
    const lens = doc.createElement("div");
    lens.className = "av-lens";
    lens.setAttribute("aria-hidden", "true");
    jux.appendChild(lens);
    let lensFor: HTMLElement | null = null;
    const place = () => {
      if (!lensFor || !lensFor.isConnected) { lens.classList.remove("is-on"); lensFor = null; return; }
      const r = lensFor.getBoundingClientRect(), W = win.innerWidth, H = win.innerHeight, lw = lens.offsetWidth, lh = lens.offsetHeight;
      const y = r.top - lh - 8 >= 8 ? r.top - lh - 8 : Math.min(H - lh - 8, r.bottom + 8);
      const x = Math.max(8, Math.min(W - lw - 8, r.left + r.width / 2 - lw / 2));
      lens.style.transform = "translate(" + Math.round(x) + "px," + Math.round(y) + "px)";
    };
    const tip = (ev: Event) => {
      const el = (ev.target as Element).closest?.<HTMLElement>(".av-jux-pane [data-av-tip]");
      if (ev.type === "pointerout" || ev.type === "focusout") { if (!el || el === lensFor) { lensFor = null; lens.classList.remove("is-on"); } return; }
      if (!el || !el.dataset.avTip) return;
      lensFor = el; lens.textContent = el.dataset.avTip; lens.classList.add("is-on"); place();
    };
    for (const type of ["pointerover", "pointerout", "focusin", "focusout"]) jux.addEventListener(type, tip);
    jux.addEventListener("scroll", () => { if (lensFor) place(); }, true);
    // The window, the text size or the page's zoom changed: keep both sides in reach, and when the stage turns between
    // side by side and stacked, share it out afresh for the new direction.
    const refit = () => { if (this.jux !== jux) return; const was = this.room.stacked; this.layout(stage, divider); if (this.room.stacked !== was) this.fit(stage, divider); };
    const RO = (win as { ResizeObserver?: typeof ResizeObserver }).ResizeObserver;
    if (RO) { const ro = new RO(refit); ro.observe(stage); this.offs.push(() => ro.disconnect()); }
    else { win.addEventListener("resize", refit, { passive: true }); this.offs.push(() => win.removeEventListener("resize", refit)); }
  }
  /** The divider by keyboard: arrows move it, Home and End go to the bounds, Enter shares the room evenly. */
  private nudge(e: KeyboardEvent, stage: HTMLElement, divider: HTMLElement): boolean {
    const less = this.room.stacked ? "ArrowUp" : "ArrowLeft", more = this.room.stacked ? "ArrowDown" : "ArrowRight";
    const step = e.shiftKey ? 0.1 : 0.04;
    if (e.key === less) this.split -= step;
    else if (e.key === more) this.split += step;
    else if (e.key === "Home") this.split = this.room.lo;
    else if (e.key === "End") this.split = this.room.hi;
    else if (e.key === "Enter" || e.key === " ") this.split = 0.5;
    else return false;
    e.preventDefault();
    const asked = this.split;
    if (this.layout(stage, divider)) this.bump(divider, asked - this.split);
    return true;
  }
  /** Trade places: each view keeps its own room, the link follows the new order. */
  private swap(jux: HTMLElement, stage: HTMLElement, divider: HTMLElement): void {
    const go = () => {
      this.sides.reverse();
      stage.prepend(this.sides[0].el);
      stage.append(this.sides[1].el);
      this.split = 1 - this.split;
      this.layout(stage, divider);
      this.addressed(jux);
    };
    const vt = (this.doc as Document & { startViewTransition?: (cb: () => void) => unknown }).startViewTransition;
    if (vt && motionOK(this.doc)) {
      this.sides.forEach((s, i) => s.el.style.setProperty("view-transition-name", "av-jux-side-" + i));
      const t = vt.call(this.doc, go) as { finished?: Promise<void> };
      void t.finished?.finally(() => this.sides.forEach(s => s.el.style.removeProperty("view-transition-name")));
    } else go();
  }

  /** Bring the source report into view when it is not, then let the real control act there (or, with none, show the
   * view itself). */
  private follow(pin: Pin, src: HTMLElement, real: HTMLElement | null): void {
    const win = this.doc.defaultView!;
    const shown = () => src.isConnected && src.getClientRects().length > 0 && !src.closest("[hidden],[inert]");
    if (real && shown()) { real.click(); return; }
    const base = memberBase(pin.member);
    const where = (base ? base + "/" : "#") + pin.frame;
    const ev = new CustomEvent("av-follow", { detail: where, cancelable: true });
    this.doc.dispatchEvent(ev);
    if (!ev.defaultPrevented && win.location.hash !== where) win.location.hash = where;
    let tries = 0;
    const act = () => {
      if (real) { if (real.isConnected) real.click(); return; }
      src.scrollIntoView({ block: "start", behavior: "auto" });
      if (!src.hasAttribute("tabindex")) src.setAttribute("tabindex", "-1");
      src.focus({ preventScroll: true });
    };
    const wait = () => { if (shown()) act(); else if (++tries < 90) win.requestAnimationFrame(wait); };
    win.requestAnimationFrame(wait);
  }
  /** Close the pair; focus returns to what opened it unless the caller moves it on. */
  close(refocus = true): void {
    if (!this.jux) return;
    for (const off of this.offs.splice(0)) off();
    this.jux.remove(); this.jux = null; this.sides = [];
    this.release?.(); this.release = null;
    this.doc.documentElement.classList.remove("av-locked");
    const done = this.onClose, inv = this.invoker;
    this.onClose = null; this.invoker = null;
    done?.();
    this.doc.dispatchEvent(new CustomEvent("av-pair-closed"));
    if (refocus && inv && inv.isConnected) inv.focus({ preventScroll: true });
  }
  get openNow(): boolean { return !!this.jux; }
  /** Whether the open pair reads a view inside el, so el must stay drawn while the pair is open. */
  holds(el: HTMLElement): boolean { return this.sides.some(s => !!s.src && el.contains(s.src)); }
}

/** The title of the report a view sits in. */
function reportOf(src: HTMLElement | null): string { return src?.closest("[data-av-report]")?.querySelector(".av-title")?.textContent?.trim() || ""; }

/** Make live read like next, node by node, keeping every node that is still the same kind in the same place, so focus,
 * the caret, scroll positions and running transitions survive an update. */
function morph(live: Node, next: Node): void {
  if (live.nodeType === 1) {
    const a = live as Element, b = next as Element;
    for (const at of Array.from(a.attributes)) if (!b.hasAttributeNS(at.namespaceURI, at.localName)) a.removeAttributeNS(at.namespaceURI, at.localName);
    for (const at of Array.from(b.attributes)) if (a.getAttributeNS(at.namespaceURI, at.localName) !== at.value) a.setAttributeNS(at.namespaceURI, at.name, at.value);
  } else if (live.nodeValue !== next.nodeValue) { live.nodeValue = next.nodeValue; return; }
  const was = Array.from(live.childNodes), now = Array.from(next.childNodes);
  now.forEach((n, i) => {
    const o = was[i];
    if (!o) live.appendChild(n);
    else if (o.nodeType !== n.nodeType || o.nodeName !== n.nodeName) live.replaceChild(n, o);
    else morph(o, n);
  });
  for (let i = now.length; i < was.length; i++) was[i].parentNode?.removeChild(was[i]);
}
