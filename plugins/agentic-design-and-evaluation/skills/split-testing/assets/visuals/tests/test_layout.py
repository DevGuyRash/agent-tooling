"""Verify the finished page at phone, desktop, zoomed and paper widths."""
from __future__ import annotations

import json

from test_browser import BrowserCase, CRAMPED, OVERFLOW, crowded_trial, kinds_trial
from visual_harness import EXAMPLES, REPORT, run_python, told_spec

# Public styling contract for authors who use their own blocks with the bundled theme.
CUSTOM_LABELS = """
const labels = document.createElement("section");
document.querySelector("[data-av-report]").append(labels);
for (let i = 0; i < 8; i++) {
  const sample = document.createElement("span");
  sample.textContent = "Alternative " + (i + 1);
  sample.className = "av-on-fill";
  sample.style.setProperty("--fill", "var(--av-arm-" + i + ")");
  sample.style.backgroundColor = "var(--fill)";
  labels.append(sample);
}
for (const theme of ["light", "dark"]) {
  document.documentElement.dataset.theme = theme;
  const backgrounds = new Set([...labels.children].map(el => getComputedStyle(el).backgroundColor));
  if (backgrounds.size !== 8 || backgrounds.has("rgba(0, 0, 0, 0)"))
    throw Error("A custom block lost its eight arm colors in " + theme);
}
"""

# Text that reads below WCAG's minimum against what is drawn behind it (4.5:1, or 3:1 for text of 24 px, or 18.66 px
# bold), in each theme, with folded detail opened. What is behind a text is its own background and its ancestors',
# each weakened by its opacity, down to the first opaque one; text on a background image, text with a halo, and text
# drawn over a sibling's fill are not measured. "low" names each failing kind once, with its colors and ratio.
CONTRAST = """
const canvas = document.createElement("canvas");
canvas.width = canvas.height = 1;
const paint = canvas.getContext("2d", { willReadFrequently: true });
const rgba = css => { paint.clearRect(0, 0, 1, 1); paint.fillStyle = css; paint.fillRect(0, 0, 1, 1); const d = paint.getImageData(0, 0, 1, 1).data; return [d[0], d[1], d[2], d[3] / 255]; };
const lum = c => c.slice(0, 3).map(v => (v /= 255) <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4).reduce((s, v, i) => s + v * [0.2126, 0.7152, 0.0722][i], 0);
const ratio = (a, b) => { const [hi, lo] = [lum(a), lum(b)].sort((p, q) => q - p); return (hi + 0.05) / (lo + 0.05); };
const hex = c => "#" + c.slice(0, 3).map(v => Math.round(v).toString(16).padStart(2, "0")).join("");
const still = document.createElement("style");
still.textContent = "*, *::before, *::after { transition: none !important; animation: none !important; }";
document.head.append(still);
for (const d of document.querySelectorAll("details")) d.open = true;
const shown = e => { const r = e.getBoundingClientRect(); if (r.width <= 1 || r.height <= 1) return false; for (let x = e; x; x = x.parentElement) { const cs = getComputedStyle(x); if (cs.display === "none" || cs.visibility === "hidden") return false; } return true; };
const faded = new Map();
const opacity = e => { if (!e) return 1; if (!faded.has(e)) faded.set(e, parseFloat(getComputedStyle(e).opacity) * opacity(e.parentElement)); return faded.get(e); };
const ground = e => {
  const layers = [];
  for (let x = e; x; x = x.parentElement) {
    const s = getComputedStyle(x);
    if (s.backgroundImage !== "none") return null;
    const c = rgba(s.backgroundColor), a = c[3] * opacity(x);
    if (a > 0) { layers.push([c, a]); if (a >= 0.999) break; }
  }
  return layers.reduceRight((under, [c, a]) => under.map((v, k) => c[k] * a + v * (1 - a)), [255, 255, 255]);
};
const out = {};
for (const theme of ["light", "dark"]) {
  document.documentElement.dataset.theme = theme;
  faded.clear();
  const low = new Map(); let measured = 0;
  for (const e of document.querySelectorAll("body *")) {
    if (!(e instanceof HTMLElement) || e.closest("svg, .av-sr, .av-lens, [hidden], dialog:not([open]), :disabled, [aria-disabled='true']")) continue;
    if (![...e.childNodes].some(n => n.nodeType === 3 && n.textContent.trim())) continue;
    const s = getComputedStyle(e);
    if (s.textShadow !== "none" || !shown(e)) continue;
    const text = rgba(s.color), alpha = text[3] * opacity(e), under = ground(e);
    if (!alpha || !under) continue;
    const seen = under.map((v, k) => text[k] * alpha + v * (1 - alpha)), px = parseFloat(s.fontSize);
    const need = px >= 24 || (parseInt(s.fontWeight, 10) >= 700 && px >= 18.66) ? 3 : 4.5, r = ratio(seen, under);
    measured++;
    if (r < need) { const key = `${String(e.className).split(" ")[0] || e.tagName.toLowerCase()} ${hex(seen)} on ${hex(under)} at ${r.toFixed(2)}:1`; if (!low.has(key)) low.set(key, `${key}, "${e.textContent.trim().slice(0, 30)}"`); }
  }
  out[theme] = { measured, low: [...low.values()].slice(0, 12) };
}
return out;
"""

MEASURE = r"""
const violations = [];
const sample = [...document.querySelectorAll('[data-av-report] :is(.av-prose, .av-prose p, .av-prose li, [data-av-msg] p)')];
let measured = 0;
for (const e of sample) {
  if (!e.getClientRects().length || e.closest('[hidden], .av-sr') || e.innerText.length < 80) continue;
  if (e.querySelector('p, li, table')) continue;
  const range = document.createRange();
  range.selectNodeContents(e);
  const lines = new Map();
  for (const r of range.getClientRects()) {
    if (!r.width) continue;
    const y = Math.round(r.top);
    const entry = lines.get(y) || [r.left, r.right];
    lines.set(y, [Math.min(r.left, entry[0]), Math.max(r.right, entry[1])]);
  }
  if (!lines.size) continue;
  measured++;
  const width = Math.max(...[...lines.values()].map(([a,b]) => b-a));
  const style = getComputedStyle(e), size = parseFloat(style.fontSize);
  const canvas = document.createElement('canvas').getContext('2d');
  canvas.font = style.fontWeight + " " + style.fontSize + " " + style.fontFamily;
  const unit = canvas.measureText(e.innerText).width / e.innerText.length;
  if (width > 100 * unit || (width < 200 && lines.size > 3) || parseFloat(style.lineHeight) < 1.25 * size) {
    violations.push([e.innerText.slice(0,48), Math.round(width), Math.round(width / unit), style.lineHeight]);
  }
}
return {measured, violations:violations.slice(0,6)};
"""


