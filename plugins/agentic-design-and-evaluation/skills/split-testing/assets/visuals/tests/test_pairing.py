"""Pin evidence, open two views together, and send the link to a reader with no previous state."""
from __future__ import annotations

import json
from pathlib import Path

from test_browser import BrowserCase
from test_collection import write_collection
from visual_harness import EXAMPLES, told_spec


PAIR = r"""
const visible = el => el.getClientRects().length > 0 && getComputedStyle(el).visibility === "visible";
const pick = sel => [...document.querySelectorAll(sel)].find(visible);
const until = async sel => {
  for (let i = 0; i < 240; i++) {
    await new Promise(requestAnimationFrame);
    const el = pick(sel);
    if (el) return el;
  }
  throw Error("No visible " + sel + " at " + location.hash);
};
const read = async () => {
  const link = await until('a[href*="pair/"]');
  const dialog = link.closest('[role="dialog"]');
  const parts = [...dialog.querySelectorAll('[data-av-frame]')].filter(visible);
  return {
    link: link.hash,
    panes: parts.map(el => [el.dataset.avBlock, el.innerText]),
    active: dialog.contains(document.activeElement),
    repeated: [...dialog.querySelectorAll('[id]')].filter(el =>
      document.querySelectorAll("#" + CSS.escape(el.id)).length > 1).map(el => el.id),
    width: document.documentElement.scrollWidth - innerWidth
  };
};
"""


