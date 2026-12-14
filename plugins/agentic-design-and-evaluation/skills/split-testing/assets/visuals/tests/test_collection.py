"""A collection of reports, end to end: report.py --collection writes one
offline file with one copy of the library and every member's data, --check
names problems in the collection and in each member's narrative, a
specification mixes collection views with any other block, and in a real
browser the index filters and switches design, a member opens in full with its
own run links, two members open side by side, and nothing scrolls sideways at
phone width. The views themselves are checked in collection.cjs."""
from __future__ import annotations

import json
from pathlib import Path
import re
import unittest

from visual_harness import EXAMPLES, REPORT, NodeCases, Scratch, run_python, told_spec
import test_browser as TB


class CollectionViewsTest(NodeCases):
    """The composition, the index designs, the cross-report views and the side-by-side view (collection.cjs)."""

    script = "collection.cjs"
    minimum = 15

    def test_collection_views(self) -> None:
        self.run_script_cases()


def write_collection(directory: Path, costs: bool = False, **changes) -> Path:
    """Three members by file: the fictional trial with its narrative, the same trial and narrative again, and a
    comparison; the collection tells its own story and reads each of its sections. With `costs`, every run of the trial
    records a cost that differs by arm, and the trial its per-arm cost change from the baseline, so changes can be set
    against their cost."""
    collection = {
        "title": "Collected reports",
        "story": {"background": "Two readings of one invented trial and one invented lunch.", "intent": "Show a collection to a reader new to it.", "questions": ["Does the collection read as one story?"], "covers": "Three reports.", "notCovered": "Anything real."},
        "readings": {s: f"What the {s} views show here." for s in ("glance", "reports", "shifts", "timeline", "matchups")},
        "themes": [{"id": "trials", "label": "Trials", "summary": "Two readings of one trial."}, {"id": "choices", "label": "Choices", "summary": "One everyday choice."}],
        "members": [
            {"id": "fictional", "theme": "trials", "trial": "fictional-trial.json", "narrative": "narratives/fictional-narrative.json"},
            {"id": "again", "theme": "trials", "follows": "fictional", "date": "2026-10-16", "trial": "fictional-trial.json", "narrative": "narratives/again.json"},
            {"id": "sandwich", "theme": "choices", "comparison": "sandwich.json", "narrative": "sandwich-narrative.json"},
        ],
        "pairs": [{"a": "fictional", "b": "again"}],
    }
    collection.update(changes)
    (directory / "narratives").mkdir(exist_ok=True)
    for name, source in (("fictional-trial.json", EXAMPLES / "fictional-trial.json"), ("narratives/fictional-narrative.json", EXAMPLES / "fictional-narrative.json"),
                         ("sandwich.json", EXAMPLES / "comparisons/sandwich.json"), ("sandwich-narrative.json", EXAMPLES / "comparisons/sandwich-narrative.json")):
        (directory / name).write_text(source.read_text(encoding="utf-8"), encoding="utf-8")
    if costs:
        trial = json.loads((directory / "fictional-trial.json").read_text(encoding="utf-8"))
        arms = list(dict.fromkeys(r["arm"] for r in trial["runs"]))
        for r in trial["runs"]:
            r.setdefault("usage", {})["cost_usd"] = round(0.02 * (1 + 0.35 * arms.index(r["arm"])) * (1 + 0.05 * (r.get("repeat") or 0)), 4)
        # trial.py's per-case median difference in cost per run from the baseline, as a share, for every other arm.
        trial["baseline"] = "current"
        # One change costs twenty times its reference more per run (+2000%), past any fixed bound an axis might assume.
        trial["pct_vs_baseline"] = {a: {"cost_usd": {"median": 20.0 if i == len(arms) - 1 else round(0.35 * i - 0.2, 2)}} for i, a in enumerate(arms) if a != "current"}
        (directory / "fictional-trial.json").write_text(json.dumps(trial), encoding="utf-8")
    again = json.loads((EXAMPLES / "fictional-narrative.json").read_text(encoding="utf-8"))
    again["decision"] = {**again["decision"], "verdict": "mixed", "label": "Read again"}
    (directory / "narratives/again.json").write_text(json.dumps(again), encoding="utf-8")
    path = directory / "collection.json"
    path.write_text(json.dumps(collection), encoding="utf-8")
    return path


def embedded(page: Path, ident: str):
    found = re.search(rf'<script[^>]*id="{ident}"[^>]*>(.*?)</script>', page.read_text(encoding="utf-8"), re.S)
    return json.loads(found.group(1).replace("<\\/", "</")) if found else None