# Waiting inside the page: a frame at a time, until a condition holds or four seconds pass.
WAIT = r"""
const frame = () => new Promise(requestAnimationFrame);
const until = async (ready, what) => { const end = performance.now() + 4000; do { await frame(); const r = ready(); if (r) return r; } while (performance.now() < end); throw Error("Waiting for " + what); };
"""


class LayoutTest(BrowserCase):
    def test_the_entire_section_index_is_reachable_and_the_bar_does_not_cover_the_destination(self) -> None:
        # The long contents list needs a reachable last entry, even on a narrow screen after a resize.
        title = "Compare " + "final " * 16 + "allocations"
        spec = told_spec({"title": title, "kicker": title, "sections": [
            {"id": f"part{i}", "title": f"Section {i} in detail", "label": f"Section {i}",
             "blocks": [{"type": "text", "text": "Look at the runs for this particular group. " * 10}]}
            for i in range(1, 46)
        ]})
        script = """
await document.fonts.ready;
const frame = () => new Promise(requestAnimationFrame);
const resize = async size => {
  const changed = new Promise(r => addEventListener('resize', r, {once:true}));
  avDriveResize(size); await changed; await frame(); await frame();
};
const results = [];
const visible = el => el.getClientRects().length;
for (const [size, id] of [['', 'part44'], ['1480x600', 'part39'], ['390x800', 'part41']]) {
  if (size) await resize(size);
  const list = document.querySelector('[data-av-rail]');
  const menu = document.querySelector('button[aria-label=Sections]');
  const menuOpen = !visible(list);
  if (menuOpen) { menu.click(); await frame(); }
  const a = [...document.querySelectorAll('a[href="#' + id + '"]')].find(el => el.closest('ol') && visible(el));
  if (!a) throw Error("Unreachable section " + id);
  a.focus();
  await frame();
  const box = a.getBoundingClientRect();
  const click = document.elementFromPoint(box.left + box.width/2, box.top + box.height/2);
  const reached = click && a.contains(click);
  a.click();
  const start = performance.now();
  let previous = scrollY, settled = 0;
  while (performance.now()-start < 3000) {
    await frame();
    settled = previous === scrollY ? settled+1 : 0;
    if (settled >= 4 && performance.now()-start >= 100) break;
    previous = scrollY;
  }
  const dest = document.getElementById(id);
  const bar = document.querySelector('[data-av-topbar]').getBoundingClientRect();
  const top = dest.getBoundingClientRect().top;
  const current = list.querySelector('a[aria-current]');
  const b = current?.getBoundingClientRect(), bounds = list.getBoundingClientRect();
  results.push({reached, hash:location.hash, focused:dest.contains(document.activeElement), top, bar:bar.bottom,
      below:top >= bar.bottom-2 && (top <= bar.bottom+100 || (top < innerHeight && innerHeight+scrollY >= document.documentElement.scrollHeight-1)),
      current:menuOpen || (current?.hash === '#'+id && b.top >= bounds.top-1 && b.bottom <= bounds.bottom+1),
      closed:!document.querySelector(':popover-open'), spill:document.documentElement.scrollWidth-innerWidth});
}
return [document.querySelector('h1').innerText, results];
"""
        page = self.build("--spec", self.trial_file(spec))
        heading, states = self.drive(page, width=998, height=905, script=script)["result"]
        self.assertEqual(" ".join(heading.split()), title)
        for state, part in zip(states, [44, 39, 41]):
            with self.subTest(section=part):
                self.assertEqual(state["hash"], f"#part{part}")
                for field in ["reached", "focused", "below", "current", "closed"]:
                    self.assertTrue(state[field], state)
                self.assertLessEqual(state["spill"], 1)

    def test_zoom_and_unbroken_labels_preserve_the_reading_width_and_literal_values(self) -> None:
        title = "Which label " + "w" * 112
        name = "R" * 510
        link = "https://example.invalid/" + "x" * 174
        sentence = "Compare each measurement with the reading that preceded it. "
        spec = told_spec({"title": "Making a choice", "sections": [
            {"title": title, "blocks": [
                {"type": "text", "text": sentence * 12},
                {"type": "table", "columns": ["Name", "Power"], "rows": [[name, 71]]},
                {"type": "excerpts", "items": [{"text": "**한글 · 目印を探す · 🍋**\\n\\nأحمر · מטען · `17|19|03:14`"}]},
                {"type": "facts", "items": [{"label": "Visit", "value": link}]}
            ]}
        ]})
        page = self.build("--spec", self.trial_file(spec))
        for width in (360, 1360, 2560):
            with self.subTest(width=width):
                state = self.drive(page, width=width, script="""
const text = document.querySelector('[data-av-block=text] .av-prose--body');
const sample = () => ({size:parseFloat(getComputedStyle(text).fontSize), spill:document.documentElement.scrollWidth-innerWidth});
const standard = sample();
document.documentElement.style.fontSize = '125%';
await document.fonts.ready;
return [standard, sample(), document.body.innerText];
""")["result"]
                normal, large, body = state
                self.assertGreaterEqual(normal["size"], 16)
                self.assertGreaterEqual(large["size"], 20)
                self.assertLessEqual(normal["spill"], 1)
                self.assertLessEqual(large["spill"], 1)
                for content in [name, title, link, "أحمر", "מטען", "目印を探す", "한글", "17|19|03:14"]:
                    self.assertIn(content, body)

    def test_prose_keeps_a_readable_measure_on_wide_screens(self) -> None:
        for args in [
            ("--spec", EXAMPLES / "showcase-spec.json"),
            ("--trial", EXAMPLES / "fictional-trial.json", "--narrative", EXAMPLES / "fictional-narrative.json"),
            ("--collection", EXAMPLES / "collection.json"),
        ]:
            page = self.build(*args)
            for width in (1360, 2560):
                with self.subTest(page=args[0], width=width):
                    data = self.drive(page, width=width, script=MEASURE)["result"]
                    self.assertGreater(data["measured"], 0)
                    self.assertFalse(data["violations"], data)

    def test_a_wide_table_scrolls_locally_and_the_last_column_can_be_read(self) -> None:
        columns = ["Item", "From", "To", "Climb", "Distance", "Stops", "Next train"]
        values = ["Harbour loop", "Quay steps", "Lighthouse", "120 m", "6.2 km", "3", "09:41"]
        spec = told_spec({"title": "Walks", "sections": [{"title": "Legs", "blocks": [
            {"type": "table", "title": "Every leg", "columns": columns, "rows": [values]},
            {"type": "table", "title": "Stops", "columns": ["Walk", "Stops"], "rows": [["Ridge", "3"]]},
        ]}]})
        script = """
const resize = async size => {
  const done = new Promise(r => addEventListener("resize", r, {once:true}));
  avDriveResize(size);
  await done;
  await new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)));
};
const tables = [...document.querySelectorAll('[data-av-block=table] table')];
const state = () => tables.map(t => {
  const r = t.closest('[role=region]') || t.parentElement;
  const last = t.rows[1].cells[t.rows[1].cells.length-1];
  r.scrollLeft = r.scrollWidth;
  const b = r.getBoundingClientRect(), end = last.getBoundingClientRect();
  const result = {scrolls:r.scrollWidth > r.clientWidth+2, tab:r.tabIndex >= 0,
                  name:r.ariaLabel || r.getAttribute('aria-labelledby'), last:last.innerText,
                  visible:end.right <= b.right+1 && end.left >= b.left-1 && end.right <= innerWidth,
                  whole:document.documentElement.scrollWidth <= innerWidth+1};
  r.scrollLeft = 0;
  return result;
});
const phone = state(); await resize('1600x900'); const wide = state(); await resize('390x900');
return [phone,wide,state()];
"""
        page = self.build("--spec", self.trial_file(spec))
        result = self.drive(page, width=390, script=script, tab_to='[data-av-block=table] [role=region]')
        self.assertIsNotNone(result["tabs"])
        phone, wide, again = result["result"]
        self.assertEqual(again, phone)
        self.assertTrue(phone[0]["scrolls"])
        self.assertFalse(phone[1]["scrolls"])
        self.assertFalse(wide[0]["scrolls"])
        for view in [phone, wide]:
            self.assertEqual([item["last"] for item in view], ["09:41", "3"])
            for table in view:
                self.assertTrue(table["visible"] and table["whole"], table)
                if table["scrolls"]:
                    self.assertTrue(table["name"])
                self.assertEqual(table["scrolls"], table["tab"], table)

    def test_story_case_names_read_separately_from_their_ids(self) -> None:
        page = self.build("--trial", EXAMPLES / "fictional-trial.json", "--narrative", EXAMPLES / "fictional-narrative.json")
        for width in (390, 1320):
            with self.subTest(width=width):
                gaps = self.drive(page, width=width, script="""
await document.fonts.ready;
return [...document.querySelectorAll('.av-story-cases dt')].map(label => {
  const name = label.querySelector('.av-case-name'), id = label.querySelector('.av-case-id');
  const end = [...name.getClientRects()].at(-1), start = id.getClientRects()[0];
  return start.top >= end.bottom - 1 || start.left > end.right + 1;
});
""")["result"]
                self.assertEqual(gaps, [True] * 4)

    def test_switching_cases_keeps_the_following_evidence_in_place(self) -> None:
        page = self.build("--trial", EXAMPLES / "fictional-trial.json", "--narrative", EXAMPLES / "fictional-narrative.json")
        # 360 is measured while the embedded face is still loading, so the stage must be measured again once it lands.
        for width in (320, 360, 1280):
            with self.subTest(width=width):
                result = self.drive(page, width=width, reduced_motion=True, script="""
await document.fonts.ready;
const box = document.querySelector('[data-av-block=cases]');
const frames = [...document.querySelectorAll('[data-av-frame]')];
const following = frames[frames.indexOf(box) + 1];
const positions = [], cases = [];
for (const tab of box.querySelectorAll('[role=tab]')) {
  tab.click();
  await new Promise(done => requestAnimationFrame(() => requestAnimationFrame(done)));
  const open = [...box.querySelectorAll('[role=tabpanel]')].filter(el => el.getClientRects().length);
  if (open.length !== 1 || open[0].id !== tab.getAttribute("aria-controls"))
    throw Error("The chosen case did not open on its own");
  cases.push(open[0].dataset.case);
  positions.push(following.getBoundingClientRect().top + scrollY);
}
return {cases, shift: Math.max(...positions) - Math.min(...positions)};
""")["result"]
                self.assertCountEqual(result["cases"], ["label-a-photo", "summarize-minutes", "reply-to-complaint", "explain-a-chart"])
                self.assertLessEqual(result["shift"], 1)

    def test_a_control_and_its_expanded_evidence_leave_the_other_views_in_place(self) -> None:
        page = self.build("--trial", EXAMPLES / "fictional-trial.json", "--narrative", EXAMPLES / "fictional-narrative.json")
        for width in (390, 998):
            with self.subTest(width=width):
                result = self.drive(page, width=width, script="""
const button = document.querySelector('[data-av-block=ladder] [data-av-data]');
button.scrollIntoView({block:'center',behavior:'instant'});
button.focus();
const next = () => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)));
await next();
const frames = [...document.querySelectorAll('[data-av-frame]')];
const sample = () => frames.map(x => {const b = x.getBoundingClientRect(); return [b.x, b.y+scrollY, b.width, b.height]});
const a = sample(), y = scrollY;
button.click();
await next();
const b = sample();
const data = [...document.querySelectorAll('[role=dialog] table')].find(x => x.getClientRects().length);
if (!data) throw Error('The chart detail did not open');
const dialog = data.closest('[role=dialog]');
const content = data.innerText;
const rowCount = data.rows.length;
dialog.querySelector('[aria-label=Close]').click();
await next();
const c = sample();
return {frames:a.length, rows:rowCount, content,
        change:Math.max(...a.flatMap((row,i) => row.map((v,j) => Math.max(Math.abs(v-b[i][j]), Math.abs(v-c[i][j]))))),
        returned:document.activeElement === button, dy:scrollY-y};
""")["result"]
                self.assertGreater(result["frames"], 5)
                self.assertGreaterEqual(result["rows"], 5)
                self.assertIn("Checklist", result["content"])
                self.assertLessEqual(result["change"], 1)
                self.assertLessEqual(abs(result["dy"]), 1)
                self.assertTrue(result["returned"])

    def test_text_reads_against_what_is_drawn_behind_it_in_either_theme(self) -> None:
        # Line numbers in a diff, a share printed on a gray segment, a count in the fail color on its tint, a cost
        # chart's quadrant captions and a neutral note's label once read at 2.7 to 4.4:1. Every page kind is measured in
        # both themes, with a callout, a bar segment, a figure and a list entry in every tone besides.
        tones = ["pass", "fail", "warn", "invalid", "accent", "neutral"]
        every_tone = self.dir / "tones.json"
        every_tone.write_text(json.dumps(told_spec({"title": "Every tone", "sections": [{"title": "Tones", "blocks": [
            *({"type": "callout", "tone": t, "text": f"A callout in the {t} tone."} for t in [*tones, "note", "limit"]),
            {"type": "bars", "segments": [{"id": t, "label": t, "tone": t} for t in tones], "rows": [{"label": "Even", "values": dict.fromkeys(tones, 1)}]},
            {"type": "bars", "scale": "percent", "segments": [{"id": t, "label": t, "tone": t} for t in tones], "rows": [{"label": "Even", "values": dict.fromkeys(tones, 1)}]},
            {"type": "figures", "items": [{"value": i, "label": t, "tone": t} for i, t in enumerate(tones)]},
            {"type": "list", "items": [{"text": f"An entry in the {t} tone.", "tone": t} for t in tones]},
            {"type": "table", "title": "Recorded status", "columns": ["Outcome", "Recorded count"],
             "rows": [[t, {"value": i, "status": t}] for i, t in enumerate(tones)]},
        ]}]})), encoding="utf-8")
        # A collection whose one trial records a cost difference against its reference draws the cost chart.
        runs = [{"job": f"{case}__{arm}__r{repeat}", "scenario": case, "arm": arm, "repeat": repeat, "status": "ok", "valid": True, "passed": arm == "y" or repeat != 1,
                 "checks": {"reply_written": True}, "usage": {"cost_usd": 0.12 if arm == "y" else 0.1}} for case in ("c1", "c2") for arm in ("x", "y") for repeat in (1, 2, 3)]
        costed = self.dir / "costs.json"
        costed.write_text(json.dumps({"title": "Costs", "members": [{"id": "costed", "label": "Costed", "narrative": {"baseline": "x", "decision": {"verdict": "adopt", "headline": "Use y."}},
                                      "trial": {"name": "costed", "runs": runs, "baseline": "x", "pct_vs_baseline": {"y": {"cost_usd": {"median": 0.2, "mean": 0.2, "n_scenarios": 2}}}}}]}), encoding="utf-8")
        comparisons = EXAMPLES / "comparisons"
        pages = {
            "trial": (("--trial", EXAMPLES / "fictional-trial.json", "--narrative", EXAMPLES / "fictional-narrative.json"), (1440, 390)),
            "showcase": (("--spec", EXAMPLES / "showcase-spec.json"), (1440,)),
            "collection": (("--collection", EXAMPLES / "collection.json"), (1440,)),
            "costs": (("--collection", costed), (1440,)),
            "comparison": (("--data", comparisons / "game-design.json", "--narrative", comparisons / "game-design-narrative.json"), (1440,)),
            "every tone": (("--spec", every_tone), (1440,)),
        }
        for name, (args, widths) in pages.items():
            page = self.build(*args)
            if name == "costs":
                self.assertEqual(self.drive(page, width=1440, script='return document.querySelectorAll(".av-cx-cg-q").length;')["result"], 4, "the cost chart and its quadrant captions are drawn")
            for width in widths:
                out = self.drive(page, width=width, script=(CUSTOM_LABELS if name == "every tone" else "") + CONTRAST)["result"]
                for theme, seen in out.items():
                    with self.subTest(page=name, width=width, theme=theme):
                        self.assertGreater(seen["measured"], 100, "too little text measured to say anything")
                        self.assertEqual(seen["low"], [], "text below its contrast minimum")

    def test_a_printed_table_keeps_every_column_and_every_number_whole_on_a4(self) -> None:
        # Paper does not scroll, yet each text cell kept at least 12rem and no heading wrapped: printed on A4, a wide table
        # lost its last columns whole and a number was cut at the page's edge, 3,042 printing as "3,0".
        effort = ["low", "medium", "high"]
        setups = [f"{bird} {level}" for bird in ("Lark", "Wren", "Finch") for level in effort]
        spec = self.dir / "print.json"
        spec.write_text(json.dumps({"title": "What the pairings cost", "sections": [{"title": "Costs", "blocks": [
            {"type": "table", "title": "Each study, alone", "columns": ["Study", "Solo setup", "Effort", "Delivered", "Median time", "Input", "Cache read", "Cache written", "Output", "Reasoning"], "numeric": list(range(3, 10)),
             "rows": [[study, f"{bird} → {other}", level, "4/4", "8.4 s", "13,230", "6,880", "6,342", "3,042", "121,904"] for study in ("First", "Replay") for bird, other in (("Lark", "Wren"), ("Finch", "Lark")) for level in effort]},
            {"type": "table", "title": "Same task", "columns": ["Study", "Brief → worker", "Reply fit", "Both readers succeeded", "Median time", "Input", "Cache read", "Cache written", "Output", "Reasoning"], "numeric": list(range(2, 10)),
             "rows": [["First", "Finch → Lark", "4/4", "—", "5.5 s", "80,627", "13,056", "0", "374", "72"],
                      ["Style", "Lark → Wren Explanatory", "0/6", "6/6", "6.4 s", "18,479", "13,565", "4,902", "2,987", "465"]]},
            {"type": "table", "title": "Lead by worker", "columns": ["Lead ↓ · Worker →", *setups, "Delivered"], "numeric": list(range(1, 11)),
             "rows": [[lead, *(f"{(i * 7919 + j * 104729) % 90000 + 10000:,}" for j in range(9)), "36/36"] for i, lead in enumerate(setups)]},
            {"type": "table", "title": "What happened", "columns": ["Study", "Lead → worker", "What the lead did next", "Read", "Written"], "numeric": [3, 4],
             "rows": [["First", "Lark → Wren", "Asked the worker to check its sources again, then accepted the second reply after comparing both against the request.", "87,040", "13,056"]]},
            {"type": "matrix", "title": "Which setups held", "columns": [{"id": s, "label": s} for s in setups], "rows": [{"id": "r", "label": "Kept the request"}],
             "cells": [{"row": "r", "column": s, "status": "pass", "text": "held"} for s in setups]},
        ]}]}), encoding="utf-8")
        # 688 px is A4's printable width under the page's 14 mm margins (182 mm at 96 px to the inch).
        script = r"""
dispatchEvent(new Event("beforeprint"));
await new Promise(r => setTimeout(r, 150));
const page = innerWidth, out = { sideways: document.documentElement.scrollWidth - page, numbers:0, past: [], split: [] };
for (const cell of document.querySelectorAll("[data-av-report] :is(th, td)")) {
  const r = cell.getBoundingClientRect();
  if (!r.width || cell.closest(".av-sr, [hidden]")) continue;
  if (r.right > page + 0.5 || r.left < -0.5) out.past.push(cell.textContent.trim().slice(0, 30));
  // "Outpu" over "t" is hard to read even when the column fits.
  if (cell.matches("thead th") && /^(Study|Output|Input|Reasoning)$/.test(cell.textContent.trim())) {
    const word = document.createRange(); word.selectNodeContents(cell);
    if (new Set([...word.getClientRects()].filter(r => r.width).map(r => Math.round(r.top))).size > 1)
      out.split.push(cell.textContent.trim());
  }
  if (/^\d[\d,.:]*$/.test(cell.textContent.trim())) out.numbers++;
  else continue;
  // A number is one piece of text: drawn on more than one line, it was broken. (A column's heading may wrap.)
  const walk = document.createTreeWalker(cell, NodeFilter.SHOW_TEXT);
  for (let n = walk.nextNode(); n; n = walk.nextNode()) {
    if (!n.textContent.trim()) continue;
    const range = document.createRange(); range.selectNodeContents(n);
    if (new Set([...range.getClientRects()].map(x => Math.round(x.top))).size > 1) out.split.push(n.textContent.trim());
  }
}
return out;
"""
        pages = {
            "wide tables": ("--spec", spec),
            "showcase": ("--spec", EXAMPLES / "showcase-spec.json"),
            "trial": ("--trial", EXAMPLES / "fictional-trial.json", "--narrative", EXAMPLES / "fictional-narrative.json"),
        }
        for name, args in pages.items():
            out = self.drive(self.build(*args), width=688, media="print", script=script)["result"]
            with self.subTest(page=name):
                self.assertGreater(out["numbers"], 0)
                self.assertEqual(out["past"], [], "cells printed past the paper's edge")
                self.assertEqual(out["split"], [], "numbers or short column headings broken across lines")
                self.assertLessEqual(out["sideways"], 0, "the printed page is wider than the paper")

    def test_no_text_is_crushed_into_a_narrow_column(self) -> None:
        narrative = json.loads((EXAMPLES / "fictional-narrative.json").read_text(encoding="utf-8"))
        long = "Series A 17/17 against 17/17 (p = 1.00); Series B 29/29 against 25/29 (p = 0.11); mean seconds per run 153, 205 and 243"
        narrative["decision"]["checks"] = [{"label": "The checklist beats both copies by 15 points", "observed": long, "threshold": "at least 15 points on pooled runs", "met": True}] * 3
        path = self.dir / "narrative.json"
        path.write_text(json.dumps(narrative), encoding="utf-8")
        page = self.build("--trial", EXAMPLES / "fictional-trial.json", "--narrative", path)
        for width in (1440, 1024, 800):
            with self.subTest(width=width):
                self.assertEqual(self.drive(page, width=width, script=CRAMPED)["result"], [], "text crushed into a column under 200 px")
        # An observation ledger whose case labels are sentences and whose sources are long run paths: the labels
        # once stayed on one line and took the room, so each path wrapped to seven lines in a 144 px column.
        cases = {"recurring": "Starting a pass: a recurring stale instruction met during a feature task",
                 "first": "Restraint: the same stale instruction met for the first time"}
        observations = [{"alternative": alt, "case": case, "metric": "passed", "value": (i + j) % 2 == 0, "unit": f"r{i}",
                         "note": "The agent edited the build file to add an alias for the old target name.",
                         "source": f"/home/someone/.cache/agent-trials/heal-any-final2-auto-{alt}/runs/heal-autolaunch-{case}__{alt}__r{i}"}
                        for j, alt in enumerate(("current", "revised")) for case in cases for i in range(1, 4)]
        comparison = {"title": "Ledger widths", "alternatives": [{"id": "current", "label": "Main's text"}, {"id": "revised", "label": "Revised text"}],
                      "cases": [{"id": k, "label": v} for k, v in cases.items()],
                      "metrics": [{"id": "passed", "label": "Passed (checks and cross-family judge)", "kind": "binary", "better": "higher"}],
                      "observations": observations}
        data = self.dir / "ledger.json"
        data.write_text(json.dumps(comparison), encoding="utf-8")
        ledger = self.build("--data", data)
        for width in (1440, 1024):
            with self.subTest(ledger=width):
                self.assertEqual(self.drive(ledger, width=width, script=CRAMPED)["result"], [], "a ledger cell crushed into a column under 200 px")
        # Six arms with long names in the checks table: the check-name column once kept 44% of the width however many
        # arms shared the rest, so at 1440 px each arm's name wrapped to five lines in a 71 px column. (At 1024 px the
        # six names and the check names share under 900 px, and a name of four short lines is the table fitting.)
        names = ["No instructions (Series A)", "Policy line naming over-engineering (Series A)", "Both directions at equal standing (Series A)",
                 "No instructions (Series B)", "Policy line naming over-engineering (Series B)", "Both directions at equal standing (Series B)"]
        arms = [f"arm{i}" for i in range(len(names))]
        runs = [{"job": f"{case}__{arm}__r{r}", "scenario": case, "arm": arm, "repeat": r, "status": "ok", "passed": (i + r) % 3 != 0, "valid": True,
                 "checks": {"reply_written": True, "cites_the_source": (i + r) % 3 != 0}}
                for case in ("first", "second") for i, arm in enumerate(arms) for r in (1, 2)]
        wide = {"name": "wide", "plan": {"arms": {a: {"executor": "command", "model": "m"} for a in arms},
                                         "scenarios": [{"name": c, "prompt": "Reply.", "required": ["reply_written", "cites_the_source"]} for c in ("first", "second")]}, "runs": runs}
        (self.dir / "wide.json").write_text(json.dumps(wide), encoding="utf-8")
        (self.dir / "wide-narrative.json").write_text(json.dumps({"arms": [{"id": a, "label": n} for a, n in zip(arms, names)]}), encoding="utf-8")
        checks = self.build("--trial", self.dir / "wide.json", "--narrative", self.dir / "wide-narrative.json")
        for width in (1440, 1280):
            with self.subTest(checks=width):
                self.assertEqual(self.drive(checks, width=width, script=CRAMPED)["result"], [], "an arm's name crushed into a column under 200 px")
        glyphs = self.drive(checks, width=1440, script='return [...document.querySelectorAll("[data-av-block=checks] thead [data-arm] svg")].map(g => Math.round(g.getBoundingClientRect().width));')["result"]
        self.assertTrue(glyphs and all(w >= 10 for w in glyphs), f"each arm's glyph in the table head is drawn: {glyphs}")

    def test_phone_width_keeps_row_heads_in_their_cells_and_every_value_readable(self) -> None:
        # A check required in only some cases carries a chip such as "in 10 of 20 cases" in its pooled row head. At 320 px
        # the chip once ran into the first arm's cell; kept whole instead, "in 9999 of 10,000 cases" widened the sticky
        # name column until the 58 px left beside it could never show "9999/9999", however far the table scrolled. Every
        # checks table (pooled, by case, and the recorded measures) keeps each row head inside its cell, and each value
        # can be scrolled to sit in full beside the sticky column.
        def chips_trial(count: int, required_in: int, measures: bool) -> dict:
            cases = [f"c{i:05d}" for i in range(1, count + 1)]
            runs = []
            for i, case in enumerate(cases):
                for j, arm in enumerate(("a", "b")):
                    cites = (i + j) % 3 != 0 if measures else True
                    checks = {"reply_written": True, "cites_the_source": cites, "under_budget": (i + j) % 2 == 0} if measures else {"cites_the_source": True}
                    runs.append({"job": f"{case}__{arm}__r1", "scenario": case, "arm": arm, "repeat": 1, "status": "ok", "valid": True, "passed": cites or i >= required_in, "checks": checks})
            required = (lambda i: ["reply_written", "cites_the_source"] if i < required_in else ["reply_written"]) if measures else (lambda i: ["cites_the_source"] if i < required_in else [])
            return {"name": "chips", "plan": {"arms": {a: {"executor": "command", "model": "m"} for a in ("a", "b")},
                                              "scenarios": [{"name": c, "prompt": "Reply.", "required": required(i)} for i, c in enumerate(cases)]}, "runs": runs}
        for count, required in [(20, 10), (10_000, 9_999)]:
            trial = chips_trial(count, required, count == 20)
            variants = [{"type": "checks", "by": "check"}]
            if count == 20:
                variants.extend([{"type": "checks", "by": "case"}, {"type": "checks", "by": "check", "required": False}])
            spec = told_spec({"title": "Citations", "sections": [{"title": "Requirements", "blocks": variants}]}, trial=trial)
            path = self.dir / "checks.json"
            path.write_text(json.dumps(spec), encoding="utf-8")
            page = self.build("--trial", self.trial_file(trial), "--spec", path)
            with self.subTest(cases=count):
                state = self.drive(page, width=320, script="""
const tables = [...document.querySelectorAll('[data-av-block=checks] table')].filter(t => t.getClientRects().length);
const lost = [], heads = [];
let cells = 0;
for (const table of tables) {
  const wrap = table.parentElement;
  for (const row of table.rows) {
    const head = row.cells[0];
    if (row.cells.length < 2) continue;
    const sticky = getComputedStyle(head).position === 'sticky';
    const anchored = sticky ? head.offsetWidth : 0;
    const bounds = head.getBoundingClientRect();
    for (const el of head.children) {
      const r = el.getBoundingClientRect();
      if (r.right > bounds.right+1 || r.left < bounds.left-1) lost.push(head.innerText);
    }
    if (head.innerText.includes("cites_the_source"))
      heads.push([head.innerText, ...[...head.querySelectorAll('[data-av-tip]')].map(n => n.dataset.avTip)].join(" "));
    for (const cell of row.querySelectorAll('td')) {
      cells++;
      const range = document.createRange(); range.selectNodeContents(cell);
      const text = range.getBoundingClientRect();
      if (text.width > wrap.clientWidth-anchored+1) lost.push(cell.innerText);
    }
  }
}
return {views:tables.length,heads:heads.slice(0,2),cells,lost:lost.slice(0,5)};
""")["result"]
                self.assertEqual(state["views"], len(variants))
                self.assertGreaterEqual(state["cells"], 2)
                self.assertFalse(state["lost"], state["lost"])
                self.assertIn(f"{required} of {count}", state["heads"][0].replace(",", ""))

    def test_a_decision_on_runs_none_of_which_is_valid_says_so_beside_it_at_the_top(self) -> None:
        # A phone reader once saw "Adopt" at the top of a report whose only run was invalid; the first warning was far
        # below. The decision at the top carries the same warning as the verdict, on the first screen, with its link.
        story = {"background": "A library tries one fabric for its reading-room chairs.", "intent": "Decide whether to order the fabric again.",
                 "questions": ["Did the fabric hold up?"], "rule": "Order it again if its run passes.", "covers": "One invented run.", "notCovered": "Real chairs.",
                 "alternatives": {"a1": "The linen fabric."}, "cases": {"c1": "A week of daily use."}}
        narrative = self.dir / "narrative.json"
        narrative.write_text(json.dumps({"decision": {"verdict": "adopt", "headline": "Order **linen** again."}, "story": story,
                                         "readings": dict.fromkeys(("setup", "cases", "invalid", "runs"), "The only run timed out, so nothing was measured.")}), encoding="utf-8")
        run = {"job": "a1--c1--1", "scenario": "c1", "arm": "a1", "repeat": 1, "status": "timeout", "valid": False, "invalid_reason": "timeout", "passed": None, "checks": {}, "seconds": 1.5}
        trial = self.trial_file({"name": "small", "runs": [run]})
        checked = run_python(REPORT, "--trial", trial, "--narrative", narrative, "--check")
        self.assertEqual(checked.returncode, 0, checked.stderr)
        script = """
const decision = document.querySelector('[data-av-block=verdict]');
const note = decision.querySelector('[role=note].av-alert');
const link = note?.querySelector('a');
const b = note?.getBoundingClientRect();
return {stamp:decision.querySelector('[data-av-seal]').ariaLabel, words:note?.innerText || "",
        link:link && !!document.getElementById(link.hash.slice(1)),
        fits:!!b && b.bottom<=innerHeight && b.left>=0 && b.right<=innerWidth && note.scrollWidth<=note.clientWidth+1};
"""
        page = self.build("--trial", trial, "--narrative", narrative)
        for width in (320, 390):
            with self.subTest(width=width):
                state = self.drive(page, width=width, script=script)["result"]
                self.assertIn("adopt", state["stamp"].lower())
                self.assertIn("The only run is invalid", state["words"])
                self.assertTrue(state["link"])
                self.assertTrue(state["fits"])
        page = self.build("--trial", self.trial_file(kinds_trial(invalid=False)), "--narrative", narrative)
        self.assertFalse(self.drive(page, width=390, script=script)["result"]["words"])

    def test_every_run_record_fits_a_phone(self) -> None:
        page = self.build("--trial", EXAMPLES / "fictional-trial.json", "--narrative", EXAMPLES / "fictional-narrative.json")
        for width in (320, 390):
            with self.subTest(width=width):
                result = self.drive(page, width=width, script="""
const issues = [], runs = JSON.parse(document.getElementById('av-trial').textContent).runs;
for (let i = 0; i < runs.length; i++) {
  location.hash = "run-" + (i+1);
  const selector = '[role=dialog] [data-run="'+i+'"]';
  for (let k=0; k<6 && !document.querySelector(selector); k++) await new Promise(requestAnimationFrame);
  const row = document.querySelector(selector);
  if (!row?.getClientRects().length) throw Error("No record for run "+(i+1));
  const panel = row.closest('[role=dialog]');
  const bounds = panel.getBoundingClientRect();
  const spill = [...panel.querySelectorAll("*")].filter(el => {
    if (el.closest('[hidden],.av-sr') || !el.getClientRects().length) return false;
    for (let p=el.parentElement;p!==panel;p=p.parentElement)
      if (p.scrollWidth>p.clientWidth && /auto|scroll/.test(getComputedStyle(p).overflowX)) return false;
    const b = el.getBoundingClientRect();
    return b.left < bounds.left-1 || b.right > bounds.right+1;
  });
  if (spill.length || bounds.left < -1 || bounds.right > innerWidth+1 || panel.scrollWidth>panel.clientWidth+1)
    issues.push([i+1, spill.map(q => q.className || q.localName).slice(0,4)]);
}
return {count:runs.length, issues:issues.slice(0,4)};
""")["result"]
                self.assertEqual(result["count"], 96)
                self.assertFalse(result["issues"], result)

    def test_phone_width_never_scrolls_the_page_sideways(self) -> None:
        # At 320 px the ledger's outcome filter for a trial of hundreds of runs ("All 864", "Passed 564", "Failed 235",
        # "Invalid 65") once ran past the window's edge.
        crowded = self.dir / "crowded.json"
        crowded.write_text(json.dumps(crowded_trial()), encoding="utf-8")
        trial = EXAMPLES / "fictional-trial.json"
        optional = told_spec({"title": "Every run", "sections": [{"title": "Evidence", "blocks": [
            {"type": "plan"}, {"type": "tapestry"}, {"type": "cases"}
        ]}]}, trial=json.loads(trial.read_text(encoding="utf-8")))
        spec = self.dir / "grid.json"
        spec.write_text(json.dumps(optional), encoding="utf-8")
        reports = {
            "fictional": ("--trial", trial, "--narrative", EXAMPLES / "fictional-narrative.json"),
            "plan and grid": ("--trial", trial, "--spec", spec),
            "kinds": ("--trial", self.trial_file(kinds_trial(invalid=True))),
            "crowded": ("--trial", crowded),
            "showcase": ("--spec", EXAMPLES / "showcase-spec.json"),
            "collection": ("--collection", EXAMPLES / "collection.json"),
            **{name: ("--data", EXAMPLES / "comparisons" / f"{name}.json",
                      "--narrative", EXAMPLES / "comparisons" / f"{name}-narrative.json")
               for name in ("game-design", "research-directions")},
        }
        for name, args in reports.items():
            page = self.build(*args)
            for width in (320, 390):
                with self.subTest(report=name, width=width):
                    result = self.drive(page, width=width, script=OVERFLOW)["result"]
                    self.assertEqual(result["offenders"], [], f"content wider than a {width} px phone outside any scrolling container")
                    self.assertLessEqual(result["scrollWidth"], result["innerWidth"], f"the page scrolls sideways at {width} px")


    def test_phone_and_desktop_can_read_the_last_run_and_reach_search_by_keyboard(self) -> None:
        page = self.build("--trial", EXAMPLES / "fictional-trial.json", "--narrative", EXAMPLES / "fictional-narrative.json")
        script = """
const ledger = document.querySelector('[data-av-ledger]');
const shown = () => [...ledger.querySelectorAll('tr[data-av-run]')].filter(e => e.getClientRects().length > 0);
const more = ledger.querySelector('.av-ledger-more');
const initial = shown().length;
for(let i=0; i<8 && more?.getClientRects().length; i++) more.click();
const labels = shown().map(e => Number(e.dataset.avRun)+1);
return {initial, labels, more:!!more?.getClientRects().length};
"""
        for width in (390, 1360):
            with self.subTest(width=width):
                out = self.drive(page, width=width, script=script, tab_to='[data-av-ledger] input[type=search]', tab_via='a.av-skip[href="#runs"]')
                self.assertGreater(out["result"]["initial"], 0)
                self.assertEqual(out["result"]["labels"], list(range(1, 97)))
                self.assertFalse(out["result"]["more"])
                self.assertIsNotNone(out["tabs"])
                self.assertIn(out["via"], [1, 2], "a direct route to the ledger must be available at the top")
                self.assertLess(out["tabs"], 15, "too many Tab presses to reach the run ledger")

    def test_how_to_read_opens_beside_its_button_on_desktop_and_phone(self) -> None:
        page = self.build("--trial", EXAMPLES / "fictional-trial.json", "--narrative", EXAMPLES / "fictional-narrative.json")
        script = WAIT + """
const place = async (button, where) => {
  button.scrollIntoView({block: where, behavior: "instant"});
  await frame();
  button.click();
  const note = await until(() => document.querySelector(".av-how:popover-open"), "the note");
  await frame();
  const b = button.getBoundingClientRect(), r = note.getBoundingClientRect();
  const below = r.top >= b.bottom;
  const out = {inside: r.left >= 0 && r.top >= 0 && r.right <= innerWidth && r.bottom <= innerHeight, side: below ? "below" : "above",
    gap: Math.round(below ? r.top - b.bottom : b.top - r.bottom), rightEdge: Math.round(r.right - b.right), margins: [Math.round(r.left), Math.round(innerWidth - r.right)]};
  note.hidePopover();
  await frame();
  return out;
};
const button = [...document.querySelectorAll("[data-av-how]")].filter(b => b.getClientRects().length)[2];
return {top: await place(button, "start"), middle: await place(button, "center"), bottom: await place(button, "end")};
"""
        for width, height in ((1440, 900), (521, 730), (390, 844)):
            out = self.drive(page, width=width, height=height, script=script)["result"]
            for where, note in out.items():
                with self.subTest(width=width, button=where):
                    self.assertTrue(note["inside"], note)
                    self.assertEqual(note["gap"], 8, note)
                    if where == "bottom":
                        self.assertEqual(note["side"], "above", note)
                    if width == 1440:
                        self.assertEqual(note["rightEdge"], 0, "the note lines up with its button")
                    elif width == 390:
                        self.assertEqual(note["margins"], [16, 16], "the note spans the phone's width")
                    else:
                        left, right = note["margins"]
                        self.assertAlmostEqual(left, right, delta=1, msg="neither side of the button has room")
            self.assertEqual(out["top"]["side"], "below")

    def test_case_check_headings_wrap_whole_and_counts_stay_beside_their_meters(self) -> None:
        page = self.build("--trial", EXAMPLES / "fictional-trial.json", "--narrative", EXAMPLES / "fictional-narrative.json")
        for width in (1440, 390):
            with self.subTest(width=width):
                out = self.drive(page, width=width, script=WAIT + """
const title = [...document.querySelectorAll(".av-dim-title")].find(t => t.textContent.includes("Checks over valid runs") && t.getClientRects().length);
const table = title.parentElement.querySelector("table");
table.scrollIntoView({block: "center", behavior: "instant"});
await frame();
const heads = [...table.tHead.rows[0].cells].filter(th => th.querySelector(".av-arm-label"));
const cut = heads.filter(th => { const l = th.querySelector(".av-arm-label"); return l.scrollWidth > l.clientWidth || l.getBoundingClientRect().right > th.getBoundingClientRect().right + 0.5; }).map(th => th.innerText);
const counts = [...table.tBodies[0].querySelectorAll("td")].filter(td => td.querySelector(".av-meter"));
const apart = counts.filter(td => { const m = td.querySelector(".av-meter").getBoundingClientRect(), k = td.querySelector(".av-kn").getBoundingClientRect(); return Math.abs(m.top + m.bottom - k.top - k.bottom) / 2 > 4; }).length;
return {heads: heads.length, cut, counts: counts.length, apart};
""")["result"]
                self.assertEqual(out["heads"], 4)
                self.assertEqual(out["cut"], [], "a setup's name is cut off in its heading")
                self.assertGreater(out["counts"], 0)
                self.assertEqual(out["apart"], 0, "a count wrapped away from its meter")

    def test_the_data_behind_a_wide_view_opens_wide_enough_to_read_without_scrolling(self) -> None:
        page = self.build("--trial", EXAMPLES / "fictional-trial.json", "--narrative", EXAMPLES / "fictional-narrative.json")
        out = self.drive(page, width=1440, script=WAIT + """
const out = [];
for (const button of [...document.querySelectorAll("[data-av-data]")].filter(b => b.getClientRects().length)) {
  button.scrollIntoView({block: "center", behavior: "instant"});
  button.click();
  const wrap = await until(() => document.querySelector(".av-insp.is-open .av-insp-data .av-table-wrap"), "the data");
  await frame();
  const sheet = wrap.closest(".av-insp-sheet").getBoundingClientRect();
  out.push({scrolls: wrap.scrollWidth > wrap.clientWidth + 1, width: Math.round(sheet.width), left: Math.round(sheet.left), right: Math.round(innerWidth - sheet.right)});
  document.querySelector(".av-insp.is-open [data-av-insp-close]").click();
  await until(() => !document.querySelector(".av-insp.is-open"), "the sheet to close");
}
return out;
""")["result"]
        self.assertTrue(any(sheet["width"] > 700 for sheet in out), out)
        for sheet in out:
            with self.subTest(sheet=sheet):
                self.assertLessEqual(sheet["width"], 1200)
                self.assertTrue(not sheet["scrolls"] or sheet["width"] == 1200, "the sheet scrolls a table it had room to show")

    def test_eight_headline_figures_with_a_told_one_fill_two_even_rows(self) -> None:
        items = [{"label": f"Figure {i + 1}", "value": i + 1} for i in range(8)]
        items[1]["note"] = "A note long enough to read as a sentence, which earns the figure a wider column."
        spec = told_spec({"title": "Figures", "sections": [{"title": "At a glance", "blocks": [{"type": "figures", "title": "Eight figures", "items": items}]}]})
        page = self.build("--spec", self.trial_file(spec))
        for width in (1440, 1024):
            with self.subTest(width=width):
                rows = self.drive(page, width=width, script=WAIT + """
const figs = [...document.querySelectorAll(".av-figs")][0];
figs.scrollIntoView({block: "center", behavior: "instant"});
await frame();
const rows = {};
for (const f of figs.children) rows[f.offsetTop] = (rows[f.offsetTop] || 0) + 1;
return Object.values(rows);
""")["result"]
                self.assertEqual(rows, [4, 4], "the eighth figure is left alone on a row")

    def test_ordinal_values_in_each_case_lane_span_the_whole_track(self) -> None:
        page = self.build("--data", EXAMPLES / "comparisons/game-design.json", "--narrative", EXAMPLES / "comparisons/game-design-narrative.json")
        shares = self.drive(page, width=1440, reduced_motion=True, script="""
const bars = [...document.querySelectorAll(".av-track--lanes .av-ordbar--lane")].filter(b => b.getClientRects().length);
return bars.map(b => Math.round(100 * b.getBoundingClientRect().width / b.closest(".av-track").getBoundingClientRect().width));
""")["result"]
        self.assertGreater(len(shares), 0)
        self.assertEqual(set(shares), {100}, "an ordinal bar in a case lane is drawn narrower than its track")
