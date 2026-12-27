"""A page for a browser, in one file with everything in it. It's drawn from the same marks as the picture of it, so the two can't differ, and it grows and shrinks with its window
without anything having to run. Plain Python.

    write(path, "Lantern", [page, narrow], pictures, scripts)

pages: the same page laid out for windows of different widths, the widest first. pictures: {what a mark's picture is: (its data, what kind it is)}.
"""
import base64
from html import escape
import json
import math
from pathlib import Path

from looks import fall

from . import Mark
from . import type as letters

STEPS = 9  # how many stops follow a light as it fades
GRAIN = 64  # a tile of fine noise, which keeps a smooth ground from showing bands


def number(value):
    text = f"{value:.2f}".rstrip("0").rstrip(".")
    return "0" if text in ("", "-0") else text


def data(blob, kind):
    return f"data:{kind};base64,{base64.b64encode(blob).decode()}"


def meet(one, other):
    """Whether two boxes on the page share some of it. Each is left, top, right, foot."""
    return one[0] < other[2] and one[2] > other[0] and one[1] < other[3] and one[3] > other[1]


class Drawn:
    """One layout of the page as a drawing that a browser scales by itself. What lies in front of a model that can be turned is a drawing of its own, since the model itself comes to lie
    on this one."""

    def __init__(self, page, i, names, alive=()):
        """alive: the parts whose pieces a script has to find."""
        self.page, self.i, self.names, self.defs, self.body, self.front = page, i, names, [], [], []
        rooms, tile = [mark.live["room"] for mark in page.marks if mark.kind == "picture" and mark.live and mark.live["kind"] == "turn"], None
        for mark in sorted(page.marks, key=lambda mark: mark.z):
            if mark.within != tile:
                self.body.append("</g>" if tile else "")
                tile = mark.within
                if tile:
                    clip = self.name()
                    x, y, wide, tall = map(number, tile)
                    self.defs.append(f'<clipPath id="{clip}"><rect x="{x}" y="{y}" width="{wide}" height="{tall}"/></clipPath>')
                    self.body.append(f'<g clip-path="url(#{clip})">')
            many = len(self.body)
            getattr(self, mark.kind)(mark)
            if mark.part in alive and mark.kind != "ground" and len(self.body) > many:
                self.body[-1] = self.body[-1].replace(" ", f' data-part="{mark.part}" ', 1)
            if mark.z >= 2 and not tile and (mark.kind == "words" or mark.part not in alive) and any(meet(mark.box(), room) for room in rooms):
                self.front += self.body[many:]
                del self.body[many:]
        self.body.append("</g>" if tile else "")

    def text(self):
        wide, tall = number(self.page.wide), number(self.page.tall)
        opens = lambda name: f'<svg class="{name} p{self.i}" viewBox="0 0 {wide} {tall}" xmlns="http://www.w3.org/2000/svg">'
        front = f'{opens("over")}{"".join(self.front)}</svg>' if self.front else ""
        return f'<div class="sheet s{self.i}">{opens("page")}<defs>{"".join(self.defs)}</defs>{"".join(self.body)}</svg>{front}</div>'

    def name(self):
        return f"d{self.i}-{len(self.defs)}"

    def ground(self, mark):
        x, y, wide, tall = (number(value) for value in (mark.x, mark.y, mark.wide, mark.tall))
        stops = mark.layers["sweep"]
        name = self.name()
        self.defs.append(f'<linearGradient id="{name}" x1="0" y1="0" x2="0" y2="1">' + "".join(f'<stop offset="{at}" stop-color="{tint}"/>' for at, tint in stops) + "</linearGradient>")
        self.body.append(f'<rect x="{x}" y="{y}" width="{wide}" height="{tall}" fill="url(#{name})"/>')
        for across, down, reach, high, tint, strong in mark.layers["lights"]:
            name = self.name()
            stops = [(k / (STEPS - 1), strong * fall(k / (STEPS - 1))) for k in range(STEPS)]
            place = f"translate({number(mark.x + across * mark.wide)} {number(mark.y + down * mark.wide)}) scale({number(reach * mark.wide)} {number(high * mark.wide)})"
            self.defs.append(f'<radialGradient id="{name}" gradientUnits="userSpaceOnUse" cx="0" cy="0" r="1" gradientTransform="{place}">'
                             + "".join(f'<stop offset="{at:.3f}" stop-color="{tint}" stop-opacity="{much:.3f}"/>' for at, much in stops) + "</radialGradient>")
            self.body.append(f'<rect x="{x}" y="{y}" width="{wide}" height="{tall}" fill="url(#{name})"/>')
        if mark.layers["lights"]:
            self.body.append(f'<rect x="{x}" y="{y}" width="{wide}" height="{tall}" fill="url(#grain)"/>')

    def paint(self, mark):
        return f' fill="{mark.colour}"' + (f' fill-opacity="{number(mark.fade)}"' if mark.fade < 1 else "")

    def shape(self, mark):
        form = mark.form
        if form is None:
            path = "".join("M" + "L".join(f"{number(x)} {number(y)}" for x, y in ring) + "Z" for ring in mark.rings)
            self.body.append(f'<path d="{path}"{self.paint(mark)}/>')
        elif form[0] == "disc":
            self.body.append(f'<circle cx="{number(form[1])}" cy="{number(form[2])}" r="{number(form[3] / 2)}"{self.paint(mark)}/>')
        elif form[0] == "panel":
            _, x, y, wide, tall, corner = form
            fill = self.paint(mark)
            if getattr(mark, "blend", None):
                name = self.name()
                self.defs.append(f'<linearGradient id="{name}">' + "".join(f'<stop offset="{at}" stop-color="{tint}"/>' for at, tint in mark.blend) + "</linearGradient>")
                fill = f' fill="url(#{name})"'
            self.body.append(f'<rect x="{number(x)}" y="{number(y)}" width="{number(wide)}" height="{number(tall)}"' + (f' rx="{number(corner)}"' if corner else "") + f"{fill}/>")
        else:
            _, points, thick, dash, closed = form
            path = "M" + "L".join(f"{number(x)} {number(y)}" for x, y in points) + ("Z" if closed else "")
            fade = f' stroke-opacity="{number(mark.fade)}"' if mark.fade < 1 else ""
            dashed = f' stroke-dasharray="{" ".join(map(number, dash))}"' if dash else ""
            self.body.append(f'<path d="{path}" fill="none" stroke="{mark.colour}" stroke-width="{number(thick)}" stroke-linejoin="round"{fade}{dashed}/>')

    def words(self, mark):
        head = f' role="heading" aria-level="{mark.tag[1]}"' if mark.tag.startswith("h") else ""
        spread = f' letter-spacing="{number(mark.spread * mark.size)}"' if mark.spread else ""
        self.body.append(f'<text class="{mark.face}" x="{number(mark.x)}" y="{number(mark.y)}" font-size="{number(mark.size)}"{spread}{self.paint(mark)}{head}>{escape(mark.text)}</text>')

    def picture(self, mark):
        name = self.names.get(id(mark))
        if not name:
            return
        place = f'transform="translate({number(mark.x)} {number(mark.y)}) scale({number(mark.wide)} {number(mark.tall)})"'
        told = f' role="img" aria-label="{escape(mark.says)}"' if mark.says else ' aria-hidden="true"'
        live = " data-live='" + escape(json.dumps(mark.live, separators=(",", ":")), quote=False).replace("'", "&#39;") + "'" if mark.live else ""  # which has far more of the other quotes in it
        drawn = f'<use href="#{name}" {place}{told}{live}/>'
        if mark.cut:
            clip = self.name()
            self.defs.append(f'<clipPath id="{clip}"><polygon points="{" ".join(f"{number(x)},{number(y)}" for x, y in mark.cut)}"/></clipPath>')
            drawn = f'<g clip-path="url(#{clip})">{drawn}</g>'
        self.body.append(drawn)