class PairingTest(BrowserCase):
    def check_pair(self, result: dict) -> None:
        self.assertTrue(result["active"], result)
        self.assertFalse(result["repeated"])
        self.assertLessEqual(result["width"], 1)
        self.assertEqual([p[0] for p in result["panes"]], ["excerpts", "table"])
        first, second = (p[1] for p in result["panes"])
        self.assertIn("Plum and cocoa", first)
        self.assertNotIn("21 of 24", first)
        self.assertIn("21 of 24", second)
        self.assertNotIn("Plum and cocoa", second)

    def test_the_pin_on_a_leading_summary_can_actually_be_clicked(self) -> None:
        page = self.build("--collection", EXAMPLES / "collection.json")
        for width in (360, 1280):
            with self.subTest(width=width):
                result = self.drive(page, width=width, script=PAIR + """
const summary = await until('[data-av-frame][data-av-block=figures]');
const pin = summary.querySelector('[data-av-pin]');
pin.scrollIntoView({block:'center', behavior:'instant'});
await new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)));
const rect = pin.getBoundingClientRect();
const target = document.elementFromPoint(rect.left + rect.width/2, rect.top + rect.height/2);
if (!target || !pin.contains(target)) return {covered: target && target.outerHTML.slice(0, 120)};
target.dispatchEvent(new MouseEvent("click", {bubbles:true, cancelable:true}));
return {chosen:pin.getAttribute("aria-pressed")};
""")["result"]
                self.assertEqual(result, {"chosen": "true"})

    def matching_ids_page(self) -> Path:
        # Same title, section, view id, and rendered position. Only the containing report identifies the view.
        members = []
        for member, title, view in [
            ("bags", "Blind tasting", {"type": "excerpts", "items": [{"source": "Print proof", "text": "**Plum and cocoa**"}]}),
            ("shelf", "Shelf test", {"type": "table", "columns": ["Label", "Picks"], "rows": [["Flavor first", "21 of 24"]]}),
        ]:
            spec = told_spec({"title": title, "sections": [
                {"title": "Study", "blocks": [{"id": "result", "title": "Evidence", **view}]}
            ]})
            filename = member + ".json"
            (self.dir / filename).write_text(json.dumps(spec), encoding="utf-8")
            members.append({"id": member, "spec": filename})
        path = write_collection(self.dir, members=members, themes=[], pairs=[])
        return self.build("--collection", path)

    def test_forward_keeps_the_link_when_back_is_still_drawing_its_member(self) -> None:
        result = self.drive(self.matching_ids_page(), width=1280, fragment="#report/bags", script=PAIR + """
const saved = '#pair/bags~result/shelf~result';
location.hash = saved;
await until('a[href*="pair/"]');
await until('a[href="#report/bags"]');
const transition = document.startViewTransition;
let release, pending;
// Hold just the browser's update callback so Forward can arrive before Back paints.
const paused = new Promise(ready => {
  document.startViewTransition = function (update) {
    document.startViewTransition = transition;
    pending = transition.call(this, async () => {
      await new Promise(resume => {release = resume; ready()});
      return update();
    });
    return pending;
  };
});
history.back();
await paused;
const changed = new Promise(done => addEventListener('hashchange', done, {once:true}));
history.forward();
await changed;
release();
await pending.finished;
const state = await read();
return {state, address:location.hash};
""")["result"]
        self.check_pair(result["state"])
        self.assertEqual(result["address"], result["state"]["link"])

    def test_a_pair_survives_a_fresh_open_with_the_same_view_id_in_two_reports(self) -> None:
        page = self.matching_ids_page()
        pair = self.drive(page, width=1280, script=PAIR + """
for (const report of ['bags', 'shelf']) {
  (await until('a[href="#report/' + report + '"]')).click();
  const pin = await until('[data-av-reader-host] [data-av-pin]');
  pin.click();
  if (pin.getAttribute('aria-pressed') !== 'true') throw Error('Pin did not stay selected');
  (await until('[data-av-reader-back]')).click();
  await until('a[href="#report/bags"]');
}
const button = await until('[data-av-jux]');
button.focus();
button.click();
const state = await read();
(await until('[data-av-jux-close]')).click();
return {state, returned: button === document.activeElement && !pick('[role="dialog"]')};
""")["result"]
        self.check_pair(pair["state"])
        self.assertTrue(pair["returned"])
        reopened = self.drive(page, width=390, fragment=pair["state"]["link"], reduced_motion=True, script=PAIR + """
const state = await read();
const dialog = pick('[role="dialog"]');
const moving = el => el.getAnimations().filter(a =>
  a.playState !== 'finished' && a.effect.getComputedTiming().endTime > 17);
const effects = [dialog.parentElement, dialog, ...dialog.querySelectorAll('*')].flatMap(moving);
return {...state, reduced: matchMedia('(prefers-reduced-motion: reduce)').matches,
  moving:effects.map(a => a.animationName || a.transitionProperty || a.playState)};
""")["result"]
        self.check_pair(reopened)
        self.assertTrue(reopened["reduced"])
        self.assertEqual(reopened["moving"], [], "the comparison should appear without an entrance animation")
        self.assertEqual(reopened["link"], pair["state"]["link"])

        # A link pasted over a member's address must survive that member leaving the screen.
        warm = self.drive(page, width=998, fragment="#report/bags", reduced_motion=True, script=PAIR + """
await until('[data-av-reader-host="report/bags"] [data-av-frame]');
location.hash = """ + json.dumps(pair["state"]["link"]) + """;
const link = await until('a[href*="pair/"]');
await new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)));
const state = await read();
const other = [...link.closest('[role=dialog]').querySelectorAll('[data-av-jux-open]')][1];
other.click();
const source = await until('[data-av-reader-host="report/shelf"] table');
return {state, selected: source.innerText, hash:location.hash};
""")["result"]
        self.check_pair(warm["state"])
        self.assertIn("21 of 24", warm["selected"])
        self.assertEqual(warm["hash"], "#report/shelf/result")

    def test_two_views_of_the_same_kind_can_be_replaced_and_unpinned(self) -> None:
        spec = told_spec({"title": "Proofs", "sections": [{"title": "Outputs", "blocks": [
            {"type": "text", "title": "Label", "text": s} for s in ["Cedar", "Maple", "Apple"]
        ]}]})
        page = self.build("--spec", self.trial_file(spec))
        actual = self.drive(page, width=998, script=PAIR + """
const pins = [...document.querySelectorAll('[data-av-pin]')].filter(visible);
const selected = () => pins.map(b => b.getAttribute('aria-pressed') === "true");
pins[0].click();
pins[1].click();
const first = selected();
pins[2].click();
const next = selected();
(await until('[data-av-jux]')).click();
const contents = await read();
(await until('[data-av-jux-close]')).click();
pins[1].click();
return {first, next, contents, remaining: selected(), offered: !!pick('[data-av-jux]')};
""")["result"]
        self.assertEqual(actual["first"], [True, True, False])
        self.assertEqual(actual["next"], [False, True, True])
        self.assertEqual(actual["remaining"], [False, False, True])
        self.assertFalse(actual["offered"])
        panes = actual["contents"]["panes"]
        self.assertEqual(len(panes), 2)
        self.assertIn("Maple", panes[0][1])
        self.assertIn("Apple", panes[1][1])
        self.assertNotIn("Cedar", repr(panes))

    def test_resizing_and_exchanging_views_keeps_their_contents_and_link_in_order(self) -> None:
        page = self.build("--trial", EXAMPLES / "fictional-trial.json", "--narrative", EXAMPLES / "fictional-narrative.json")
        result = self.drive(page, width=1312, reduced_motion=True, script=PAIR + """
for (const kind of ['cases', 'cost']) (await until('[data-av-block=' + kind + '] [data-av-pin]')).click();
(await until('[data-av-jux]')).click();
const divider = await until('[role=dialog] [role=separator]');
divider.focus();
const before = await read();
const panes = () => [...divider.closest('[role=dialog]').querySelectorAll('.av-jux-pane')];
const overflow = new Set(), widths = [];
for (const key of ['Home', 'Enter', 'ArrowRight', 'ArrowRight', 'End', 'Enter']) {
  divider.dispatchEvent(new KeyboardEvent('keydown', {key, bubbles:true, cancelable:true}));
  await new Promise(requestAnimationFrame);
  widths.push(panes()[0].clientWidth);
  for (const p of panes())
    if (p.scrollWidth > p.clientWidth + 2) overflow.add(p.querySelector('[data-av-frame]').dataset.avBlock);
}
(await until('[data-av-jux-swap]')).click();
const after = await read();
return {before, after, widths, overflow: [...overflow]};
""")["result"]
        before, after = result["before"], result["after"]
        self.assertEqual([row[0] for row in before["panes"]], ["cases", "cost"])
        self.assertEqual(before["panes"][::-1], after["panes"])
        self.assertEqual(after["link"].split("/"), ["#pair", *reversed(before["link"].split("/")[1:])])
        positions = result["widths"]
        self.assertLess(positions[0], positions[1])
        self.assertGreater(positions[4], positions[3])
        self.assertGreater(positions[3], positions[1])
        self.assertEqual(positions[1], positions[5])
        self.assertEqual(result["overflow"], [], "a pane must not require sideways scrolling to see the rest of its chart")

    def test_case_evidence_opened_from_a_pair_can_be_read_to_the_last_column(self) -> None:
        page = self.build("--collection", EXAMPLES / "collection.json")
        result = self.drive(page, width=390, height=844, reduced_motion=True, script=PAIR + """
for (const kind of ['figures','reports']) (await until('[data-av-block='+kind+'] [data-av-pin]')).click();
(await until('[data-av-jux]')).click();
const cases = await until('[role=dialog] [data-av-block=reports] button[popovertarget]');
cases.scrollIntoView({block:'center', behavior:'instant'});
cases.click();
const sheet = await until('[role=dialog]:popover-open');
const scroll = sheet.querySelector('[role=region]');
scroll.focus();
const active = document.activeElement === scroll;
const last = scroll.querySelector('tbody tr td:last-child');
const before = last.getBoundingClientRect().right;
scroll.scrollLeft = scroll.scrollWidth;
await new Promise(requestAnimationFrame);
const edge = scroll.getBoundingClientRect().right;
const hit = last.getBoundingClientRect();
const reachable = last.contains(document.elementFromPoint(hit.right - 5, hit.top + hit.height / 2));
const rows = scroll.querySelectorAll('tbody tr').length;
sheet.querySelector('button[aria-label=Close]').click();
return {active, rows, before, edge, right:hit.right, reachable, closed:!sheet.matches(':popover-open')};
""")["result"]
        self.assertEqual(result["rows"], 4)
        self.assertTrue(result["active"], "the evidence must accept keyboard focus")
        self.assertGreater(result["before"], result["edge"])
        self.assertLessEqual(result["right"], result["edge"] + 1)
        self.assertTrue(result["reachable"])
        self.assertTrue(result["closed"])

    def test_only_operable_controls_are_offered_beside_the_other_report(self) -> None:
        page = self.build("--collection", EXAMPLES / "collection.json")
        result = self.drive(page, width=1280, reduced_motion=True, script=PAIR + """
for (const [id, kind] of [['reply-guidance','ledger'], ['sandwich','observations']]) {
  (await until('a[href="#report/' + id + '"]')).click();
  const view = await until('[data-av-reader-host] [data-av-block="' + kind + '"]');
  view.querySelector('[data-av-pin]').click();
  (await until('[data-av-reader-back]')).click();
  await until('a[href="#report/reply-guidance"]');
}
(await until('[data-av-jux]')).click();
const link = await until('a[href*="pair/"]');
const pair = link.closest('[role=dialog]');
const ledger = pair.querySelector('[data-av-ledger]');
const observations = pair.querySelector('[data-av-block=observations]');
const shown = view => [...view.querySelectorAll('tbody tr')].filter(visible);
const before = [shown(ledger).length, shown(observations).length];
const inertSearch = [];
for (const view of [ledger, observations]) {
  const edit = view.querySelector('input[type=search]:enabled:not([readonly])');
  if (edit && visible(edit)) {
    const enter = async value => {
      edit.value = value;
      edit.dispatchEvent(new Event('input',{bubbles:true}));
      await new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)));
    };
    await enter('There are no such jobs in this study');
    if (shown(view).length) inertSearch.push(edit.placeholder);
    await enter('');
  }
}
shown(ledger)[0].click();
const run = await until('[role=dialog] article[data-run]');
return {before, inertSearch, run: run.innerText, hash:location.hash};
""")["result"]
        self.assertTrue(all(result["before"]), result)
        self.assertEqual(result["hash"], "#report/reply-guidance/run-1")
        self.assertIn("Names the scene, the light and the mood without inventing detail.", result["run"])
        self.assertEqual(result["inertSearch"], [])
