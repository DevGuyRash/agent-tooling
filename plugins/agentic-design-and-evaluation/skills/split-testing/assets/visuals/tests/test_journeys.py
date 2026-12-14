"""Exercise the generated file without rewriting it or importing any reader internals."""
from __future__ import annotations

import csv
import json
from urllib.parse import quote, urlencode

from test_browser import BrowserCase, HOSTILE, kinds_trial
from visual_harness import EXAMPLES, told_spec, write_hostile_fixtures


ACTIONS = r"""
const $ = sel => document.querySelector(sel);
const all = sel => [...document.querySelectorAll(sel)];
const shown = el => el && el.getClientRects().length && getComputedStyle(el).visibility !== 'hidden';
const key = (el, key) => el.dispatchEvent(new KeyboardEvent('keydown', {key, bubbles:true, cancelable:true}));
const waitFor = async (check, message) => {
  for (let i = 0; i < 180; i++) {
    if (check()) return;
    await new Promise(requestAnimationFrame);
  }
  throw Error(message + " at " + location.hash);
};
const rows = () => all('[data-av-ledger] tbody tr[data-av-run]').filter(shown);
const numbers = () => rows().map(row => Number(row.dataset.avRun) + 1);
const record = () => all('[role="dialog"] [data-run]').find(shown);
const search = $('[data-av-ledger] input[type="search"]');
const type = (input, text) => { input.value = text; input.dispatchEvent(new Event('input', {bubbles:true})); };
const count = () => $('[data-av-ledger-count]').innerText;
"""