class CollectionCliTest(unittest.TestCase):
    def setUp(self) -> None:
        self._scratch = Scratch()
        self.dir = self._scratch.__enter__()

    def tearDown(self) -> None:
        self._scratch.__exit__(None, None, None)

    def test_writes_one_offline_file_with_one_library_and_every_member(self) -> None:
        source = write_collection(self.dir)
        page = self.dir / "collection.html"
        built = run_python(REPORT, "--collection", source, "--output", page)
        self.assertEqual(built.returncode, 0, built.stderr)
        self.assertRegex(built.stdout, r"^assembled .*collection\.html \(\d+ bytes\)")
        self.assertEqual(built.stderr, "", "a clean collection writes no warning")
        document = page.read_text(encoding="utf-8")
        self.assertEqual(len(re.findall(r'id="av-script-\d+"', document)), 1, "one copy of the library")
        self.assertIn("default-src 'none'", document)
        self.assertIn("<title>Collected reports</title>", document)
        data = embedded(page, "av-collection")
        self.assertEqual([m["id"] for m in data["members"]], ["fictional", "again", "sandwich"])
        self.assertEqual(data["members"][1]["trial"], json.loads((EXAMPLES / "fictional-trial.json").read_text(encoding="utf-8")), "a member's file is read relative to the collection")
        self.assertIsInstance(data["members"][2]["narrative"], dict)
        again = run_python(REPORT, "--collection", source, "--output", page)
        self.assertEqual(again.returncode, 0, again.stderr)
        self.assertTrue(again.stdout.startswith("unchanged "), "the same inputs write the same file")

    def test_check_names_problems_in_the_collection_and_in_each_narrative(self) -> None:
        source = write_collection(self.dir)
        clean = run_python(REPORT, "--check", "--collection", source)
        self.assertEqual(clean.returncode, 0, clean.stderr)
        self.assertIn("no problems", clean.stdout)
        data = json.loads(source.read_text(encoding="utf-8"))
        data["members"][1].update(follows="fictionl", theme="trails", date="16 Oct")
        data["members"].append({"id": "two words", "trial": "fictional-trial.json", "comparison": "sandwich.json"})
        data["pairs"].append({"a": "again", "b": "again"})
        narrative = json.loads((EXAMPLES / "fictional-narrative.json").read_text(encoding="utf-8"))
        narrative["decision"]["verdict"] = "adpot"
        (self.dir / "narrative.json").write_text(json.dumps(narrative), encoding="utf-8")
        data["members"][0]["narrative"] = "narrative.json"
        source.write_text(json.dumps(data), encoding="utf-8")
        checked = run_python(REPORT, "--check", "--collection", source)
        self.assertEqual(checked.returncode, 1, checked.stdout)
        for line in ('error: collection.members[1].follows: "fictionl" is not a report in this collection', 'hint: did you mean "fictional"?',
                     'error: collection.members[3].id: "two words" cannot be a report id', 'error: collection.members[3]: has more than one of "trial", "comparison" and "spec"',
                     "error: collection.pairs[1]: pairs a report with itself", "error: collection.members[0].narrative.decision.verdict:",
                     'warning: collection.members[1].theme: "trails" is not a theme in this collection', 'warning: collection.members[1].date: "16 Oct" is not a calendar day'):
            self.assertIn(line, checked.stderr)
        written = run_python(REPORT, "--collection", source, "--output", self.dir / "out.html")
        self.assertEqual(written.returncode, 0, written.stderr)
        self.assertIn("warning: the inputs have", written.stderr, "a report with problems is still written, and says so")

    def test_rejects_duplicate_json_before_replacing_a_collection_report(self) -> None:
        for scope in ("collection", "member"):
            with self.subTest(scope=scope):
                folder = self.dir / scope
                folder.mkdir()
                source = write_collection(folder)
                page = folder / "collection.html"
                good = run_python(REPORT, "--collection", source, "--output", page)
                self.assertEqual(good.returncode, 0, good.stderr)
                self.assertEqual(good.stderr, "")
                previous = page.read_bytes()
                before = page.stat()

                if scope == "collection":
                    location, key = "--collection", "members"
                    bad = source
                    text = '{"members": [], ' + bad.read_text(encoding="utf-8")[1:]
                else:
                    location, key = "collection.members[0].narrative", "verdict"
                    bad = folder / "narratives/fictional-narrative.json"
                    original = bad.read_text(encoding="utf-8")
                    self.assertIn('"verdict":', original)
                    text = original.replace('"verdict":', '"verdict": "reject", "verdict":', 1)
                bad.write_text(text, encoding="utf-8")

                checked = run_python(REPORT, "--check", "--collection", source)
                self.assertEqual(checked.returncode, 1, checked.stdout + checked.stderr)
                self.assertIn(f"error: {location}", checked.stderr)
                self.assertIn(f"duplicate object key {key!r}", checked.stderr)

                rendered = run_python(REPORT, "--collection", source, "--output", page, "--replace")
                self.assertEqual(rendered.returncode, 1, rendered.stdout + rendered.stderr)
                self.assertEqual(rendered.stdout, "")
                self.assertEqual(rendered.stderr, checked.stderr)
                self.assertEqual(page.read_bytes(), previous)
                self.assertEqual(page.stat().st_mtime_ns, before.st_mtime_ns)
                self.assertEqual(bad.read_text(encoding="utf-8"), text)

    def test_refuses_to_replace_collection_or_member_inputs(self) -> None:
        for source_name in ("collection.json", "narratives/fictional-narrative.json"):
            for alias in ("same-path", "symlink", "hardlink"):
                with self.subTest(source=source_name, alias=alias):
                    folder = self.dir / (Path(source_name).stem + "-" + alias)
                    folder.mkdir()
                    collection = write_collection(folder)
                    protected = folder / source_name
                    output = protected if alias == "same-path" else folder / "output.html"
                    if alias == "symlink":
                        output.symlink_to(protected)
                    elif alias == "hardlink":
                        output.hardlink_to(protected)

                    previous = protected.read_bytes()
                    protected_stat, output_stat = protected.stat(), output.lstat()
                    checked = run_python(REPORT, "--check", "--collection", collection, "--output", output, "--replace")
                    self.assertEqual(checked.returncode, 0, checked.stdout + checked.stderr)
                    rendered = run_python(REPORT, "--collection", collection, "--output", output, "--replace")
                    self.assertEqual(rendered.returncode, 1, rendered.stdout + rendered.stderr)
                    self.assertIn("output would overwrite an input", rendered.stderr)
                    self.assertEqual(protected.read_bytes(), previous)
                    self.assertEqual(protected.stat().st_ino, protected_stat.st_ino)
                    self.assertEqual(protected.stat().st_mtime_ns, protected_stat.st_mtime_ns)
                    self.assertEqual(output.lstat().st_ino, output_stat.st_ino)
                    self.assertEqual(output.lstat().st_mtime_ns, output_stat.st_mtime_ns)

    def test_replaces_a_separate_output_without_changing_collection_inputs(self) -> None:
        collection = write_collection(self.dir)
        member = self.dir / "narratives/fictional-narrative.json"
        previous_inputs = [path.read_bytes() for path in (collection, member)]
        output = self.dir / "existing report.html"
        output.write_text("An earlier report", encoding="utf-8")
        refused = run_python(REPORT, "--collection", collection, "--output", output)
        self.assertEqual(refused.returncode, 1, refused.stdout + refused.stderr)
        self.assertEqual(output.read_text(encoding="utf-8"), "An earlier report")
        rendered = run_python(REPORT, "--collection", collection, "--output", output, "--replace")
        self.assertEqual(rendered.returncode, 0, rendered.stdout + rendered.stderr)
        self.assertEqual(embedded(output, "av-collection")["members"][0]["narrative"], json.loads(previous_inputs[1]))
        self.assertEqual([path.read_bytes() for path in (collection, member)], previous_inputs)

    def test_refuses_a_missing_member_file_and_inputs_it_cannot_mix(self) -> None:
        source = write_collection(self.dir)
        data = json.loads(source.read_text(encoding="utf-8"))
        data["members"][1]["trial"] = "missing.json"
        broken = self.dir / "broken.json"
        broken.write_text(json.dumps(data), encoding="utf-8")
        page = self.dir / "out.html"
        missing = run_python(REPORT, "--collection", broken, "--output", page)
        self.assertEqual(missing.returncode, 1)
        self.assertIn("error: collection.members[1].trial file not found:", missing.stderr)
        self.assertIn("hint:", missing.stderr)
        self.assertFalse(page.exists(), "nothing is written")
        mixed = run_python(REPORT, "--collection", source, "--trial", EXAMPLES / "fictional-trial.json", "--output", page)
        self.assertEqual(mixed.returncode, 1)
        self.assertIn("--collection names each report's own files", mixed.stderr)
        shapeless = self.dir / "shapeless.json"
        shapeless.write_text('{"reports": []}', encoding="utf-8")
        self.assertIn('needs a "members" list', run_python(REPORT, "--collection", shapeless, "--output", page).stderr)

    def test_member_files_stay_inside_the_collection_directory(self) -> None:
        inner = self.dir / "inner"
        inner.mkdir()
        source = write_collection(inner)
        (self.dir / "outside.json").write_text('{"secret": "outside"}', encoding="utf-8")
        (inner / "link.json").symlink_to(self.dir / "outside.json")
        page = self.dir / "out.html"
        for name, message in (("../outside.json", "is outside the collection's directory"), (str(self.dir / "outside.json"), "is an absolute path"), ("link.json", "is outside the collection's directory")):
            with self.subTest(name=name):
                data = json.loads(source.read_text(encoding="utf-8"))
                data["members"][1]["narrative"] = name
                bad = inner / "bad.json"
                bad.write_text(json.dumps(data), encoding="utf-8")
                for args in (("--collection", bad, "--output", page), ("--check", "--collection", bad)):
                    refused = run_python(REPORT, *args)
                    self.assertEqual(refused.returncode, 1)
                    self.assertIn(f"error: collection.members[1].narrative: {name} {message}", refused.stderr)
                    self.assertIn("hint:", refused.stderr)
                self.assertFalse(page.exists(), "nothing is written, so nothing outside is embedded")

    def test_check_with_a_specification_checks_the_borrowed_collection(self) -> None:
        source = write_collection(self.dir)
        data = json.loads(source.read_text(encoding="utf-8"))
        data["members"][1].update(follows="missing", date="2026-02-30")
        source.write_text(json.dumps(data), encoding="utf-8")
        spec = self.dir / "spec.json"
        spec.write_text(json.dumps(told_spec({"title": "Mixed", "sections": [{"title": "Index", "blocks": [{"type": "reports"}]}]})), encoding="utf-8")
        checked = run_python(REPORT, "--check", "--spec", spec, "--collection", source)
        self.assertEqual(checked.returncode, 1, "the page checks the collection it borrows, so --check does too")
        self.assertIn('error: collection.members[1].follows: "missing" is not a report in this collection', checked.stderr)
        self.assertIn('warning: collection.members[1].date: "2026-02-30" is not a calendar day written YYYY-MM-DD, alone or with a time such as T09:30:00Z, so it is not used', checked.stderr)

    def test_a_member_may_be_a_specification_file(self) -> None:
        source = write_collection(self.dir)
        (self.dir / "custom.json").write_text(json.dumps(told_spec({"title": "Hand-built", "sections": [{"title": "Decision", "blocks": [{"type": "verdict", "verdict": "adopt", "headline": "Ship it."}]}]})), encoding="utf-8")
        data = json.loads(source.read_text(encoding="utf-8"))
        data["members"].append({"id": "custom", "spec": "custom.json"})
        source.write_text(json.dumps(data), encoding="utf-8")
        self.assertEqual(run_python(REPORT, "--check", "--collection", source).returncode, 0)
        page = self.dir / "c.html"
        self.assertEqual(run_python(REPORT, "--collection", source, "--output", page).returncode, 0)
        self.assertEqual(embedded(page, "av-collection")["members"][3]["spec"]["title"], "Hand-built")

    def test_a_specification_mixes_collection_views_with_any_block(self) -> None:
        source = write_collection(self.dir)
        spec = told_spec({"title": "Mixed", "sections": [
            {"title": "Story", "blocks": [{"type": "text", "text": "Why these two."}, {"type": "decisions", "themes": ["trials"]}]},
            {"title": "Index", "blocks": [{"type": "reports", "layouts": ["table"]}, {"type": "report-compare", "a": "fictional", "b": "again"}]},
        ]})
        path = self.dir / "spec.json"
        path.write_text(json.dumps(spec), encoding="utf-8")
        self.assertEqual(run_python(REPORT, "--check", "--spec", path, "--collection", source).returncode, 0)
        built = run_python(REPORT, "--spec", path, "--collection", source, "--output", self.dir / "mixed.html")
        self.assertEqual(built.returncode, 0, built.stderr)
        self.assertEqual(embedded(self.dir / "mixed.html", "av-spec")["title"], "Mixed")
        spec["sections"][1]["blocks"][1]["b"] = "agian"
        spec["sections"][1]["blocks"][0]["layouts"] = ["grid"]
        path.write_text(json.dumps(spec), encoding="utf-8")
        checked = run_python(REPORT, "--check", "--spec", path, "--collection", source)
        self.assertEqual(checked.returncode, 1)
        self.assertIn('error: sections[1].blocks[1] (report-compare).b: "agian" is not a report in this collection', checked.stderr)
        self.assertIn('warning: sections[1].blocks[0] (reports).layouts[0]: "grid" is not one of the allowed values', checked.stderr)
        alone = run_python(REPORT, "--check", "--spec", path)
        self.assertIn("the report-compare block needs a collection", alone.stderr)


