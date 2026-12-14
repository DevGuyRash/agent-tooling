"""Read the numbers, positions and explanations in the assembled offline charts."""
from __future__ import annotations

import csv
import json

from test_browser import BrowserCase
from visual_harness import EXAMPLES

COMPARISONS = EXAMPLES / "comparisons"
TRIAL = EXAMPLES / "fictional-trial.json"
NARRATIVE = EXAMPLES / "fictional-narrative.json"
SHOWCASE = EXAMPLES / "showcase-spec.json"

CHARTS = r"""
const $ = (sel, root = document) => root.querySelector(sel);
const all = (sel, root = document) => [...root.querySelectorAll(sel)];
const box = el => el.getBoundingClientRect();
const visible = el => !!el && box(el).width > 0 && box(el).height > 0 &&
    el.checkVisibility({opacityProperty:true, visibilityProperty:true});
const centre = el => box(el).left + box(el).width / 2;
const targetAt = (mark, dense = false) => {
  const r = box(mark);
  for (const [dx,dy] of [[0,0],[-.35,0],[.35,0],[0,-.35],[0,.35]]) {
    const el = document.elementFromPoint(centre(mark)+dx*r.width,r.top+(.5+dy)*r.height);
    if (el && (mark.contains(el) || (dense && el.closest(".av-cdot")))) return el;
  }
};
const frames = () => new Promise(done => requestAnimationFrame(() => requestAnimationFrame(done)));
const resize = async (w, h) => {
  if (w === innerWidth && h === innerHeight) return;
  const changed = new Promise(done => addEventListener("resize", done, {once:true}));
  avDriveResize(w + "x" + h);
  await changed;
  await frames();
  if (w !== innerWidth || h !== innerHeight) throw Error("Resize failed");
};
const visit = async el => {
  el.scrollIntoView({block:"center", behavior:"instant"});
  await frames();
  // IntersectionObserver can start the chart's entrance after both frames have run.
  const chart = el.closest("[data-av-motion] [data-av-reveal]");
  const deadline = performance.now() + 5000;
  while (chart && !chart.classList.contains("is-in")) {
    if (performance.now() > deadline) throw Error("Chart did not enter the viewport: " + chart.className);
    await frames();
  }
  await Promise.allSettled((chart || el).getAnimations({subtree:true})
    .filter(a => isFinite(a.effect.getComputedTiming().endTime)).map(a => a.finished));
};
// Read the printed scale. The two edge labels turn inwards; other ticks are centred.
const ticks = chart => all(".av-tick", chart).filter(visible).map(t => ({
  x: t.matches(".is-start") ? box(t).left : t.matches(".is-end") ? box(t).right : centre(t),
  v: parseFloat(t.innerText.replace("−","-")) * (/k$/i.test(t.innerText) ? 1000 : 1)
}));
const plot = chart => {
  const ts = ticks(chart), a = ts[0], b = ts.at(-1);
  if (!(b?.v > a?.v && b.x > a.x)) throw Error("No readable scale: " + chart.innerText.slice(0,100));
  return x => a.v + (x - a.x) / (b.x - a.x) * (b.v - a.v);
};
"""

INTERACT = CHARTS + r"""
const hit = mark => {
  const el = targetAt(mark);
  if (!el) throw Error("Cannot point to " + mark.outerHTML.slice(0,140));
  return el;
};
const pointer = (target, type, pointerType="mouse") => target.dispatchEvent(
  new PointerEvent(type, {bubbles:true,pointerType,clientX:centre(target),clientY:box(target).top+box(target).height/2}));
const key = key => document.activeElement.dispatchEvent(new KeyboardEvent("keydown",{key,bubbles:true,cancelable:true}));
const tap = mark => {
  const target = hit(mark);
  for (const type of ["pointerover","pointerdown","pointerup","pointerout","click"]) pointer(target,type,"touch");
};
const lens = () => all(".av-lens").find(el=>visible(el) && Number(getComputedStyle(el).opacity)>.95);
const read = async () => {
  for (let i=0; i<60 && !lens(); ++i) await new Promise(requestAnimationFrame);
  const el = lens();
  if (!el) throw Error("No explanation appeared, focus on " + (document.activeElement.ariaLabel || document.activeElement.tagName));
  const r = box(el);
  if (r.left<0 || r.top<0 || r.right>innerWidth || r.bottom>innerHeight) throw Error("Explanation outside window");
  return el.innerText;
};
const dismissed = async () => {
  await frames();
  await Promise.allSettled(all(".av-lens").flatMap(el=>el.getAnimations().map(a=>a.finished)));
  return !all(".av-lens").some(visible);
};
const showTip = async mark => {
  await visit(mark);
  const target = hit(mark);
  pointer(target,"pointerover");
  return {target, text:await read()};
};
const hover = async mark => {
  const {target, text} = await showTip(mark);
  pointer(target,"pointerout");
  if (!await dismissed()) throw Error("Explanation remains after leaving " + text);
  return text;
};
"""


