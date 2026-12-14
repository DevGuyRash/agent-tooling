/** Local scrollers: a table, code block, difference or message source too big for its place scrolls inside it, never
 * the page.
 * The renderer marks each with data-av-scroll="its name". While it overflows it is a named region with a keyboard stop,
 * and it says which edges hide more; when it fits it is plain content, with no empty stop. Content that overruns by no
 * more than a pixel of rounding fits: that axis stops scrolling (data-av-flush), so nothing scrolls without a stop. Names are made unique on
 * the page, so no two landmarks share one. One watcher per document covers every report, inspector and pinned copy,
 * including content added later. */
import { qsa } from "./dom";

const watched = new WeakMap<Document, (root: ParentNode) => void>();

/** Start watching the document's local scrollers (once per document) and take in those under root now. */
export function watchScrollers(root: HTMLElement): void {
  const doc = root.ownerDocument, win = doc.defaultView;
  if (!win) return;
  let take = watched.get(doc);
  if (!take) {
    const used = new Map<string, number>();
    const fit = (el: HTMLElement) => {
      const x = el.scrollWidth - el.clientWidth, y = el.scrollHeight - el.clientHeight, over = x > 1 || y > 1;
      const flush = (x > 0 && x <= 1 ? "x " : "") + (y > 0 && y <= 1 ? "y" : "");
      if (flush.trim()) el.setAttribute("data-av-flush", flush.trim()); else el.removeAttribute("data-av-flush");
      if (over !== el.hasAttribute("data-av-overflow")) {
        el.toggleAttribute("data-av-overflow", over);
        if (over) { el.tabIndex = 0; el.setAttribute("role", "region"); el.setAttribute("aria-label", el.dataset.avScrollName || ""); }
        else for (const a of ["tabindex", "role", "aria-label"]) el.removeAttribute(a);
      }
      // scrollLeft runs negative from the start edge of right-to-left content.
      const at = Math.abs(el.scrollLeft);
      el.toggleAttribute("data-av-more-start", x > 1 && at > 1);
      el.toggleAttribute("data-av-more-end", x > 1 && at < x - 1);
      el.toggleAttribute("data-av-more-below", y > 1 && el.scrollTop < y - 1);
    };
    const ro = "ResizeObserver" in win ? new win.ResizeObserver(entries => { for (const e of entries) { const el = (e.target as HTMLElement).closest<HTMLElement>("[data-av-scroll]"); if (el) fit(el); } }) : null;
    const seen = new WeakSet<HTMLElement>();
    take = (at: ParentNode) => {
      const found = qsa<HTMLElement>(at, "[data-av-scroll]");
      if (at instanceof win.HTMLElement && at.matches("[data-av-scroll]")) found.unshift(at);
      for (const el of found) {
        if (seen.has(el)) continue;
        seen.add(el);
        // A copy (a pinned view, a message opened whole) arrives with its original's state and takes a name of its own.
        const base = (el.dataset.avScroll || "Scrolling content").trim(), n = (used.get(base) || 0) + 1;
        used.set(base, n);
        el.dataset.avScrollName = n > 1 ? base + " (" + n + ")" : base;
        for (const a of ["data-av-overflow", "data-av-flush", "tabindex", "role", "aria-label"]) el.removeAttribute(a);
        fit(el);
        // The box and what it holds: either can change size alone (a font arrives, a fold opens, the page narrows).
        ro?.observe(el);
        if (el.firstElementChild) ro?.observe(el.firstElementChild);
      }
    };
    // A font arriving late changes what fits without resizing the scroller itself.
    doc.fonts?.addEventListener("loadingdone", () => { for (const el of qsa<HTMLElement>(doc, "[data-av-scroll]")) fit(el); });
    doc.addEventListener("scroll", ev => { const el = ev.target; if (el instanceof win.HTMLElement && el.hasAttribute("data-av-scroll")) fit(el); }, { capture: true, passive: true });
    if ("MutationObserver" in win) new win.MutationObserver(records => { for (const r of records) for (const n of Array.from(r.addedNodes)) if (n instanceof win.HTMLElement) take!(n); }).observe(doc.documentElement, { childList: true, subtree: true });
    watched.set(doc, take);
  }
  take(root);
}
