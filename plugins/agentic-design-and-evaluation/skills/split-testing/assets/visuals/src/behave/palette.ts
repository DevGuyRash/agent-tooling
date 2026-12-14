/** The command palette (/ or ⌘K): jump to any section, view, case, setup, run or report, or act (theme, print, save). */
import { esc, holdPage, isTyping, listen, qs, qsa } from "./dom";

export interface PaletteItem { group: string; label: string; hint?: string; keywords?: string; run: () => void }

export class Palette {
  private el: HTMLElement | null = null;
  private items: PaletteItem[] = [];
  private shown: PaletteItem[] = [];
  private active = 0;
  private invoker: HTMLElement | null = null;
  private release: (() => void) | null = null;
  private off: () => void;
  constructor(private root: HTMLElement, private collect: () => PaletteItem[]) {
    const doc = root.ownerDocument;
    this.off = listen(doc, "keydown", ev => {
      const e = ev as KeyboardEvent;
      if (e.defaultPrevented) return;
      if (!this.mine()) return;
      if ((e.key === "/" && !isTyping(doc.activeElement) && !e.metaKey && !e.ctrlKey) || ((e.key === "k" || e.key === "K") && (e.metaKey || e.ctrlKey))) { e.preventDefault(); this.open(); }
    });
  }
  /** Only the innermost visible report answers the keyboard. */
  private mine(): boolean { return this.root.isConnected && !this.root.closest("[hidden],[inert]") && !this.root.querySelector(".av-app:not([hidden])") && this.root.getClientRects().length > 0; }
  open(): void {
    const doc = this.root.ownerDocument;
    if (this.el) return;
    this.invoker = doc.activeElement as HTMLElement | null;
    this.items = this.collect();
    const el = doc.createElement("div");
    el.className = "av-palette";
    const id = "av-pal-" + Math.random().toString(36).slice(2, 8);
    el.innerHTML = '<div class="av-palette-scrim" data-av-pal-close></div><div class="av-palette-box" role="dialog" aria-modal="true" aria-label="Search this report"><label class="av-palette-field"><svg class="av-icon" viewBox="0 0 24 24" aria-hidden="true"><path d="M11 19a8 8 0 1 0 0-16 8 8 0 0 0 0 16ZM21 21l-4.35-4.35"/></svg><input type="text" role="combobox" aria-expanded="true" aria-controls="' + id + '" aria-autocomplete="list" placeholder="Jump to a section, view, case, setup, run or report…" autocomplete="off" spellcheck="false"><kbd class="av-kbd">Esc</kbd></label><ul class="av-palette-list" role="listbox" id="' + id + '"></ul><p class="av-palette-foot"><span><kbd class="av-kbd">↑</kbd><kbd class="av-kbd">↓</kbd> move</span><span><kbd class="av-kbd">Enter</kbd> go</span><span>Type a number like <b>#12</b> for that run</span></p></div>';
    this.root.appendChild(el);
    this.el = el;
    this.release = holdPage(el);
    doc.documentElement.classList.add("av-locked");
    const input = qs<HTMLInputElement>(el, "input")!;
    input.addEventListener("input", () => this.filter(input.value));
    input.addEventListener("keydown", ev => this.keys(ev));
    el.addEventListener("click", ev => { const t = ev.target as Element; if (t.closest("[data-av-pal-close]")) this.close(); const li = t.closest<HTMLElement>("[data-i]"); if (li) this.choose(Number(li.dataset.i)); });
    el.addEventListener("pointermove", ev => { const li = (ev.target as Element).closest<HTMLElement>("[data-i]"); if (li && Number(li.dataset.i) !== this.active) { this.active = Number(li.dataset.i); this.paint(false); } });
    this.filter("");
    input.focus();
  }
  close(): void {
    if (!this.el) return;
    this.el.remove(); this.el = null;
    this.release?.(); this.release = null;
    this.root.ownerDocument.documentElement.classList.remove("av-locked");
    if (this.invoker && this.invoker.isConnected) this.invoker.focus({ preventScroll: true });
  }
  private filter(q: string): void {
    const words = q.toLowerCase().trim().split(/\s+/).filter(Boolean);
    const score = (it: PaletteItem) => {
      const hay = (it.label + " " + (it.hint || "") + " " + (it.keywords || "") + " " + it.group).toLowerCase();
      if (!words.every(w => hay.includes(w))) return -1;
      const l = it.label.toLowerCase();
      return words.reduce((s, w) => s + (l.startsWith(w) ? 3 : l.includes(" " + w) ? 2 : l.includes(w) ? 1 : 0), 0);
    };
    const runMatch = /^#?\s*(\d+)$/.exec(q.trim());
    let list = this.items.map(it => ({ it, s: score(it) })).filter(x => x.s >= 0);
    if (words.length) list = list.sort((a, b) => b.s - a.s);
    this.shown = list.map(x => x.it).slice(0, 80);
    if (runMatch) { const hit = this.items.find(it => it.group === "Runs" && it.keywords === "#" + runMatch[1]); if (hit) this.shown = [hit, ...this.shown.filter(x => x !== hit)]; }
    this.active = 0;
    this.paint(true);
  }
  private paint(rebuild: boolean): void {
    if (!this.el) return;
    const ul = qs(this.el, ".av-palette-list")!;
    const input = qs<HTMLInputElement>(this.el, "input")!;
    if (rebuild) {
      let last = "";
      ul.innerHTML = this.shown.length ? this.shown.map((it, i) => { const g = it.group !== last ? '<li class="av-palette-group" role="presentation">' + esc(it.group) + '</li>' : ""; last = it.group; return g + '<li role="option" id="' + ul.id + '-' + i + '" data-i="' + i + '" aria-selected="false"><span class="av-palette-label">' + esc(it.label) + '</span>' + (it.hint ? '<span class="av-palette-hint">' + esc(it.hint) + '</span>' : "") + '</li>'; }).join("") : '<li class="av-palette-none" role="presentation">Nothing matches.</li>';
    }
    qsa<HTMLElement>(ul, "[data-i]").forEach(li => li.setAttribute("aria-selected", String(Number(li.dataset.i) === this.active)));
    const cur = qs<HTMLElement>(ul, '[data-i="' + this.active + '"]');
    if (cur) { input.setAttribute("aria-activedescendant", cur.id); cur.scrollIntoView({ block: "nearest" }); } else input.removeAttribute("aria-activedescendant");
  }
  private keys(ev: KeyboardEvent): void {
    if (ev.key === "Escape") { ev.preventDefault(); ev.stopPropagation(); this.close(); }
    else if (ev.key === "ArrowDown") { ev.preventDefault(); this.active = Math.min(this.shown.length - 1, this.active + 1); this.paint(false); }
    else if (ev.key === "ArrowUp") { ev.preventDefault(); this.active = Math.max(0, this.active - 1); this.paint(false); }
    else if (ev.key === "Enter") { ev.preventDefault(); this.choose(this.active); }
    else if (ev.key === "Tab") ev.preventDefault();
  }
  private choose(i: number): void { const it = this.shown[i]; if (!it) return; this.close(); it.run(); }
  cleanup(): void { this.off(); this.close(); }
}
