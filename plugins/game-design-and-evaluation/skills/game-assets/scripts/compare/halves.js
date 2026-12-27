// The cut between two versions of one thing can be taken hold of and moved, and one version can blink over the other, which shows an eye the smallest change.
(() => {
  "use strict";
  const held = document.querySelector('script[data-part="halves"]');
  if (!held) return;
  const { told, places } = JSON.parse(held.textContent), calm = matchMedia("(prefers-reduced-motion: reduce)").matches;

  class Cut {
    constructor(sheet, [, y], narrow) {
      this.sheet = sheet; this.svg = sheet.querySelector("svg"); this.at = 0.5; this.speed = 0;
      const [, , wide, tall] = this.svg.getAttribute("viewBox").split(" ").map(Number);
      Object.assign(this, { wide, tall });
      // Each half lies behind a window of its own, whose edge is the cut.
      const window_ = (piece) => this.svg.querySelector(`#${piece.closest("g[clip-path]").getAttribute("clip-path").match(/#([^)]+)/)[1]} rect`);
      const windows = [...new Set([...this.svg.querySelectorAll('g[clip-path] [data-part="halves"]')].map(window_))];
      this.left = windows.filter((one) => +one.getAttribute("x") === 0); this.right = windows.filter((one) => +one.getAttribute("x") > 0);
      this.halves = new Map([...this.svg.querySelectorAll('g[clip-path] use[data-part="halves"][data-live*="turn"]')].map((use) => [String(JSON.parse(use.dataset.live).id), this.right.includes(window_(use))]));
      this.line = [...this.svg.querySelectorAll('path[data-part="halves"][stroke]')].find((one) => { const box = one.getBBox(); return box.height > 100 && box.width < 5; });
      if (!this.left.length || !this.right.length || !this.line) return;
      const box = this.line.getBBox(); this.home = +this.right[0].getAttribute("x"); this.x = this.home;
      const pictures = [...this.svg.querySelectorAll('use[data-part="halves"][role="img"]')].map((one) => one.getBoundingClientRect()), page = this.svg.getBoundingClientRect(), one = wide / page.width;
      this.from = (Math.min(...pictures.map((p) => p.left)) - page.left) * one; this.to = (Math.max(...pictures.map((p) => p.right)) - page.left) * one;
      this.line.classList.add("cut-still");
      this.grip = Object.assign(document.createElement("div"), { className: "cut", tabIndex: 0, role: "slider", ariaLabel: `How much of ${told.names[1]} shows`, ariaValueMin: 0, ariaValueMax: 100 });
      this.grip.style.cssText = `top:${box.y / tall * 100}%;height:${box.height / tall * 100}%;--cut-ink:${told.ink};--cut-ground:${told.ground}`;
      const ball = document.createElement("i"); // as large in every window, while the room for it shrinks with the page, so it goes up the line before it comes over the keys
      ball.style.top = `min(100%, calc(${(y + told.keys[+narrow] - box.y) / box.height * 100}% - 30px))`; this.grip.append(ball);
      this.keys = Object.assign(document.createElement("div"), { className: "keys cut-keys" });
      const key = (words, does) => { const b = Object.assign(document.createElement("button"), { type: "button", textContent: words, onclick: () => { this.stop(); does(); } }); this.keys.append(b); return b; };
      this.ends = [key(told.names[0], () => this.go(this.to + 1)), key("Half and half", () => this.go(this.home)), key(told.names[1], () => this.go(this.from - 1))];
      this.blinks = key("Blink", () => this.blink());
      this.dock = Object.assign(document.createElement("div"), { className: "dock" }); this.dock.append(this.keys); // where a script of the page's own puts the keys to turn them, too
      sheet.append(this.grip, this.dock);
      this.dock.style.cssText = `top:${y / tall * 100}%;height:calc(${told.keys[+narrow] / tall * 100}% + ${this.keys.offsetHeight}px)`;
      this.hold(); this.move(this.home);
      new MutationObserver(() => { this.together(); this.move(this.x); }).observe(sheet, { childList: true }); // the models themselves come later than their pictures, and are cut as well
      new ResizeObserver(() => this.move(this.x)).observe(sheet);
    }

    // Whatever else can be asked of the models has a row of keys of its own, and these go in front of it.
    together() {
      const others = this.sheet.querySelector(".keys:not(.cut-keys)");
      if (!others || !this.keys.isConnected) return;
      const between = document.createElement("i"); between.ariaHidden = "true";
      others.prepend(...this.keys.children, between); this.dock.remove();
    }

    hold() {
      const { grip } = this; let off = null;
      grip.addEventListener("pointerdown", (e) => { this.stop(); off = e.clientX - grip.getBoundingClientRect().x; grip.setPointerCapture(e.pointerId); e.preventDefault(); grip.focus({ preventScroll: true }); });
      grip.addEventListener("pointermove", (e) => { if (off !== null) { const page = this.sheet.getBoundingClientRect(); this.move((e.clientX - off - page.x) / page.width * this.wide); } });
      for (const end of ["pointerup", "pointercancel"]) grip.addEventListener(end, () => (off = null));
      grip.addEventListener("keydown", (e) => { const step = { ArrowLeft: -1, ArrowRight: 1, PageUp: -5, PageDown: 5 }[e.key]; if (step) { e.preventDefault(); this.stop(); this.move(this.x + step * (this.to - this.from) / 50); } if (e.key === "Home") this.go(this.from - 1); if (e.key === "End") this.go(this.to + 1); });
    }

    stop() { clearInterval(this.beat); this.beat = 0; cancelAnimationFrame(this.gliding); this.blinks.setAttribute("aria-pressed", "false"); }

    go(to) {
      if (calm) { this.move(to); return; }
      const from = this.x, begun = performance.now(), step = (now) => { const k = Math.min(1, (now - begun) / 520); this.move(from + (to - from) * (1 - (1 - k) ** 3)); if (k < 1) this.gliding = requestAnimationFrame(step); };
      this.gliding = requestAnimationFrame(step);
    }

    blink() { this.blinks.setAttribute("aria-pressed", "true"); let second = false; const turn = () => this.move((second = !second) ? this.from - 1 : this.to + 1); turn(); this.beat = setInterval(turn, 650); }

    move(x) {
      this.x = x = Math.min(Math.max(x, this.from - 1), this.to + 1);
      for (const one of this.left) one.setAttribute("width", x);
      for (const one of this.right) { one.setAttribute("x", x); one.setAttribute("width", this.wide - x); }
      const share = (this.to - x) / (this.to - this.from), page = this.sheet.clientWidth / this.wide;
      this.grip.style.left = `${x / this.wide * 100}%`; this.grip.ariaValueNow = Math.round(Math.min(Math.max(share, 0), 1) * 100); this.grip.ariaValueText = share >= 1 ? told.names[1] : share <= 0 ? told.names[0] : `${this.grip.ariaValueNow}% ${told.names[1]}`;
      this.ends.forEach((b, i) => b.setAttribute("aria-pressed", !this.beat && [share <= 0, share > 0 && share < 1, share >= 1][i]));
      for (const canvas of this.sheet.querySelectorAll("canvas[data-of]")) {
        if (!this.halves.has(canvas.dataset.of)) continue;
        const edge = x * page - canvas.offsetLeft;
        canvas.style.clipPath = this.halves.get(canvas.dataset.of) ? `inset(0 0 0 ${edge}px)` : `inset(0 ${canvas.offsetWidth - edge}px 0 0)`;
      }
    }
  }

  const done = new Set(), begin = () => document.querySelectorAll(".sheet").forEach((sheet, n) => { if (sheet.offsetParent && !done.has(sheet)) { done.add(sheet); new Cut(sheet, places[n], n > 0); } });
  addEventListener("resize", begin);
  begin();
})();
