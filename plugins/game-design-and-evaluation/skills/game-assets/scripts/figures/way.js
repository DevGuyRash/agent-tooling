// Shows a whole stage in place of its strip while somebody points at that strip or at the small picture of it below, or comes to one with the keyboard.
(() => {
  "use strict";
  const told = JSON.parse(document.querySelector('script[data-part="way"]').textContent).told;
  for (const [layout, page] of document.querySelectorAll("svg.page").entries()) {
    const strips = [...page.querySelectorAll('g[data-part="way"][clip-path]')], small = [...page.querySelectorAll('use[data-part="way"][role="img"]')];
    for (const many of told[layout] ?? []) {
      const own = strips.splice(0, many), below = small.splice(0, many), clips = own.map((strip) => strip.getAttribute("clip-path"));
      const show = (chosen) => own.forEach((strip, i) => {
        strip.style.visibility = chosen === undefined || i === chosen ? "" : "hidden";
        if (i === chosen) strip.removeAttribute("clip-path");
        else strip.setAttribute("clip-path", clips[i]);
      });
      own.forEach((strip, i) => {
        // A strip that shows its whole picture would lie over the others, so what's pointed at is the shape it was cut to.
        const area = page.querySelector(clips[i].slice(4, -1)).firstElementChild.cloneNode();
        area.setAttribute("fill", "transparent");
        page.append(area);
        for (const one of [area, below[i]]) {
          one.style.cursor = "pointer";
          one.addEventListener("pointerenter", () => show(i));
          one.addEventListener("pointerleave", (event) => event.pointerType === "mouse" && show());
        }
        below[i].setAttribute("tabindex", "0");
        below[i].addEventListener("focus", () => show(i));
        below[i].addEventListener("blur", () => show());
      });
      document.addEventListener("pointerdown", (event) => { if (event.target.style?.cursor !== "pointer") show(); });
    }
  }
})();
