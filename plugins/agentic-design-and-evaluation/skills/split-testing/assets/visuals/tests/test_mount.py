"""Read the real assembler's embedded inputs through the browser entry point."""
from __future__ import annotations

import json
import re

import test_browser as browser
from visual_harness import EXAMPLES, VISUALS, run_python, told_spec


class MountTest(browser.BrowserCase):
    def test_trial_and_narrative_open_with_the_decision_and_its_context(self) -> None:
        narrative = EXAMPLES / "fictional-narrative.json"
        page = self.build("--trial", EXAMPLES / "fictional-trial.json", "--narrative", narrative)
        state = self.drive(page, width=1280, script="""
const shell = document.querySelector("[data-av-mount][data-av-mounted]");
return {
  title: shell.querySelector("h1").innerText,
  sections: [...shell.querySelectorAll("section[data-av-section]")].map(s => s.id),
  mountedAgain: AgenticVisuals.autoMount()
};
""")["result"]
        self.assertEqual(state["title"], json.loads(narrative.read_text(encoding="utf-8"))["title"])
        self.assertEqual(state["sections"], ["verdict", "story", "setup", "arms", "cases", "failures", "checks", "pairwise", "cost", "invalid", "runs"])
        self.assertFalse(state["mountedAgain"])

    def test_spec_borrows_the_trial_beside_it(self) -> None:
        trial = EXAMPLES / "fictional-trial.json"
        spec = told_spec({"title": "Spec title", "sections": [{"title": "Arms", "blocks": [{"type": "ladder"}]}]},
                         trial=json.loads(trial.read_text(encoding="utf-8")))
        page = self.build("--trial", trial, "--spec", self.trial_file(spec))
        self.assertEqual(self.drive(page, width=1024, script="""
const ladder = document.querySelector('[data-av-block="ladder"]');
return [document.querySelector("h1").innerText, !!ladder.querySelector('[data-arm="checklist"]'),
        !!document.querySelector('.av-block-error')];
""")["result"], ["Spec title", True, False])

    def test_comparison_uses_the_narrative_and_includes_the_groups(self) -> None:
        data = EXAMPLES / "comparisons"
        narrative = json.loads((data / "research-directions-narrative.json").read_text(encoding="utf-8"))
        page = self.build("--data", data / "research-directions.json", "--narrative", self.trial_file({**narrative, "title": "Directions"}))
        self.assertEqual(self.drive(page, width=1280, script="""
return [document.querySelector("h1").innerText, !!document.querySelector("section#groups")];
""")["result"], ["Directions", True])

    def damaged_document(self, block: str, value: str) -> str:
        # An edited or damaged offline copy can reach the browser even though the CLI refuses to write it.
        page = self.build("--trial", EXAMPLES / "fictional-trial.json", "--narrative", EXAMPLES / "fictional-narrative.json")
        html = page.read_text(encoding="utf-8")
        pattern = f'<script type="application/json" id="{block}">.*?</script>'
        html, count = re.subn(pattern, f'<script type="application/json" id="{block}">{value}</script>', html, flags=re.S)
        self.assertEqual(count, 1)
        page.write_text(html, encoding="utf-8")
        return self.browse(page)

    def test_an_unreadable_narrative_leaves_the_trial_available(self) -> None:
        dom = self.damaged_document("av-narrative", "{not json")
        self.assertIn('data-av-verdict="none"', dom)
        self.assertIn('data-arm="checklist"', dom)

    def test_unusable_trial_shows_a_visible_error(self) -> None:
        dom = self.damaged_document("av-trial", '{"runs":"not a list"}')
        self.assertIn('role="alert"', dom)
        self.assertIn("This report could not render.", dom)

    def test_without_data_the_target_stays_unmounted(self) -> None:
        dom = self.damaged_document("av-trial", "null")
        self.assertIn("data-av-mount", dom)
        self.assertNotIn("data-av-mounted", dom)
        self.assertNotIn("data-av-ready", dom)

    def test_a_registered_block_can_open_the_run_it_describes(self) -> None:
        body = self.dir / "body.html"
        body.write_text("<div data-av-mount></div>", encoding="utf-8")
        renderer = self.dir / "source.js"
        renderer.write_text("""
AgenticVisuals.registerBlock('source', (b, ctx) => {
  const run = ctx.runs.find(x => x.job === 'label-a-photo__current__r1');
  return AgenticVisuals.blocks.frame('source', b,
    '<button type="button" data-run="' + ctx.runIndex.get(run) + '">Source record</button>');
});
""", encoding="utf-8")
        trial = EXAMPLES / "fictional-trial.json"
        spec = told_spec({"title": "Originals", "sections": [
            {"title": "Photographs", "blocks": [{"type": "source", "title": "Our caption"}]}
        ]}, trial=json.loads(trial.read_text(encoding="utf-8")))
        path = self.dir / "spec.json"
        path.write_text(json.dumps(spec), encoding="utf-8")
        page = self.dir / "assembled.html"
        build = run_python(VISUALS / "assemble.py", "--body", body, "--title", spec["title"],
                           "--style", VISUALS / "styles/agentic-visuals.css",
                           "--script", VISUALS / "dist/agentic-visuals.js", "--script", renderer,
                           "--data", f"av-spec={path}", "--data", f"av-trial={trial}", "--output", page)
        self.assertEqual(build.returncode, 0, build.stderr)
        result = self.drive(page, width=960, script="""
const button = document.querySelector('[data-av-block="source"] button[data-run]');
button.click();
await new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)));
const record = document.querySelector('[role=dialog] [data-run]');
return [button.innerText, location.hash, record?.dataset.run, record?.innerText];
""")["result"]
        self.assertEqual(result[:3], ["Source record", "#run-1", "0"])
        self.assertIn("Names the scene, the light and the mood without inventing detail.", result[3])