READER = r"""
const all = (sel, root = document) => [...root.querySelectorAll(sel)];
const shown = el => el.getClientRects().length && getComputedStyle(el).visibility === "visible";
const visible = (sel, root) => all(sel, root).filter(shown);
const find = (sel, root) => {
  const el = visible(sel, root)[0];
  if (!el) throw Error("No visible " + sel + " at " + location.hash);
  return el;
};
const frame = () => new Promise(requestAnimationFrame);
const until = async (ready, what) => {
  const end = performance.now() + 4000;
  do {
    await frame();
    const result = ready();
    if (result) return result;
  } while (performance.now() < end);
  throw Error("Waiting for " + what + " at " + location.hash + " (" + document.title + ")");
};
const settled = async root => {
  await frame();
  await frame();
  await until(() => !root.getAnimations({subtree:true}).some(a =>
    a.playState === "running" && Number.isFinite(a.effect.getComputedTiming().endTime)), "animation to finish");
};
const homeReport = document.querySelector("[data-av-report]");
const view = key => until(() => key ? visible('[data-av-reader-host="' + key + '"]')[0] : shown(homeReport) && homeReport, key || "collection");
const go = async key => { location.hash = "#" + key; return view(key); };
const change = (sel, value) => {
  const el = find(sel);
  el.value = value;
  if (el.value !== value) throw Error("No choice " + value + " in " + sel);
  el.dispatchEvent(new Event(el.type === "search" ? "input" : "change", {bubbles:true}));
};
const layout = name => find('[data-av-layout="' + name + '"]').click();
const reports = () => [...new Set(visible("[data-av-coll-views] a[data-av-member]").map(a => a.hash.slice(8)))];
const rect = el => el.getBoundingClientRect();
const words = el => el.innerText.replace(/\s+/g, " ").trim();
const hover = async el => {
  const previous = visible(".av-lens").map(words).join("");
  el.dispatchEvent(new PointerEvent("pointerover",{bubbles:true,pointerType:"mouse"}));
  const lens = await until(() => visible(".av-lens").find(x => words(x) && words(x) !== previous), "point values");
  await settled(lens);
  return lens;
};
"""