AUDIT = CHARTS + r"""
const audit = () => {
  const errors = new Set(), charts = all(".av-chart, .av-pw-rate").filter(visible);
  const bad = (el, why) => errors.add(el.closest("[data-av-frame]")?.dataset.avLabel + ": " + why);
  for (const chart of charts) {
    const tracks = all(".av-track", chart).filter(visible);
    if (!tracks.length) bad(chart, "no tracks");
    if (chart.querySelector(".av-track--ord")) {
      if (!all(".av-ordseg",chart).some(visible)) bad(chart, "no rating segments");
      continue;
    }
    const axis = $(".av-axis", chart), labels = all(".av-tick", chart).filter(visible);
    if (!visible(axis) || labels.length < 2) { bad(chart,"no readable axis"); continue; }
    for (const track of tracks) {
      if (Math.abs(box(track).left-box(axis).left)>1 || Math.abs(box(track).right-box(axis).right)>1)
        bad(track, "track does not span its axis");
    }
    for (const [i,t] of labels.entries()) {
      const prev = labels[i-1];
      if (prev && box(prev).right > box(t).left + 0.5 && box(prev).bottom > box(t).top && box(prev).top < box(t).bottom)
        bad(chart, "overlapping ticks " + prev.innerText + " and " + t.innerText);
    }
  }
  for (const label of all(".av-chart .av-arm-label,.av-chart .av-case,.av-tick,.av-rate-sub,.av-tr-x,.av-seg-part b,.av-tug b").filter(visible)) {
    if (label.scrollWidth > label.clientWidth + 1 && ["hidden","clip"].includes(getComputedStyle(label).overflowX))
      bad(label,"clipped " + label.innerText);
    for (const text of label.childNodes) {
      if (text.nodeType !== Node.TEXT_NODE) continue;
      for (const match of text.data.matchAll(/[A-Za-z]{4,}/g)) {
        const range = document.createRange();
        range.setStart(text,match.index);
        range.setEnd(text,match.index+match[0].length);
        if (new Set([...range.getClientRects()].map(r=>Math.round(r.top))).size>1) bad(label,"broken word " + match[0]);
      }
    }
  }
  // Dense observations may overlap. A pointer must still reach an observation, not a summary above them.
  for (const kind of [".av-rd", ".av-cdot", ".av-cmed", ".av-tr-pt", ".av-ordseg", ".av-tug > span", ".av-seg-part"]) {
    for (const mark of all(kind).filter(visible).slice(0,12)) {
      if (!mark.dataset.avTip?.trim()) { bad(mark, kind + " has no explanation"); break; }
      mark.scrollIntoView({block:"center",behavior:"instant"});
      if (!targetAt(mark, kind === ".av-cdot")) { bad(mark,"unreachable " + mark.dataset.avTip); break; }
    }
  }
  return {errors:[...errors].slice(0,10), charts:charts.length,
    lanes:all(".av-metric--lanes .av-track:not(.av-track--ord)").filter(visible).length,
    marks:all(".av-est,.av-cdot,.av-tr-pt,.av-ordseg").filter(visible).length};
};
const results = {};
for (const w of [390,1024,1920]) {
  await resize(w,900);
  // The reader reveals the marks as their charts enter the viewport. Let each chart draw before measuring it.
  for (const chart of all(".av-bars, .av-chart, .av-pw-rate, .av-trend").filter(visible)) await visit(chart);
  results[w] = audit();
}
return results;
"""


