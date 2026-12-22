// Tells how high the land lies under the pointer, or under a finger, on every island of the map.
(() => {
  "use strict";
  const lies = document.querySelector('script[data-part="cover"], script[data-part="crowd"], script[data-part="halves"]'), lands = lies && JSON.parse(lies.textContent).told;
  if (!lands) return;
  const said = document.createElement("div"); said.className = "height"; said.setAttribute("role", "status"); document.body.append(said);
  const round = (metres, inches) => inches ? (metres / 0.0254 < 12 ? `${(metres / 0.0254).toFixed(1)} in` : `${(metres / 0.3048).toFixed(1)} ft`) : metres >= 1 ? `${metres.toFixed(2)} m` : metres >= 0.01 ? `${(metres * 100).toFixed(1)} cm` : `${(metres * 1000).toFixed(1)} mm`;
  const sheets = new Map();
  document.querySelectorAll('use[data-live*="height"]').forEach((island) => {
    const { which, room } = JSON.parse(island.dataset.live), { across, down, over, top, tall: high_, low, heights, imperial } = lands[which], bytes = Uint8Array.from(atob(heights), (c) => c.charCodeAt(0));
    const [x, y, wide, tall] = island.getAttribute("transform").match(/-?[\d.]+/g).map(Number);
    const tell = (e) => {  // wherever on the sheet that is, since names and marks lie over an island
      const p = new DOMPoint(e.clientX, e.clientY).matrixTransform(island.ownerSVGElement.getScreenCTM().inverse());
      const column = Math.floor((p.x - x - room) / (wide - 2 * room) * across), row = Math.floor((p.y - y - room) / (tall - 2 * room) * down);
      const high = column >= 0 && row >= 0 && column < across && row < down ? bytes[2 * (row * across + column)] * 256 + bytes[2 * (row * across + column) + 1] : 0;
      const near = round((high - 1) / 65534 * top, imperial);
      said.textContent = !high ? "" : over ? `${near} up` : `${round(Math.max(0, low + (1 - (row + 0.5) / down) * high_), imperial)} up, ${near} from its far side`;
      said.style.transform = `translate(${Math.min(e.clientX + 16, innerWidth - 300)}px,${Math.max(e.clientY - 40, 4)}px)`;
      said.classList.toggle("there", !!high);
    };
    const sheet = island.ownerSVGElement;
    sheets.has(sheet) || (sheets.set(sheet, []), ["pointermove", "pointerdown"].forEach((kind) => sheet.addEventListener(kind, (e) => { said.classList.remove("there"); sheets.get(sheet).some((ask) => ask(e)); })), sheet.addEventListener("pointerleave", () => said.classList.remove("there")));
    sheets.get(sheet).push((e) => { tell(e); return said.textContent !== ""; });
  });
})();
