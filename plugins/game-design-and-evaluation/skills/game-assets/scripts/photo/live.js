// Puts the models themselves where their pictures are. Whoever looks at the page can take hold of one and turn it, and all that stand side by side turn with it.
// Wherever that can't be, on paper or once the browser has taken the graphics card away, the picture is there again.
(() => {
  "use strict";
  if (!window.showTurning) return;
  const { opened, Turning } = window.showTurning, calm = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const MOST = 8, AGAIN = 4, DOTS = 6e6; // how many are turned at once, how often one is tried again that the browser has dropped, and how many dots one gets at most
  const { light, models } = JSON.parse(document.querySelector('script[data-part="turning"]').textContent).told;
  const bytes = async (name) => {
    const packed = Uint8Array.from(atob(document.querySelector(`script[data-model="${name}"]`).textContent), (c) => c.charCodeAt(0));
    return new Response(new Blob([packed]).stream().pipeThrough(new DecompressionStream("gzip"))).arrayBuffer();
  };
  const files = {}, model = (name) => (files[name] ??= bytes(name).then(opened));
  const within = (value, low, high) => Math.min(Math.max(value, low), high);

  class Shelf {
    // Everything in one layout of the page that can be turned together.
    constructor(sheet) {
      Object.assign(this, { sheet, svg: sheet.querySelector("svg"), over: sheet.querySelector("svg.over"), things: [], live: [], turned: 0, raised: 0, speed: 0, coat: 0, plays: "" });
      const [, , wide, tall] = this.svg.getAttribute("viewBox").split(" ").map(Number);
      Object.assign(this, { wide, tall });
      for (const use of this.svg.querySelectorAll('use[data-live*="turn"]')) {
        // Everything about it in metres on the page, counted from the middle of the floor it stands on: the room it has there, and the frame of the canvas, which is as much of that as it needs.
        const told = JSON.parse(use.dataset.live), [x, y, w] = use.getAttribute("transform").match(/-?[\d.]+/g).map(Number), unit = w / (told.frame[2] - told.frame[0]);
        const at = [x - told.frame[0] * unit, y + told.frame[3] * unit], [left, top, right, foot] = told.room, room = [(left - at[0]) / unit, (at[1] - foot) / unit, (right - at[0]) / unit, (at[1] - top) / unit];
        const out = told.reach * 1.2, frame = [Math.max(room[0], -out), Math.max(room[1], -out), Math.min(room[2], out), Math.min(room[3], told.reach * 1.3)], free = 0.02 * (room[2] - room[0]);
        const keeps = [Math.min(room[0] + free, told.frame[0]), Math.min((at[1] - told.low) / unit, told.frame[1]), Math.max(room[2] - free, told.frame[2]), Math.max(room[3] - free, told.frame[3])];
        this.things.push({
          use, unit, top, told: { ...told, ...models[told.model], frame, room: keeps }, still: [use, ...this.svg.querySelectorAll(`use[data-live*='"shade","of":${told.id}}']`)], tries: 0,
          box: [(at[0] + frame[0] * unit) / wide, (at[1] - frame[3] * unit) / tall, (frame[2] - frame[0]) * unit / wide, (frame[3] - frame[1]) * unit / tall].map((share) => `${share * 100}%`),
        });
      }
    }

    async begin() {
      if (this.begun || !this.things.length) return;
      this.begun = true;
      for (const thing of this.things.slice(0, MOST)) await this.place(thing);
      if (!this.live.length) return;
      this.keys(); this.fit();
      new ResizeObserver(() => this.fit()).observe(this.sheet);
      this.hello = calm ? 0 : performance.now();
      this.wake();
    }

    // Puts the model itself over its picture. The picture stays under it until the model is solid, however long that takes.
    async place(thing) {
      const { use, told, box, still } = thing, canvas = document.createElement("canvas");
      thing.canvas?.remove(); thing.canvas = canvas; thing.tries += 1; thing.lost = thing.rested = false;
      [canvas.style.left, canvas.style.top, canvas.style.width, canvas.style.height] = box;
      canvas.dataset.of = told.id; canvas.tabIndex = 0; canvas.setAttribute("role", "img"); canvas.setAttribute("aria-label", `${use.getAttribute("aria-label")}. Drag it, or use the arrow keys, to turn it`);
      this.sheet.insertBefore(canvas, this.over);
      try {
        thing.turning = new Turning(canvas, await model(told.model), told, light);
      } catch (error) {
        console.warn("the picture stays", error);
        canvas.remove(); this.live = this.live.filter((one) => one !== thing);
        return;
      }
      if (!this.live.includes(thing)) this.live.push(thing);
      this.hold(thing);
      canvas.addEventListener("webglcontextlost", () => {
        if (canvas !== thing.canvas) return;
        still.forEach((one) => (one.style.visibility = "")); canvas.classList.remove("there"); canvas.style.transition = "none"; thing.lost = true;
        setTimeout(() => { thing.rested = true; this.wake(); }, 1000);
      });
      this.sized(thing); this.aim(thing); thing.turning.play(this.plays, performance.now()); thing.turning.draw(performance.now());
      requestAnimationFrame(() => requestAnimationFrame(() => {
        const done = () => { if (thing.lost || canvas !== thing.canvas) return; canvas.style.transition = "none"; still.forEach((one) => (one.style.visibility = "hidden")); };
        canvas.addEventListener("transitionend", done, { once: true });
        canvas.classList.add("there");
        if (!parseFloat(getComputedStyle(canvas).transitionDuration)) done();
      }));
    }

    // As many dots as the screen shows, within reason.
    sized({ canvas }) {
      const [wide, tall] = [canvas.clientWidth, canvas.clientHeight], sharp = Math.min(devicePixelRatio || 1, 2, Math.sqrt(DOTS / Math.max(wide * tall, 1)));
      const [w, h] = [wide, tall].map((side) => Math.max(1, Math.round(side * sharp)));
      if (canvas.width !== w || canvas.height !== h) { canvas.width = w; canvas.height = h; }
    }

    fit() {
      this.live.forEach((thing) => this.sized(thing));
      if (this.row) this.dock.style.height = `${this.deep * this.sheet.clientWidth / this.wide + this.row.offsetHeight}px`;
      this.wake();
    }

    hold({ canvas, told, unit }) {
      let from = null;
      canvas.addEventListener("pointerdown", (e) => { if (e.button) return; from = [e.clientX, e.clientY]; this.speed = 0; this.hello = 0; canvas.setPointerCapture(e.pointerId); canvas.classList.add("held"); });
      canvas.addEventListener("pointermove", (e) => {
        if (!from) return;
        const far = told.reach * unit * this.sheet.clientWidth / this.wide, by = (e.clientX - from[0]) / far * 170; // once across the model is about half way round it
        this.turned -= by; this.speed = -by; this.raise((e.clientY - from[1]) / far * 90); from = [e.clientX, e.clientY]; this.wake();
      });
      for (const end of ["pointerup", "pointercancel"]) canvas.addEventListener(end, () => { from = null; canvas.classList.remove("held"); if (calm) this.speed = 0; this.wake(); });
      canvas.addEventListener("dblclick", () => { this.turned = this.raised = this.speed = 0; this.wake(); });
      canvas.addEventListener("keydown", (e) => {
        const step = { ArrowLeft: [15, 0], ArrowRight: [-15, 0], ArrowUp: [0, 10], ArrowDown: [0, -10] }[e.key];
        if (step) { e.preventDefault(); this.hello = 0; this.turned += step[0]; this.raise(step[1]); this.wake(); }
      });
    }

    raise(by) { this.raised = within(this.raised + by, -45, 70); }

    // The keys stay in sight at the foot of the window for as long as the models are, however low their own place is.
    keys() {
      const row = document.createElement("div"), dock = document.createElement("div"), some = this.live.map(({ told }) => told), top = Math.min(...this.live.map((thing) => thing.top));
      const press = (words, does, on) => { const b = document.createElement("button"); b.type = "button"; b.textContent = words; b.setAttribute("aria-pressed", !!on); b.onclick = () => { does(b); this.wake(); }; row.append(b); return b; };
      const only = (all, b) => all.forEach((one) => one.setAttribute("aria-pressed", one === b));
      const coats = ["Finished", "Clay", ...(some.some(({ left }) => left) ? [] : ["Triangles"])].map((words, i) => press(words, (b) => { this.coat = i; only(coats, b); }, !i)); // a thinned out copy has triangles of its own
      const names = [...new Set(this.live.flatMap(({ turning }) => turning.clips.map((clip) => clip.name)))];
      if (names.length) {
        row.append(Object.assign(document.createElement("i"), { ariaHidden: true }));
        const moves = names.slice(0, 6).map((name) => press(name, (b) => {
          this.plays = this.plays === name ? "" : name; only(moves, this.plays ? b : null);
          for (const { turning } of this.live) turning.play(this.plays, performance.now());
        }));
      }
      row.className = "keys"; dock.className = "dock"; this.row = row; this.dock = dock; this.deep = Math.max(...some.map(({ keys }) => keys)) - top; dock.style.top = `${top / this.tall * 100}%`;
      dock.append(row); this.sheet.append(dock);
    }

    wake() { if (!this.asked && this.live.length) this.asked = requestAnimationFrame((time) => this.draw(time)); }

    aim({ turning, told }, sway = 0) { turning.around = told.around + this.turned + sway; turning.up = within(told.up + this.raised, -60, 85); turning.coat = this.coat; }

    draw(time) {
      this.asked = 0;
      let more = false, sway = 0;
      if (this.hello) { const k = (time - this.hello - 300) / 2600; if (k < 1) { more = true; sway = k > 0 ? 26 * Math.sin(k * 2 * Math.PI) * (1 - k) ** 1.2 : 0; } else this.hello = 0; }
      if (Math.abs(this.speed) > 0.02 && !this.sheet.querySelector(".held")) { this.turned += this.speed; this.speed *= 0.94; more = true; }
      for (const thing of this.live) {
        const box = thing.canvas.getBoundingClientRect();
        if (!box.width || box.bottom < 0 || box.top > innerHeight) continue;
        if (thing.lost) { if (thing.rested && thing.tries < AGAIN && !document.hidden) this.place(thing); continue; }
        this.aim(thing, sway);
        more = thing.turning.draw(time) || more;
      }
      if (more) this.wake();
    }
  }

  const shelves = [...document.querySelectorAll(".sheet")].map((sheet) => new Shelf(sheet)), wake = () => shelves.forEach((shelf) => shelf.wake());
  const begin = () => shelves.forEach((shelf) => { if (shelf.sheet.offsetParent) { shelf.begin(); if (shelf.live.length) shelf.fit(); } });
  addEventListener("resize", begin); addEventListener("scroll", wake, { passive: true }); document.addEventListener("visibilitychange", wake);
  "requestIdleCallback" in window ? requestIdleCallback(begin, { timeout: 1500 }) : setTimeout(begin, 300);
})();
