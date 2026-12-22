// A round glass over the film, and through it the finished model. It follows the pointer or a finger, and the arrow keys once it has been tabbed to.
(() => {
  "use strict";
  const lies = document.querySelector('script[data-part="cover"]'), own = lies && JSON.parse(lies.textContent).pictures.own;
  if (!own) return;
  const make = (name, set) => { const one = document.createElementNS("http://www.w3.org/2000/svg", name); for (const key in set) one.setAttribute(key, set[key]); return one; };
  document.querySelectorAll('use[data-live*="lens"]').forEach((film, i) => {
    const svg = film.ownerSVGElement, [x, y, wide, tall] = film.getAttribute("transform").match(/-?[\d.]+/g).map(Number), r = Math.min(wide, tall) * 0.19;
    const hole = make("circle", { r }), clip = make("clipPath", { id: `lens-${i}` }), rim = make("circle", { r, fill: "none", stroke: "#dfe8ec", "stroke-width": 9 }), edge = make("circle", { r: r + 5, fill: "none", stroke: "#2e3940", "stroke-width": 3 });
    const glass = make("g", { "clip-path": `url(#lens-${i})` }), over = make("rect", { x, y, width: wide, height: tall, fill: "transparent", tabindex: 0, role: "img", class: "lens",
      "aria-label": "A lens over the film shows the finished model. Move it with the pointer or with the arrow keys" });
    clip.append(hole);
    glass.append(make("rect", { x, y, width: wide, height: tall, fill: "#eef4f7" }), make("use", { href: `#${own}`, transform: film.getAttribute("transform") }));
    const group = make("g", {}); group.append(clip, glass, edge, rim, over); film.closest("g[data-part]")?.append(group) ?? film.after(group);
    let at = [x + wide * 0.36, y + tall * 0.62];
    const put = (a, b) => { at = [Math.min(Math.max(a, x + r * 0.6), x + wide - r * 0.6), Math.min(Math.max(b, y + r * 0.6), y + tall - r * 0.6)]; for (const one of [hole, rim, edge]) { one.setAttribute("cx", at[0]); one.setAttribute("cy", at[1]); } };
    const from = (e) => { const p = new DOMPoint(e.clientX, e.clientY).matrixTransform(svg.getScreenCTM().inverse()); put(p.x, p.y); };
    over.addEventListener("pointermove", from); over.addEventListener("pointerdown", from);
    over.addEventListener("keydown", (e) => {
      const step = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }[e.key];
      if (step) { e.preventDefault(); put(at[0] + step[0] * r * 0.4, at[1] + step[1] * r * 0.4); }
    });
    put(...at);
  });
})();