class CollectionBrowserTest(TB.BrowserCase):
    def read(self, page: Path, script: str, width: int = 1280, **kwargs):
        return self.drive(page, width=width, script=READER + script, **kwargs)["result"]

    def test_filters_follow_the_reader_across_layouts_and_count_reports_not_questions(self) -> None:
        source = write_collection(self.dir)
        data = json.loads(source.read_text(encoding="utf-8"))
        data["members"][1]["models"] = ["model-x"]
        source.write_text(json.dumps(data), encoding="utf-8")
        page = self.build("--collection", source)
        out = self.read(page, """
const results = {};
const current = () => [words(find("[data-av-coll-count]")), reports()];
results.start = current();
find("[data-av-coll-verdict=adopt]").click();
results.adopt = current();
change("[data-av-coll-filter=theme]", "choices");
results.theme = current();
change("[data-av-coll-filter=q]", "SANDWICH");
results.search = current();
change("[data-av-coll-filter=model]", "model-x");
results.none = [current(), words(find("[data-av-coll-empty]"))];
find("[data-av-coll-clear]").click();
results.reset = current();
change("[data-av-coll-filter=model]", "model-x");
for (const name of ["cards","list","table","matrix"]) {
  layout(name);
  results[name] = [visible("[data-av-coll-views] > [data-view]").map(v => v.dataset.view), current()];
}
find("[data-av-coll-verdict=adopt]").click();
results.crossed = current();
return results;
""")
        full = ["3 reports", ["fictional", "again", "sandwich"]]
        self.assertEqual(out["start"], full)
        self.assertEqual(out["adopt"], ["2 of 3 reports", ["fictional", "sandwich"]])
        self.assertEqual(out["theme"], ["1 of 3 reports", ["sandwich"]])
        self.assertEqual(out["search"], out["theme"])
        self.assertEqual(out["none"][0], ["0 of 3 reports", []])
        self.assertIn("No report matches", out["none"][1])
        self.assertEqual(out["reset"], full)
        for name in ("cards", "list", "table", "matrix"):
            with self.subTest(layout=name):
                self.assertEqual(out[name], [[name], ["1 of 3 reports", ["again"]]])
        self.assertEqual(out["crossed"], ["0 of 3 reports", []])

    def test_search_order_and_a_copied_filtered_address(self) -> None:
        page = self.build("--collection", write_collection(self.dir))
        out = self.read(page, """
layout("table");
change("[data-av-coll-sort]", "decision");
const ordered = reports();
change("[data-av-coll-filter=q]", "SANDWICH");
return {ordered, found:reports(), hash:location.hash};
""")
        self.assertEqual(out["ordered"], ["fictional", "sandwich", "again"])
        self.assertEqual(out["found"], ["sandwich"])
        copied = self.read(page, """
return [reports(), find("[data-av-coll-filter=q]").value, find("[data-av-coll-sort]").value,
        find("[data-av-layout][aria-pressed=true]").dataset.avLayout];
""", fragment=out["hash"])
        self.assertEqual(copied, [["sandwich"], "SANDWICH", "decision", "table"])

    def table_orders(self, page: Path, column: str) -> list:
        return self.read(page, """
layout("table");
const column = %s;
const head = visible("[data-view=table] thead th").find(el => words(el).startsWith(column));
if (!head || !head.querySelector("button")) throw Error("No sort button for " + column);
const button = find("button", head);
button.click();
const up = [reports(), head.getAttribute("aria-sort")];
button.click();
return [up, [reports(), head.getAttribute("aria-sort")]];
""" % json.dumps(column))

    def test_sorting_evidence_keeps_equal_sized_reports_in_order(self) -> None:
        page = self.build("--collection", write_collection(self.dir))
        # Two trials of 96 runs and one report with 16 observations.
        self.assertEqual(self.table_orders(page, "Evidence"), [
            [["sandwich", "fictional", "again"], "ascending"],
            [["fictional", "again", "sandwich"], "descending"],
        ])

    def test_sorting_changes_never_ranks_one_measure_against_another(self) -> None:
        # Two trials whose candidates moved the pass rate by +50 and +10 points, and a comparison whose candidate took 0.3
        # minutes longer. Sorted by size alone, 0.3 minutes would sit between the two rates; reports on one measure sort
        # together instead.
        def trial(name: str, ref: str, cand: str) -> dict:
            runs = [{"job": f"c__{arm}__r{i}", "scenario": "c", "arm": arm, "repeat": i, "status": "ok", "passed": mark == "P", "valid": True}
                    for arm, marks in (("ref", ref), ("cand", cand)) for i, mark in enumerate(marks, 1)]
            return {"name": name, "plan": {"arms": {"ref": {"executor": "command"}, "cand": {"executor": "command"}}, "scenarios": [{"name": "c", "prompt": "Do it.", "required": []}]}, "runs": runs, "baseline": "ref"}
        timed = {"alternatives": [{"id": "x"}, {"id": "y"}], "baseline": "x", "metrics": [{"id": "minutes", "kind": "numeric", "unit": "min", "better": "lower", "primary": True}],
                 "observations": [{"alternative": a, "metric": "minutes", "value": v} for a, vs in (("x", (4.0, 4.0)), ("y", (4.3, 4.3))) for v in vs]}
        files = {"big.json": trial("big", "PFFF", "PPPF"), "small.json": trial("small", "PPPPPFFFFF", "PPPPPPFFFF"), "timed.json": timed}
        for name, value in files.items():
            (self.dir / name).write_text(json.dumps(value), encoding="utf-8")
        collection = {"title": "Changes", "members": [{"id": "big", "trial": "big.json"}, {"id": "timed", "comparison": "timed.json"}, {"id": "small", "trial": "small.json"}]}
        (self.dir / "changes.json").write_text(json.dumps(collection), encoding="utf-8")
        up, down = self.table_orders(self.build("--collection", self.dir / "changes.json"), "Change")
        for order, direction in (up, down):
            self.assertCountEqual(order, ["big", "small", "timed"])
            self.assertEqual(abs(order.index("big") - order.index("small")), 1, direction)
        self.assertLess(up[0].index("small"), up[0].index("big"))
        self.assertLess(down[0].index("big"), down[0].index("small"))

    def test_the_comparison_action_is_in_reach_where_the_second_report_is_chosen(self) -> None:
        page = self.build("--collection", EXAMPLES / "collection.json")
        for width in (390, 1320):
            with self.subTest(width=width):
                result = self.read(page, """
layout('cards');
for (const id of ['sandwich', 'research-directions']) {
  const box = find('[data-av-pick="'+id+'"]');
  box.scrollIntoView({block:'center', behavior:'instant'});
  box.click();
  await frame();
}
const link = find('[data-av-compare-go]');
await settled(link);
const r = rect(link);
const hit = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2);
if (!link.contains(hit)) return {y:r.top, height:innerHeight, coveredBy:hit?.tagName};
hit.click();
const comparison = await view('compare/sandwich/research-directions');
return {heading:words(find('h1',comparison)), url:location.hash};
""", width=width, height=830, reduced_motion=True)
                self.assertEqual(result.get("url"), "#compare/sandwich/research-directions", result)
                self.assertTrue(result["heading"])

    def test_opening_case_evidence_leaves_each_report_in_place(self) -> None:
        page = self.build("--collection", write_collection(self.dir))
        for width in (390, 1920):
            with self.subTest(width=width):
                out = self.read(page, """
const cards = visible("[data-view=cards] [data-member]");
const button = find("button[popovertarget]", cards[0]);
button.scrollIntoView({block:"center", behavior:"instant"});
await settled(find("[data-av-coll-views]"));
const places = () => cards.map(el => { const r = rect(el); return [r.x,r.y,r.width,r.height].map(Math.round); });
const before = places(), summary = words(cards[0]);
button.focus();
button.click();
const pop = find('[role=dialog]:popover-open');
await settled(pop);
const rows = visible("tbody tr", pop).map(words);
const during = places(), r = rect(pop);
find('button[aria-label="Close"]',pop).click();
await settled(pop);
return {before, during, after:places(), summary, rows, fits:r.left >= 0 && r.right <= innerWidth,
        closed:!visible('[role=dialog]:popover-open').length};
""", width=width)
                self.assertEqual(len(out["before"]), 3)
                self.assertEqual(out["before"], out["during"])
                self.assertEqual(out["before"], out["after"])
                self.assertTrue(out["closed"] and out["fits"])
                # Worked example passed 5/6, 4/4, 5/6, 1/6. Its equal-case mean rounds to 71%, pooled to 68%.
                self.assertRegex(out["summary"].lower(), r"worked example 71% case-balanced 15 of 22")
                self.assertIn("pooled 68%", out["summary"])
                self.assertEqual(len(out["rows"]), 4)
                self.assertTrue(any("Summarize minutes" in r and "4 of 4" in r for r in out["rows"]), out["rows"])

    def test_reader_opens_a_full_member_and_returns_by_history(self) -> None:
        page = self.build("--collection", write_collection(self.dir))
        out = self.read(page, """
const link = find('[data-view=cards] a[data-av-member="fictional"]');
link.scrollIntoView({block:"center",behavior:"instant"});
await settled(link.closest("[data-view]"));
const y = scrollY;
link.focus();
link.click();
const member = await view("report/fictional");
const title = find("h1", member);
const result = {title:words(title), focused:document.activeElement === title, headings:visible("h1").length,
                sections:visible("[data-av-section]", member).length};
history.back();
const back = async () => {
  const home = await view("");
  await settled(home);
  return [location.hash, document.activeElement === link, Math.abs(scrollY-y) < innerHeight/4,
          rect(link).top >= 0 && rect(link).bottom <= innerHeight];
};
result.back = await back();
history.forward();
await view("report/fictional");
result.forward = [location.hash, words(find("h1"))];
find('[data-av-toc="cases"]').click();
result.cases = location.hash;
find("[data-av-topbar] a").click();
result.top = location.hash;
return result;
""", fragment="#reports")
        title = json.loads((EXAMPLES / "fictional-narrative.json").read_text(encoding="utf-8"))["title"]
        self.assertEqual(out["title"], title)
        self.assertTrue(out["focused"])
        self.assertEqual(out["headings"], 1)
        self.assertGreater(out["sections"], 5)
        self.assertEqual(out["back"], ["#reports", True, True, True])
        self.assertEqual(out["forward"], ["#report/fictional", title])
        self.assertEqual(out["cases"], "#report/fictional/cases")
        self.assertEqual(out["top"], "#report/fictional/top")

    def test_escape_from_a_section_returns_focus_to_the_index(self) -> None:
        page = self.build("--collection", write_collection(self.dir))
        out = self.read(page, """
const link = find('[data-view=cards] a[data-av-member="sandwich"]');
link.focus();
link.click();
await view("report/sandwich");
find('[data-av-toc="results"]').click();
document.activeElement.dispatchEvent(new KeyboardEvent("keydown", {key:"Escape", bubbles:true}));
await view("");
return [location.hash,document.activeElement === link];
""", fragment="#reports")
        self.assertEqual(out, ["#reports", True])

    def test_run_controls_are_reachable_above_collection_navigation_and_pins(self) -> None:
        page = self.build("--collection", EXAMPLES / "collection.json")
        for width in (390, 1320):
            with self.subTest(width=width):
                out = self.read(page, """
const host = await view('report/reply-guidance');
find('[data-av-pin]', host).click();
const behind = [find('[data-av-reader-back]'),find('[data-av-unpin]')];
const hit = button => {
  const b = rect(button);
  return document.elementFromPoint(b.x + b.width / 2, b.y + b.height / 2);
};
const row = find('[data-av-ledger] [data-av-run]',host);
row.scrollIntoView({block:'center', behavior:'instant'});
row.click();
const sheet = await until(() => visible('[role=dialog]')[0], 'first run');
await settled(sheet);
const activeBehind = behind.some(el => shown(el) && el.contains(hit(el)));
for (const action of ['Next', 'Close']) {
  const button = find('button[aria-label='+action+']',sheet);
  const target = hit(button);
  if (!button.contains(target)) return {obscured:action, by:target?.tagName};
  target.dispatchEvent(new MouseEvent('click',{bubbles:true,cancelable:true}));
  await frame();
  if (action === 'Next' && location.hash !== '#report/reply-guidance/run-2') return {wrong:location.hash};
}
return {activeBehind, closed:!shown(sheet), returned:document.activeElement === row};
""", width=width, fragment="#report/reply-guidance", reduced_motion=True)
                self.assertEqual(out, {"activeBehind": False, "closed": True, "returned": True})

    def test_member_addresses_open_the_run_and_filter_only_its_ledger(self) -> None:
        page = self.build("--collection", write_collection(self.dir))
        out = self.read(page, r"""
const dialog = find('[role=dialog]');
const run = words(dialog);
find("button[data-av-insp-close]", dialog).click();
const closed = location.hash;
find("[data-av-filter-o=fail]").click();
const ledger = location.hash, count = words(find("[data-av-ledger-count]"));
const host = await view("report/fictional");
const cases = find('[data-av-toc="cases"]', host);
const links = [cases.hash, find('[data-av-section][id$="cases"] .av-section-link', host).hash,
               find('[data-av-toc="runs"]',host).hash, find('[data-av-topbar] a',host).hash];
find("[data-av-reader-next]").click();
await view("report/again");
const ids = all("[id]").map(el => el.id);
const missing = visible("[data-av-reader-host] [aria-labelledby]").flatMap(el =>
  el.getAttribute("aria-labelledby").split(/\s+/).filter(id => !el.closest("[data-av-reader-host]").contains(document.getElementById(id))));
return {run, closed, ledger, count, links, missing, duplicates:ids.filter((id,i) => ids.indexOf(id)!==i),
        next:[location.hash,words(find("[data-av-ledger-count]"))]};
""", fragment="#report/fictional/run-1")
        self.assertIn("Names the scene, the light and the mood without inventing detail.", out["run"])
        self.assertEqual(out["closed"], "#report/fictional")
        self.assertEqual(out["count"], "32 of 96 runs")
        self.assertEqual(out["next"], ["#report/again", "96 runs"])
        self.assertTrue(out["ledger"].startswith("#report/fictional/"))
        self.assertEqual(out["duplicates"], [])
        self.assertEqual(out["missing"], [])
        self.assertEqual(out["links"], ["#report/fictional/" + t for t in ("cases", "cases", "runs", "top")])
        self.assertEqual(self.read(page, 'return words(find("[data-av-ledger-count]"));', fragment=out["ledger"]), out["count"])
        y = self.read(page, """return rect(find('[data-av-section][id$="cases"]')).top;""", fragment=out["links"][0])
        self.assertTrue(0 <= y < 200, y)

    def test_pick_across_layouts_replace_the_oldest_and_read_both_reports(self) -> None:
        # In B, two timeouts become failures. Only the minutes case changes, from 4/4 to 4/6.
        # Equal case weights give (-1/3)/4 = -8.33 points. Pooled counts instead give -5.68.
        source = write_collection(self.dir)
        data = json.loads(source.read_text(encoding="utf-8"))
        again = json.loads((self.dir / "fictional-trial.json").read_text(encoding="utf-8"))
        for run in again["runs"]:
            if run["arm"] == "worked-example" and not run["valid"]:
                run.update(passed=False, valid=True, status="ok", invalid_reason=None)
        (self.dir / "again.json").write_text(json.dumps(again), encoding="utf-8")
        data["members"][1]["trial"] = "again.json"
        source.write_text(json.dumps(data), encoding="utf-8")
        page = self.build("--collection", source)
        out = self.read(page, """
const pick = id => find('[data-av-pick="' + id + '"]').click();
pick("sandwich");
layout("matrix");
pick("fictional");
const before = find("[data-av-compare-go]").hash;
layout("list");
pick("again");
layout("table");
const checked = visible("[data-av-pick]:checked").map(el => el.dataset.avPick);
const link = find("[data-av-compare-go]");
link.click();
const pair = await view("compare/fictional/again");
const sides = visible(".av-cx-rc-side", pair).map(el => [find("a[data-av-member]",el).hash,words(el)]);
const row = visible(".av-rc-row", pair).find(el => words(el).includes("Worked example"));
const summary = words(row);
find("button[popovertarget]",row).click();
const cases = visible("[role=dialog]:popover-open tbody tr").map(words);
find('[role=dialog]:popover-open button[aria-label=Close]').click();
find('[data-av-member-scope=again] a[href="#report/again"]',pair).click();
await view("report/again");
const next = find("[data-av-reader-next]");
next.click();
await view("report/sandwich");
const stepped = words(find("h1"));
find("[data-av-reader-prev]").click();
await view("report/again");
change("[data-av-reader-compare]","sandwich");
const mixed = await view("compare/again/sandwich");
return {before,checked,sides,summary,cases,stepped,apart:words(find(".av-cx-differs",mixed)),
        own:visible(".av-cx-rc-list",mixed).map(words), deltas:visible(".av-cx-rc-chip",mixed).length};
""")
        self.assertEqual(out["before"], "#compare/sandwich/fictional")
        self.assertEqual(out["checked"], ["fictional", "again"])
        self.assertEqual([s[0] for s in out["sides"]], ["#report/fictional", "#report/again"])
        self.assertIn("Adopt", out["sides"][0][1])
        self.assertIn("Read again", out["sides"][1][1])
        self.assertIn("15 of 22", out["summary"])
        self.assertIn("A 71%, B 63%", out["summary"])
        self.assertIn("−8 pts", out["summary"])
        self.assertEqual(len(out["cases"]), 4)
        self.assertTrue(any("Summarize minutes" in r and "4 of 4" in r and "4 of 6" in r and "−33 pts" in r for r in out["cases"]))
        self.assertEqual(out["stepped"], "Peanut butter or jelly?")
        self.assertIn("never subtracted", out["apart"])
        self.assertEqual(out["deltas"], 0)
        self.assertIn("15 of 24", out["own"][0])
        self.assertIn("2 of 2 decisive judgments", out["own"][1])

    def test_comparison_member_traces_a_result_to_its_observations(self) -> None:
        page = self.build("--collection", write_collection(self.dir))
        out = self.read(page, """
const metric = find('button[data-av-obs="alt=pb&metric=taste"]');
metric.focus();
metric.click();
const sheet = find('[role=dialog]');
const items = visible("li",sheet).map(words);
find("button[data-av-insp-close]",sheet).click();
const returned = document.activeElement === metric;
change("[data-av-obs-filter=metric]","taste");
change("[data-av-obs-filter=alt]","jelly");
find("[data-av-obs-valid=invalid]").click();
return {items,returned,hash:location.hash, rows:visible("[data-av-obs-body]>tr").map(words)};
""", fragment="#report/sandwich")
        self.assertTrue(out["returned"])
        self.assertEqual(len(out["items"]), 4)
        self.assertIn("Crunchy and salty, exactly what I wanted.", out["items"][0])
        self.assertEqual(len(out["rows"]), 1)
        self.assertIn("Dee had no jelly left", out["rows"][0])
        self.assertTrue(out["hash"].startswith("#report/sandwich/"))
        copied = self.read(page, 'return visible("[data-av-obs-body]>tr").map(words);', fragment=out["hash"])
        self.assertEqual(copied, out["rows"])

    def test_theme_follows_the_active_view_even_without_storage(self) -> None:
        page = self.build("--collection", write_collection(self.dir))
        for denied in (False, True):
            with self.subTest(denied=denied):
                states = self.read(page, """
const theme = () => document.documentElement.getAttribute("data-theme");
const saved = () => { try { return localStorage.getItem("av-theme"); } catch { return "unavailable"; } };
const button = () => find("button[data-av-theme]");
const state = () => [theme(), button().getAttribute("aria-label"), saved()];
const cycle = async () => {
  const before = theme();
  button().click();
  await until(() => theme() !== before, "theme change");
  return state();
};
const results = [state(), await cycle()];
find('[data-view=cards] a[data-av-member="fictional"]').click();
await view("report/fictional");
results.push(state(), await cycle());
dispatchEvent(new Event("beforeprint"));
dispatchEvent(new Event("afterprint"));
results.push(state(), await cycle());
find("[data-av-reader-back]").click();
await view("");
results.push(state());
return results;
""", no_local_storage=denied)
                modes = [None, "light", "light", "dark", "dark", None, None]
                self.assertEqual([s[0] for s in states], modes)
                self.assertEqual([s[2] for s in states], ["unavailable"] * len(modes) if denied else modes)
                for state, mode in zip(states, modes, strict=True):
                    self.assertIn(mode or "system", state[1].lower())

    def test_print_uses_a_light_page_and_only_the_open_report(self) -> None:
        page = self.build("--collection", write_collection(self.dir))
        out = self.read(page, """
document.documentElement.setAttribute("data-theme","dark");
dispatchEvent(new Event("beforeprint"));
const paper = getComputedStyle(document.body).backgroundColor;
const titles = visible("h1").map(words);
dispatchEvent(new Event("afterprint"));
return [paper,titles,document.documentElement.getAttribute("data-theme")];
""", fragment="#report/sandwich", media="print")
        self.assertEqual(out[1:], [["Peanut butter or jelly?"], "dark"])
        self.assertGreaterEqual(min(map(int, re.findall(r"\d+", out[0])[:3])), 230, out[0])

    def test_stale_and_self_comparisons_explain_the_problem_and_offer_return(self) -> None:
        page = self.build("--collection", write_collection(self.dir))
        for key, reason in (("report/nope", "nope"), ("compare/fictional/nope", "nope"),
                            ("compare/fictional/fictional", "different reports")):
            with self.subTest(route=key):
                out = self.read(page, """
const text = words(find("[data-av-reader-host]"));
const sides = visible(".av-cx-rc-side").length;
find("[data-av-reader-back]").click();
await view("");
return [text, sides,words(find("h1"))];
""", fragment="#" + key)
                self.assertEqual(out[2], "Collected reports")
                self.assertIn(reason, out[0].lower(), out[0][:250])
                self.assertEqual(out[1], 0)
                if reason == "nope":
                    self.assertRegex(out[0].lower(), "not .{0,30}collection|no report|unknown")

    def test_return_does_not_scroll_the_next_report_or_leave_global_listeners(self) -> None:
        page = self.build("--collection", write_collection(self.dir))
        out = self.read(page, """
const live = [];
for (const target of [window, document]) {
  const add = target.addEventListener, remove = target.removeEventListener;
  target.addEventListener = function(type, fn, opts) {
    if (!opts?.once) live.push({target,type,fn,signal:opts?.signal});
    return add.call(this,type,fn,opts);
  };
  target.removeEventListener = function(type, fn, opts) {
    const i = live.findIndex(x => x.target === this && x.fn === fn && x.type === type);
    if (i >= 0) live.splice(i,1);
    return remove.call(this,type,fn,opts);
  };
}
const link = find('[data-view=cards] a[data-av-member="fictional"]');
link.scrollIntoView({block:"center",behavior:"instant"});
await settled(link.closest("[data-view]"));
const origin = scrollY;
link.click();
await view("report/fictional");
history.back();
await view("");
find('[data-view=cards] a[data-av-member="sandwich"]').click();
await settled(await view("report/sandwich"));
const y = scrollY;
await go("report/again");
await go("report/fictional");
location.hash = "#reports";
await view("");
return {origin,y,live:live.filter(x => !x.signal?.aborted).map(x => x.type)};
""", fragment="#reports")
        self.assertGreater(out["origin"], 400)
        self.assertLessEqual(out["y"], 1)
        self.assertEqual(out["live"], [])

    def test_section_starts_clear_the_visible_bars_even_on_a_small_phone(self) -> None:
        path = write_collection(self.dir, kicker="Short")
        source = self.dir / "narratives/fictional-narrative.json"
        narrative = json.loads(source.read_text(encoding="utf-8"))
        narrative["kicker"] = " ".join(["A report with a long name"] * 6)
        source.write_text(json.dumps(narrative), encoding="utf-8")
        out = self.read(self.build("--collection", path), """
const gap = async (id, scroll) => {
  const section = find('[data-av-section][id$="' + id + '"]');
  if (scroll) section.scrollIntoView({block:"start",behavior:"instant"});
  await settled(section);
  const bottom = Math.max(...visible("[data-av-topbar], .av-reader-bar").map(x => rect(x).bottom));
  return rect(section).top - bottom;
};
const home = await gap("reports",true);
await go("report/fictional");
const member = await gap("cases",true);
location.hash = "#reports";
await view("");
const back = await gap("reports",true);
await go("report/fictional");
location.hash = "#story";
await view("");
return {home,member,back,direct:await gap("story",false)};
""", width=320)
        for when, gap in out.items():
            with self.subTest(when=when):
                self.assertTrue(-1 <= gap <= 24, gap)

    def test_setup_marks_are_reachable_by_tab_and_reveal_their_own_values(self) -> None:
        page = self.build("--collection", write_collection(self.dir, costs=True))
        target = '.av-cx-shift[data-member="fictional"] .av-cx-mark'
        out = self.drive(page, width=1440, tab_to=target, script=READER + """
const plot = find('.av-cx-shift[data-member="fictional"]');
plot.scrollIntoView({block:"center",behavior:"instant"});
await settled(plot);
const marks = visible(".av-cx-mark",plot);
const overlaps = marks.filter((a,i) => marks.slice(i+1).some(b => {
  const x = rect(a), y = rect(b);
  return x.left < y.right && y.left < x.right && x.top < y.bottom && y.top < x.bottom;
})).length;
const tips = [];
for (const mark of marks) {
  mark.focus({preventScroll:true});
  if (document.activeElement !== mark) throw Error("Setup mark did not take focus");
  tips.push(words(find(".av-lens")));
}
return {tips,overlaps,values:words(plot),ticks:visible(".av-cx-saxis span",plot).map(words)};
""")
        self.assertIsNotNone(out["tabs"])
        result = out["result"]
        self.assertEqual(result["ticks"], ["0%", "25%", "50%", "75%", "100%"])
        self.assertEqual(result["overlaps"], 0)
        self.assertEqual(len(result["tips"]), 4)
        for label, rate in (("Current guidance", "58%"), ("Current guidance (copy)", "50%"),
                            ("Checklist", "88%"), ("Worked example", "71%")):
            self.assertIn(label, result["values"])
            self.assertIn(rate, result["values"])
            self.assertTrue(any(label in t and rate in t for t in result["tips"]), result["tips"])

    def test_cost_and_gain_scales_cover_the_data_and_points_open_their_reports(self) -> None:
        page = self.build("--collection", write_collection(self.dir, costs=True))
        out = self.read(page, """
const plot = find(".av-cx-cg-plot");
plot.scrollIntoView({block:"center",behavior:"instant"});
await settled(plot);
const links = visible("a",plot);
const ticks = axis => visible(".av-cx-cg-" + axis + " span").map(words);
const sample = {x:ticks("x"),y:ticks("y"),links:links.map(a => a.hash)};
const point = links.find(a => a.hash === "#report/fictional" && a.textContent.includes("Checklist"));
sample.tip = words(await hover(point));
point.click();
await view("report/fictional");
sample.member = words(find("h1"));
return sample;
""", width=1440)
        self.assertCountEqual(out["links"], ["#report/fictional", "#report/again"] * 3)
        self.assertIn("checklist", out["member"].lower())
        for word in ("Checklist", "+29 pts", "+50%"):
            self.assertIn(word, out["tip"])
        for axis, bound in (("x", 2000), ("y", 29)):
            with self.subTest(axis=axis):
                ticks = [int(re.search(r"[+-]?\d+", t.replace("−", "-")).group()) for t in out[axis]]
                self.assertIn(0, ticks)
                self.assertGreaterEqual(max(ticks), bound, ticks)
                self.assertEqual(max(ticks), -min(ticks), ticks)
                self.assertTrue(all(t % 5 == 0 for t in ticks), ticks)

    def test_coincident_and_nearby_cost_points_remain_individually_reachable(self) -> None:
        # Eleven identical trials, then twelve reports spaced by only 0.35 percentage points in cost.
        path = write_collection(self.dir, costs=True)
        collection = json.loads(path.read_text(encoding="utf-8"))
        base = collection["members"][0]
        trial = json.loads((self.dir / "fictional-trial.json").read_text(encoding="utf-8"))
        copies = [base, collection["members"][1]] + [{**base, "id": f"copy-{i}"} for i in range(9)]
        nearby = []
        for i in range(12):
            t = {**trial, "pct_vs_baseline": {a: {"cost_usd": {"median": -0.0333 + 0.0035 * i}} for a in trial["pct_vs_baseline"]}}
            (self.dir / f"row-{i}.json").write_text(json.dumps(t), encoding="utf-8")
            nearby.append({**base, "id": f"row-{i}", "trial": f"row-{i}.json"})
        for name, members in (("identical", copies), ("nearby", nearby)):
            path.write_text(json.dumps({**collection, "members": members, "pairs": []}), encoding="utf-8")
            page = self.build("--collection", path)
            for width in (390, 1440):
                with self.subTest(case=name, width=width):
                    out = self.read(page, """
const plot = find(".av-cx-cg-plot");
plot.scrollIntoView({block:"center",behavior:"instant"});
await settled(plot);
const dots = visible("a",plot).map(a => {
  const r = rect(find(".av-glyph", a));
  return {a,x:r.left+r.width/2,y:r.top+r.height/2,r:r.width/2};
});
const box = rect(plot);
const outside = dots.filter(p => p.x-p.r < box.left-.5 || p.x+p.r > box.right+.5 ||
                            p.y-p.r < box.top-.5 || p.y+p.r > box.bottom+.5);
const overlaps = dots.filter((p,i) => dots.slice(i+1).some(q => Math.hypot(p.x-q.x,p.y-q.y) < p.r+q.r-.5));
const blocked = dots.filter(p => !p.a.contains(document.elementFromPoint(p.x,p.y)));
const point = dots[Math.floor(dots.length/2)];
const lens = await hover(point.a);
const r = rect(lens);
return {links:dots.map(p => p.a.hash), outside:outside.length, overlaps:overlaps.length, blocked:blocked.length,
        tip:words(lens), near:point.x >= r.left-2 && point.x <= r.right+2 && r.left >= 0 && r.right <= innerWidth};
""", width=width)
                    self.assertCountEqual(out["links"], ["#report/" + m["id"] for m in members] * 3)
                    self.assertEqual([out["outside"], out["overlaps"], out["blocked"]], [0, 0, 0],
                                     "points outside the plot, overlapping, or unreachable at their centers")
                    self.assertIn("cost per run", out["tip"])
                    self.assertTrue(out["near"])

    def test_nested_views_use_the_width_of_their_own_box(self) -> None:
        source = write_collection(self.dir)
        data = json.loads(source.read_text(encoding="utf-8"))
        data["story"]["glossary"] = [{"term": "A term long enough to need room of its own", "meaning": "A meaning written as a whole sentence, the way a reader new to the work needs it explained, with a clause or two more."}] * 3
        source.write_text(json.dumps(data), encoding="utf-8")
        page = self.build("--collection", source)
        for width in (1024, 1280, 1440):
            result = self.read(page, """
const cramped = () => { %s };
const home = cramped(), terms = visible(".av-gloss dd").length;
await go("compare/fictional/again");
return {home,terms,pair:cramped(), sides:visible("[data-av-member-scope]").length};
""" % TB.CRAMPED, width=width, fragment="#story")
            self.assertEqual([result["terms"], result["sides"]], [3, 2])
            for where in ("home", "pair"):
                with self.subTest(width=width, where=where):
                    self.assertEqual(result[where], [], "text squeezed under 200 px")

    def test_wide_screens_keep_paragraphs_whole_and_use_the_available_rows(self) -> None:
        sentence = "Each report holds its question, its rule, its decision and every run down to its checks."
        story = {"background": [" ".join([sentence] * 6), " ".join([sentence] * 6), " ".join([sentence] * 2)], "intent": "Show a collection to a reader new to it.",
                 "questions": ["Does the collection read as one story?"], "covers": "Three reports.", "notCovered": "Anything real.",
                 "glossary": [{"term": f"Term {i}", "meaning": sentence} for i in range(1, 8)]}
        themes = [{"id": "trials", "label": "Trials", "summary": " ".join([sentence] * 5)}, {"id": "choices", "label": "Choices", "summary": "One everyday choice."}]
        page = self.build("--collection", write_collection(self.dir, costs=True, story=story, themes=themes))
        for width in (1750, 1920):
            out = self.read(page, """
const groups = visible("[data-view=cards] [data-av-coll-items]");
const rows = groups.map(g => visible("[data-member]",g).map(el => {
  const r = rect(el);
  return [Math.round(r.top), Math.round(r.width), Math.round(rect(g).width)];
}));
const paragraphs = visible(".av-story-bg p, .av-cx-group-story p, .av-cx-card-head");
const split = paragraphs.filter(p => p.getClientRects().length > 1).map(words);
const long = paragraphs.filter(p => {
  const range = document.createRange();
  range.selectNodeContents(p);
  return [...range.getClientRects()].some(r => r.width > 48 * parseFloat(getComputedStyle(p).fontSize));
}).map(words);
const terms = visible(".av-gloss dt");
return {rows,split,long,paragraphs:paragraphs.map(words),terms:terms.length,
        columns:new Set(terms.map(t => Math.round(rect(t).left))).size};
""", width=width)
            with self.subTest(width=width):
                self.assertIn(story["background"][0], out["paragraphs"])
                self.assertIn(themes[0]["summary"], out["paragraphs"])
                self.assertEqual(out["split"], [])
                self.assertEqual(out["long"], [])
                self.assertEqual(out["terms"], 7)
                self.assertGreaterEqual(out["columns"], 2)
                (a, b), (single,) = out["rows"]
                self.assertEqual(a[0], b[0])
                self.assertAlmostEqual(a[1], b[1], delta=2)
                self.assertGreaterEqual(single[1], single[2] * .95, single)

    def test_phone_width_never_scrolls_any_index_reader_or_pair_sideways(self) -> None:
        page = self.build("--collection", write_collection(self.dir, costs=True))
        out = self.read(page, """
const check = () => { %s };
const readings = {};
for (const name of ["cards","list","table","matrix"]) {
  layout(name);
  const current = find("[data-view=" + name + "]");
  await settled(current);
  readings[name] = check();
}
for (const key of ["compare/fictional/sandwich","report/sandwich","report/fictional"]) {
  await settled(await go(key));
  readings[key] = check();
}
return readings;
""" % TB.OVERFLOW, width=390)
        for view, result in out.items():
            with self.subTest(view=view):
                self.assertEqual(result["offenders"], [])
                self.assertLessEqual(result["scrollWidth"], result["innerWidth"])

    def test_search_lists_each_report_under_the_name_the_index_gives_it(self) -> None:
        page = self.build("--collection", write_collection(self.dir))
        out = self.read(page, """
layout("list");
const listed = {};
for (const a of visible(".av-cx-line-title")) listed[a.hash.slice(8)] = a.textContent.trim();
layout("cards");
const searchLabel = async (id, query) => {
  find("[data-av-palette-open]").click();
  const input = await until(() => document.activeElement?.closest(".av-palette") && document.activeElement, "the search field");
  input.value = query;
  input.dispatchEvent(new Event("input", {bubbles: true}));
  await frame();
  const items = all(".av-palette-list > li");
  const at = items.findIndex(li => li.classList.contains("av-palette-group") && li.textContent.trim() === "Reports");
  const hit = at < 0 ? null : items.slice(at + 1).find(li => li.querySelector(".av-palette-hint")?.textContent === id);
  const label = hit ? hit.querySelector(".av-palette-label").textContent : null;
  input.dispatchEvent(new KeyboardEvent("keydown", {key: "Escape", bubbles: true}));
  await until(() => !visible(".av-palette-box").length, "search to close");
  return label;
};
const named = {};
for (const id of Object.keys(listed)) named[id] = await searchLabel(id, id);
return {listed, named, byHeadline: await searchLabel("sandwich", "would rather eat")};
""", width=1440)
        self.assertEqual(len(out["listed"]), 3)
        self.assertEqual(out["named"], out["listed"], "search names a report by everything its first link shows")
        self.assertEqual(out["byHeadline"], out["listed"]["sandwich"], "a phrase in the headline still finds the report by name")

    def test_timeline_months_read_over_the_rail_and_the_rail_starts_beneath_the_first(self) -> None:
        page = self.build("--collection", write_collection(self.dir))
        out = self.read(page, """
const tl = find(".av-cx-timeline");
tl.scrollIntoView({block: "center", behavior: "instant"});
await settled(tl);
const rail = getComputedStyle(tl, "::before");
const labels = [];
for (const s of visible(".av-cx-tl-month span", tl)) {
  s.scrollIntoView({block: "center", behavior: "instant"});
  await frame();
  const r = rect(s), x = rect(tl).left + parseFloat(rail.left) + parseFloat(rail.width) / 2;
  labels.push([s.textContent, s.contains(document.elementFromPoint(x, r.top + r.height / 2))]);
}
return {labels, railStartsUnderFirst: rect(tl.firstElementChild).top - rect(tl).top <= parseFloat(rail.top)};
""", width=1440)
        self.assertGreaterEqual(len(out["labels"]), 2)
        for month, over in out["labels"]:
            with self.subTest(month=month):
                self.assertTrue(over, "the rail is drawn across the month's label")
        self.assertTrue(out["railStartsUnderFirst"], "the rail shows above the first month")

    def test_the_stuck_toolbar_hides_the_cards_scrolling_beneath_it(self) -> None:
        page = self.build("--collection", write_collection(self.dir))
        out = self.read(page, """
const controls = find(".av-cx-controls"), cards = find(".av-cx-cards");
scrollTo({top: rect(cards).top + scrollY, behavior: "instant"});
await frame(); await frame();
const top = rect(controls).top;
scrollBy({top: 120, behavior: "instant"});
await frame(); await frame();
const c = rect(controls), y = c.top - 4;
const probes = [0.25, 0.75].map(f => c.left + f * c.width);
const behind = probes.map(x => visible(".av-cx-card").some(k => { const r = rect(k); return r.left < x && r.right > x && r.top < y && r.bottom > y; }));
const seen = probes.map(x => { const el = document.elementFromPoint(x, y); return !!el && !!el.closest(".av-cx-card"); });
return {stuck: Math.abs(c.top - top) < 1, behind, seen};
""", width=1440)
        self.assertTrue(out["stuck"])
        self.assertEqual(out["behind"], [True, True], "no card passes under the toolbar, so nothing was tested")
        self.assertEqual(out["seen"], [False, False], "a card shows through between the top bar and the toolbar")

    def test_a_card_ends_at_its_footer_beside_a_taller_one(self) -> None:
        source = write_collection(self.dir)
        data = json.loads(source.read_text(encoding="utf-8"))
        # The trial and the shorter comparison share a row, where the comparison's card used to stretch to the trial's.
        for member in data["members"]:
            member["theme"] = "trials" if member["id"] in ("fictional", "sandwich") else "choices"
        source.write_text(json.dumps(data), encoding="utf-8")
        page = self.build("--collection", source)
        out = self.read(page, """
layout("cards");
await settled(find("[data-av-coll-views]"));
const cards = visible(".av-cx-card");
const slack = cards.map(k => { const foot = k.querySelector(".av-cx-card-foot"); return Math.round(k.offsetHeight - foot.offsetTop - foot.offsetHeight - parseFloat(getComputedStyle(k).paddingBottom)); });
const rows = {};
for (const k of cards) (rows[k.offsetTop] = rows[k.offsetTop] || []).push(k.offsetHeight);
return {slack, rows: Object.values(rows)};
""", width=1440, reduced_motion=True)
        self.assertTrue(any(len(row) == 2 and abs(row[0] - row[1]) > 24 for row in out["rows"]), out["rows"])
        for slack in out["slack"]:
            self.assertLessEqual(slack, 1, "a card runs on past its footer")

if __name__ == "__main__":
    unittest.main()