class ReaderJourneysTest(BrowserCase):
    def run_trial(self, script, *, fragment="", data=None, **opts):
        if data is None:
            data = kinds_trial(invalid=True)
        page = self.build("--trial", self.trial_file(data))
        return self.drive(page, width=1360, script=ACTIONS + script, fragment=fragment, **opts)["result"]

    def test_trial_report_mounts_and_section_links_reach_their_targets(self) -> None:
        files = write_hostile_fixtures(self.dir / "fixtures")
        page = self.build("--trial", files["trial"], "--narrative", files["narrative"])
        result = self.drive(page, width=1360, script=ACTIONS + """
const shell = $('[data-av-mounted] [data-av-ready]');
return {
  mounted: !!shell,
  targets: all('[data-av-toc]').map(a => a.hash.slice(1)),
  sections: all('[data-av-section]').map(e => e.id),
  missed: all('[data-av-section]').filter(s => !s.querySelector('a[href="#'+CSS.escape(s.id)+'"]')).map(s => s.id),
  broken: !!$('.av-block-error,x-hostile'), literal: document.body.innerText.includes('<x-hostile')
};
""")["result"]
        self.assertTrue(result["mounted"])
        self.assertFalse(result["broken"])
        self.assertTrue(result["literal"])
        self.assertIn("verdict", result["sections"])
        self.assertIn("runs", result["sections"])
        self.assertIn("runs", result["targets"])
        self.assertFalse(set(result["targets"]) - set(result["sections"]))
        self.assertFalse(result["missed"])

    def test_showcase_draws_its_diagram(self) -> None:
        page = self.build("--spec", EXAMPLES / "showcase-spec.json")
        state = self.drive(page, width=1280, script=ACTIONS + """
await waitFor(() => $('[data-av-mermaid]')?.dataset.avMermaidState === 'ready', 'The diagram did not finish drawing');
const figure = $('[data-av-mermaid]');
return [figure.dataset.avMermaidState, !!shown(figure.querySelector('[data-av-mermaid-scene]')), !!$('.av-block-error')];
""")["result"]
        self.assertEqual(state, ["ready", True, False])

    def test_run_link_opens_and_the_address_follows_the_reader(self) -> None:
        result = self.run_trial("""
await waitFor(record, 'No run opened');
const dialog = record().closest('[role=dialog]');
const first = {run:record().dataset.run, text:dialog.innerText, hash:location.hash,
  focus:dialog.contains(document.activeElement),
  link:[...dialog.querySelectorAll('a,button')].some(e => /link/i.test(e.ariaLabel || e.innerText) && shown(e))};
const next = dialog.querySelector('[aria-label="Next"]');
next.focus();
key(next, 'ArrowRight');
await waitFor(() => record()?.dataset.run === '1', 'ArrowRight did not advance');
await waitFor(() => all('[aria-live]').some(e => /Run 2 of 12/i.test(e.textContent)), 'The next run was not announced');
const second = {hash:location.hash, focused:document.activeElement === next};
key(next, 'Escape');
await waitFor(() => !record() && !location.hash, 'A closed record retained its address');
return {first, second};
""", fragment="#run-1")
        first = result["first"]
        self.assertEqual(first["run"], "0")
        for text in ["run 1 of 12", "budget", "within_budget", "pricing-down"]:
            self.assertIn(text, first["text"].lower())
        self.assertTrue(first["focus"])
        self.assertTrue(first["link"])
        self.assertEqual(first["hash"], "#run-1")
        self.assertEqual(result["second"], {"hash": "#run-2", "focused": True})

    def test_section_link_lands_at_once_and_takes_focus(self) -> None:
        result = self.run_trial("""
const section = document.getElementById('runs');
return {
  focused:section.contains(document.activeElement),
  y:scrollY, top:section.getBoundingClientRect().top,
  header:$('[data-av-topbar]').getBoundingClientRect().bottom
};
""", fragment="#runs")
        self.assertTrue(result["focused"])
        self.assertGreater(result["y"], 0)
        self.assertGreaterEqual(result["top"], result["header"] - 2)
        self.assertLess(result["top"], 160)

    def test_filter_link_restores_the_selection_and_decodes_search_once(self) -> None:
        data = kinds_trial(invalid=True)
        words = "R&D + café 75% %2B?"
        run = next(r for r in data["runs"] if r["scenario"] == "reply" and r["passed"])
        run["judge"]["reason"] = words
        for outcome, query, number in [("fail", "budget", 1), ("pass", words, 7)]:
            with self.subTest(query=query):
                params = urlencode({"outcome": outcome, "q": query})
                result = self.run_trial("""
const selected = all('[data-av-filter-o][aria-pressed=true]').map(b => b.dataset.avFilterO);
const found = {numbers:numbers(), text:search.value, count:count(), selected};
if (rows().length === 1) {
  rows()[0].click();
  await waitFor(record, 'The filtered run did not open');
  found.detail = record().innerText;
}
return found;
""", fragment=f"#r%75ns?{params}", data=data)
                self.assertEqual(result["text"], query)
                self.assertEqual(result["selected"], [outcome])
                self.assertEqual(result["numbers"], [number])
                self.assertEqual(result["count"], "1 of 12 runs")
                self.assertIn(query, result["detail"])

    def test_legacy_run_job_link_keeps_an_encoded_question_mark_in_the_id(self) -> None:
        data = kinds_trial(invalid=True)
        job = "budget + café ? %2B"
        data["runs"][0]["job"] = job
        result = self.run_trial("""
await waitFor(record, 'The escaped job did not open');
return [record().dataset.run, location.hash];
""", fragment=f"#run-{quote(job, safe='')}", data=data)
        self.assertEqual(result, ["0", "#run-1"])

    def test_ledger_filters_count_and_clear_including_empty_matches(self) -> None:
        result = self.run_trial("""
const fail = $('[data-av-filter-o=fail]');
const clear = () => all('[data-av-ledger] button').find(el => /clear|reset/i.test(el.ariaLabel || el.innerText) && shown(el));
const first = {n:rows().length, disabled:$('[data-av-filter-o=invalid]').disabled, clear:!!clear()};
fail.click();
const filtered = {runs:numbers(), count:count(), live:$('[data-av-ledger-count]').getAttribute('aria-live'), hash:location.hash};
type(search,'no such record');
await waitFor(() => !rows().length, 'The search did not filter the records');
const empty = $('[data-av-ledger-empty]');
const note = shown(empty) && empty.innerText;
if (!clear()) throw Error('No clear action for an empty selection');
clear().click();
await waitFor(() => rows().length === first.n,'The results did not return');
return {first, filtered, note, restored:[search.value, !shown(empty), location.hash]};
""", data=kinds_trial(invalid=False))
        self.assertEqual(result["first"], {"n": 12, "disabled": True, "clear": False})
        self.assertEqual(result["filtered"], {"runs": [1, 8], "count": "2 of 12 runs", "live": "polite", "hash": "#runs?outcome=fail"})
        self.assertRegex(result["note"], r"No runs? match")
        self.assertEqual(result["restored"], ["", True, "#runs"])

    def test_ledger_keys_and_sort_order_open_the_displayed_run(self) -> None:
        result = self.run_trial("""
const sort = $('[data-av-sort=n]');
sort.click();
if (numbers()[0] === 1) sort.click();
const order = numbers();
const stop = () => rows().filter(r => r.tabIndex === 0).map(r => Number(r.dataset.avRun) + 1);
const start = stop();
const first = rows()[0];
first.focus();
key(first, 'ArrowDown');
const moved = stop();
const second = rows()[1];
const focus = document.activeElement === second;
key(second,'Enter');
await waitFor(record, 'Enter did not open the focused row');
const n = record().dataset.run;
key(document.activeElement,'ArrowRight');
await waitFor(() => record()?.dataset.run !== n,'The next sorted run did not open');
const next = record().dataset.run;
key(document.activeElement,'Escape');
await waitFor(() => !record(), 'Could not close');
return {order,start,moved,focus,n,next};
""")
        self.assertEqual(result["order"], list(range(12, 0, -1)))
        self.assertEqual(result["start"], [12])
        self.assertEqual(result["moved"], [11])
        self.assertTrue(result["focus"])
        self.assertEqual([result["n"], result["next"]], ["10", "9"])

    def test_export_saves_the_shown_runs_and_the_complete_trial(self) -> None:
        data = kinds_trial(invalid=False)
        destination = self.dir / "downloads"
        destination.mkdir()
        result = self.run_trial("""
$('[data-av-filter-o=fail]').click();
const button = $('[data-av-csv]');
button.click();
$('[data-av-export=trial]').click();
return {numbers:numbers(), label:button.ariaLabel || button.innerText};
""", data=data, downloads=destination)
        self.assertRegex(result["label"], r"(?i)(shown|view|filtered)")
        self.assertEqual(result["numbers"], [1, 8])
        with (destination / "kinds-runs.csv").open(encoding="utf-8", newline="") as f:
            records = list(csv.DictReader(f))
        self.assertEqual([row["job"] for row in records], [data["runs"][i]["job"] for i in (0, 7)])
        self.assertEqual([row["outcome"] for row in records], ["fail", "fail"])
        self.assertTrue(all(row["cause"] for row in records))
        self.assertEqual(json.loads((destination / "kinds-trial.json").read_text(encoding="utf-8")), data)

    def test_every_run_link_opens_with_hostile_text_kept_as_text(self) -> None:
        result = self.run_trial("""
const evidence = [];
for (let i = 0; i < 12; i++) {
  location.hash = 'run-' + (i + 1);
  await waitFor(() => Number(record()?.dataset.run) === i, 'Missing record ' + (i + 1));
  if ($('x-hostile')) throw Error('Text became an element');
  evidence.push([record().closest('[role=dialog]').innerText,record().querySelector('.av-rv-why')?.innerText || ""]);
}
return evidence;
""", data=kinds_trial(invalid=True, hostile=True))
        for i, (text, _) in enumerate(result, start=1):
            self.assertIn(f"run {i} of 12", text.lower())
        causes = [cause for _, cause in result if cause]
        self.assertEqual(len(causes), 3)
        self.assertTrue(any(HOSTILE in cause for cause in causes))

    def test_search_reaches_a_reply_by_its_contents_without_knowing_the_title(self) -> None:
        spec = told_spec({"title": "Dispatch", "sections": [
            {"title": "Exchanges", "blocks": [
                {"type": "excerpts", "title": "First answer", "items": [{"text": "42|72|27"}]},
                {"type": "excerpts", "title": "Correction", "items": [
                    {"text": "**Updated edition:** `42|71|26|10:20`"}]},
            ]}
        ]})
        page = self.build("--spec", self.trial_file(spec))
        replies = self.drive(page, width=390, script=ACTIONS + """
const replies = [];
for (const query of ["updated edition", "42|72|27", "42|71|26|10:20"]) {
  key(document, "/");
  const input = document.activeElement;
  type(input, query);
  key(input, "Enter");
  await waitFor(() => !input.isConnected, "No result for " + query);
  const target = document.getElementById(location.hash.slice(1));
  if (!target?.contains(document.activeElement)) throw Error("Search lost focus for " + query);
  replies.push(target.innerText);
}
return replies;
""")["result"]
        for reply, expected in zip(replies, ["42|71|26|10:20", "42|72|27", "42|71|26|10:20"], strict=True):
            self.assertIn(expected, reply)

    def test_keyboard_reaches_marks_search_and_returns_to_the_same_run(self) -> None:
        page = self.build("--trial", EXAMPLES / "fictional-trial.json", "--narrative", EXAMPLES / "fictional-narrative.json")
        result = self.drive(page, width=1360, script=ACTIONS + """
const marks = all('[data-av-cases] [data-av-run]').filter(shown);
const group = marks[0].closest('[data-av-roving]');
const members = [...group.querySelectorAll('[data-av-run]')];
const stops = () => members.filter(m => m.tabIndex === 0);
const first = stops()[0];
if (!first) throw Error('No keyboard stop for the marks');
first.scrollIntoView({block:'center',behavior:'instant'});
await new Promise(requestAnimationFrame);
first.focus();
const lens = $('.av-lens');
const tip = {shown:shown(lens) && lens.classList.contains('is-on'), label:first.ariaLabel, text:lens.innerText};
key(first, 'ArrowRight');
const right = document.activeElement === members[1] && stops().length === 1 && stops()[0] === members[1];
key(document.activeElement, 'End');
const end = document.activeElement === members.at(-1);
key(document.activeElement, 'Home');
const home = document.activeElement === members[0];
const origin = document.activeElement;
origin.click();
await waitFor(record, 'No detail from a mark');
const opened = [record().dataset.run, origin.dataset.avRun, location.hash, lens.classList.contains('is-on')];
key(document.activeElement, 'Escape');
await waitFor(() => !record() && !location.hash, 'No return from detail');
const returned = document.activeElement === origin;
key(document, '/');
await waitFor(() => document.activeElement?.matches('input'), 'Search did not accept keyboard input');
const input = document.activeElement;
type(input,'ledger');
key(input,'Enter');
await waitFor(() => $('#runs')?.contains(document.activeElement), 'The keyboard search did not reach the run ledger');
return {marks:marks.length, stops:stops().length, titles:marks.filter(m => m.title).length, tip,
        right, end, home, opened, returned, skip:!!$('a.av-skip[href="#runs"]')};
""")["result"]
        self.assertGreater(result["marks"], 20)
        self.assertEqual(result["stops"], 1)
        self.assertEqual(result["titles"], 0)
        self.assertTrue(result["tip"]["shown"])
        for field in ["label", "text"]:
            self.assertIn("Passed", result["tip"][field])
            self.assertIn("Current guidance", result["tip"][field])
            self.assertIn("Alt text for a photo", result["tip"][field])
            self.assertIn("1", result["tip"][field])
        for key in ["right", "end", "home", "returned", "skip"]:
            self.assertTrue(result[key], key)
        run, selected, link, still_showing = result["opened"]
        self.assertEqual(run, selected)
        self.assertEqual(link, f"#run-{int(run) + 1}")
        self.assertFalse(still_showing)

    def test_print_includes_hidden_records_and_restores_the_filtered_selection(self) -> None:
        result = self.run_trial("""
$('[data-av-filter-o=fail]').click();
const snapshot = () => [numbers(), location.hash, document.documentElement.getAttribute('data-theme')];
const start = snapshot();
dispatchEvent(new Event('beforeprint'));
const print = numbers();
dispatchEvent(new Event('afterprint'));
return [start, print, snapshot()];
""")
        before, printed, restored = result
        self.assertEqual(before[0], [1, 8])
        self.assertEqual(printed, list(range(1, 13)))
        self.assertEqual(restored, before)
