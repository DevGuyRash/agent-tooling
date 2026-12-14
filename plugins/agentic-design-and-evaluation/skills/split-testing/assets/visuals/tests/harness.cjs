// Node-side checks use the shipped bundle and a fresh registry per context.
// The matching Python wrapper reads one JSON result per named case.
"use strict";
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

const VISUALS = path.resolve(__dirname, "..");
const BUNDLE = path.join(VISUALS, "dist", "agentic-visuals.js");
let script;

/** A fresh AgenticVisuals global. `globals` seeds the context (for example a
 * stub `document`, which makes the bundle auto-mount as it loads). */
function loadVisuals(globals = {}) {
  script ||= new vm.Script(fs.readFileSync(BUNDLE, "utf8"), { filename: BUNDLE });
  const context = vm.createContext({ console, ...globals });
  script.runInContext(context);
  if (!context.AgenticVisuals) throw new Error("dist/agentic-visuals.js did not define AgenticVisuals");
  return context.AgenticVisuals;
}

/** Values created inside the vm realm have foreign prototypes; compare plain copies. */
const plain = value => JSON.parse(JSON.stringify(value));

// ------------------------------------------------------------------ cases

const results = [];
function run(name, fn, defect) {
  try { fn(); return { name, defect, error: null }; }
  catch (error) { return { name, defect, error: error instanceof Error ? error.message : String(error) }; }
}
/** A behavior the library must have. */
function test(name, fn) { results.push(run(name, fn, false)); }
/** A known library defect: expected to fail until the library is fixed, at
 * which point the Python side asks for the case to become an ordinary test. */
test.defect = (name, fn) => { results.push(run(name, fn, true)); };
function report() { process.stdout.write(JSON.stringify(results) + "\n"); }

// ------------------------------------------------------------------ assertions

function fail(message) { throw new Error(message); }
function snippet(html, needle, radius = 120) {
  const at = html.indexOf(needle);
  return at < 0 ? "" : html.slice(Math.max(0, at - radius), at + needle.length + radius);
}
function includes(html, needle, what = needle) {
  if (!html.includes(needle)) fail(`expected ${what} in the output`);
}
function excludes(html, needle, what = needle) {
  if (html.includes(needle)) fail(`unexpected ${what} in the output: …${snippet(html, needle)}…`);
}
function equal(actual, expected, what) {
  const a = JSON.stringify(actual), e = JSON.stringify(expected);
  if (a !== e) fail(`${what}: expected ${e}, got ${a}`);
}
function ok(value, what) { if (!value) fail(what); }
/** Problems apart from the story and readings every report must carry, for cases that test other rules; the
 * story's own checks are tested in story.cjs. */
const STORY_FAMILY = /^missing "story"|^missing "rule"|^no reading for|^says nothing about what (its views show|this view shows)|^says nothing$|^is blank$|^does not describe|^lists no question|^points the reader at|has no summary$/;
function withoutStory(problems) { return plain(problems).filter(p => !STORY_FAMILY.test(p.message) && !/(^|\.)story(\.|\[|$)/.test(p.where)); }
function count(html, needle) { return html.split(needle).length - 1; }
function throws(fn, pattern, what) {
  try { fn(); } catch (error) {
    if (pattern && !pattern.test(String(error && error.message))) fail(`${what}: wrong error "${error && error.message}"`);
    return;
  }
  fail(`${what}: expected an error`);
}

/** The markup of the element that opens at `marker`, through its matching close.
 * Enough for the library's own well-formed output; not a general HTML parser. */
function element(html, marker) {
  const start = html.indexOf(marker);
  if (start < 0) fail(`no element matching ${marker}`);
  const open = html.lastIndexOf("<", start);
  const tag = /^<([a-z0-9-]+)/i.exec(html.slice(open))[1];
  const re = new RegExp(`<(/?)${tag}(?=[\\s>/])`, "gi");
  re.lastIndex = open;
  let depth = 0, m;
  while ((m = re.exec(html))) {
    depth += m[1] ? -1 : 1;
    if (depth === 0) return html.slice(open, html.indexOf(">", m.index) + 1);
  }
  fail(`unclosed element at ${marker}`);
}

/** Every hover card in rendered markup, as a reader sees it: its heading above (`over`), its title, its rows as an
 * object of label to value, and its note; a mark with plain words has them as `title`. */
function cards(html) {
  const unescape = v => v.replace(/&quot;/g, '"').replace(/&#39;/g, "'").replace(/&lt;/g, "<").replace(/&gt;/g, ">").replace(/&amp;/g, "&");
  return [...html.matchAll(/data-av-tip="([^"]*)"/g)].map(m => {
    const raw = unescape(m[1]);
    if (!raw.startsWith("{")) return { over: "", title: raw, rows: {}, note: "" };
    const c = JSON.parse(raw);
    return { over: c.over || "", title: c.title, rows: Object.fromEntries(c.rows || []), note: c.note || "" };
  });
}

/** Section ids of a rendered report, in order. */
function sectionIds(html) {
  return [...html.matchAll(/<section\b(?=[^>]*\bdata-av-section\b)[^>]*\sid="([^"]+)"/g)].map(m => m[1]);
}

function frame(html, type) { return element(html, 'data-av-block="' + type + '"'); }

/** The words in a rendered fragment, independent of line wrapping and inline markup. */
function text(html) {
  return html.replace(/<wbr\s*\/?>/gi, "").replace(/<[^>]*>/g, " ")
    .replace(/&#39;/g, "'").replace(/&quot;/g, '"').replace(/&lt;/g, "<").replace(/&gt;/g, ">")
    .replace(/&nbsp;/g, " ").replace(/&amp;/g, "&").replace(/\s+/g, " ").trim();
}

function row(html, label) {
  const found = (html.match(/<tr\b[^>]*>[\s\S]*?<\/tr>/g) || []).find(tr => text(tr).includes(label));
  if (!found) fail("no row containing " + label);
  return found;
}

module.exports = {
  cards,
  VISUALS, loadVisuals, plain, test, report,
  fail, includes, excludes, equal, ok, count, withoutStory, throws, element, frame, text, row, sectionIds, snippet,
};
