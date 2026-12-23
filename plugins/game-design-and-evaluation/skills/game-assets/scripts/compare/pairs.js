// Each thing opens with a click: all its versions large and side by side, and what became of every number.
(() => {
  "use strict";
  const held = document.querySelector('script[data-part="pairs"]'), cards = window.showCards;
  if (!held || !cards) return;
  const { told: { sets } } = JSON.parse(held.textContent), done = new Set();
  const begin = () => document.querySelectorAll(".sheet").forEach((sheet) => {
    if (!sheet.offsetParent || done.has(sheet)) return;
    done.add(sheet);
    const page = sheet.getBoundingClientRect(), pictures = [...sheet.querySelectorAll('use[data-part="pairs"][role="img"]')];
    for (const [thing, some] of Object.entries(sets)) {
      const boxes = pictures.filter((one) => some.some((i) => cards.models[i].says === one.getAttribute("aria-label"))).map((one) => one.getBoundingClientRect());
      if (!boxes.length) continue;
      const edge = (side, most) => most(...boxes.map((box) => box[side])), left = edge("left", Math.min), right = edge("right", Math.max), top = edge("top", Math.min), foot = edge("bottom", Math.max);
      const key = cards.make("button", { type: "button", className: "pair", ariaLabel: `${thing}: its versions side by side`, onclick: () => cards.beside(some) });
      key.style.cssText = `left:${(left - page.left) / page.width * 100}%;width:${(right - left) / page.width * 100}%;top:${(top - page.top) / page.height * 100}%;height:${(foot - top) / page.height * 100}%`;
      sheet.append(key);
    }
  });
  addEventListener("resize", begin);
  begin();
})();
