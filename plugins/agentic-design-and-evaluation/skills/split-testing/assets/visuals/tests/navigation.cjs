// Landmarks and headings as a reader moving by them meets the page: the top bar is its one banner, the report itself,
// its title first, is the main content, no heading skips a level, a view's own headings sit under its title or its
// section, and every header cell names its row or column. Run through the public renderers on the reports the
// examples compose.
"use strict";
const fs = require("node:fs");
const path = require("node:path");
const H = require("./harness.cjs");
const { test } = H;

const V = H.loadVisuals();
const read = (...parts) => JSON.parse(fs.readFileSync(path.join(H.VISUALS, "examples", ...parts), "utf8"));
const reports = {
  trial: V.trialReport(read("fictional-trial.json"), read("fictional-narrative.json")),
  "game design": V.comparisonReport(read("comparisons", "game-design.json"), read("comparisons", "game-design-narrative.json")),
  sandwich: V.comparisonReport(read("comparisons", "sandwich.json"), read("comparisons", "sandwich-narrative.json")),
  showcase: read("showcase-spec.json"),
};
const levels = html => [...html.matchAll(/<h([1-6])[\s>]/g)].map(m => Number(m[1]));
// Views and layouts with headings of their own that the composed examples do not draw.
const extra = { trial: [{ type: "plan" }, { type: "checks", by: "case" }, { type: "checks", required: false }, { type: "verdict", verdict: "none", rule: "Adopt the checklist if it passes more often." }] };

test("the top bar is the page's one banner, and the main content opens with the report's title", () => {
  for (const [name, spec] of Object.entries(reports)) {
    const html = V.renderReport(spec), main = H.element(html, "<main");
    // Outside main, and outside any article, aside, nav or section, a header is a banner landmark.
    const outside = html.replace(main, "");
    H.equal(H.count(outside, "<header"), 1, `${name}: headers outside main`);
    H.includes(outside, "data-av-topbar", `${name}: the top bar`);
    H.ok(main.includes("<h1") && main.indexOf("<h1") < main.indexOf("<section"), `${name}: the title opens main, before the first section`);
  }
});

test("no heading skips a level, from the title down through every section and view", () => {
  for (const [name, spec] of Object.entries(reports)) {
    const seen = levels(V.renderReport(spec));
    H.equal(seen[0], 1, `${name}: the first heading`);
    seen.forEach((level, i) => { if (i && level > seen[i - 1] + 1) H.fail(`${name}: heading ${i + 1} is h${level} right after h${seen[i - 1]}`); });
  }
});

test("each view has one top heading under its section, with and without a supplied title", () => {
  const checked = new Set();
  for (const [name, spec] of Object.entries(reports)) {
    const ctx = V.createContext(spec, spec.cases || {});
    for (const block of [...spec.sections.flatMap(s => s.blocks || []), ...(extra[name] || [])]) {
      const { title: _title, ...bare } = block;
      const untitled = levels(V.renderBlock(bare, ctx)), titled = levels(V.renderBlock({ ...bare, title: "A title" }, ctx));
      checked.add(block.type);
      for (const headings of [untitled, titled]) {
        const label = name + " " + block.type;
        H.equal(headings[0], 3, label + " starts one level below its section");
        for (const [i, level] of headings.slice(1).entries()) {
          H.ok(level > 3 && level <= headings[i] + 1, label + " misnested heading " + level);
        }
      }
    }
  }
  for (const type of ["verdict", "setup", "cases", "checks", "cost", "plan", "failures", "alternatives", "preferences", "decision-matrix"]) H.ok(checked.has(type), `a ${type} view with headings was checked`);
});

test("every header cell names its row or column, so a matrix's empty corner is no header", () => {
  const matrix = V.renderBlock({ type: "matrix", columns: [{ id: "a", label: "Alpha" }, { id: "b", label: "Beta" }], rows: [{ id: "r", label: "Reads the file" }], cells: [{ row: "r", column: "a", status: "pass", text: "yes" }] }, V.createContext({}));
  for (const [name, html] of [["a matrix", matrix], ...Object.entries(reports).map(([n, spec]) => [n, V.renderReport(spec)])]) {
    const empty = [...html.matchAll(/<th\b[^>]*>([\s\S]*?)<\/th>/g)].filter(m => !m[1].replace(/<[^>]*>/g, "").trim());
    H.equal(empty.length, 0, `${name}: empty header cells${empty.length ? ` such as ${empty[0][0].slice(0, 80)}` : ""}`);
  }
});

test("the decision rule beside a verdict is part of it, not a landmark of its own", () => {
  const html = V.renderBlock({ type: "verdict", verdict: "adopt", headline: "Adopt.", rule: "Adopt it when it passes more often.", checks: [{ label: "Pass rate", observed: "80%", met: true }] }, V.createContext({}));
  H.includes(H.text(html), "Adopt it when it passes more often.", "the rule beside the verdict");
  H.excludes(html, "<aside", "a complementary landmark inside the verdict");
});

H.report();
