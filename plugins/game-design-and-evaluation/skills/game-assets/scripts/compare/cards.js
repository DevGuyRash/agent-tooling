// Everything there is to know about one model, or about a few of them side by side, in a box over the page. Whatever part shows small pictures of them can open it.
window.showCards ??= (() => {
  "use strict";
  const held = [...document.querySelectorAll("script[data-part]")].map((one) => JSON.parse(one.textContent)).find(({ told }) => told?.kind === "cards"); // other parts tell of models in their own way
  if (!held) return null;
  const { told: { models, numbers, colours }, pictures } = held, MOST = 6;
  const SAID = 0, AMOUNT = 1, LOAD = 2, WORD = 3, NOTE = 4, WRONG = 5; // what each number of a model says, in this order
  for (const [name, colour] of Object.entries(colours)) document.documentElement.style.setProperty(`--card-${name}`, colour);

  const make = (tag, set = {}, ...inside) => { const one = document.createElement(tag); for (const [k, v] of Object.entries(set)) k in one ? (one[k] = v) : one.setAttribute(k, v); one.append(...inside.filter(Boolean)); return one; };
  const file = (name) => document.getElementById(pictures[name]).getAttribute("href");
  const colour = (number, kind) => `var(--card-${number[WRONG] ? kind + 4 : number[LOAD] === null ? (kind === "scale" ? "soft" : "ink") : kind + [1 / 6, 1 / 3, 2 / 3, 5 / 6].filter((edge) => number[LOAD] > edge).length})`;
  const amount = (i, k) => (k === "size" ? models[i].size : models[i].numbers[k]?.[AMOUNT] ?? null);
  const measured = numbers.map((_, k) => k).filter((k) => new Set(models.map((_, i) => amount(i, k)).filter((v) => v !== null)).size > 1);
  const first = measured.find((k) => models.some((model) => model.numbers[k]?.[LOAD] != null)) ?? measured[0] ?? "size";
  const number_ = (i, k) => (k === "size" ? [models[i].tall, models[i].size, null, "", "", false] : models[i].numbers[k]);
  const titled = (k) => (k === "size" ? "Real size" : numbers[k][0]);

  // Where along a line from 0 to 1 a number belongs. Each doubling is as far as the one before, where a plain measure would leave all but a few at one end.
  const placing = (values) => {
    const low = Math.min(...values), high = Math.max(...values), least = Math.min(...values.filter((v) => v > 0), high);
    const log = low >= 0 && high / least > 30, at = log ? (v) => Math.log(Math.max(v, least) / least) / Math.log(high / least) : (v) => (v - low) / (high - low || 1);
    return { at, log, low: log ? least : low, high };
  };

  // Who else wants to know: picked is called when one more or one less is picked, and order says who comes before and after whom.
  const picked = new Set(), ears = { picked: () => {}, order: () => models.map((_, i) => i) };
  const tray = make("div", { className: "card-tray", role: "region", ariaLabel: "Picked models" }), box = make("dialog", { className: "card-box" });
  box.onclick = (e) => { if (e.target === box) box.close(); };
  const bar = (number, most) => { const line = make("i", { className: "bar" }); line.style.cssText = `--much:${Math.max(number[AMOUNT] / most, 0.02)};--hue:${colour(number, "scale")}`; return line; };
  const said = (number) => { // colours are shown as themselves, each as wide as its share
    const hues = [...number[SAID].matchAll(/(#[0-9a-f]{6}) ([\d.]+)%/g)], text = make("b", hues.length > 1 ? { className: "hues", role: "img", ariaLabel: number[SAID], title: number[SAID] } : { textContent: number[SAID] });
    if (hues.length > 1) for (const [, hue, share] of hues) { const one = make("i"); one.style.cssText = `flex:${share};background:${hue}`; text.append(one); }
    else text.style.color = colour(number, "grade");
    return text;
  };
  // What became of a number, in the very words of the page: see change() in figures/numbers.py. counted: whether it's a number of things. A size is how tall something is.
  const change = (before, after, counted, size) => {
    const a = before[AMOUNT], b = after[AMOUNT];
    if (a == null || b == null) return "";
    if (a === b) return "the same";
    if (before[SAID].endsWith("%") && after[SAID].endsWith("%")) { const points = Math.abs(b - a) * 100; return `${points < 1 ? "under 1 point" : points < 1.5 ? "1 point" : `${Math.round(points)} points`} ${b > a ? "more" : "less"}`; }
    if (a <= 0 || b <= 0) return !counted ? "" : b === 0 ? "none any more" : a === 0 ? "new" : "";
    const [less, more, many] = size ? ["shorter", "taller", "tall"] : counted ? ["fewer", "more", "many"] : ["less", "more", "much"], times = b / a, share = Math.abs(times - 1) * 100;
    if (times >= 1.995) return `${times >= 9.95 ? Math.round(times).toLocaleString("en") : times.toFixed(1).replace(".0", "")} times as ${many}`;
    return `${share < 1 ? "under 1" : share > 99.9 ? "over 99.9" : share > 99 ? share.toFixed(1) : Math.round(share)}% ${times > 1 ? more : less}`;
  };
  const button = (words, does, kind = "") => make("button", { type: "button", textContent: words, onclick: does, className: kind });

  function open(i) {
    const model = models[i], order = ears.order(), next = (by) => open(order[(order.indexOf(i) + by + order.length) % order.length]);
    const rows = model.numbers.map((number, k) => {
      if (!number) return null;
      const line = make("div", { className: "row" }, make("dt", { textContent: numbers[k][0], title: numbers[k][1] }), make("dd", {}, said(number), make("small", { textContent: number[WORD] || number[NOTE] })));
      if (measured.includes(k) && number[AMOUNT] !== null) { // where it stands among all the others
        const every = models.map((_, j) => amount(j, k)).filter((v) => v !== null), scale = placing(every), strip = make("div", { className: "strip", role: "img" }), less = every.filter((v) => v < number[AMOUNT]).length, more = every.filter((v) => v > number[AMOUNT]).length;
        for (const v of [...new Set(every)]) { const dot = make("i"); dot.style.left = `${scale.at(v) * 100}%`; strip.append(dot); }
        const own = make("i", { className: "own" }); own.style.cssText = `left:${scale.at(number[AMOUNT]) * 100}%;--hue:${colour(number, "scale")}`; strip.append(own);
        strip.ariaLabel = more ? (less ? `more than ${less} of the others and less than ${more}` : "the least of all") : "the most of all"; strip.title = strip.ariaLabel; line.append(strip);
      }
      return line;
    });
    const pick_ = button(picked.has(i) ? "Leave it out" : "Compare it", () => { pick(i); box.close(); }, "main");
    box.replaceChildren(make("div", { className: "opened" }, make("img", { src: file("l" + i), alt: model.name }), make("div", {}, make("h3", { textContent: model.name }), model.words && make("p", { className: "words", textContent: `“${model.words}”` }), model.credit && make("p", { textContent: model.credit }), make("dl", {}, ...rows.filter(Boolean)),
      make("nav", {}, pick_, order.length > 1 && button("Before it", () => next(-1)), order.length > 1 && button("After it", () => next(1)), button("Close", () => box.close())))));
    box.onkeydown = (e) => { if (e.key === "ArrowLeft") next(-1); if (e.key === "ArrowRight") next(1); };
    if (!box.open) box.showModal();
    pick_.focus({ preventScroll: true });
  }

  function pick(i) {
    if (!picked.delete(i)) { if (picked.size === MOST) { tray.classList.remove("full"); void tray.offsetWidth; tray.classList.add("full"); return; } picked.add(i); }
    ears.picked();
    tray.replaceChildren(...[...picked].map((k) => { const one = button("", () => pick(k), "chip"); one.ariaLabel = `Leave out ${models[k].name}`; one.append(make("img", { src: file("s" + k), alt: "" })); return one; }),
      make("span", { textContent: picked.size < 2 ? "Pick another one" : picked.size === MOST ? "Six is as many as fit" : `${picked.size} picked` }), picked.size > 1 && button("Hold them side by side", () => beside([...picked]), "main"), button("Clear", () => [...picked].forEach(pick)));
    tray.classList.toggle("there", picked.size > 0);
  }

  // --- those that were picked, side by side ----------------------------------------------------------------------------------------------------
  function beside(some, true_ = false) {
    const table = make("div", { className: "beside" }); table.style.setProperty("--many", some.length);
    const DEEP = 1.05, fits = some.map((i) => Math.min(1 / models[i].wide, DEEP * models[i].shape / models[i].wide)), one = Math.min(...fits); // a place's widths for each metre: as many as each has room for, or as many as all of them have
    table.append(make("div"), ...some.map((i) => { const img = make("img", { src: file("l" + i), alt: models[i].name }), share = models[i].wide * (true_ ? one : fits[some.indexOf(i)]); img.style.cssText = `width:${share * 100}%`; return make("div", { className: "stand" }, img); }));
    table.append(make("div"), ...some.map((i) => make("h4", { textContent: models[i].name })));
    numbers.forEach(([title, means], k) => {
      const row = some.map((i) => models[i].numbers[k]);
      if (row.every((n) => !n)) return;
      const amounts = row.map((n) => n?.[AMOUNT]).filter((v) => v != null), most = Math.max(...amounts), same = new Set(row.map((n) => n?.[SAID])).size === 1;
      table.append(make("div", { className: same ? "name same" : "name" }, make("b", { textContent: title }), make("small", { textContent: means })), ...row.map((n, at) => {
        if (!n) return make("div", { textContent: "–" });
        return make("div", { className: same ? "same" : "" }, said(n), amounts.length > 1 && n[AMOUNT] > 0 && !same && bar(n, most), make("small", { textContent: [n[WORD] || n[NOTE], some.length === 2 && at && !same && row[0] && change(row[0], n, numbers[k][3], numbers[k][4])].filter(Boolean).join(", ") }));
      }));
    });
    box.onkeydown = null;
    box.replaceChildren(table, make("nav", {}, button(true_ ? "Equally large" : "At their true size", () => beside(some, !true_)), button("Close", () => box.close(), "main")));
    if (!box.open) box.showModal();
  }

  document.body.append(tray, box);
  return { models, numbers, picked, ears, make, file, colour, amount, measured, first, number_, titled, placing, open, pick, beside, change, SAID, AMOUNT, LOAD, WORD, WRONG };
})();
