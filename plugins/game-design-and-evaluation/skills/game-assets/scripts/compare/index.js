// The wall answers: a model is found by its name, and all of them are put in order, spread out or mapped by any number. What one of them opens is in cards.js.
(() => {
  "use strict";
  const held = document.querySelector('script[data-part="index"]'), cards = window.showCards;
  if (!held || !cards) return;
  const { told, places } = JSON.parse(held.textContent), { columns } = told, calm = matchMedia("(prefers-reduced-motion: reduce)").matches, GRADES = ["good", "fair", "heavy", "wrong"];
  const { models, numbers, picked, make, file, colour, amount, measured, first, number_, titled, placing, open, pick, SAID, AMOUNT, LOAD, WORD, WRONG } = cards;
  const KNOWN = [[0.024, "a coin"], [0.095, "a mug"], [0.3, "a bottle"], [1.75, "a person"], [4.5, "a car"], [12, "a bus"], [50, "a church"]];

  const short = (v) => (v >= 1e6 ? `${+(v / 1e6).toPrecision(2)} M` : v >= 1e4 ? `${Math.round(v / 1e3)} k` : v >= 100 ? Math.round(v).toLocaleString("en") : `${+v.toPrecision(2)}`);
  const ticks = ({ log, low, high }) => {
    const out = [];
    if (log) for (let p = Math.floor(Math.log10(low)); p <= Math.log10(high); p++) for (const m of Math.log10(high / low) < 2.5 ? [1, 3] : [1]) { const v = m * 10 ** p; if (v >= low && v <= high) out.push(v); }
    else { const step = 10 ** Math.floor(Math.log10((high - low) / 3)), by = [1, 2, 5, 10].map((m) => m * step).find((s) => (high - low) / s <= 6); for (let v = Math.ceil(low / by) * by; v <= high; v += by) out.push(v); }
    return out;
  };

  // A name that's too long for two lines loses words in its middle, since names that begin alike are told apart by their ends. A version of a thing, as in "Lantern / Before", gets the
  // second line to itself. See shortened() in figures/numbers.py.
  const pen = document.createElement("canvas").getContext("2d");
  const shortened = (name, room, size, most = 2) => {
    pen.font = `${size}px show-text, system-ui, sans-serif`;
    const lines = (text) => { let many = 1, line = ""; for (const word of text.split(" ")) { const longer = line ? `${line} ${word}` : word; if (line && pen.measureText(longer).width > room) { many++; line = word; } else line = longer; } return many; };
    const words = name.split(" "), slash = name.lastIndexOf(" / "), wide = (text) => pen.measureText(text).width > room;
    if (slash > 0 && most > 1 && wide(name)) return [name.slice(0, slash), name.slice(slash + 3)].map((part) => shortened(part, room, size, 1)).join("\n");
    let text = name;
    for (let kept = words.length - 1; lines(text) > most && kept > 1; kept--) { const end = Math.min(kept - 1, (kept + 1) >> 1); text = `${words.slice(0, kept - end).join(" ")} … ${words.slice(words.length - end).join(" ")}`; }
    if (most === 1 && wide(text)) for (text = name; wide(text) && text.length > 2; ) text = `${text.slice(0, -2)}…`;
    return text;
  };

  const credits = models.some((model) => model.brief) ? 1.3 : 0; // lines that who made it takes up
  const walls = new Map(); // one for each layout of the page that has been on screen, by its sheet
  const inUse = () => [...walls.values()].find((wall) => wall.stage.offsetParent);
  const asked = { find: "", by: String(first), way: "rows" };

  // --- the wall ------------------------------------------------------------------------------------------------------------------------------
  class Wall {
    constructor(sheet, [x, y, wide, tall], narrow) {
      this.narrow = narrow;
      const svg = sheet.querySelector("svg"), [, , W, H] = svg.getAttribute("viewBox").split(" ").map(Number), begins = y + 84 + 34 + (narrow ? told.tools : 0);
      const page = svg.getBoundingClientRect(), one = page.width / W;
      for (const piece of svg.querySelectorAll('[data-part="index"]')) { // the heading stays, and what it says beside itself makes room for the tools
        const box = piece.getBoundingClientRect();
        if ((box.bottom - page.top) / one > y + 100 || (!narrow && (box.left - page.left) / one > x + 640)) piece.classList.add("index-still");
      }
      const spot = (from, to, top, foot) => `left:${from / W * 100}%;width:${(to - from) / W * 100}%;top:${top / H * 100}%;height:${(foot - top) / H * 100}%`;
      this.stage = make("div", { className: "index" }); this.stage.style.cssText = spot(x, x + wide, begins, y + tall);
      this.marks = make("div", { className: "marks", ariaHidden: "true" }); this.stage.append(this.marks);
      this.cards = models.map((model, i) => this.card(model, i));
      const tools = make("div", { className: "index-tools" + (narrow ? " narrow" : "") }); tools.style.cssText = spot(narrow ? x : x + 400, x + wide, narrow ? y + 104 : y, narrow ? begins : y + 84);
      this.controls(tools);
      sheet.append(tools, this.stage);
      this.lay(false);
      new ResizeObserver(() => { if (this.stage.clientWidth && this.stage.clientWidth !== this.wide) this.lay(false); }).observe(this.stage);
    }

    card(model, i) {
      const says = number_(i, first), card = make("button", { type: "button", className: "one", "data-name": model.name, ariaLabel: [model.name, says && `${says[SAID]} ${titled(first).toLowerCase()}`, says?.[WORD]].filter(Boolean).join(", ") });
      const img = make("img", { alt: "", draggable: false, decoding: "async" }), bar = make("i"), name = make("span", { textContent: model.name }), told = make("small"), made = model.brief && make("small", { textContent: model.brief, title: model.credit });
      card.append(...[img, bar, name, told, made].filter(Boolean)); this.stage.append(card);
      card.onclick = () => (picked.size && !document.querySelector("dialog[open]") ? pick(i) : open(i));
      card.onpointerenter = card.onfocus = () => this.tip(i, card); card.onpointerleave = card.onblur = () => tip.classList.remove("there");
      return { el: card, img, bar, name, told, i, at: null };
    }

    tip(i, card) {
      const by = this.by(), says = number_(i, by);
      if (asked.way === "rows" && card.querySelector("span").textContent.replace("\n", " / ") === models[i].name) return; // it's all there to read
      tip.replaceChildren(make("b", { textContent: models[i].name }), make("span", { textContent: `${says?.[SAID] ?? "–"} ${by === "size" ? "tall" : titled(by).toLowerCase()}` }));
      const box = card.getBoundingClientRect(); tip.classList.add("there");
      tip.style.transform = `translate(${Math.min(Math.max(box.x + box.width / 2 - tip.offsetWidth / 2, 8), innerWidth - tip.offsetWidth - 8)}px,${box.y - tip.offsetHeight - 6 < 8 ? box.bottom + 6 : box.y - tip.offsetHeight - 6}px)`;
    }

    controls(tools) {
      this.find = make("input", { type: "search", placeholder: "Find one", ariaLabel: "Find models by name, or by a word such as heavy", value: asked.find });
      this.find.oninput = () => ask({ find: this.find.value });
      this.order = make("select", { ariaLabel: "Put them in order by" }, make("option", { value: "given", textContent: "As they came" }), make("option", { value: "name", textContent: "Name" }),
        ...measured.map((k) => make("option", { value: k, textContent: titled(k) })), measured.some((k) => titled(k) === "Real size") ? null : make("option", { value: "size", textContent: "Real size" }), make("option", { value: "hue", textContent: "Colour" }));
      this.order.onchange = () => ask({ by: this.order.value });
      this.ways = make("div", { className: "ways", role: "group", ariaLabel: "How they're laid out" }, ...[["rows", "Rows"], ["spread", "Spread"], ["map", "Map"]].map(([way, words]) => make("button", { type: "button", textContent: words, value: way, onclick: () => ask({ way }) })));
      this.count = make("output", { className: "count" });
      tools.append(this.find, this.order, this.ways, this.count);
    }

    by() { return isNaN(+asked.by) ? (asked.by === "size" ? "size" : first) : +asked.by; }

    // Which models are shown, and in which order.
    shown() {
      const words = asked.find.toLowerCase().split(/\s+/).filter(Boolean), by = this.by();
      const some = this.cards.filter(({ i }) => words.every((word) => models[i].name.toLowerCase().includes(word) || (GRADES.includes(word) && (word === "wrong" ? models[i].numbers.some((n) => n?.[WRONG]) : number_(i, by)?.[WORD] === word))));
      const hue = (i) => { const [r, g, b] = [1, 3, 5].map((k) => parseInt(models[i].hue.slice(k, k + 2), 16) / 255), high = Math.max(r, g, b), d = high - Math.min(r, g, b); return d < 0.09 ? 10 + high : ((high === r ? (g - b) / d + 6 : high === g ? (b - r) / d + 2 : (r - g) / d + 4) % 6); };
      const key = { given: ({ i }) => i, name: ({ i }) => models[i].name.toLowerCase(), hue: ({ i }) => hue(i) }[asked.by] ?? (({ i }) => -(amount(i, by) ?? -Infinity));
      return some.map((card) => [key(card), card]).sort(([a, x], [b, y]) => (a < b ? -1 : a > b ? 1 : x.i - y.i)).map(([, card]) => card);
    }

    lay(moves = true) {
      const W = (this.wide = this.stage.clientWidth), H = this.stage.clientHeight, some = this.shown(), by = this.by(), most = Math.max(...models.map((_, i) => amount(i, by) ?? 0));
      this.find.value = asked.find; this.order.value = asked.by; this.count.textContent = some.length === models.length ? "" : `${some.length} of ${models.length}`;
      for (const b of this.ways.children) b.setAttribute("aria-pressed", b.value === asked.way);
      this.stage.dataset.way = asked.way; this.marks.replaceChildren();
      const spots = some.length ? this[asked.way](some, W, H, by) : [], there = new Set(some);
      if (!some.length) this.marks.append(make("p", { className: "none", textContent: `Nothing here is called “${asked.find}”` }));
      some.forEach((card, n) => {
        const spot = spots[n], from = card.at, { el, i } = card, says = number_(i, by);
        el.style.width = `${spot.w}px`; el.style.height = `${spot.h}px`; el.style.fontSize = `${spot.fs || 0}px`; el.style.transform = `translate(${spot.x}px,${spot.y}px)`; el.tabIndex = 0;
        card.img.style.height = `${spot.high}px`; card.bar.style.cssText = `width:${(amount(i, by) ?? 0) / most * (spot.long ?? 0) || 0}px;--hue:${says ? colour(says, "scale") : "transparent"}`; card.bar.hidden = !(amount(i, by) > 0);
        if (spot.fs) card.name.textContent = shortened(models[i].name, spot.w, spot.fs);
        const told_ = says ? `${says[SAID]} ${titled(by).toLowerCase()}` : "";
        card.told.textContent = told_.length * spot.fs * 0.52 > spot.w ? says[SAID] : told_;
        const sharp = Math.max(spot.w, spot.high) * Math.min(devicePixelRatio || 1, 2) > told.small * 1.15 ? "l" : "s";
        if (card.sharp !== sharp) { card.img.src = file(sharp + i); card.sharp = sharp; }
        if (moves && !calm && from) el.animate([{ transform: `translate(${from.x}px,${from.y}px) scale(${from.w / spot.w})`, opacity: el.classList.contains("gone") ? 0 : 1 }, { transform: `translate(${spot.x}px,${spot.y}px)`, opacity: 1 }], { duration: 640, easing: "cubic-bezier(.3,.8,.25,1)" });
        el.classList.remove("gone"); el.classList.toggle("picked", picked.has(i)); el.setAttribute("aria-pressed", picked.has(i));
        card.at = spot;
      });
      for (const card of this.cards) if (!there.has(card)) { card.el.classList.add("gone"); card.el.tabIndex = -1; }
      this.stage.append(...some.map(({ el }) => el)); // whoever goes from one to the next with the keyboard meets them in this order
    }

    // Everybody in rows, as large as there's room for. What's wide gets a wide place, as on the page.
    rows(some, W, H) {
      const laid = (across) => {
        const place = W / across, fs = Math.min(Math.max(place * 0.115, 12), 17), out = [];
        let row = [], used = 0, y = 0;
        const done = (last) => {
          const spare = W - used, more = !last || spare < place * 0.5 ? spare / row.length : 0, high = Math.max(...row.map(({ tall }) => tall)), lines = row.some(({ i, room }) => models[i].name.length > (room + more - place * 0.1) / (fs * 0.52)) ? 2 : 1;
          let x = 0;
          for (const { room, tall } of row) { const w = room + more - place * 0.1; out.push({ x: x + place * 0.05, y: y + high - tall, w, high: tall, h: tall + 14 + fs * (lines * 1.25 + 1.4 + credits), fs, long: place * 0.62 }); x += room + more; }
          y += high + 18 + fs * (lines * 1.25 + 1.4 + credits) + place * 0.12; row = []; used = 0;
        };
        for (const { i } of some) {
          const { shape } = models[i], room = Math.min(Math.max(shape * place * 0.84 + place * 0.14, place * 0.72), place * 2);
          if (row.length && used + room > W + 1) done(false);
          row.push({ i, room, tall: Math.min(place * 0.84, (room - place * 0.14) / shape) }); used += room;
        }
        done(true);
        return [out, y];
      };
      const most = columns[+this.narrow];
      let across = some.length === models.length ? most : this.narrow ? 2 : 4;
      while (laid(across)[1] > H && across < most * 2) across++;
      return laid(across)[0];
    }

    // Each over its number, on top of whoever is there already.
    spread(some, W, H, by) {
      const known = some.filter(({ i }) => amount(i, by) !== null), scale = placing(models.map((_, i) => amount(i, by)).filter((v) => v !== null)), foot = Math.min(H, innerHeight * 0.84) - 84;
      let low = 8, high = Math.min(W / 5, 130);
      const lines = (numbers[by]?.[2] ?? []).map((v) => scale.at(Math.min(Math.max(v, scale.low), scale.high))), zone = (share) => lines.filter((edge) => share >= edge).length;
      const piles = (s) => {
        const across = Math.max(1, Math.floor(W / s)), many = new Array(across).fill(0), zones = many.map((_, at) => zone(((W % s) / 2 + (at + 0.5) * s) / W));
        return known.map(({ i }) => { // whoever is just past a line stands past it, and not over what lies before it
          const share = scale.at(amount(i, by)), wanted = Math.min(across - 1, Math.floor(share * across)), own = zones.flatMap((one, at) => (one === zone(share) ? [at] : [])), at = own.length ? own.reduce((a, b) => (Math.abs(b - wanted) < Math.abs(a - wanted) ? b : a)) : wanted;
          return [at, many[at]++];
        });
      };
      for (let k = 0; k < 16; k++) { const s = (low + high) / 2, tallest = Math.max(...piles(s).map(([, up]) => up + 1)); if (tallest * s <= foot) low = s; else high = s; }
      const s = low, side = s * 0.94, spots = new Map(piles(s).map(([at, up], n) => { const { shape } = models[known[n].i], tall = Math.min(side, side / shape); return [known[n], { x: at * s + (W % s) / 2, y: foot - up * s - tall, w: side, high: tall, h: tall }]; }));
      this.axis(scale, W, foot, by);
      return some.map((card) => spots.get(card) ?? { x: -W, y: foot, w: side, high: side, h: side });
    }

    // Each where its number and its true size meet, so that whatever is small and heavy stands by itself.
    map(some, W, H, by) {
      const all = models.map((_, i) => i), foot = Math.min(H, innerHeight * 0.84) - 84, over = placing(all.map((i) => amount(i, by)).filter((v) => v !== null)), up = placing(all.map((i) => models[i].size)), side = Math.min(Math.max(Math.sqrt(W * foot / models.length) * 0.62, 26), 110);
      const spots = some.map(({ i }) => ({ x: over.at(amount(i, by) ?? over.low) * (W - side), y: (1 - up.at(models[i].size)) * (foot - side) }));
      for (let round = 0; round < 24; round++) for (let a = 0; a < spots.length; a++) for (let b = a + 1; b < spots.length; b++) { // whoever stands on somebody else steps aside a little
        const dx = spots[b].x - spots[a].x, dy = spots[b].y - spots[a].y, far = Math.hypot(dx, dy) || 0.01, need = side * 0.72;
        if (far < need) { const by_ = (need - far) / far * 0.22, x = dx * by_ || 0.5, y = dy * by_; spots[a].x -= x; spots[a].y -= y; spots[b].x += x; spots[b].y += y; }
      }
      this.axis(over, W, foot, by, side);
      for (const [size, words] of KNOWN) if (size >= up.low && size <= up.high) { const y = (1 - up.at(size)) * (foot - side) + side / 2; this.marks.append(make("div", { className: "level" }, make("span", { textContent: words }))); this.marks.lastChild.style.top = `${y}px`; }
      return spots.map(({ x, y }, n) => { const { shape } = models[some[n].i], tall = Math.min(side, side / shape); return { x: Math.min(Math.max(x, 0), W - side), y: Math.min(Math.max(y, 0), foot - side) + (side - tall) / 2, w: side, high: tall, h: tall }; });
    }

    axis(scale, W, foot, by, side = 0) {
      const line = make("div", { className: "axis" }); line.style.top = `${foot}px`;
      const lines = numbers[by]?.[2], at = (v) => side / 2 + scale.at(v) * (W - side);
      for (const v of ticks(scale)) { const tick = make("span", { textContent: by === "size" ? (v < 1 ? `${+(v * 100).toPrecision(2)} cm` : `${+v.toPrecision(2)} m`) : short(v) }); tick.style.left = `${at(v)}px`; line.append(tick); }
      if (lines) {
        const edges = lines.map((v) => Math.min(Math.max(v, scale.low), scale.high));
        for (const v of edges) if (v > scale.low && v < scale.high) { const edge = make("em"); edge.style.left = `${at(v)}px`; line.append(edge); }
        [[scale.low, edges[0], "good"], [edges[0], edges[1], "fair"], [edges[1], scale.high, "heavy"]].forEach(([from, to, words], k) => { const zone = at(to) - at(from); if (zone > 44) { const name = make("b", { textContent: words }); name.style.cssText = `left:${at(from)}px;width:${zone}px;--hue:var(--card-scale${[1, 2, 4][k]})`; line.append(name); } });
      }
      line.append(make("strong", { textContent: titled(by) })); this.marks.append(line);
    }
  }

  const ask = (more) => { Object.assign(asked, more); if (more.way && more.way !== "rows" && ["given", "name", "hue"].includes(asked.by)) asked.by = String(first); tip.classList.remove("there"); inUse()?.lay(); };

  const tip = make("div", { className: "index-tip", ariaHidden: "true" });
  cards.ears.order = () => inUse()?.shown().map((card) => card.i) ?? models.map((_, i) => i);
  cards.ears.picked = () => { for (const wall of walls.values()) for (const { el, i } of wall.cards) { el.classList.toggle("picked", picked.has(i)); el.setAttribute("aria-pressed", picked.has(i)); } };

  const begin = () => document.querySelectorAll(".sheet").forEach((sheet, n) => { if (sheet.offsetParent && !walls.has(sheet)) walls.set(sheet, new Wall(sheet, places[n], n > 0)); else if (sheet.offsetParent) walls.get(sheet).lay(false); });
  document.body.append(tip);
  addEventListener("resize", begin); addEventListener("scroll", () => tip.classList.remove("there"), { passive: true });
  begin();
  document.fonts.ready.then(() => walls.forEach((wall) => wall.stage.clientWidth && wall.lay(false))); // names are measured in the page's own letters, which come a little later
})();
