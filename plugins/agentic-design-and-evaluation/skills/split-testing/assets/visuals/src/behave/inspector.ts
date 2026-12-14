/** The inspector: one sheet that slides over the page for any detail (a run, the runs or observations behind a number,
 * a chart's data, a whole message or diff). It never moves the page under it, and holds it while open: nothing behind
 * the sheet (the report, the collection's bar, the dock) can be reached. Escape, the close button or the scrim close it;
 * focus returns to whatever opened it. Views push onto a short stack, so Back returns to a list. */
import { announce, esc, holdPage, listen, qs } from "./dom";

export interface InspectorView { kicker?: string; title: string; body: string | Node; nav?: { prev?: () => void; next?: () => void; label?: string }; onClose?: () => void; key?: string; order?: number[] }

export class Inspector {
  readonly el: HTMLElement;
  private stack: InspectorView[] = [];
  private invoker: HTMLElement | null = null;
  private offs: Array<() => void> = [];
  private release: (() => void) | null = null;
  constructor(private root: HTMLElement) {
    const doc = root.ownerDocument;
    const el = doc.createElement("div");
    el.className = "av-insp";
    el.hidden = true;
    el.innerHTML = '<div class="av-insp-scrim" data-av-insp-close></div><section class="av-insp-sheet" role="dialog" aria-modal="true" aria-labelledby="av-insp-title-' + rid(root) + '" tabindex="-1">' +
      '<header class="av-insp-head"><button type="button" class="av-iconbtn av-insp-back" data-av-insp-back hidden aria-label="Back"><svg class="av-icon" viewBox="0 0 24 24" aria-hidden="true"><path d="M19 12H5M12 19l-7-7 7-7"/></svg></button>' +
      '<div class="av-insp-titles"><p class="av-insp-kicker"></p><h2 class="av-insp-title" id="av-insp-title-' + rid(root) + '"></h2></div>' +
      '<div class="av-insp-nav"><button type="button" class="av-iconbtn" data-av-insp-prev aria-label="Previous"><svg class="av-icon" viewBox="0 0 24 24" aria-hidden="true"><path d="m15 18-6-6 6-6"/></svg></button><span class="av-insp-pos av-num"></span><button type="button" class="av-iconbtn" data-av-insp-next aria-label="Next"><svg class="av-icon" viewBox="0 0 24 24" aria-hidden="true"><path d="m9 18 6-6-6-6"/></svg></button></div>' +
      '<button type="button" class="av-iconbtn av-insp-close" data-av-insp-close aria-label="Close"><svg class="av-icon" viewBox="0 0 24 24" aria-hidden="true"><path d="M18 6 6 18M6 6l12 12"/></svg></button></header>' +
      '<div class="av-insp-body"></div></section>';
    root.appendChild(el);
    this.el = el;
    this.offs.push(listen(el, "click", ev => {
      const t = ev.target as Element;
      if (t.closest("[data-av-insp-close]")) this.close();
      else if (t.closest("[data-av-insp-back]")) this.back();
      else if (t.closest("[data-av-insp-prev]")) this.top()?.nav?.prev?.();
      else if (t.closest("[data-av-insp-next]")) this.top()?.nav?.next?.();
    }));
    this.offs.push(listen(el, "keydown", ev => {
      const k = (ev as KeyboardEvent).key;
      if (k === "Escape") { ev.stopPropagation(); this.close(); }
      else if ((k === "ArrowLeft" || k === "ArrowRight") && !(ev.target as Element).closest("input,textarea,select,[contenteditable]") && this.top()?.nav) {
        const n = this.top()!.nav!; (k === "ArrowLeft" ? n.prev : n.next)?.();
      }
    }));
  }
  get open(): boolean { return !this.el.hidden; }
  top(): InspectorView | undefined { return this.stack[this.stack.length - 1]; }
  /** Show a view; replace swaps the top view (prev/next), push keeps the one below for Back. */
  show(view: InspectorView, opts: { invoker?: HTMLElement | null; push?: boolean; replace?: boolean } = {}): void {
    const wasOpen = this.open;
    if (!wasOpen) { this.stack = []; this.invoker = opts.invoker || (this.root.ownerDocument.activeElement as HTMLElement | null); }
    if (opts.replace && this.stack.length) this.stack[this.stack.length - 1] = view;
    else if (opts.push && wasOpen) this.stack.push(view);
    else this.stack = [view];
    this.paint();
    if (!wasOpen) {
      this.el.hidden = false;
      this.release = holdPage(this.el);
      this.root.classList.add("av-has-insp");
      void this.el.offsetWidth;
      this.el.classList.add("is-open");
    }
    const sheet = qs<HTMLElement>(this.el, ".av-insp-sheet")!;
    if (!opts.replace) sheet.focus({ preventScroll: true });
    announce(this.root, (view.kicker ? view.kicker + ": " : "") + view.title);
  }
  back(): void { if (this.stack.length > 1) { this.stack.pop()!.onClose?.(); this.paint(); qs<HTMLElement>(this.el, ".av-insp-sheet")!.focus({ preventScroll: true }); } }
  close(): void {
    if (!this.open) return;
    const views = this.stack.slice();
    this.stack = [];
    this.el.classList.remove("is-open");
    this.el.hidden = true;
    this.root.classList.remove("av-has-insp");
    this.release?.();
    this.release = null;
    qs<HTMLElement>(this.el, ".av-insp-body")!.replaceChildren();
    for (const v of views.reverse()) v.onClose?.();
    const inv = this.invoker;
    this.invoker = null;
    if (inv && inv.isConnected) inv.focus({ preventScroll: true });
  }
  private paint(): void {
    const v = this.top();
    if (!v) return;
    qs(this.el, ".av-insp-kicker")!.textContent = v.kicker || "";
    qs(this.el, ".av-insp-title")!.textContent = v.title;
    const body = qs<HTMLElement>(this.el, ".av-insp-body")!;
    if (typeof v.body === "string") body.innerHTML = v.body; else body.replaceChildren(v.body);
    body.scrollTop = 0;
    qs<HTMLElement>(this.el, "[data-av-insp-back]")!.hidden = this.stack.length < 2;
    const nav = qs<HTMLElement>(this.el, ".av-insp-nav")!;
    nav.hidden = !v.nav;
    if (v.nav) {
      (qs<HTMLButtonElement>(nav, "[data-av-insp-prev]")!).disabled = !v.nav.prev;
      (qs<HTMLButtonElement>(nav, "[data-av-insp-next]")!).disabled = !v.nav.next;
      qs(nav, ".av-insp-pos")!.textContent = v.nav.label || "";
    }
  }
  cleanup(): void { for (const off of this.offs) off(); this.release?.(); this.release = null; this.el.remove(); }
}

let seq = 0;
const ids = new WeakMap<HTMLElement, number>();
function rid(root: HTMLElement): number { let n = ids.get(root); if (!n) { n = ++seq; ids.set(root, n); } return n; }
export { esc };
