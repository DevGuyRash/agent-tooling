"""Check recorded evidence as a reader actually opens each run in the offline document."""
from __future__ import annotations

import json
from pathlib import Path
import re

import test_browser as browser
from visual_harness import EXAMPLES, write_hostile_fixtures


class RunRecordTest(browser.BrowserCase):
    def records(self, page: Path, *numbers: int) -> list[dict]:
        script = f"const numbers = {json.dumps(numbers)};\n" + r"""
const cards = [];
for (const n of numbers) {
  location.hash = 'run-' + n;
  const selector = '[role="dialog"] .av-rv[data-run="' + (n-1) + '"]';
  let view = null;
  for (let tries = 0; tries < 120; ++tries) {
    await new Promise(requestAnimationFrame);
    view = document.querySelector(selector);
    if (view && view.getClientRects().length) break;
  }
  if (!view?.getClientRects().length) throw Error('No open record for run ' + n);
  const dialog = view.closest('[role="dialog"]');
  const checks = [...view.querySelectorAll('tbody tr')].map(row => row.innerText);
  cards.push({
    title: dialog.innerText.split('\n').slice(0, 5).join(' '),
    text: view.innerText, record: view.textContent, checks,
    fields: [...view.querySelectorAll('dt')].map(el => el.innerText),
    why: view.querySelector('.av-rv-why')?.innerText || '',
    injected: !!document.querySelector("x-hostile"),
    buttons: [...dialog.querySelectorAll('button')].map(b => b.ariaLabel || b.innerText)
  });
}
return cards;
"""
        return self.drive(page, width=998, height=905, script=script)["result"]

    def test_a_run_keeps_its_number_source_reply_and_judgment(self) -> None:
        source, narrative = EXAMPLES / "fictional-trial.json", EXAMPLES / "fictional-narrative.json"
        trial = json.loads(source.read_text(encoding="utf-8"))
        labels = json.loads(narrative.read_text(encoding="utf-8"))["cases"]
        run = trial["runs"][0]
        card, = self.records(self.build("--trial", source, "--narrative", narrative), 1)
        self.assertIn(f"run 1 of {len(trial['runs'])}", card["title"].lower())
        self.assertIn(labels[run["scenario"]], card["text"])
        self.assertIn(run["judge"]["reason"], card["text"])
        self.assertIn(run["final_message_excerpt"], card["record"])
        self.assertIn(f"{trial['run_directory'].rstrip('/')}/runs/{run['job']}/", card["record"])
        for check in run["checks"]:
            self.assertIn(check, card["record"])

    def test_failed_passed_and_invalid_runs_retain_their_distinct_evidence(self) -> None:
        trial = browser.kinds_trial(invalid=True)
        trial["plan"]["scenarios"][0]["required"].append("recorded_later")
        for run in trial["runs"][1:6]:
            run["checks"]["recorded_later"] = True
        trial["runs"][1].pop("setup_seconds")
        page = self.build("--trial", self.trial_file(trial))
        failed, passed, judged, invalid = self.records(page, 1, 2, 8, 12)
        self.assertIn("within_budget", failed["why"])
        self.assertIn("pricing-down: median 0.650 s, limit 0.400 s", failed["text"])
        checks = " ".join(failed["checks"]).lower()
        self.assertIn("recorded_later", checks)
        self.assertIn("not recorded", checks)
        self.assertIn("required", checks)
        self.assertLess(checks.index("within_budget"), checks.index("results_correct"))
        self.assertFalse(passed["why"])
        self.assertNotIn("Setup", passed["fields"])
        self.assertNotIn("Judging", passed["fields"])
        self.assertIn("Judging", judged["fields"])
        self.assertIn("Invents a detail the source lacks.", judged["why"])
        self.assertIn("run 8 of 12", judged["title"].lower())
        self.assertTrue(any("link" in name.lower() for name in judged["buttons"]))
        self.assertIn("invalid", invalid["text"].lower())
        self.assertIn("timeout", invalid["record"].lower())
        self.assertNotIn("Why it failed", invalid["why"])
        self.assertIn("--retry-invalid", invalid["why"])

    def test_literal_fields_survive_opening_each_record(self) -> None:
        paths = write_hostile_fixtures(self.dir / "fixtures")
        trial = json.loads(paths["trial"].read_text(encoding="utf-8"))
        fields = set(re.findall(r'<x-hostile id="h-([^"]+)"', str(trial["runs"])))
        self.assertIn("invalid-excerpt", fields)
        shown = set()
        for options in ((), ("--narrative", paths["narrative"])):
            page = self.build("--trial", paths["trial"], *options)
            cards = self.records(page, *range(1, len(trial["runs"]) + 1))
            self.assertEqual(len(cards), len(trial["runs"]))
            self.assertTrue(cards[1]["why"])
            self.assertTrue(cards[2]["why"])
            for card in cards:
                self.assertFalse(card["injected"])
                shown.update(re.findall(r'<x-hostile id="h-([^"]+)"', card["record"]))
        self.assertFalse(fields - shown, "run fields missing from the reader")