class ChartTest(BrowserCase):
    def comparison(self, name):
        data = ("--csv", COMPARISONS / "commute.csv") if name == "commute" else ("--data", COMPARISONS / f"{name}.json")
        return self.build(*data, "--narrative", COMPARISONS / f"{name}-narrative.json")

    def test_axes_align_with_their_rows_and_labels_are_readable(self) -> None:
        for kind in ("trial", "general", "sandwich", "research-directions", "ad-campaign", "game-design", "commute"):
            with self.subTest(page=kind):
                if kind == "trial":
                    page = self.build("--trial", TRIAL, "--narrative", NARRATIVE)
                elif kind == "general":
                    page = self.build("--spec", SHOWCASE)
                else:
                    page = self.comparison(kind)
                results = self.drive(page, width=390, script=AUDIT)["result"]
                for width in ("390", "1024", "1920"):
                    with self.subTest(width=width):
                        result = results[width]
                        self.assertGreater(result["charts"], 0)
                        self.assertGreater(result["marks"], 0)
                        if kind == "research-directions":
                            self.assertGreater(result["lanes"], 0, "no per-case values")
                        self.assertEqual(result["errors"], [])

    def test_bars_keep_their_labels_totals_and_relative_lengths(self) -> None:
        segments = [{"id": "kept", "label": "Kept", "tone": "pass"}, {"id": "lost", "label": "Lost", "tone": "fail"}]
        boats = [("North", 18, 4), ("South", 9, None), ("A harbour with a long name on the east side", 120, 37), ("West", 40, 0)]
        durations = [{"id": "short", "label": "Under an hour", "tone": "accent"}, {"id": "long", "label": "An hour or more", "tone": "neutral"}]

        def bars(scale, parts, values):
            return {"type": "bars", "scale": scale, "segments": parts, "rows": [
                {"label": name, "values": {parts[0]["id"]: a, parts[1]["id"]: b}} for name, a, b in values]}

        blocks = [
            bars("count", segments, boats), bars("percent", segments, boats),
            bars("percent", durations, [("units", 2, 3), ("tenths", 0.2, 0.3), ("thousandths", 0.002, 0.003)]),
            bars("count", durations, [("whole", 0.2, 0.3), ("half", 0.1, 0.15)]),
        ]
        path = self.dir / "bars.json"
        path.write_text(json.dumps({"title": "Boats", "sections": [{"title": "Landings", "blocks": blocks}]}), encoding="utf-8")
        script = CHARTS + """
const result = {};
for (const w of [320,390,560,1440]) {
  await resize(w,900);
  result[w] = [];
  for (const chart of all(".av-bars")) {
    await visit(chart);
    const rows = all(".av-brow", chart);
    result[w].push(rows.map((row,i) => {
      const track = box($(".av-brow-bar", row)), parts = all(".av-seg-part", row).filter(visible);
      const label = $(".av-brow-label", row), next = rows[i+1] && $(".av-brow-label", rows[i+1]);
      const value = $(".av-brow-value",row).innerText;
      return {name:label.innerText, value, total:parseFloat(value), track:track.width, left:track.left,
        grouped:track.bottom > box(label).top && (!next || track.bottom <= box(next).top+1),
        widths:parts.map(p=>box(p).width), labels:parts.map(p=>p.innerText.trim())};
    }));
  }
}
return result;
"""
        results = self.drive(self.build("--spec", path), width=320, script=script)["result"]
        # The longest count row fills its track. Shares always fill it, including totals well below one.
        expected = [([22, 9, 157, 40], 157), ([22, 9, 157, 40], None), ([5, 0.5, 0.005], None), ([0.5, 0.25], 0.5)]
        for width in ("320", "390", "560", "1440"):
            self.assertEqual(len(results[width]), len(expected))
            detached = []
            for i, (totals, maximum) in enumerate(expected):
                rows = results[width][i]
                self.assertEqual(len(rows), len(totals))
                for row, total, source in zip(rows, totals, blocks[i]["rows"]):
                    with self.subTest(width=width, chart=i, row=source["label"]):
                        self.assertEqual(row["name"], source["label"])
                        self.assertEqual(row["total"], total)
                        if source["label"] == "South":
                            self.assertIn("not recorded", row["value"].lower())
                        self.assertGreater(row["track"], 0)
                        self.assertAlmostEqual(row["track"], rows[0]["track"], delta=1)
                        self.assertAlmostEqual(row["left"], rows[0]["left"], delta=1)
                        self.assertAlmostEqual(sum(row["widths"]), row["track"] * total / (maximum or total), delta=1)
                        if i >= 2:
                            self.assertEqual(len(row["widths"]), 2)
                            self.assertAlmostEqual(row["widths"][0] / sum(row["widths"]), 0.4, delta=0.01)
                        if i == 2:
                            self.assertEqual(row["labels"], ["40%", "60%"])
                        if not row["grouped"]:
                            detached.append(row["name"])
            with self.subTest(width=width):
                self.assertEqual(detached, [], "another label separates the bar from its name")

    def test_pair_counts_and_win_rate_use_the_right_denominators(self) -> None:
        page = self.build("--trial", TRIAL, "--narrative", NARRATIVE)
        script = CHARTS + """
const result = {};
for (const w of [320,390,560,1440]) {
  await resize(w,900);
  const pairs = $(".av-pw"), rate = $(".av-pw-rate",pairs);
  const bars = all(".av-tug",pairs).map(b => ({width:box(b).width, parts:[...b.children].filter(visible).map(p=>box(p).width)}));
  result[w] = {bars, rate:plot(rate)(centre($(".av-est",rate))), counts:$(".av-pw-counts",pairs).innerText};
}
return result;
"""
        results = self.drive(page, width=320, script=script)["result"]
        # Overall, then each case. The two inconsistent decisions aren't ties or wins.
        parts = [[12, 4, 2, 4], [4, 1, 1], [2, 1, 1], [5, 1], [1, 2, 1, 2]]
        for width in ("320", "390", "560", "1440"):
            with self.subTest(width=width):
                chart = results[width]
                self.assertIn("22 pairs", chart["counts"])
                self.assertAlmostEqual(chart["rate"], 75, delta=0.2)  # 12 wins out of 16 decisive pairs
                bars = chart["bars"]
                self.assertEqual(len(bars), len(parts))
                for counts, bar in zip(parts, bars):
                    pixels = bar["parts"]
                    self.assertEqual(len(pixels), len(counts))
                    for count, length in zip(counts, pixels):
                        self.assertAlmostEqual(length / sum(pixels), count / sum(counts), delta=0.01)
                for pairs, bar in zip((6, 4, 6, 6), bars[1:]):
                    self.assertAlmostEqual(bar["width"], bars[1]["width"] * pairs / 6, delta=1)

    def test_cost_positions_match_every_valid_run(self) -> None:
        page = self.build("--trial", TRIAL, "--narrative", NARRATIVE)
        script = CHARTS + """
const result = {};
for (const w of [320,390,560,1440]) {
  await resize(w,900);
  result[w] = all(".av-costchart").map(chart => {
    const value = plot(chart);
    return all(".av-cdot",chart).filter(visible).map(dot => [Number(dot.dataset.avRun),value(centre(dot))]);
  });
}
return result;
"""
        runs = json.loads(TRIAL.read_text(encoding="utf-8"))["runs"]
        valid = {i: r for i, r in enumerate(runs) if r["valid"]}
        results = self.drive(page, width=320, script=script)["result"]
        for width in ("320", "390", "560", "1440"):
            with self.subTest(width=width):
                self.assertEqual(len(results[width]), 3)
                for field, dots in zip(("output_tokens", "input_tokens", "seconds"), results[width]):
                    self.assertCountEqual([i for i, _ in dots], valid.keys(), field)
                    for i, drawn in dots:
                        expected = valid[i]["seconds"] if field == "seconds" else valid[i]["usage"][field]
                        self.assertAlmostEqual(drawn, expected, delta=0.02 if field == "seconds" else 1, msg=f"{field}, run {i+1}")

    def test_net_share_axis_covers_the_estimate_and_stays_within_a_hundred_points(self) -> None:
        result = self.drive(self.comparison("sandwich"), width=1440, script=CHARTS + """
const chart = all(".av-contrast").find(c=>/decisive/i.test(c.parentElement.innerText));
return {ticks:ticks(chart).map(t=>t.v), estimate:plot(chart)(centre($(".av-est",chart))), label:$(".av-dval",chart).innerText};
""")["result"]
        self.assertGreaterEqual(min(result["ticks"]), -100)
        self.assertIn(0, result["ticks"])
        self.assertEqual(max(result["ticks"]), 100)
        self.assertIn("+100", result["label"])
        self.assertAlmostEqual(result["estimate"], 100, delta=0.2)

    def test_trend_points_match_their_stages_and_rates_without_assuming_passes(self) -> None:
        # The showcase author calls the measure a pass rate. Give the same counts a different meaning.
        spec = json.loads(SHOWCASE.read_text(encoding="utf-8"))
        trend = next(b for s in spec["sections"] for b in s["blocks"] if b["type"] == "trend")
        trend.update(title="Share of return visits", read={"says": "Each round measures visits."})
        path = self.dir / "visits.json"
        path.write_text(json.dumps(spec), encoding="utf-8")
        result = self.drive(self.build("--spec", path), width=1440, script=CHARTS + """
const chart = $(".av-trend");
await visit(chart);
const stages = all(".av-tr-x",chart).filter(visible);
const grid = all(".av-tr-gl",chart).filter(g=>visible($("span",g)));
const y = n => box(grid.find(g=>parseFloat(g.innerText)===n)).top;
const points = all(".av-tr-pt",chart).filter(visible).map(p=>{
  const r=box(p), stage=stages.find(t=>Math.abs(centre(t)-centre(p))<2);
  return [stage?.innerText, (r.top+r.height/2-y(0))/(y(100)-y(0))];
});
return {points, text:chart.closest("[data-av-frame]").innerText};
""")["result"]
        self.assertNotIn("pass rate", result["text"].lower())
        self.assertEqual(len(result["points"]), 8)
        for (stage, value), point in zip(result["points"], (p for s in trend["series"] for p in s["points"])):
            self.assertEqual(stage, point["stage"])
            self.assertAlmostEqual(value, point["k"] / point["n"], delta=0.005)

    def test_commute_marks_show_actual_trips_and_exclude_the_cancelled_bus(self) -> None:
        with (COMPARISONS / "commute.csv").open(encoding="utf-8", newline="") as f:
            expected = {}
            for row in csv.DictReader(f):
                if row["metric"] == "minutes" and row["valid"] != "false":
                    expected.setdefault(row["alternative"], []).append(float(row["value"]))
        result = self.drive(self.comparison("commute"), width=1440, script=INTERACT + """
const chart = $(".av-strip").closest(".av-chart");
await visit(chart);
const value = plot(chart);
const rows = all(".av-lrow[data-arm]",chart).map(row=>[row.dataset.arm,
  all(".av-strip",row).filter(visible).map(m=>value(centre(m))).sort((a,b)=>a-b)]);
const bus = all('[data-arm="Bus 14"] .av-strip',chart).filter(visible).sort((a,b)=>centre(b)-centre(a));
return {rows, tip:bus.length ? await hover(bus[0]) : ""};
""")["result"]
        self.assertCountEqual([name for name, _ in result["rows"]], expected.keys())
        for name, values in result["rows"]:
            with self.subTest(alternative=name):
                self.assertEqual(len(values), len(expected[name]))
                for drawn, minutes in zip(values, sorted(expected[name])):
                    self.assertAlmostEqual(drawn, minutes, delta=0.08)
        self.assertIn("44.1", result["tip"], "hovering the longest bus trip should give its own value")

    def test_hovering_a_difference_identifies_the_case_and_its_interval(self) -> None:
        page = self.build("--trial", TRIAL, "--narrative", NARRATIVE)
        tip = self.drive(page, width=1440, script=INTERACT + """
const row = all('[data-arm="current-copy"][data-av-runs]').find(x=>x.innerText.includes("Alt text for a photo"));
return await hover($(".av-est",row));
""")["result"]
        # Current copy passed 2/6 on this case vs 4/6 for current guidance.
        self.assertIn("-33", tip.replace("−", "-"))
        self.assertIn("95%", tip)
        self.assertIn("Alt text for a photo", tip)
        self.assertIn("Current guidance", tip)

    def test_keyboard_explains_the_selected_run_and_updates_on_arrow_keys(self) -> None:
        page = self.build("--trial", TRIAL, "--narrative", NARRATIVE)
        out = self.drive(page, width=1440, tab_to='.av-cdot[data-av-run="0"]', script=INTERACT + """
const dot = $('.av-cdot[data-av-run="0"]');
await visit(dot);
dot.focus();
const first = await read();
key("ArrowRight");
const next = await read(), run = document.activeElement.dataset.avRun;
key("Home");
document.activeElement.blur();
return {first,next,run,blurred:await dismissed()};
""")
        self.assertIsNotNone(out["tabs"], "Tab never reaches the first cost mark")
        info = out["result"]
        self.assertTrue(info["blurred"])
        self.assertIn("Alt text for a photo", info["first"])
        self.assertIn("passed", info["first"].lower())
        self.assertIn("125", info["first"])
        self.assertEqual(info["run"], "4")
        self.assertIn("repeat 2", info["next"].lower())
        self.assertIn("failed", info["next"].lower())
        self.assertIn("213", info["next"])

    def test_a_segment_explanation_opens_on_tap_and_can_be_dismissed(self) -> None:
        result = self.drive(self.build("--spec", SHOWCASE), width=390, height=420, script=INTERACT + """
const chart = $(".av-bars");
await visit(chart);
const segment = $(".av-seg-part", chart);
const open = async () => { tap(segment); return await read(); };
const text = await open();
key("Escape");
const escape = await dismissed();
await open();
tap($(".av-brow-label",chart));
const outside = await dismissed();
await open();
window.scrollTo({top:0,behavior:"instant"});
const scroll = await dismissed();
return {text,escape,outside,scroll,away:box(segment).top>innerHeight};
""")["result"]
        for value in ("passed", "14", "58%"):
            self.assertIn(value, result["text"].lower())
        for field in ("escape", "outside", "away", "scroll"):
            self.assertTrue(result[field], field)

    def test_explanations_fit_the_window_and_can_reopen_after_resize(self) -> None:
        result = self.drive(self.build("--spec", SHOWCASE), width=390, height=420, script=INTERACT + """
const mark = $(".av-seg-part");
const {target, text} = await showTip(mark);
await resize(390,30);
const hidden = await dismissed();
pointer(target,"pointerout");
await resize(390,420);
return {text,hidden,again:await hover(mark)};
""")["result"]
        self.assertIn("58%", result["text"])
        self.assertTrue(result["hidden"], "the explanation is stranded outside the window")
        self.assertEqual(result["again"], result["text"])

    def test_a_long_judgment_reached_from_a_run_remains_readable_after_resize(self) -> None:
        trial = json.loads(TRIAL.read_text(encoding="utf-8"))
        reason = "The reply names the harbour, the light and the mood, and invents nothing the photograph does not show. " * 60 + "End of the judgment."
        trial["runs"][0]["judge"]["reason"] = reason
        page = self.build("--trial", self.trial_file(trial), "--narrative", NARRATIVE)
        result = self.drive(page, width=1440, height=420, script=INTERACT + """
const run = $('.av-rd[data-av-run="0"]');
const summary = await hover(run);
tap(run);
const dialog = $('[role="dialog"] [data-run="0"]').closest('[role="dialog"]');
await visit(dialog);
const open = $("[data-av-msg-open]",dialog);
await visit(open);
tap(open);
const full = $(".av-msg-plain",dialog);
const check = () => {
  const end = document.createRange();
  end.selectNodeContents(full);
  const line = [...end.getClientRects()].at(-1);
  return line.top>=0 && line.bottom<=innerHeight && line.right<=innerWidth && line.left>=0 &&
    full.contains(document.elementFromPoint(line.left+2,line.top+line.height/2));
};
const before = check(), readable = [];
for (const [w,h] of [[1440,420],[390,260],[390,420]]) {
  await resize(w,h);
  full.scrollIntoView({block:"end",behavior:"instant"});
  await frames();
  readable.push(check());
}
// An explanation on the inspector's own scrolling surface must go when its target scrolls away.
const copy = $("[data-av-copy]",dialog);
const {target} = await showTip(copy);
full.scrollIntoView({block:"end",behavior:"instant"});
const gone = await dismissed();
return {summary,before,readable,text:full.innerText,gone,away:box(target).bottom<box(dialog).top};
""")["result"]
        with self.subTest(action="hover"):
            self.assertIn("passed", result["summary"].lower())
            self.assertIn("Alt text for a photo", result["summary"])
        self.assertEqual(result["text"], reason)
        self.assertFalse(result["before"], "the long judgment already fit")
        self.assertEqual(result["readable"], [True, True, True])
        with self.subTest(action="scroll"):
            self.assertTrue(result["away"])
            self.assertTrue(result["gone"], "explanation remained after scrolling the target out of the inspector")