def grain():
    """The noise as a tile, the same every time."""
    out, seed = [], 7
    for y in range(0, GRAIN, 2):
        for x in range(0, GRAIN, 2):
            seed = seed * 1103515245 + 12345 & 0x7FFFFFFF
            if seed >> 16 & 1:
                out.append(f"M{x + (seed >> 18 & 1)} {y + (seed >> 19 & 1)}h1v1h-1z")
    return f'<pattern id="grain" width="{GRAIN}" height="{GRAIN}" patternUnits="userSpaceOnUse"><path d="{"".join(out)}" fill="#fff" fill-opacity=".012"/></pattern>'


def faces(pages, more=()):
    """The fonts the page is set in, with the page. A browser finds letters that none of them has by itself."""
    used = sorted({mark.face for page in pages for mark in page.marks if mark.kind == "words"} | set(more))
    known = [name for name in used if (letters.FACES / f"{name}.ttf").is_file()]
    rules = [f"@font-face{{font-family:show-{name};src:url({data((letters.FACES / (name + '.ttf')).read_bytes(), 'font/ttf')})}}" for name in known]
    return "".join(rules) + "".join(f".{name}{{font-family:show-{name},{'Georgia,serif' if name == 'serif' else 'system-ui,sans-serif'}}}" for name in used)


