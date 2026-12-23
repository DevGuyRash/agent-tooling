// Says who it is that somebody points at, where there are too many to write a name under each, and opens it with a click where the page knows more about it.
(() => {
  "use strict";
  const PARTS = '[data-part]:is(use)[role="img"][aria-label*="; "]', FINE = 48, tip = Object.assign(document.createElement("div"), { className: "names-tip", ariaHidden: "true" });
  const cards = window.showCards, who = new Map(cards?.models.map((model, i) => [model.says, i])), masks = new Map();

  // Most of a picture is empty, and somebody else may show there. Which of its places are solid is looked up in a coarse copy of it.
  const solid = (one, x, y) => {
    const image = document.querySelector(one.getAttribute("href")), box = one.getBoundingClientRect();
    if (!masks.has(image)) {
      const picture = new Image(), mask = {}; masks.set(image, mask);
      picture.onload = () => { const canvas = Object.assign(document.createElement("canvas"), { width: FINE, height: FINE }), pen = canvas.getContext("2d", { willReadFrequently: true }); pen.drawImage(picture, 0, 0, FINE, FINE); mask.dots = pen.getImageData(0, 0, FINE, FINE).data; };
      picture.src = image.getAttribute("href");
    }
    const { dots } = masks.get(image), at = (from, length) => Math.min(FINE - 1, Math.floor(from / length * FINE));
    return !dots || dots[(at(y - box.y, box.height) * FINE + at(x - box.x, box.width)) * 4 + 3] > 24;
  };
  const under = (e) => (e.target.closest?.("svg.page") ? document.elementsFromPoint(e.clientX, e.clientY).filter((one) => one.matches(PARTS)).find((one) => solid(one, e.clientX, e.clientY)) : null);

  let shown = null;
  const hide = () => { shown = null; tip.classList.remove("there"); document.documentElement.classList.remove("names-known"); };
  const show = (one) => {
    if (one === shown) return;
    shown = one;
    const says = one.getAttribute("aria-label"), [name, ...rest] = says.split("; "), box = one.getBoundingClientRect(), b = document.createElement("b");
    b.textContent = name; tip.replaceChildren(b, rest.join("; ")); tip.classList.add("there"); document.documentElement.classList.toggle("names-known", who.has(says));
    const x = Math.min(Math.max(box.x + box.width / 2 - tip.offsetWidth / 2, 8), innerWidth - tip.offsetWidth - 8), y = box.y - tip.offsetHeight - 8;
    tip.style.transform = `translate(${x}px,${y < 8 ? Math.min(box.bottom + 8, innerHeight - tip.offsetHeight - 8) : y}px)`;
  };
  document.body.append(tip);
  for (const kind of ["pointermove", "pointerdown"]) document.addEventListener(kind, (e) => { const one = under(e); one ? show(one) : hide(); }, { passive: true });
  document.addEventListener("click", (e) => { const i = who.get(under(e)?.getAttribute("aria-label")); if (i !== undefined) { hide(); cards.open(i); } });
  addEventListener("scroll", hide, { passive: true });
})();