def write(path, title, pages, pictures, rules="", scripts=(), held=(), made="", parts=None):
    """pictures: {id of a mark: the name of its picture, which several marks may share} and {that name: (its data, what kind it is)}. rules: more of how the page looks.
    scripts: what runs in it. held: more that lies in it for them, as (name, text). made: what made it. parts: {the name of a part
    that can answer: what its script has to know}."""
    parts = parts or {}
    names, files = pictures
    drawn = [Drawn(page, i, names, parts) for i, page in enumerate(pages)]
    under = pages[0].marks and pages[0].under(Mark("words", 0), pages[0].wide / 2, pages[0].tall - 1)  # what a window shows below a page that's shorter
    widths = [page.wide for page in pages]
    worn = ["html{background:%s}body{margin:0}.sheet{position:relative;overflow:hidden;overflow:clip;max-width:2200px;margin:0 auto;container-type:inline-size}svg.page{display:block;width:100%%;height:auto}"
            "svg.over{position:absolute;left:0;top:0;width:100%%;height:auto;pointer-events:none}.over text{pointer-events:auto}"
            "text{white-space:pre;text-rendering:geometricPrecision}" % under]
    for i, wide in enumerate(widths[1:], 1):
        turn = round(math.sqrt(widths[i - 1] * wide) * 0.8)  # the window where one layout gives way to the next
        worn.append(f".s{i}{{display:none}}@media(max-width:{turn}px){{.s{i - 1}{{display:none}}.s{i}{{display:block}}}}")
    worn += [f".s{i}{{--ink:{page.wears.colours['ink']};--ground:{page.wears.colours['ground']};--one:calc(100cqw / {page.wide})}}" for i, page in enumerate(pages)]
    shared = "".join(f'<image id="{name}" width="1" height="1" preserveAspectRatio="none" href="{data(*file)}"/>' for name, file in files.items())
    with open(path, "w", encoding="utf-8") as out:
        out.write(f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="generator" content="{escape(made)}"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{escape(title)}</title>'
                  f"<style>{faces(pages, ['strong'] if held else ())}{''.join(worn)}{rules}</style></head><body>")
        out.write(f'<svg width="0" height="0" style="position:absolute" aria-hidden="true"><defs>{grain()}{shared}</defs></svg>')
        for one in drawn:
            out.write(one.text())
        for name, text in held:
            out.write(f'<script type="application/octet-stream" data-model="{escape(name)}">{text}</script>')
        for name, told in parts.items():
            out.write(f'<script type="application/json" data-part="{escape(name)}">{json.dumps(told, ensure_ascii=False, separators=(",", ":")).replace("<", chr(92) + "u003c")}</script>')
        for script in scripts:
            out.write(f"<script>{script}</script>")
        out.write("</body></html>")
    return Path(path).stat().st_size
